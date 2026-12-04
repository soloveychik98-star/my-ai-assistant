"""Страница «База знаний»: загрузка, список и удаление документов."""
import streamlit as st
import html
from file_handlers import extract_full_text
from rag import add_user_document, list_user_documents, delete_user_document

_KB_TYPES = ["txt", "md", "csv", "json", "py", "log", "pdf", "docx", "xlsx", "xls"]


def render():
    docs = list_user_documents(st.session_state.username)
    total_chunks = sum(int(d.get("chunks", 0)) for d in docs)

    st.markdown(
        '<div class="page-head">'
        '<div class="page-title">🗂 База знаний</div>'
        f'<div class="page-sub">{len(docs)} документ(ов) · {total_chunks} фрагментов в индексе</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.session_state.setdefault("kb_nonce", 0)

    # Дроп-зона на всю ширину экрана вместо узкого аплоадера в сайдбаре
    with st.container(key="kb_up"):
        up = st.file_uploader(
            "Файл в базу знаний",
            type=_KB_TYPES,
            key=f"kb_up_{st.session_state['kb_nonce']}",
            label_visibility="collapsed",
        )
        ac1, ac2 = st.columns([0.55, 0.45])
        with ac1:
            add_clicked = st.button(
                "➕ Добавить в базу знаний",
                key="kb_add_btn",
                use_container_width=True,
                disabled=up is None,
            )
        if add_clicked and up is not None:
            with st.spinner("Индексирую документ…"):
                full = extract_full_text(up)
            if full.startswith(("⚠️", "❌", "Ошибка")):
                st.toast(full)
            else:
                res = add_user_document(st.session_state.username, up.name, full)
                st.toast(res)
            st.session_state["kb_nonce"] += 1
            st.rerun()

    st.markdown('<div class="kb-list-title">Документы в базе</div>', unsafe_allow_html=True)

    if not docs:
        st.markdown(
            '<div class="page-empty">База пуста. Загрузите первый документ — '
            'ассистент начнёт опираться на него в ответах.</div>',
            unsafe_allow_html=True,
        )
        return

    for di, d in enumerate(docs):
        with st.container(key=f"kb_doc_{di}"):
            dc1, dc2, dc3 = st.columns([0.55, 0.25, 0.2], vertical_alignment="center")
            dc1.markdown(f"📄 **{html.escape(str(d.get('name', '')))[:120]}**")
            dc2.caption(f"{d.get('chunks', 0)} фрагментов")
            with dc3:
                if st.button("✕ Удалить", key=f"kb_del_{di}", use_container_width=True):
                    res = delete_user_document(st.session_state.username, di)
                    st.toast(res)
                    st.rerun()
