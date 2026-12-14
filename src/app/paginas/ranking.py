"""Página: ranking completo com filtros."""

import pandas as pd
import streamlit as st

from db import carregar_ranking

# Os 2 primeiros dígitos do código IBGE do município identificam o estado.
UF_POR_CODIGO = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP",
    "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}

# O 1º dígito do código IBGE do município identifica a região.
REGIAO_POR_CODIGO = {
    "1": "Norte",
    "2": "Nordeste",
    "3": "Sudeste",
    "4": "Sul",
    "5": "Centro-Oeste",
}

COLUNAS_NUMERICAS = [
    "populacao_atual",
    "pib_total",
    "pib_per_capita",
    "crescimento_populacional_pct",
    "score_populacao",
    "score_crescimento",
    "score_renda",
    "score_final",
]

NOMES_COLUNAS = {
    "ranking": "Posição",
    "municipio": "Município",
    "uf": "UF",
    "regiao": "Região",
    "populacao_atual": "População",
    "pib_bilhoes": "PIB (R$ bilhões)",
    "pib_per_capita": "PIB per capita (R$)",
    "crescimento_populacional_pct": "Crescimento em 5 anos (%)",
    "score_populacao": "Nota população",
    "score_crescimento": "Nota crescimento",
    "score_renda": "Nota PIB per capita",
    "score_final": "Score",
}


def formatar_inteiro(valor: int) -> str:
    """Formata 5570 como '5.570' (padrão brasileiro)."""
    return f"{valor:,}".replace(",", ".")


st.title("Ranking completo")
st.caption(
    "Filtre por região, estado, população ou nome. A posição é sempre a do ranking nacional."
)

ranking = carregar_ranking()
for coluna in COLUNAS_NUMERICAS:
    ranking[coluna] = pd.to_numeric(ranking[coluna])
codigo = ranking["codigo_municipio"].astype(str)
ranking["uf"] = codigo.str[:2].map(UF_POR_CODIGO)
ranking["regiao"] = codigo.str[:1].map(REGIAO_POR_CODIGO)
# O IBGE publica o PIB municipal em mil reais; na tabela mostramos em bilhões.
ranking["pib_bilhoes"] = ranking["pib_total"] / 1_000_000

# --- Filtros (barra lateral) --------------------------------------------
with st.sidebar:
    st.subheader("Filtros")
    regioes = st.multiselect(
        "Região",
        options=list(REGIAO_POR_CODIGO.values()),
        placeholder="Todas as regiões",
    )
    # Com região escolhida, o filtro de estado mostra só as UFs dela.
    opcoes_uf = ranking if not regioes else ranking[ranking["regiao"].isin(regioes)]
    ufs = st.multiselect(
        "Estado (UF)",
        options=sorted(opcoes_uf["uf"].dropna().unique()),
        placeholder="Todos os estados",
    )
    populacao_minima = st.slider(
        "População mínima",
        min_value=0,
        max_value=1_000_000,
        value=0,
        step=10_000,
    )
    busca = st.text_input("Buscar município", placeholder="Ex.: Itajaí")

filtrado = ranking[ranking["populacao_atual"] >= populacao_minima]
if regioes:
    filtrado = filtrado[filtrado["regiao"].isin(regioes)]
if ufs:
    filtrado = filtrado[filtrado["uf"].isin(ufs)]
if busca:
    filtrado = filtrado[filtrado["municipio"].str.contains(busca, case=False, na=False)]

if filtrado.empty:
    st.warning("Nenhum município encontrado com esses filtros.")
    st.stop()

# --- Tabela e download --------------------------------------------------
tabela = filtrado[list(NOMES_COLUNAS)].rename(columns=NOMES_COLUNAS)
tabela["PIB (R$ bilhões)"] = tabela["PIB (R$ bilhões)"].round(2)
tabela["PIB per capita (R$)"] = tabela["PIB per capita (R$)"].round(0)
tabela["Crescimento em 5 anos (%)"] = tabela["Crescimento em 5 anos (%)"].round(1)

topo_esquerda, topo_direita = st.columns([4, 1], vertical_alignment="center")
topo_esquerda.markdown(
    f"**{formatar_inteiro(len(tabela))}** de {formatar_inteiro(len(ranking))} municípios"
)
csv = tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
topo_direita.download_button(
    "Baixar CSV",
    data=csv,
    file_name="ranking_expansao.csv",
    mime="text/csv",
    icon=":material/download:",
)

st.dataframe(
    tabela,
    hide_index=True,
    width="stretch",
    height=600,
    column_config={
        "Posição": st.column_config.NumberColumn(format="%d", width="small"),
        "UF": st.column_config.TextColumn(width="small"),
        "Região": st.column_config.TextColumn(width="small"),
        "População": st.column_config.NumberColumn(format="localized"),
        "PIB (R$ bilhões)": st.column_config.NumberColumn(
            format="localized", help="PIB do município em 2023 (IBGE)"
        ),
        "PIB per capita (R$)": st.column_config.NumberColumn(format="localized"),
        "Crescimento em 5 anos (%)": st.column_config.NumberColumn(format="localized"),
        "Nota população": st.column_config.NumberColumn(format="%.1f"),
        "Nota crescimento": st.column_config.NumberColumn(format="%.1f"),
        "Nota PIB per capita": st.column_config.NumberColumn(format="%.1f"),
        "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f"),
    },
)