"""Utilitários compartilhados pelas transformações de tabelas Silver."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from typing import Any

import psycopg

LOGGER = logging.getLogger(__name__)
FETCH_SIZE = 20
WRITE_BATCH_SIZE = 1_000

BRONZE_TABLES = {
    "bronze_localidades",
    "bronze_populacao",
    "bronze_pib",
    "bronze_macroeconomia",
}


def iter_bronze_rows(
    connection: psycopg.Connection[Any],
    table: str,
    ingested_after: datetime | None = None,
) -> Iterator[tuple[Any, datetime, dict[str, Any]]]:
    """Lê uma tabela Bronze por páginas, limitando memória e transações.

    Com ``ingested_after``, lê só os lotes gravados depois desse instante.
    """
    if table not in BRONZE_TABLES:
        raise ValueError("Tabela Bronze não permitida.")
    last_id = 0
    while True:
        with connection.cursor() as cursor:
            cursor.execute(
                f"select id, payload_json, data_ingestao, parametros "
                f"from bronze.{table} where id > %s "
                f"and (%s::timestamptz is null or data_ingestao > %s) "
                f"order by id limit %s",
                (last_id, ingested_after, ingested_after, FETCH_SIZE),
            )
            rows = cursor.fetchall()
        connection.commit()
        if not rows:
            return
        for last_id, payload, ingested_at, parameters in rows:
            yield payload, ingested_at, parameters


def batches(items: Iterable[tuple[Any, ...]], size: int = WRITE_BATCH_SIZE) -> Iterator[list[tuple[Any, ...]]]:
    """Agrupa registros para escritas SQL limitadas em memória."""
    batch: list[tuple[Any, ...]] = []
    for item in items:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def execute_many(
    connection: psycopg.Connection[Any],
    query: str,
    rows: Iterable[tuple[Any, ...]],
) -> None:
    """Executa uma operação repetida através da API de cursor do psycopg."""
    with connection.cursor() as cursor:
        cursor.executemany(query, rows)


def nullable_float(value: Any) -> float | None:
    """Converte números da fonte; marcadores de ausência viram nulo."""
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-", "..."}:
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        LOGGER.warning("Valor numérico inválido ignorado: %r", text[:40])
        return None


def latest_bronze_rows(
    connection: psycopg.Connection[Any],
    table: str,
    key_fields: tuple[str, ...],
) -> list[tuple[Any, datetime, dict[str, Any]]]:
    """Return the newest Bronze payload for each snapshot key."""
    latest: dict[tuple[str, ...], tuple[Any, datetime, dict[str, Any]]] = {}
    for payload, ingested_at, parameters in iter_bronze_rows(connection, table):
        key = tuple(str(parameters.get(field, "")) for field in key_fields)
        current = latest.get(key)
        if current is None or ingested_at >= current[1]:
            latest[key] = (payload, ingested_at, parameters)
    return list(latest.values())




def register_calendar_dates(
    connection: psycopg.Connection[Any],
    dates: Iterable[date],
) -> None:
    """Insere datas no calendário sem duplicar registros existentes."""
    rows = [(day, day.year, day.month, day.day) for day in set(dates)]
    if rows:
        execute_many(
            connection,
            """
            insert into silver.silver_dim_calendario (data, ano, mes, dia)
            values (%s, %s, %s, %s)
            on conflict (data) do nothing
            """,
            rows,
        )


def annual_reference_date(year: int) -> date:
    """Cria a chave de calendário técnica para um indicador anual.

    A data é o primeiro dia do ano e serve apenas como chave do período anual;
    ano_referencia mantém o período informado pela fonte.
    """
    return date(year, 1, 1)
