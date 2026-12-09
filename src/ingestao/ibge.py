"""IngestÃ£o bruta de populaÃ§Ã£o e PIB municipal publicados pelo IBGE.

Cada chamada persistida representa uma resposta original da API. As rotinas
acrescentam novos registros Bronze e nunca atualizam registros existentes.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import requests
import psycopg
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
SIDRA_BASE_URL = "https://apisidra.ibge.gov.br/values"
IBGE_API_BASE_URL = "https://servicodados.ibge.gov.br/api/v1"
LOCALITIES_BASE_URL = f"{IBGE_API_BASE_URL}/localidades"
REQUEST_TIMEOUT_SECONDS = 60
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2

# Tabela 6579: populaÃ§Ã£o residente estimada; variÃ¡vel 9324.
POPULATION_TABLE = "6579"
POPULATION_VARIABLE = "9324"
# Tabela 5938: PIB municipal; variÃ¡vel 37, em mil reais.
GDP_TABLE = "5938"
GDP_VARIABLE = "37"
# Pesquisa 38: PIB dos MunicÃ­pios; indicador 47001 (PIB per capita).
GDP_PER_CAPITA_INDICATOR = "47001"
IPCA_TABLE = "7060"
IPCA_VARIABLE = "63"

# CÃ³digos oficiais de UF no nÃ­vel N3 do SIDRA.
STATE_CODES = (
    "11", "12", "13", "14", "15", "16", "17", "21", "22", "23",
    "24", "25", "26", "27", "28", "29", "31", "32", "33", "35",
    "41", "42", "43", "50", "51", "52", "53",
)


@dataclass(frozen=True)
class BronzeRecord:
    """Resposta original e metadados necessÃ¡rios para persistÃªncia Bronze."""

    payload_json: Any
    fonte: str
    endpoint: str
    parametros: dict[str, Any]
    data_ingestao: str


class SupabaseDatabaseError(RuntimeError):
    """The configured PostgreSQL pooler connection could not be used."""


def _request_json(
    session: requests.Session,
    endpoint: str,
    params: dict[str, Any] | None = None,
) -> Any:
    """Consulta uma API JSON com timeout, retry e log de falhas."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(
                endpoint,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return response.json()
        except (requests.Timeout, requests.HTTPError, requests.ConnectionError, ValueError) as exc:
            LOGGER.warning(
                "Falha na consulta ao IBGE (tentativa %s/%s, endpoint=%s): %s",
                attempt,
                MAX_RETRIES,
                endpoint,
                exc,
            )
            if attempt == MAX_RETRIES:
                raise
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError("Fluxo de tentativas do IBGE terminou inesperadamente.")


def _database_connection_string() -> str:
    """Returns the optional PostgreSQL session pooler DSN."""
    load_dotenv()
    return os.getenv("SUPABASE_DB_URL", "")


def _persistence_ready() -> bool:
    """Requires PostgreSQL so endpoint checks keep ingestion incremental."""
    if not _database_connection_string():
        raise RuntimeError("SUPABASE_DB_URL is required for incremental IBGE ingestion.")
    return True


def _existing_endpoints(table: str) -> set[str]:
    """Return endpoints already in Bronze so completed batches are skipped."""
    if table not in {
        "bronze_localidades", "bronze_populacao", "bronze_pib",
        "bronze_macroeconomia",
    }:
        raise ValueError("Tabela Bronze IBGE inválida.")
    dsn = _database_connection_string()
    if not dsn:
        raise SupabaseDatabaseError("SUPABASE_DB_URL é obrigatório para carga incremental.")
    try:
        with psycopg.connect(dsn, connect_timeout=10) as connection:
            rows = connection.execute(
                f"select distinct endpoint from bronze.{table}"
            ).fetchall()
    except psycopg.Error as exc:
        LOGGER.error(
            "Falha ao consultar lotes existentes em %s (%s).",
            table,
            type(exc).__name__,
        )
        raise SupabaseDatabaseError(
            "Falha na conexão PostgreSQL do Supabase; verifique a configuração."
        ) from None
    return {row[0] for row in rows}


def _persist_bronze(table: str, record: BronzeRecord) -> None:
    """Append an original API response to the PostgreSQL Bronze schema."""
    if table not in {
        "bronze_localidades", "bronze_populacao", "bronze_pib",
        "bronze_macroeconomia",
    }:
        raise ValueError("Tabela Bronze IBGE inválida.")
    dsn = _database_connection_string()
    if not dsn:
        raise SupabaseDatabaseError("SUPABASE_DB_URL é obrigatório para persistência Bronze.")
    try:
        with psycopg.connect(dsn, connect_timeout=10) as connection:
            connection.execute(
                f"""insert into bronze.{table}
                (payload_json, fonte, endpoint, parametros, data_ingestao)
                values (%s, %s, %s, %s, %s)""",
                (
                    psycopg.types.json.Jsonb(record.payload_json),
                    record.fonte,
                    record.endpoint,
                    psycopg.types.json.Jsonb(record.parametros),
                    record.data_ingestao,
                ),
            )
    except psycopg.Error as exc:
        LOGGER.error(
            "Falha PostgreSQL na tabela %s (%s).",
            table,
            type(exc).__name__,
        )
        raise SupabaseDatabaseError(
            "Falha na conexão PostgreSQL do Supabase; verifique a configuração."
        ) from None


def _collect_and_store(
    session: requests.Session,
    *,
    table: str,
    endpoint: str,
    metadata: dict[str, Any],
) -> bool:
    """Consulta e persiste imediatamente um lote; falhas nÃ£o interrompem outros."""
    try:
        payload = _request_json(session, endpoint)
        _persist_bronze(
            table,
            BronzeRecord(
                payload_json=payload,
                fonte="IBGE",
                endpoint=endpoint,
                parametros=metadata,
                data_ingestao=datetime.now(timezone.utc).isoformat(),
            ),
        )
        LOGGER.info("Lote IBGE persistido: tabela=%s, parâmetros=%s", table, metadata)
        return True
    except SupabaseDatabaseError:
        raise
    except (requests.RequestException, RuntimeError) as exc:
        LOGGER.error(
            "Lote IBGE nÃ£o concluÃ­do; os demais lotes serÃ£o processados "
            "(tabela=%s, parÃ¢metros=%s): %s",
            table,
            metadata,
            exc,
        )
        return False


def _available_periods(
    session: requests.Session,
    table: str,
    variable: str,
) -> list[str]:
    """ObtÃ©m os perÃ­odos disponÃ­veis na tabela SIDRA consultada."""
    endpoint = f"{SIDRA_BASE_URL}/t/{table}/n1/1/v/{variable}/p/all"
    payload = _request_json(session, endpoint)
    periods = {
        str(row.get("D3C"))
        for row in payload[1:]
        if isinstance(row, dict) and row.get("D3C", "").isdigit()
    }
    if not periods:
        raise RuntimeError(f"A API SIDRA nÃ£o retornou perÃ­odos para a tabela {table}.")
    return sorted(periods, key=int)


def ingest_localities(session: requests.Session | None = None) -> int:
    """Append a fresh IBGE Localities snapshot for regions, states, and each UF."""
    own_session = session is None
    http = session or requests.Session()
    completed = 0
    failed = 0
    endpoints = [
        ("regioes", f"{LOCALITIES_BASE_URL}/regioes", {}),
        ("estados", f"{LOCALITIES_BASE_URL}/estados", {}),
        *[
            (
                "municipios",
                f"{LOCALITIES_BASE_URL}/estados/{state_code}/municipios",
                {"uf": state_code},
            )
            for state_code in STATE_CODES
        ],
    ]
    try:
        for kind, endpoint, extra_metadata in endpoints:
            metadata = {"tipo": kind, **extra_metadata}
            if _collect_and_store(
                http,
                table="bronze_localidades",
                endpoint=endpoint,
                metadata=metadata,
            ):
                completed += 1
            else:
                failed += 1
        if failed:
            raise RuntimeError(
                f"IBGE Localities snapshot incomplete: {failed} of {len(endpoints)} batches failed."
            )
        LOGGER.info("IBGE Localities snapshot persisted: %s batches.", completed)
        return completed
    finally:
        if own_session:
            http.close()


def ingest_population(session: requests.Session | None = None) -> int:
    """Ingere respostas anuais de populaÃ§Ã£o, particionadas por UF."""
    own_session = session is None
    http = session or requests.Session()
    completed = 0
    skipped = 0
    try:
        existing = _existing_endpoints("bronze_populacao")
        periods = _available_periods(http, POPULATION_TABLE, POPULATION_VARIABLE)
        for year in periods:
            for state_code in STATE_CODES:
                endpoint = (
                    f"{SIDRA_BASE_URL}/t/{POPULATION_TABLE}/n6/in%20n3%20{state_code}"
                    f"/v/{POPULATION_VARIABLE}/p/{year}"
                )
                if endpoint in existing:
                    skipped += 1
                    continue
                if _collect_and_store(
                    http,
                    table="bronze_populacao",
                    endpoint=endpoint,
                    metadata={
                        "tabela": POPULATION_TABLE,
                        "variavel": POPULATION_VARIABLE,
                        "periodo": year,
                        "nivel_territorial": "municipio",
                        "uf": state_code,
                    },
                ):
                    completed += 1
        LOGGER.info(
            "População: %s lotes novos persistidos; %s já existentes pulados.",
            completed,
            skipped,
        )
        return completed
    finally:
        if own_session:
            http.close()


def ingest_gdp(session: requests.Session | None = None) -> int:
    """Ingere PIB total e PIB per capita por ano e UF, preservando respostas."""
    own_session = session is None
    http = session or requests.Session()
    completed = 0
    skipped = 0
    try:
        existing = _existing_endpoints("bronze_pib")
        periods = _available_periods(http, GDP_TABLE, GDP_VARIABLE)
        for year in periods:
            sidra_endpoint = (
                f"{SIDRA_BASE_URL}/t/{GDP_TABLE}/n6/in%20n3%20{{uf}}"
                f"/v/{GDP_VARIABLE}/p/{year}"
            )
            for state_code in STATE_CODES:
                endpoint = sidra_endpoint.format(uf=state_code)
                if endpoint in existing:
                    skipped += 1
                elif _collect_and_store(
                    http,
                    table="bronze_pib",
                    endpoint=endpoint,
                    metadata={
                        "tabela": GDP_TABLE,
                        "variavel": GDP_VARIABLE,
                        "periodo": year,
                        "nivel_territorial": "municipio",
                        "uf": state_code,
                    },
                ):
                    completed += 1

                # A API de pesquisas fornece o indicador de PIB per capita.
                per_capita_endpoint = (
                    f"{IBGE_API_BASE_URL}/pesquisas/38/periodos/{year}/"
                    f"indicadores/{GDP_PER_CAPITA_INDICATOR}/"
                    f"resultados/N6[N3[{state_code}]]"
                )
                if per_capita_endpoint in existing:
                    skipped += 1
                elif _collect_and_store(
                    http,
                    table="bronze_pib",
                    endpoint=per_capita_endpoint,
                    metadata={
                        "pesquisa": "38",
                        "indicador": GDP_PER_CAPITA_INDICATOR,
                        "periodo": year,
                        "nivel_territorial": "municipio",
                        "uf": state_code,
                    },
                ):
                    completed += 1
        LOGGER.info(
            "PIB: %s lotes novos persistidos; %s já existentes pulados.",
            completed,
            skipped,
        )
        return completed
    finally:
        if own_session:
            http.close()


def ingest_ipca(session: requests.Session | None = None) -> int:
    """Ingere o IPCA mensal do SIDRA, tabela 7060 e variável 63."""
    own_session = session is None
    http = session or requests.Session()
    completed = 0
    skipped = 0
    try:
        existing = _existing_endpoints("bronze_macroeconomia")
        periods = _available_periods(http, IPCA_TABLE, IPCA_VARIABLE)
        for period in periods:
            endpoint = (
                f"{SIDRA_BASE_URL}/t/{IPCA_TABLE}/n1/1/v/{IPCA_VARIABLE}/p/{period}"
            )
            if endpoint in existing:
                skipped += 1
                continue
            if _collect_and_store(
                http,
                table="bronze_macroeconomia",
                endpoint=endpoint,
                metadata={
                    "fonte_dado": "SIDRA",
                    "tabela": IPCA_TABLE,
                    "variavel": IPCA_VARIABLE,
                    "periodo": period,
                    "indicador": "ipca",
                    "nivel_territorial": "Brasil",
                },
            ):
                completed += 1
        LOGGER.info("IPCA SIDRA: %s lotes novos; %s existentes pulados.", completed, skipped)
        return completed
    finally:
        if own_session:
            http.close()



def main() -> int:
    """Executa a ingestÃ£o de populaÃ§Ã£o e PIB e retorna falha se parcial."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        _persistence_ready()
    except RuntimeError as exc:
        LOGGER.error("Ingestão não iniciada: %s", exc)
        return 1
    session = requests.Session()
    try:
        population_batches = ingest_population(session)
        gdp_batches = ingest_gdp(session)
        ipca_batches = ingest_ipca(session)
        locality_batches = ingest_localities(session)
    except (requests.RequestException, RuntimeError) as exc:
        LOGGER.exception("IngestÃ£o do IBGE interrompida: %s", exc)
        return 1
    finally:
        session.close()
    LOGGER.info(
        "Ingestão IBGE concluída: %s lotes de população, %s de PIB, %s de IPCA "
        "e %s snapshots de localidades.",
        population_batches,
        gdp_batches,
        ipca_batches,
        locality_batches,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
