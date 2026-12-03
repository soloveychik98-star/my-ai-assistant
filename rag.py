"""
База знаний (RAG): документы из папки docs + документы, загруженные
пользователем через интерфейс. Индекс Chroma хранится на диске и не
пересчитывается при каждом запуске. Найденные куски снабжаются
названием источника — модель может ссылаться на документ.
"""
import json
import uuid
from pathlib import Path

import streamlit as st

from config import GIGACHAT_AUTH_KEY

CHROMA_DIR = Path(__file__).parent / "chroma_db"
CHUNK_SIZE = 800
BASE_COLLECTION = "base_knowledge"


def _safe_name(user: str) -> str:
    return "".join(c for c in (user or "") if c.isalnum() or c == "_") or "guest"


def _embeddings():
    from langchain_gigachat.embeddings import GigaChatEmbeddings
    return GigaChatEmbeddings(credentials=GIGACHAT_AUTH_KEY, verify_ssl_certs=False)


@st.cache_resource(show_spinner=False)
def _collection(name: str):
    """Загружает коллекцию Chroma с диска. persist_directory = не пересчитываем эмбеддинги заново."""
    from langchain_chroma import Chroma
    CHROMA_DIR.mkdir(exist_ok=True)
    return Chroma(
        persist_directory=str(CHROMA_DIR),
        collection_name=name,
        embedding_function=_embeddings(),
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
        for file_path in docs_path.glob("*.txt"):
            content = file_path.read_text(encoding="utf-8")
            for chunk in _chunk_text(content):
                documents.append(Document(
                    page_content=chunk,
                    metadata={"source": file_path.name},
                ))
        if documents:
            vs.add_documents(documents, ids=[str(uuid.uuid4()) for _ in documents])
        return vs
    except Exception as e:
        print(f"Ошибка загрузки базы знаний: {e}")
        return None


# ============================== ДОКУМЕНТЫ ПОЛЬЗОВАТЕЛЯ ==============================
def _user_registry_path(user: str) -> Path:
    return Path(__file__).parent / f"kb_index_{_safe_name(user)}.json"


def _load_registry(user: str) -> list:
    p = _user_registry_path(user)
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_registry(user: str, docs: list):
    _user_registry_path(user).write_text(
        json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def list_user_documents(user: str) -> list:
    """Список документов, загруженных пользователем: [{name, chunks}]."""
    return _load_registry(user)


def add_user_document(user: str, filename: str, text: str) -> str:
    """Добавляет текст документа в личную базу знаний пользователя."""
    if not text or not text.strip():
        return "❌ Из файла не удалось извлечь текст."
    if len(text) > 200_000:
        text = text[:200_000]

    try:
        vs = _collection("user_" + _safe_name(user))
        chunks = _chunk_text(text)
        if not chunks:
            return "❌ Текст файла оказался пустым."
        metadatas = [{"source": filename, "user": _safe_name(user)}] * len(chunks)
        vs.add_documents(
            __import__("langchain_core.documents", fromlist=["Document"]).Document(
                page_content=c, metadata=m
            )
            for c, m in zip(chunks, metadatas)
        )
        registry = _load_registry(user)
        registry.append({"name": filename, "chunks": len(chunks)})
        _save_registry(user, registry)
        return f"✅ Документ «{filename}» добавлен в базу знаний ({len(chunks)} фрагментов)."
    except Exception as e:
        return f"❌ Не удалось добавить документ: {e}"


def delete_user_document(user: str, index: int) -> str:
    """Удаляет документ пользователя из базы (по позиции в списке)."""
    registry = _load_registry(user)
    if index < 0 or index >= len(registry):
        return "❌ Документ не найден."
    doc = registry.pop(index)
    try:
        vs = _collection("user_" + _safe_name(user))
        # Удаляем все чанки этого документа по метаданным
        found = vs.get(where={"source": doc["name"]})
        if found.get("ids"):
            vs._collection.delete(ids=found["ids"])
        _save_registry(user, registry)
        return f"🗑 Документ «{doc['name']}» удалён из базы знаний."
    except Exception as e:
        # Возвращаем запись на место, чтобы список не разъехался с базой
        registry.insert(index, doc)
        _save_registry(user, registry)
        return f"❌ Не удалось удалить документ: {e}"


# ============================== ПОИСК ==============================
def get_knowledge_context(query: str, user: str = None) -> str:
    """Ищет информацию в базе знаний: сначала в общей, затем в личной пользователя."""
    pieces = []  # (текст, источник)

    try:
        vs = _init_base_collection()
        if vs:
            for res in vs.similarity_search(query, k=2):
                src = (res.metadata or {}).get("source", "docs")
                pieces.append((res.page_content, src))
    except Exception:
        pass

    if user:
        try:
            if _load_registry(user):
                uvs = _collection("user_" + _safe_name(user))
                for res in uvs.similarity_search(query, k=2):
                    src = (res.metadata or {}).get("source", "документ пользователя")
                    pieces.append((res.page_content, src))
        except Exception:
            pass

    if not pieces:
        return ""

    context = "\n\n--- ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ ---\n"
    for text, src in pieces:
        context += f"[Источник: {src}]\n{text}\n---\n"
    context += (
        "Если ты используешь эту информацию, обязательно упомяни в ответе, "
        "из какого документа(ов) она взята, например: «Согласно документу X…». "
        "Если информации недостаточно для ответа — не выдумывай, скажи об этом честно.\n"
    )
    return context
