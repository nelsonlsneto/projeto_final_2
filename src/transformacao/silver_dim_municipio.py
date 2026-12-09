"""Load the municipality dimension from IBGE Localities snapshots in Bronze."""

import logging
from typing import Any

import psycopg

from src.transformacao.silver_common import execute_many, latest_bronze_rows

LOGGER = logging.getLogger(__name__)


def refresh(connection: psycopg.Connection[Any]) -> dict[str, str]:
    """Upsert municipalities and return the unambiguous six-digit code map."""
    municipalities: dict[str, tuple[str, str]] = {}
    for payload, _ingested_at, parameters in latest_bronze_rows(
        connection, "bronze_localidades", ("tipo", "uf")
    ):
        if parameters.get("tipo") != "municipios" or not isinstance(payload, list):
            continue
        state_code = str(parameters.get("uf", ""))
        if not state_code.isdigit() or len(state_code) != 2:
            continue
        for row in payload:
            if not isinstance(row, dict):
                continue
            code = str(row.get("id", ""))
            name = str(row.get("nome", "")).strip()
            if len(code) == 7 and code.isdigit() and code.startswith(state_code) and name:
                municipalities[code] = (name, state_code)
    if not municipalities:
        raise RuntimeError("No valid municipalities were found in IBGE Localities Bronze.")

    execute_many(
        connection,
        """
        insert into silver.silver_dim_municipio
            (codigo_municipio, municipio, codigo_estado)
        values (%s, %s, %s)
        on conflict (codigo_municipio) do update set
            municipio = excluded.municipio,
            codigo_estado = excluded.codigo_estado
        """,
        [
            (code, municipality, state_code)
            for code, (municipality, state_code) in municipalities.items()
        ],
    )
    connection.commit()

    prefix_to_code: dict[str, str] = {}
    ambiguous: set[str] = set()
    for code in municipalities:
        prefix = code[:6]
        existing = prefix_to_code.get(prefix)
        if existing and existing != code:
            ambiguous.add(prefix)
        else:
            prefix_to_code[prefix] = code
    for prefix in ambiguous:
        prefix_to_code.pop(prefix, None)
        LOGGER.warning("Ambiguous IBGE municipality prefix ignored: %s", prefix)
    LOGGER.info("Municipality dimension updated: %s municipalities.", len(municipalities))
    return prefix_to_code
