"""Transformação Bronze → Silver das séries nacionais do Banco Central."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import date, datetime
from typing import Any

import psycopg

from src.transformacao.silver_common import (
    batches,
    execute_many,
    iter_bronze_rows,
    nullable_float,
)

LOGGER = logging.getLogger(__name__)
MACRO_SERIES = {"432": "selic", "10813": "cambio"}
UPSERT = """
insert into silver.silver_fato_indicador_macro (data, indicador, valor, data_ingestao)
values (%s, %s, %s, %s)
on conflict (data, indicador) do update set
    valor = excluded.valor,
    data_ingestao = excluded.data_ingestao
where excluded.data_ingestao >= silver_fato_indicador_macro.data_ingestao
"""


def _rows(
    payload: Any,
    parameters: dict[str, Any],
    ingested_at: datetime,
) -> Iterator[tuple[date, str, float | None, datetime]]:
    """Extrai observações nacionais da resposta JSON do SGS."""
    indicator = "ipca" if (
        parameters.get("fonte_dado") == "SIDRA"
        and str(parameters.get("tabela")) == "7060"
        and str(parameters.get("variavel")) == "63"
    ) else MACRO_SERIES.get(str(parameters.get("serie")))
    if not indicator or not isinstance(payload, list):
        return
    for row in payload:
        if not isinstance(row, dict):
            continue
        if indicator == "ipca":
            period = str(row.get("D3C", ""))
            if not (len(period) == 6 and period.isdigit()):
                continue
            try:
                observation_date = date(int(period[:4]), int(period[4:]), 1)
            except ValueError:
                continue
            yield observation_date, indicator, nullable_float(row.get("V")), ingested_at
            continue
        try:
            observation_date = datetime.strptime(
                str(row.get("data", "")), "%d/%m/%Y"
            ).date()
        except ValueError:
            LOGGER.warning("Data inválida na resposta da série SGS %s.", parameters.get("serie"))
            continue
        yield observation_date, indicator, nullable_float(row.get("valor")), ingested_at


def refresh(connection: psycopg.Connection[Any]) -> tuple[int, int]:
    """Transforma respostas BCB sem agregação temporal e remove duplicados."""
    persisted = 0
    failed_payloads = 0
    # O IPCA da SGS 433 foi substituído pelo agregado SIDRA 7060 em 2020.
    # Recria apenas a série correta; Bronze mantém os payloads antigos imutáveis.
    connection.execute(
        "delete from silver.silver_fato_indicador_macro "
        "where indicador = 'ipca'"
    )
    connection.commit()
    for payload, ingested_at, parameters in iter_bronze_rows(
        connection, "bronze_macroeconomia"
    ):
        try:
            for batch in batches(_rows(payload, parameters, ingested_at)):
                execute_many(connection, UPSERT, batch)
                connection.commit()
                persisted += len(batch)
        except (TypeError, ValueError, psycopg.Error) as exc:
            failed_payloads += 1
            LOGGER.exception(
                "Falha transformando payload macro (parâmetros=%s; erro=%s).",
                parameters,
                type(exc).__name__,
            )
    return persisted, failed_payloads
