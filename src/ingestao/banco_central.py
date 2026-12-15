"""Ingestão imutável das séries macroeconômicas do Banco Central (SGS)."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

import psycopg
import requests
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
BCB_BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados"
REQUEST_TIMEOUT_SECONDS = 60
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2
# A SGS aceita até 10 anos por consulta, mas em dez/2026 a janela 2010-2018 da
# Selic passou a voltar 304 sem corpo. Janelas de 5 anos funcionam para as duas séries.
MAX_QUERY_YEARS = 5
INITIAL_DATE = date(2010, 1, 1)

SERIES: dict[str, str] = {
    "432": "selic",
    "10813": "cambio",
}


@dataclass(frozen=True)
class BronzeRecord:
    """Resposta JSON original e metadados para persistência Bronze."""

    payload_json: Any
    endpoint: str
    parametros: dict[str, Any]
    data_ingestao: str


def _database_connection_string() -> str:
    """Carrega a connection string PostgreSQL configurada no ambiente."""
    load_dotenv()
    return os.getenv("SUPABASE_DB_URL", "")


def _request_json(
    session: requests.Session,
    endpoint: str,
    params: dict[str, str],
) -> Any:
    """Consulta SGS com timeout, tentativas limitadas e log de falhas.

    Devolve None quando a SGS responde 404 "Value(s) not found", que é como ela
    avisa que a janela pedida ainda não tem observações (fim de semana, feriado
    ou cotação do dia ainda não publicada). Isso não é erro.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(
                endpoint,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            if response.status_code == 404 and "not found" in response.text.lower():
                return None
            response.raise_for_status()
            return response.json()
        except (requests.Timeout, requests.HTTPError, requests.ConnectionError, ValueError) as exc:
            LOGGER.warning(
                "Falha na consulta SGS (tentativa %s/%s, série=%s): %s",
                attempt,
                MAX_RETRIES,
                endpoint.rsplit(".", maxsplit=1)[-1].split("/", maxsplit=1)[0],
                type(exc).__name__,
            )
            if attempt == MAX_RETRIES:
                raise
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise RuntimeError("Fluxo de tentativas do BCB terminou inesperadamente.")


def _latest_observation_date(connection: psycopg.Connection[Any], serie: str) -> date | None:
    """Retorna a observação mais recente persistida para uma série SGS."""
    result = connection.execute(
        """
        select max(to_date(item->>'data', 'DD/MM/YYYY'))
        from bronze.bronze_macroeconomia as bronze
        cross join lateral jsonb_array_elements(
            case when jsonb_typeof(bronze.payload_json) = 'array'
                 then bronze.payload_json else '[]'::jsonb end
        ) as item
        where bronze.parametros->>'serie' = %s
        """,
        (serie,),
    ).fetchone()
    return result[0] if result else None


def _query_windows(start: date, end: date) -> list[tuple[date, date]]:
    """Divide o intervalo em janelas menores que o limite de dez anos do SGS."""
    windows: list[tuple[date, date]] = []
    window_start = start
    while window_start <= end:
        try:
            window_end = window_start.replace(year=window_start.year + MAX_QUERY_YEARS)
        except ValueError:
            window_end = window_start.replace(
                year=window_start.year + MAX_QUERY_YEARS,
                day=28,
            )
        window_end -= timedelta(days=1)
        window_end = min(window_end, end)
        windows.append((window_start, window_end))
        window_start = window_end + timedelta(days=1)
    return windows


def _persist_bronze(connection: psycopg.Connection[Any], record: BronzeRecord) -> None:
    """Acrescenta uma resposta sem upsert nem alteração do histórico existente."""
    connection.execute(
        """
        insert into bronze.bronze_macroeconomia
            (payload_json, fonte, endpoint, parametros, data_ingestao)
        values (%s, 'BCB', %s, %s, %s)
        """,
        (
            psycopg.types.json.Jsonb(record.payload_json),
            record.endpoint,
            psycopg.types.json.Jsonb(record.parametros),
            record.data_ingestao,
        ),
    )


def ingest_series(
    connection: psycopg.Connection[Any],
    session: requests.Session,
    *,
    serie: str,
    indicador: str,
    end_date: date,
) -> tuple[int, int]:
    """Ingere janelas da série indicada e retorna persistidas e com falha."""
    latest = _latest_observation_date(connection, serie)
    start_date = latest + timedelta(days=1) if latest else INITIAL_DATE
    if start_date > end_date:
        LOGGER.info("Série SGS %s já está atualizada até %s.", serie, latest)
        return 0, 0

    endpoint = BCB_BASE_URL.format(serie=serie)
    completed = 0
    failed = 0
    for window_start, window_end in _query_windows(start_date, end_date):
        params = {
            "formato": "json",
            "dataInicial": window_start.strftime("%d/%m/%Y"),
            "dataFinal": window_end.strftime("%d/%m/%Y"),
        }
        metadata = {
            "serie": serie,
            "indicador": indicador,
            "data_inicial": window_start.isoformat(),
            "data_final": window_end.isoformat(),
            "parametros_api": params,
        }
        try:
            payload = _request_json(session, endpoint, params)
            if payload is None:
                LOGGER.info(
                    "Série SGS %s sem observações novas entre %s e %s.",
                    serie,
                    window_start,
                    window_end,
                )
                continue
            if not isinstance(payload, list):
                raise ValueError("A resposta SGS não é uma lista JSON.")
            with connection.transaction():
                _persist_bronze(
                    connection,
                    BronzeRecord(
                        payload_json=payload,
                        endpoint=endpoint,
                        parametros=metadata,
                        data_ingestao=datetime.now(timezone.utc).isoformat(),
                    ),
                )
            completed += 1
            LOGGER.info(
                "Janela SGS persistida: série=%s, início=%s, fim=%s, observações=%s",
                serie,
                window_start,
                window_end,
                len(payload),
            )
        except (requests.RequestException, ValueError, psycopg.Error) as exc:
            failed += 1
            LOGGER.error(
                "Janela SGS não concluída; as demais serão processadas "
                "(série=%s, início=%s, fim=%s, erro=%s).",
                serie,
                window_start,
                window_end,
                type(exc).__name__,
            )
    return completed, failed


def main() -> int:
    """Executa a carga incremental das três séries SGS para a camada Bronze."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    dsn = _database_connection_string()
    if not dsn:
        LOGGER.error("SUPABASE_DB_URL não está configurada no ambiente local.")
        return 1

    total_windows = 0
    failed_windows = 0
    session = requests.Session()
    try:
        with psycopg.connect(dsn, connect_timeout=10) as connection:
            for serie, indicador in SERIES.items():
                try:
                    persisted, failed = ingest_series(
                        connection,
                        session,
                        serie=serie,
                        indicador=indicador,
                        end_date=date.today(),
                    )
                    total_windows += persisted
                    failed_windows += failed
                except (requests.RequestException, psycopg.Error) as exc:
                    failed_windows += 1
                    LOGGER.error(
                        "Série SGS interrompida (série=%s, erro=%s).",
                        serie,
                        type(exc).__name__,
                    )
    except psycopg.Error as exc:
        LOGGER.error("Falha na conexão PostgreSQL do Supabase (%s).", type(exc).__name__)
        return 1
    finally:
        session.close()

    LOGGER.info(
        "Ingestão BCB concluída: %s janelas persistidas; %s séries com falha.",
        total_windows,
        failed_windows,
    )
    return 1 if failed_windows else 0


if __name__ == "__main__":
    raise SystemExit(main())
