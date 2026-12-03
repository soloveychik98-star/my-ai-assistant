"""
База знаний (RAG): документы из папки docs + документы, загруженные
пользователем через интерфейс. Индекс Chroma хранится на диске и не
пересчитывается при каждом запуске. Найденные куски снабжаются
названием источника — модель может ссылаться на документ.

Эмбеддинги — ЛОКАЛЬНЫЕ (sentence-transformers), без платного API GigaChat:
решает ошибку «402 Payment Required» на /v1/embeddings.

- уникальный doc_id у каждого документа: удаление не задевает одноимённые,
- копии текстов документов сохраняются в data/kb/ — возможна авто-переиндексация,
- лимиты: документов на пользователя, чанков на документ, длины запроса,
- аудит загрузки/удаления через chat_storage.log_event.
"""
import json
import uuid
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
SEARCH_K = 2                # сколько кусков берём из каждой коллекции
MAX_REINDEX_CHUNKS = 1500   # лимит чанков за одну авто-переиндексацию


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

    model = SentenceTransformer(EMBED_MODEL_NAME, device="cpu")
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

        registry.append({"name": filename, "chunks": len(chunks), "doc_id": doc_id})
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
def get_knowledge_context(query: str, user: str = None) -> str:
    """Ищет информацию в базе знаний: сначала в общей, затем в личной пользователя."""
    q = str(query or "").strip()[:QUERY_MAX_CHARS]
    if not q:
        return ""

    pieces = []  # (текст, источник)

    try:
        vs = _init_base_collection()
        if vs:
            for res in vs.similarity_search(q, k=SEARCH_K):
                src = (res.metadata or {}).get("source", "docs")
                pieces.append((res.page_content, src))
    except Exception:
        pass

    if user:
        try:
            if _load_registry(user):
                _ensure_user_collection(user)
                uvs = _collection("user_" + _safe_name(user))
                for res in uvs.similarity_search(q, k=SEARCH_K):
                    src = (res.metadata or {}).get("source", "документ пользователя")
                    pieces.append((res.page_content, src))
        except Exception:
            pass

    if not pieces:
        return ""

    context = "\n\n--- ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ ---\n"
    total = 0
    for text, src in pieces:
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
