"""Transformação Bronze → Silver dos indicadores municipais IBGE."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import date, datetime
from typing import Any

import psycopg

from src.transformacao.silver_common import (
    annual_reference_date,
    batches,
    execute_many,
    iter_bronze_rows,
    nullable_float,
)

LOGGER = logging.getLogger(__name__)
UPSERT = """
insert into silver.silver_fato_indicador_municipal
    (codigo_municipio, data, ano_referencia, indicador, valor, data_ingestao)
values (%s, %s, %s, %s, %s, %s)
on conflict (codigo_municipio, data, indicador) do update set
    ano_referencia = excluded.ano_referencia,
    valor = excluded.valor,
    data_ingestao = excluded.data_ingestao
where excluded.data_ingestao >= silver_fato_indicador_municipal.data_ingestao
"""


def _sidra_rows(
    payload: Any,
    parameters: dict[str, Any],
    ingested_at: datetime,
    indicator: str,
) -> Iterator[tuple[str, date, int, str, float | None, datetime]]:
    """Extrai observações municipais do JSON tabular SIDRA."""
    if not isinstance(payload, list):
        return
    for row in payload[1:]:
        if not isinstance(row, dict):
            continue
        code = str(row.get("D1C") or "").strip()
        year_text = str(row.get("D3C") or parameters.get("periodo") or "").strip()
        if len(code) != 7 or not code.isdigit() or not year_text.isdigit():
            continue
        year = int(year_text)
        yield (
            code,
            annual_reference_date(year),
            year,
            indicator,
            nullable_float(row.get("V")),
            ingested_at,
        )


def _per_capita_rows(
    payload: Any,
    parameters: dict[str, Any],
    ingested_at: datetime,
    code_by_prefix: dict[str, str],
) -> Iterator[tuple[str, date, int, str, float | None, datetime]]:
    """Achata localidade e ano do JSON aninhado da API IBGE Pesquisas."""
    if not isinstance(payload, list):
        return
    for block in payload:
        if not isinstance(block, dict) or not isinstance(block.get("res"), list):
            continue
        for row in block["res"]:
            if not isinstance(row, dict):
                continue
            localidade = str(row.get("localidade") or "").strip()
            if not localidade.isdigit():
                continue
            code = localidade if len(localidade) == 7 else code_by_prefix.get(localidade)
            values = row.get("res")
            if not code or not isinstance(values, dict):
                continue
            year_text = str(parameters.get("periodo") or "").strip()
            if year_text not in values and len(values) == 1:
                year_text = str(next(iter(values)))
            if not year_text.isdigit() or year_text not in values:
                continue
            year = int(year_text)
            yield (
                code,
                annual_reference_date(year),
                year,
                "pib_per_capita",
                nullable_float(values.get(year_text)),
                ingested_at,
            )


def refresh(
    connection: psycopg.Connection[Any],
    code_by_prefix: dict[str, str],
) -> tuple[int, int]:
    """Transforma população e PIB e deduplica por município, período e indicador."""
    persisted = 0
    failed_payloads = 0
    for table in ("bronze_populacao", "bronze_pib"):
        for payload, ingested_at, parameters in iter_bronze_rows(connection, table):
            try:
                if table == "bronze_populacao":
                    rows = _sidra_rows(payload, parameters, ingested_at, "populacao")
                elif parameters.get("pesquisa") == "38":
                    rows = _per_capita_rows(payload, parameters, ingested_at, code_by_prefix)
                else:
                    rows = _sidra_rows(payload, parameters, ingested_at, "pib_total")
                for batch in batches(rows):
                    execute_many(connection, UPSERT, batch)
                    connection.commit()
                    persisted += len(batch)
            except (TypeError, ValueError, psycopg.Error) as exc:
                failed_payloads += 1
                LOGGER.exception(
                    "Falha transformando payload municipal (%s, parâmetros=%s; erro=%s).",
                    table,
                    parameters,
                    type(exc).__name__,
                )
    return persisted, failed_payloads
