"""Geração da tabela mensal gold.contexto_macro."""

from __future__ import annotations

import logging
import os
from typing import Any

import psycopg
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)


def refresh(connection: psycopg.Connection[Any]) -> int:
    """Consolida Selic e câmbio pela média mensal; mantém o IPCA mensal.

    `periodo` usa o primeiro dia do mês como identificador técnico do mês.
    AVG considera somente observações diárias disponíveis naquele mês.
    """
    connection.execute(
        """
        insert into gold.contexto_macro (periodo, selic, cambio, ipca)
        select
            date_trunc('month', data)::date as periodo,
            avg(valor) filter (where indicador = 'selic') as selic,
            avg(valor) filter (where indicador = 'cambio') as cambio,
            avg(valor) filter (where indicador = 'ipca') as ipca
        from silver.silver_fato_indicador_macro
        group by date_trunc('month', data)::date
        on conflict (periodo) do update set
            selic = excluded.selic,
            cambio = excluded.cambio,
            ipca = excluded.ipca
        """
    )
    row = connection.execute("select count(*) from gold.contexto_macro").fetchone()
    connection.commit()
    count = int(row[0]) if row else 0
    LOGGER.info("Gold contexto macro atualizada: %s períodos mensais.", count)
    return count


def main() -> int:
    """Permite executar somente a geração da tabela macroeconômica Gold."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    load_dotenv()
    dsn = os.getenv("SUPABASE_DB_URL", "")
    if not dsn:
        LOGGER.error("SUPABASE_DB_URL não está configurada no ambiente local.")
        return 1
    try:
        with psycopg.connect(dsn, connect_timeout=10) as connection:
            refresh(connection)
    except psycopg.Error as exc:
        LOGGER.error("Falha em gold.contexto_macro (%s).", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
