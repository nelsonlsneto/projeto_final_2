"""Acesso de leitura às tabelas Gold do Supabase para o dashboard."""

from __future__ import annotations

import logging
import os
from typing import Any

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
load_dotenv()


def _dsn() -> str:
    """Lê a connection string de st.secrets (deploy) ou do .env (local)."""
    try:
        return str(st.secrets["SUPABASE_DB_URL"])
    except (KeyError, FileNotFoundError):
        return os.environ["SUPABASE_DB_URL"]


def _consultar(sql: str, params: tuple[Any, ...] | None = None) -> pd.DataFrame:
    """Executa um SELECT e devolve o resultado como DataFrame."""
    try:
        with psycopg.connect(_dsn(), connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                colunas = [coluna.name for coluna in cur.description or []]
                return pd.DataFrame(cur.fetchall(), columns=colunas)
    except psycopg.Error as exc:
        LOGGER.error("Falha na consulta ao banco (%s).", type(exc).__name__)
        raise RuntimeError("Não foi possível consultar o banco de dados.") from None


@st.cache_data(ttl=3600)
def carregar_ranking() -> pd.DataFrame:
    """Ranking completo, já com população, PIB, PIB per capita e crescimento."""
    sql = """
        select r.ranking, r.codigo_municipio, r.municipio,
               r.score_populacao, r.score_crescimento, r.score_renda,
               r.score_final,
               i.populacao_atual, i.pib_total, i.pib_per_capita,
               i.crescimento_populacional_pct
        from gold.ranking_expansao as r
        join gold.indicadores_municipio as i
          on i.codigo_municipio = r.codigo_municipio
        order by r.ranking
    """
    return _consultar(sql)

@st.cache_data(ttl=3600)
def carregar_contexto_macro() -> pd.DataFrame:
    """Série mensal de Selic, câmbio e IPCA"""
    sql = """
        select r.periodo, r.selic, r.cambio, r.ipca
        from gold.contexto_macro as r
        order by r.periodo
    """
    return _consultar(sql)