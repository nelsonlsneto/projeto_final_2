"""Load the region dimension from IBGE Localities snapshots in Bronze."""

from typing import Any

import psycopg

from src.transformacao.silver_common import execute_many, latest_bronze_rows


def refresh(connection: psycopg.Connection[Any]) -> int:
    """Upsert Brazilian regions returned by the latest IBGE API snapshot."""
    regions: dict[str, str] = {}
    for payload, _ingested_at, parameters in latest_bronze_rows(
        connection, "bronze_localidades", ("tipo",)
    ):
        if parameters.get("tipo") != "regioes" or not isinstance(payload, list):
            continue
        for row in payload:
            if isinstance(row, dict) and row.get("id") is not None and row.get("nome"):
                regions[str(row["id"])] = str(row["nome"])
    if not regions:
        raise RuntimeError("No valid IBGE regions were found in Bronze.")

    execute_many(
        connection,
        """
        insert into silver.silver_dim_regiao (codigo_regiao, nome_regiao)
        values (%s, %s)
        on conflict (codigo_regiao) do update set nome_regiao = excluded.nome_regiao
        """,
        list(regions.items()),
    )
    connection.commit()
    return len(regions)
