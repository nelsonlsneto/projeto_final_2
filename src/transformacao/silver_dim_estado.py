"""Load the state dimension from IBGE Localities snapshots in Bronze."""

from typing import Any

import psycopg

from src.transformacao.silver_common import execute_many, latest_bronze_rows


def refresh(connection: psycopg.Connection[Any]) -> int:
    """Upsert states and their region IDs from the latest IBGE API response."""
    states: dict[str, tuple[str, str]] = {}
    for payload, _ingested_at, parameters in latest_bronze_rows(
        connection, "bronze_localidades", ("tipo",)
    ):
        if parameters.get("tipo") != "estados" or not isinstance(payload, list):
            continue
        for row in payload:
            if not isinstance(row, dict):
                continue
            region = row.get("regiao")
            state_id = row.get("id")
            state_uf = row.get("sigla")
            if state_id is None or not state_uf or not isinstance(region, dict):
                continue
            region_id = region.get("id")
            if region_id is not None:
                states[str(state_id)] = (str(state_uf).upper(), str(region_id))
    if len(states) < 27:
        raise RuntimeError(
            f"Incomplete IBGE states snapshot in Bronze: {len(states)} of 27."
        )

    execute_many(
        connection,
        """
        insert into silver.silver_dim_estado (codigo_estado, sigla_uf, codigo_regiao)
        values (%s, %s, %s)
        on conflict (codigo_estado) do update set
            sigla_uf = excluded.sigla_uf,
            codigo_regiao = excluded.codigo_regiao
        """,
        [(code, state_uf, region_id) for code, (state_uf, region_id) in states.items()],
    )
    connection.commit()
    return len(states)
