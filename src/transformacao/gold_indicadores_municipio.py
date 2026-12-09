"""Geração de gold.indicadores_municipio a partir dos fatos municipais Silver."""

from __future__ import annotations

import logging
import os
from typing import Any

import psycopg
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
UPSERT = """
insert into gold.indicadores_municipio (
    codigo_municipio, municipio, populacao_atual, ano_referencia_populacao,
    crescimento_populacional_pct, ano_inicio_crescimento, ano_fim_crescimento,
    pib_total, pib_per_capita, ano_referencia_pib
)
values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
on conflict (codigo_municipio) do update set
    municipio = excluded.municipio,
    populacao_atual = excluded.populacao_atual,
    ano_referencia_populacao = excluded.ano_referencia_populacao,
    crescimento_populacional_pct = excluded.crescimento_populacional_pct,
    ano_inicio_crescimento = excluded.ano_inicio_crescimento,
    ano_fim_crescimento = excluded.ano_fim_crescimento,
    pib_total = excluded.pib_total,
    pib_per_capita = excluded.pib_per_capita,
    ano_referencia_pib = excluded.ano_referencia_pib
"""


def _latest_complete_year(
    connection: psycopg.Connection[Any],
    indicator: str,
    *,
    all_municipalities: bool,
) -> int:
    """Finds the newest year complete for the selected indicator population."""
    denominator = (
        "(select count(*) from silver.silver_dim_municipio)"
        if all_municipalities
        else "(select count(distinct codigo_municipio) "
        "from silver.silver_fato_indicador_municipal "
        "where indicador = %s and valor is not null)"
    )
    query = f"""
        select ano_referencia
        from silver.silver_fato_indicador_municipal
        where indicador = %s and valor is not null
        group by ano_referencia
        having count(distinct codigo_municipio) = {denominator}
        order by ano_referencia desc
        limit 1
    """
    params = (indicator, indicator) if not all_municipalities else (indicator,)
    row = connection.execute(query, params).fetchone()
    if not row:
        raise RuntimeError(f"Não há ano com cobertura completa para {indicator}.")
    return int(row[0])


def _latest_common_pib_year(connection: psycopg.Connection[Any]) -> int:
    """Retorna o ano mais recente com cobertura completa nos dois campos de PIB."""
    row = connection.execute(
        """
        with universes as (
            select indicador, count(distinct codigo_municipio) as total
            from silver.silver_fato_indicador_municipal
            where indicador in ('pib_total', 'pib_per_capita') and valor is not null
            group by indicador
        ), yearly as (
            select ano_referencia,
                   count(distinct codigo_municipio)
                       filter (where indicador = 'pib_total') as total_count,
                   count(distinct codigo_municipio)
                       filter (where indicador = 'pib_per_capita') as per_capita_count
            from silver.silver_fato_indicador_municipal
            where indicador in ('pib_total', 'pib_per_capita') and valor is not null
            group by ano_referencia
        )
        select yearly.ano_referencia
        from yearly
        join universes as total_universe on total_universe.indicador = 'pib_total'
        join universes as capita_universe on capita_universe.indicador = 'pib_per_capita'
        where yearly.total_count = total_universe.total
          and yearly.per_capita_count = capita_universe.total
        order by yearly.ano_referencia desc
        limit 1
        """
    ).fetchone()
    if not row:
        raise RuntimeError("Não há ano com cobertura comum para PIB total e per capita.")
    return int(row[0])


def refresh(connection: psycopg.Connection[Any]) -> tuple[int, int, int]:
    """Atualiza indicadores anuais, crescimento de cinco anos e campos de PIB.

    Municípios sem PIB per capita permanecem na tabela, com os campos de PIB
    nulos, e não serão elegíveis para o ranking que combina os três critérios.
    """
    population_year = _latest_complete_year(
        connection, "populacao", all_municipalities=True
    )
    population_start_year = population_year - 5
    pib_year = _latest_common_pib_year(connection)

    population_rows = connection.execute(
        """
        select codigo_municipio, valor
        from silver.silver_fato_indicador_municipal
        where indicador = 'populacao' and ano_referencia = %s
        """,
        (population_year,),
    ).fetchall()
    initial_rows = connection.execute(
        """
        select codigo_municipio, valor
        from silver.silver_fato_indicador_municipal
        where indicador = 'populacao' and ano_referencia = %s
        """,
        (population_start_year,),
    ).fetchall()
    pib_rows = connection.execute(
        """
        select codigo_municipio, indicador, valor
        from silver.silver_fato_indicador_municipal
        where indicador in ('pib_total', 'pib_per_capita') and ano_referencia = %s
        """,
        (pib_year,),
    ).fetchall()
    municipalities = connection.execute(
        "select codigo_municipio, municipio from silver.silver_dim_municipio"
    ).fetchall()

    current_population = {code: value for code, value in population_rows}
    initial_population = {code: value for code, value in initial_rows}
    gdp_values: dict[str, dict[str, float | None]] = {}
    for code, indicator, value in pib_rows:
        gdp_values.setdefault(code, {})[indicator] = value

    output: list[tuple[Any, ...]] = []
    missing_growth = 0
    missing_pib = 0
    for code, municipality in municipalities:
        current = current_population.get(code)
        initial = initial_population.get(code)
        growth = None
        growth_start: int | None = None
        growth_end: int | None = None
        if current is not None and initial not in (None, 0):
            growth = ((float(current) / float(initial)) - 1) * 100
            growth_start = population_start_year
            growth_end = population_year
        else:
            missing_growth += 1

        gdp = gdp_values.get(code, {})
        per_capita = gdp.get("pib_per_capita")
        if per_capita is None:
            missing_pib += 1
            year_reference_pib = None
        else:
            year_reference_pib = pib_year
        output.append(
            (
                code,
                municipality,
                int(current) if current is not None else None,
                population_year if current is not None else None,
                growth,
                growth_start,
                growth_end,
                gdp.get("pib_total"),
                per_capita,
                year_reference_pib,
            )
        )

    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.executemany(UPSERT, output)
    LOGGER.info(
        "Gold indicadores atualizada: população %s, PIB %s; %s municípios sem crescimento "
        "calculável e %s sem PIB per capita.",
        population_year,
        pib_year,
        missing_growth,
        missing_pib,
    )
    return len(output), missing_growth, missing_pib


def main() -> int:
    """Permite executar somente a geração da tabela municipal Gold."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    load_dotenv()
    dsn = os.getenv("SUPABASE_DB_URL", "")
    if not dsn:
        LOGGER.error("SUPABASE_DB_URL não está configurada no ambiente local.")
        return 1
    try:
        with psycopg.connect(dsn, connect_timeout=10) as connection:
            refresh(connection)
    except (psycopg.Error, RuntimeError) as exc:
        LOGGER.error("Falha em gold.indicadores_municipio (%s).", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
