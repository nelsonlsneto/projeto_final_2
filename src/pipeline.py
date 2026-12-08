"""Executa o pipeline completo do Radar de Expansão em uma única chamada.

Ordem: ingestão do IBGE, ingestão do Banco Central, Bronze para Silver e
Silver para Gold. As ingestões são incrementais e as transformações podem ser
executadas de novo sem duplicar dados. A execução para na primeira etapa que
falhar e devolve código de saída 1, para que o orquestrador (GitHub Actions,
disparado pelo n8n) registre a falha.

Uso: uv run python -m src.pipeline
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from src.ingestao import banco_central, ibge
from src.transformacao import bronze_to_silver, silver_to_gold

LOGGER = logging.getLogger(__name__)

ETAPAS: tuple[tuple[str, Callable[[], int]], ...] = (
    ("Ingestão IBGE", ibge.main),
    ("Ingestão Banco Central", banco_central.main),
    ("Bronze para Silver", bronze_to_silver.main),
    ("Silver para Gold", silver_to_gold.main),
)


def executar_pipeline() -> int:
    """Executa as etapas em ordem e devolve 0 em sucesso ou 1 na primeira falha."""
    inicio_total = time.perf_counter()
    for nome, etapa in ETAPAS:
        LOGGER.info("Iniciando etapa: %s", nome)
        inicio = time.perf_counter()
        try:
            codigo = etapa()
        except Exception:  # noqa: BLE001 - registra qualquer erro inesperado da etapa
            LOGGER.exception("Erro inesperado na etapa %s.", nome)
            codigo = 1
        duracao = time.perf_counter() - inicio
        if codigo != 0:
            LOGGER.error("Etapa %s falhou após %.1f s; pipeline interrompido.", nome, duracao)
            return 1
        LOGGER.info("Etapa %s concluída em %.1f s.", nome, duracao)
    LOGGER.info(
        "Pipeline concluído com sucesso em %.1f s.",
        time.perf_counter() - inicio_total,
    )
    return 0


def main() -> int:
    """Configura o log e executa o pipeline."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return executar_pipeline()


if __name__ == "__main__":
    raise SystemExit(main())
