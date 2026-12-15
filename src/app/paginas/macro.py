"""Página: contexto macroeconômico (Selic, IPCA e câmbio)."""

import pandas as pd
import streamlit as st

from db import carregar_contexto_macro

PERIODOS: dict[str, int | None] = {
    "Últimos 5 anos": 60,
    "Últimos 10 anos": 120,
    "Tudo": None,
}


def formatar(valor: float, casas: int = 2) -> str:
    """Formata 14.75 como '14,75' (padrão brasileiro)."""
    return f"{valor:.{casas}f}".replace(".", ",")


def ultimo_dado(serie: pd.Series) -> tuple[pd.Timestamp, float, float | None]:
    """Último valor disponível e o valor de 12 meses antes (se existir)."""
    validos = serie.dropna()
    data = validos.index[-1]
    antes = serie.get(data - pd.DateOffset(months=12))
    anterior = None if antes is None or pd.isna(antes) else float(antes)
    return data, float(validos.iloc[-1]), anterior


def cartao(coluna: str, rotulo: str, prefixo: str, sufixo: str) -> None:
    """Desenha um KPI com o último valor e a variação contra 12 meses antes."""
    data, valor, anterior = ultimo_dado(macro[coluna])
    delta = None
    if anterior is not None:
        delta = f"{formatar(valor - anterior)} vs. 12 meses antes"
    st.metric(
        rotulo,
        f"{prefixo}{formatar(valor)}{sufixo}",
        delta=delta,
        delta_color="off",
        help=f"Último dado disponível: {data:%m/%Y}",
    )


st.title("Contexto macroeconômico")
st.caption("Selic, IPCA e câmbio ajudam a ler o cenário, mas não entram na nota do ranking.")

macro = carregar_contexto_macro()
if macro.empty:
    st.info("Ainda não há dados na Gold. Rode o pipeline (`uv run python -m src.pipeline`) e recarregue a página.")
    st.stop()
macro["periodo"] = pd.to_datetime(macro["periodo"])
for coluna in ["selic", "cambio", "ipca"]:
    macro[coluna] = pd.to_numeric(macro[coluna])
macro = macro.set_index("periodo")

# --- KPIs ---------------------------------------------------------------
col1, col2, col3 = st.columns(3)
with col1:
    cartao("selic", "Selic (meta, % ao ano)", "", "%")
with col2:
    cartao("ipca", "IPCA (variação mensal)", "", "%")
with col3:
    cartao("cambio", "Dólar (R\\$/US\\$)", "R\\$ ", "")

# --- Gráficos -----------------------------------------------------------
escolha = st.radio("Período", list(PERIODOS), horizontal=True)
limite = PERIODOS[escolha]
recorte = macro if limite is None else macro.tail(limite)

grafico1, grafico2, grafico3 = st.columns(3)
with grafico1:
    st.subheader("Selic (% ao ano)")
    st.line_chart(recorte[["selic"]], height=300, color="#2E9BE6")
with grafico2:
    st.subheader("IPCA (% no mês)")
    st.line_chart(recorte[["ipca"]], height=300, color="#8FD0FF")
    st.caption("Disponível a partir de jan/2020 (início da tabela 7060 do IBGE).")
with grafico3:
    st.subheader("Dólar (R\\$/US\\$)")
    st.line_chart(recorte[["cambio"]], height=300, color="#FFB454")

st.caption(
    "Fontes: Selic e dólar, Banco Central do Brasil (SGS, séries 432 e 10813); "
    "IPCA, IBGE (SIDRA, tabela 7060). O IPCA é divulgado com defasagem, "
    "então os meses mais recentes podem aparecer em branco."
)