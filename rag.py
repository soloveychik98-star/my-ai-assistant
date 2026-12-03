import streamlit as st

from config import GIGACHAT_AUTH_KEY


@st.cache_resource(show_spinner=False)
def load_vector_store():
    """Загружает базу знаний из папки docs. Делает это только 1 раз."""
    from langchain_gigachat.embeddings import GigaChatEmbeddings
    from langchain_chroma import Chroma
    from langchain_core.documents import Document
    from pathlib import Path

    try:
        docs_path = Path("docs")
        if not docs_path.exists():
            return None

        documents = []
        for file_path in docs_path.glob("*.txt"):
            content = file_path.read_text(encoding="utf-8")
            for i in range(0, len(content), 800):
                chunk = content[i:i+800]
                if chunk.strip():
                    documents.append(Document(page_content=chunk))

        if not documents:
            return None

        embeddings = GigaChatEmbeddings(
            credentials=GIGACHAT_AUTH_KEY,
            verify_ssl_certs=False
        )
        vectorstore = Chroma.from_documents(documents, embeddings)
        return vectorstore
    except Exception as e:
        print(f"Ошибка загрузки базы знаний: {e}")
        return None


def get_knowledge_context(query: str) -> str:
    """Ищет информацию в базе знаний по запросу."""
    try:
        vectorstore = load_vector_store()
        if not vectorstore:
            return ""

        results = vectorstore.similarity_search(query, k=3)
        if not results:
            return ""

        context = "\n\n--- ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ ---\n"
        for res in results:
            context += res.page_content + "\n---\n"
        return context
    except Exception:
        return ""
