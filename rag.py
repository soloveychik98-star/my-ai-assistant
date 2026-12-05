"""
База знаний (RAG): документы из папки docs + документы, загруженные
пользователем через интерфейс. Индекс Chroma хранится на диске и не
пересчитывается при каждом запуске. Найденные куски снабжаются
названием источника — модель может ссылаться на документ.

Эмбеддинги — ЛОКАЛЬНЫЕ (sentence-transformers), без платного API GigaChat:
решает ошибку «402 Payment Required» на /v1/embeddings.

Переранжирование (новое):
- векторная близость (Chroma) комбинируется с лексическим перекрытием
  запроса и фрагмента (TF-IDF cosine) — векторная модель ловит смысл,
  лексика отсеивает «случайно похожие» куски,
- дедупликация почти одинаковых фрагментов,
- приоритет личных документов пользователя над общей базой,
- свежесть документа (реестр хранит дату добавления).

Прочее как раньше:
- уникальный doc_id у каждого документа: удаление не задевает одноимённые,
- копии текстов документов сохраняются в data/kb/ — возможна авто-переиндексация,
- лимиты: документов на пользователя, чанков на документ, длины запроса,
- аудит загрузки/удаления через chat_storage.log_event.
"""
import json
import math
import time
import uuid
import hashlib
import logging
from pathlib import Path

import streamlit as st

from config import GIGACHAT_AUTH_KEY, DATA_DIR
from chat_storage import log_event

logger = logging.getLogger("assistant")

# Отдельная папка: векторы новой модели (384-мерные) несовместимы со старыми
# (1024 от GigaChat) — смешивать в одной коллекции нельзя.
CHROMA_DIR = Path(__file__).parent / "chroma_db_local"
EMBED_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CHUNK_SIZE = 800
BASE_COLLECTION = "base_knowledge"

MAX_DOCS_PER_USER = 50      # максимум документов в личной базе
MAX_DOC_CHUNKS = 300        # максимум чанков на один документ
MAX_DOC_TEXT = 200_000      # максимум символов текста документа
QUERY_MAX_CHARS = 500       # максимум длины поискового запроса
CONTEXT_MAX_CHARS = 6000    # максимум символов итогового контекста для промпта
SEARCH_K = 6                # кандидатов из каждой коллекции (до переранжирования)
MAX_REINDEX_CHUNKS = 1500   # лимит чанков за одну авто-переиндексацию
FINAL_K = 4                 # сколько фрагментов попадает в итоговый контекст

# ---------- Параметры переранжирования ----------
LEX_WEIGHT = 0.35           # вес лексического перекрытия (TF-IDF) в итоговой оценке
USER_DOC_PRIORITY = 1.15    # множитель для личных документов пользователя
FRESHNESS_DAYS = 14         # документы младше этого срока получают бонус
FRESHNESS_BONUS = 0.05      # величина бонуса за свежесть
DEDUP_SIM_THRESHOLD = 0.85  # порог сходства для дедупликации фрагментов
MIN_SCORE = 0.05            # ниже этого итогового балла фрагмент отбрасывается


def _safe_name(user: str) -> str:
    return "".join(c for c in (user or "") if c.isalnum() or c == "_") or "guest"


@st.cache_resource(show_spinner=False)
def _embedder():
    """Локальная модель эмбеддингов. Грузится один раз на всё приложение."""
    from sentence_transformers import SentenceTransformer
    from langchain_core.embeddings import Embeddings

    class LocalEmbeddings(Embeddings):
        """Обёртка над SentenceTransformer с интерфейсом LangChain."""

        def __init__(self, model):
            self._model = model

        def embed_documents(self, texts):
            vecs = self._model.encode(list(texts), show_progress_bar=False)
            return [v.tolist() for v in vecs]

        def embed_query(self, text):
            v = self._model.encode([str(text)], show_progress_bar=False)[0]
            return v.tolist()

    logger.info("Загружаю модель эмбеддингов (один раз на процесс)…")
    t0 = time.time()
    model = SentenceTransformer(EMBED_MODEL_NAME, device="cpu")
    logger.info("Модель эмбеддингов готова за %.1f сек", time.time() - t0)
    return LocalEmbeddings(model)


@st.cache_resource(show_spinner=False)
def _collection(name: str):
    """Загружает коллекцию Chroma с диска — эмбеддинги не пересчитываются заново."""
    from langchain_chroma import Chroma
    CHROMA_DIR.mkdir(exist_ok=True)
    return Chroma(
        persist_directory=str(CHROMA_DIR),
        collection_name=name,
        embedding_function=_embedder(),
    )


def _chunk_text(text: str) -> list:
    """Режет текст на куски по ~800 символов, стараясь не рвать слова."""
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + CHUNK_SIZE, n)
        if end < n:
            # ищем ближайший перенос строки или пробел, чтобы не резать слово
            cut = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if cut > start + 200:
                end = cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end
    return chunks


def _kb_dir(user: str) -> Path:
    """Папка с копиями текстов документов пользователя (для переиндексации)."""
    d = Path(DATA_DIR) / "kb" / _safe_name(user)
    d.mkdir(parents=True, exist_ok=True)
    return d


# ============================== ПЕРЕРАНЖИРОВАНИЕ ==============================
def _lex_overlap(query: str, doc_text: str) -> float:
    """Лексическое перекрытие запроса и фрагмента: косинус TF-векторов.

    Тяжёлый TfidfVectorizer не нужен — сравниваем только один запрос с одним
    документом, поэтому считаем частоты слов напрямую. Слова короче 2 символов
    отсекаем, регистр и пунктуация не влияют.
    """
    q_words = [w for w in str(query).lower().split() if len(w) >= 2]
    d_words = [w for w in str(doc_text).lower().split() if len(w) >= 2]
    if not q_words or not d_words:
        return 0.0
    q_tf, d_tf = {}, {}
    for w in q_words:
        q_tf[w] = q_tf.get(w, 0) + 1
    for w in d_words:
        d_tf[w] = d_tf.get(w, 0) + 1
    # косинус между векторами частот
    dot = sum(c * d_tf.get(w, 0) for w, c in q_tf.items())
    q_norm = math.sqrt(sum(c * c for c in q_tf.values()))
    d_norm = math.sqrt(sum(c * c for c in d_tf.values()))
    if q_norm == 0 or d_norm == 0:
        return 0.0
    return dot / (q_norm * d_norm)


def _freshness_bonus(added_at) -> float:
    """Бонус за свежесть: полный — если документ добавлен недавно, затухает со временем."""
    if not added_at:
        return 0.0
    try:
        age_days = (time.time() - float(added_at)) / 86400
    except Exception:
        return 0.0
    if age_days < 0:
        return 0.0
    if age_days <= FRESHNESS_DAYS:
        return FRESHNESS_BONUS
    # плавное затухание: половина бонуса за каждый период FRESHNESS_DAYS после первого
    periods = (age_days - FRESHNESS_DAYS) / FRESHNESS_DAYS
    return FRESHNESS_BONUS / (2 ** math.ceil(periods))


def _text_key(text: str) -> str:
    """Ключ для дедупликации: нормализованный текст — регистр и пробелы не важны."""
    return hashlib.md5(" ".join(str(text).lower().split()).encode("utf-8")).hexdigest()


def _near_dup(a: str, b: str) -> bool:
    """Почти одинаковые фрагменты (перекрытие множеств слов > порога)."""
    sa = set(str(a).lower().split())
    sb = set(str(b).lower().split())
    if not sa or not sb:
        return False
    inter = len(sa & sb)
    union = len(sa | sb)
    return (inter / union) >= DEDUP_SIM_THRESHOLD


def _rerank(candidates, query: str) -> list:
    """Переранжирует кандидатов: [(text, source, vec_sim, added_at)] → итоговый список.

    Итоговый балл: векторная близость + лексическое перекрытие (взвешенно),
    множитель приоритета личных документов, бонус за свежесть.
    Одинаковые фрагменты схлопываются, слабые отбрасываются.
    """
    scored = []
    for text, source, vec_sim, added_at in candidates:
        vec_sim = max(0.0, min(1.0, vec_sim))
        lex = _lex_overlap(query, text)
        score = (1 - LEX_WEIGHT) * vec_sim + LEX_WEIGHT * lex
        # личные документы важнее общей базы
        if source and not source.startswith("docs") and source != "docs":
            score *= USER_DOC_PRIORITY
        score += _freshness_bonus(added_at)
        scored.append((score, text, source))
    scored.sort(key=lambda x: x[0], reverse=True)

    out, seen_keys = [], []
    for score, text, source in scored:
        if score < MIN_SCORE:
            continue
        key = _text_key(text)
        if key in seen_keys:
            continue
        # мягкая дедупликация: очень похожие фрагменты схлопываем
        dup = any(_near_dup(text, prev) for prev in (t for _, t, _ in out[-3:]))
        if dup:
            continue
        seen_keys.append(key)
        out.append((score, text, source))
        if len(out) >= FINAL_K:
            break
    return out


# ============================== БАЗОВАЯ БАЗА (папка docs) ==============================
def _init_base_collection():
    """Наполняет базовую коллекцию из docs/*.txt, если она ещё пуста."""
    try:
        vs = _collection(BASE_COLLECTION)
        if vs._collection.count() > 0:
            return vs

        docs_path = Path("docs")
        if not docs_path.exists():
            return vs

        from langchain_core.documents import Document
        documents = []
        ids = []
        for file_path in docs_path.glob("*.txt"):
            try:
                content = file_path.read_text(encoding="utf-8")
            except Exception:
                continue
            for chunk in _chunk_text(content):
                documents.append(Document(
                    page_content=chunk,
                    metadata={"source": file_path.name},
                ))
                ids.append(str(uuid.uuid4()))
        if documents:
            vs.add_documents(documents, ids=ids)
        return vs
    except Exception as e:
        logger.warning("Ошибка загрузки базовой базы знаний: %s", e)
        return None


# ============================== ДОКУМЕНТЫ ПОЛЬЗОВАТЕЛЯ ==============================
def _user_registry_path(user: str) -> Path:
    return Path(__file__).parent / f"kb_index_{_safe_name(user)}.json"


def _load_registry(user: str) -> list:
    p = _user_registry_path(user)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_registry(user: str, docs: list):
    _user_registry_path(user).write_text(
        json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def list_user_documents(user: str) -> list:
    """Список документов, загруженных пользователем: [{name, chunks, doc_id?}]."""
    return _load_registry(user)


def _ensure_user_collection(user: str):
    """Если реестр документов непуст, а коллекция пуста (смена модели,
    очистка диска на Cloud) — переиндексирует документы из сохранённых копий."""
    safe_user = _safe_name(user)
    registry = _load_registry(user)
    if not registry:
        return
    try:
        vs = _collection("user_" + safe_user)
        if vs._collection.count() > 0:
            return
        from langchain_core.documents import Document
        total = 0
        for doc in registry:
            if total >= MAX_REINDEX_CHUNKS:
                logger.warning("Переиндексация остановлена по лимиту %s чанков",
                               MAX_REINDEX_CHUNKS)
                break
            doc_id = doc.get("doc_id")
            if not doc_id:
                continue
            f = _kb_dir(user) / f"{doc_id}.txt"
            if not f.exists():
                continue
            text = f.read_text(encoding="utf-8")
            chunks = _chunk_text(text)[:MAX_DOC_CHUNKS]
            docs = [
                Document(page_content=c, metadata={
                    "source": doc["name"], "user": safe_user, "doc_id": doc_id,
                })
                for c in chunks
            ]
            vs.add_documents(docs, ids=[str(uuid.uuid4()) for _ in docs])
            total += len(docs)
        if total:
            log_event(user, "rag_reindex", f"{total} фрагментов")
    except Exception as e:
        logger.warning("Переиндексация базы знаний не удалась: %s", e)


def add_user_document(user: str, filename: str, text: str) -> str:
    """Добавляет текст документа в личную базу знаний пользователя."""
    if not text or not text.strip():
        return "❌ Из файла не удалось извлечь текст."
    if len(text) > MAX_DOC_TEXT:
        text = text[:MAX_DOC_TEXT]

    safe_user = _safe_name(user)
    registry = _load_registry(user)
    if len(registry) >= MAX_DOCS_PER_USER:
        return (f"❌ В личной базе уже {MAX_DOCS_PER_USER} документов — лимит. "
                "Удалите что-нибудь и попробуйте снова.")

    try:
        from langchain_core.documents import Document
        vs = _collection("user_" + safe_user)
        chunks = _chunk_text(text)
        if not chunks:
            return "❌ Текст файла оказался пустым."
        if len(chunks) > MAX_DOC_CHUNKS:
            chunks = chunks[:MAX_DOC_CHUNKS]

        doc_id = uuid.uuid4().hex[:12]
        documents = [
            Document(page_content=c, metadata={
                "source": filename,
                "user": safe_user,
                "doc_id": doc_id,
            })
            for c in chunks
        ]
        vs.add_documents(documents, ids=[str(uuid.uuid4()) for _ in documents])

        # Сохраняем копию текста — по ней возможна переиндексация
        (_kb_dir(user) / f"{doc_id}.txt").write_text(text, encoding="utf-8")

        registry.append({
            "name": filename,
            "chunks": len(chunks),
            "doc_id": doc_id,
            "added_at": round(time.time(), 1),   # для бонуса свежести
        })
        _save_registry(user, registry)
        log_event(user, "rag_add", filename)
        return f"✅ Документ «{filename}» добавлен в базу знаний ({len(chunks)} фрагментов)."
    except Exception as e:
        return f"❌ Не удалось добавить документ: {e}"


def delete_user_document(user: str, index: int) -> str:
    """Удаляет документ пользователя из базы (по позиции в списке).
    Ищет чанки по doc_id (или по паре пользователь+имя для старых записей),
    поэтому одноимённые документы не задеваются."""
    registry = _load_registry(user)
    try:
        index = int(index)
    except Exception:
        return "❌ Некорректный номер документа."
    if index < 0 or index >= len(registry):
        return "❌ Документ не найден."
    doc = registry.pop(index)

    safe_user = _safe_name(user)
    try:
        vs = _collection("user_" + safe_user)
        doc_id = doc.get("doc_id")
        if doc_id:
            where = {"$and": [{"user": safe_user}, {"doc_id": doc_id}]}
        else:
            # Старая запись без doc_id — запасной фильтр: пользователь + имя файла
            where = {"$and": [{"user": safe_user}, {"source": doc["name"]}]}
        found = vs.get(where=where)
        ids = found.get("ids") or []
        if ids:
            vs._collection.delete(ids=ids)
        # Удаляем и сохранённую копию текста
        if doc_id:
            try:
                (_kb_dir(user) / f"{doc_id}.txt").unlink(missing_ok=True)
            except Exception:
                pass
        _save_registry(user, registry)
        log_event(user, "rag_delete", doc["name"])
        return f"🗑 Документ «{doc['name']}» удалён из базы знаний."
    except Exception as e:
        # Возвращаем запись на место, чтобы список не разъехался с базой
        registry.insert(index, doc)
        _save_registry(user, registry)
        return f"❌ Не удалось удалить документ: {e}"


# ============================== ПОИСК ==============================
def _search_collection(vs, query: str, k: int, default_source: str):
    """Векторный поиск по коллекции с вектором близости вместо «сырого» расстояния.

    LangChain возвращает расстояние (L2 или косинусное) — превращаем его
    в похожесть 1/(1+dist), чтобы все коллекции оказались в единой шкале.
    """
    out = []
    try:
        results = vs.similarity_search_with_score(query, k=k)
    except Exception:
        return out
    if not results:
        return out
    for res in results:
        doc = res[0]
        dist = res[1] if len(res) > 1 else 1.0
        try:
            dist = float(dist)
        except Exception:
            dist = 1.0
        vec_sim = 1.0 / (1.0 + max(0.0, dist))
        src = (doc.metadata or {}).get("source", default_source)
        out.append((doc.page_content, src, vec_sim, None))
    return out


def get_knowledge_context(query: str, user: str = None) -> str:
    """Ищет информацию в базе знаний: общая база + личные документы пользователя.

    Кандидаты собираются с запасом (SEARCH_K из каждой коллекции), затем
    переранжируются: векторная близость + лексическое перекрытие + приоритет
    личных документов + свежесть. Дубликаты схлопываются, в контекст попадают
    только лучшие FINAL_K фрагментов.
    """
    q = str(query or "").strip()[:QUERY_MAX_CHARS]
    if not q:
        return ""

    candidates = []  # (text, source, vec_sim, added_at)

    # Общая база (docs)
    try:
        vs = _init_base_collection()
        if vs:
            for text, src, vec_sim, _ in _search_collection(vs, q, SEARCH_K, "docs"):
                candidates.append((text, src, vec_sim, None))
    except Exception as e:
        logger.warning("Поиск по базовой базе не удался: %s", e)

    # Личные документы пользователя: добавляем дату из реестра для свежести
    if user:
        try:
            registry = _load_registry(user)
            if registry:
                _ensure_user_collection(user)
                uvs = _collection("user_" + _safe_name(user))
                # doc_id -> дата добавления (для бонуса свежести)
                added_map = {}
                for d in registry:
                    if d.get("doc_id"):
                        try:
                            added_map[d["doc_id"]] = float(d.get("added_at") or 0)
                        except Exception:
                            added_map[d["doc_id"]] = 0.0
                for res in uvs.similarity_search_with_score(q, k=SEARCH_K):
                    doc = res[0]
                    dist = res[1] if len(res) > 1 else 1.0
                    try:
                        dist = float(dist)
                    except Exception:
                        dist = 1.0
                    vec_sim = 1.0 / (1.0 + max(0.0, dist))
                    meta = doc.metadata or {}
                    src = meta.get("source", "документ пользователя")
                    added_at = added_map.get(meta.get("doc_id") or "", 0.0) or None
                    candidates.append((doc.page_content, src, vec_sim, added_at))
        except Exception as e:
            logger.warning("Поиск по личной базе не удался: %s", e)

    if not candidates:
        return ""

    ranked = _rerank(candidates, q)
    if not ranked:
        return ""

    context = "\n\n--- ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ ---\n"
    total = 0
    for score, text, src in ranked:
        if total + len(text) > CONTEXT_MAX_CHARS:
            break
        context += f"[Источник: {src}]\n{text}\n---\n"
        total += len(text)
    context += (
        "Если ты используешь эту информацию, обязательно упомяни в ответе, "
        "из какого документа(ов) она взята, например: «Согласно документу X…». "
        "Если информации недостаточно для ответа — не выдумывай, скажи об этом честно.\n"
    )
    return context
