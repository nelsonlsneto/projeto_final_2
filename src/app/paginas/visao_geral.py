"""Página: visão geral."""

import pandas as pd
import streamlit as st

from db import carregar_ranking

PESOS = {
    "score_populacao": 0.3889,
    "score_crescimento": 0.2778,
    "score_renda": 0.3333,
}

COLUNAS_NUMERICAS = [
    "populacao_atual",
    "pib_per_capita",
    "crescimento_populacional_pct",
    "score_populacao",
    "score_crescimento",
    "score_renda",
    "score_final",
]


def formatar_inteiro(valor: int) -> str:
    """Formata 5570 como '5.570' (padrão brasileiro)."""
    return f"{valor:,}".replace(",", ".")


st.title("Visão geral")
st.caption("Onde vale mais a pena expandir? Os municípios brasileiros em um só ranking.")

ranking = carregar_ranking()
if len(ranking) < 10:
    st.info("Ainda não há dados na Gold. Rode o pipeline (`uv run python -m src.pipeline`) e recarregue a página.")
    st.stop()
for coluna in COLUNAS_NUMERICAS:
    ranking[coluna] = pd.to_numeric(ranking[coluna])

# --- KPIs ---------------------------------------------------------------
total_municipios = len(ranking)
municipios_grandes = int((ranking["populacao_atual"] > 100_000).sum())
top10 = ranking.sort_values("ranking").head(10).copy()
score_10o = float(top10.iloc[9]["score_final"])

col1, col2, col3 = st.columns(3)
col1.metric(
    "Municípios no ranking",
    formatar_inteiro(total_municipios),
    help="Municípios com população, crescimento e PIB per capita disponíveis.",
)
col2.metric("Municípios com mais de 100 mil habitantes", formatar_inteiro(municipios_grandes))
col3.metric(
    "Score do 10º colocado",
    f"{score_10o:.1f}".replace(".", ","),
    help="Nota (0 a 100) do município que fecha o Top 10.",
)

# --- Top 10 -------------------------------------------------------------
st.subheader("Top 10 municípios para expansão")
esquerda, direita = st.columns([5, 4])

with esquerda:
    tabela = top10[
        [
            "ranking",
            "municipio",
            "populacao_atual",
            "pib_per_capita",
            "crescimento_populacional_pct",
            "score_final",
        ]
    ].copy()
    tabela["pib_per_capita"] = tabela["pib_per_capita"].round(0)
    tabela["crescimento_populacional_pct"] = tabela["crescimento_populacional_pct"].round(1)
    st.dataframe(
        tabela,
        hide_index=True,
        width="stretch",
        column_config={
            "ranking": st.column_config.NumberColumn("Posição", format="%d", width="small"),
            "municipio": st.column_config.TextColumn("Município"),
            "populacao_atual": st.column_config.NumberColumn("População", format="localized"),
            "pib_per_capita": st.column_config.NumberColumn(
                "PIB per capita (R$)", format="localized"
            ),
            "crescimento_populacional_pct": st.column_config.NumberColumn(
                "Crescimento em 5 anos (%)", format="localized"
            ),
            "score_final": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=100, format="%.1f"
            ),
        },
    )

with direita:
    st.caption("Composição do score: quanto cada critério contribui (peso × nota)")
    contribuicao = pd.DataFrame(
        {
            "População": top10["score_populacao"] * PESOS["score_populacao"],
            "Crescimento": top10["score_crescimento"] * PESOS["score_crescimento"],
            "PIB per capita": top10["score_renda"] * PESOS["score_renda"],
        }
    ).round(1)
    contribuicao.index = top10["ranking"].astype(str).str.zfill(2) + " · " + top10["municipio"]
    st.bar_chart(
        contribuicao,
        horizontal=True,
        stack=True,
        color=["#0B5FA5", "#2E9BE6", "#8FD0FF"],
        height=420,
    ) 

# --- Metodologia --------------------------------------------------------
with st.expander("Como o ranking é calculado"):
    st.markdown(
        """
Cada município recebe uma nota de 0 a 100 em três critérios (posição relativa entre
todos os municípios) e a nota final é a média ponderada:

- **População atual:** 38,89%
- **Crescimento populacional (5 anos):** 27,78%
- **PIB per capita:** 33,33%

Selic, IPCA e câmbio **não entram na nota**; servem só de contexto (página *Contexto macro*).

**Limitações:** o PIB per capita pode ficar inflado em municípios com mineração, petróleo,
portos ou agronegócio forte, e a nota por posição comprime as diferenças de população.
O ranking é um ponto de partida para análise, não uma decisão pronta.
"""
    )