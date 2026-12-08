"""Ponto de entrada do dashboard Radar de Expansão."""

import streamlit as st

st.set_page_config(
    page_title="Radar de Expansão",
    page_icon=":material/insights:",
    layout="wide",
)

st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #12294A;
        border: 1px solid #1F3B63;
        border-left: 4px solid #2E9BE6;
        border-radius: 10px;
        padding: 14px 18px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

navegacao = st.navigation(
    [
        st.Page(
            "paginas/visao_geral.py",
            title="Visão geral",
            icon=":material/dashboard:",
            default=True,
        ),
        st.Page(
            "paginas/ranking.py",
            title="Ranking",
            icon=":material/format_list_numbered:",
        ),
        st.Page(
            "paginas/macro.py",
            title="Contexto macro",
            icon=":material/show_chart:",
        ),
    ]
)

with st.sidebar:
    st.markdown("**Radar de Expansão**")
    st.caption(
        "Dados do Lakehouse (camada Gold) no Supabase. "
        "Fontes: IBGE e Banco Central do Brasil."
    )

navegacao.run()