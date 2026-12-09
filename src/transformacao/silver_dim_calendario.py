"""Carga da dimensão calendário a partir dos períodos das fontes."""

from datetime import date, datetime
from typing import Any

import psycopg

from src.transformacao.silver_common import execute_many, iter_bronze_rows


def _source_dates(connection: psycopg.Connection[Any]) -> set[date]:
    """Obtém períodos anuais e datas observadas sem agregar indicadores."""
    dates: set[date] = set()
    for table in ("bronze_populacao", "bronze_pib"):
        for _payload, _ingested_at, parameters in iter_bronze_rows(connection, table):
            year = str(parameters.get("periodo", ""))
            if year.isdigit():
                dates.add(date(int(year), 1, 1))
    for payload, _ingested_at, _parameters in iter_bronze_rows(
        connection, "bronze_macroeconomia"
    ):
        if not isinstance(payload, list):
            continue
        for row in payload:
            if not isinstance(row, dict):
                continue
            try:
                dates.add(datetime.strptime(str(row.get("data", "")), "%d/%m/%Y").date())
            except ValueError:
                continue
    return dates


def refresh(connection: psycopg.Connection[Any]) -> int:
    """Insere todos os períodos anuais e dias observados no calendário Silver."""
    dates = _source_dates(connection)
    if not dates:
        return 0
    execute_many(
        connection,
        """
        insert into silver.silver_dim_calendario (data, ano, mes, dia)
        values (%s, %s, %s, %s)
        on conflict (data) do nothing
        """,
        [(day, day.year, day.month, day.day) for day in dates],
    )
    connection.commit()
    return len(dates)
