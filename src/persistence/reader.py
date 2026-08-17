"""src/persistence/reader.py — Queries de leitura do banco SQLite."""
import contextlib
import logging
from typing import List

import pandas as pd

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.persistence._db import get_conn

logger = logging.getLogger("persistence.reader")


def buscar_sessoes_logs() -> List[str]:
    """Retorna as sessões únicas registradas, da mais recente para a mais antiga."""
    with contextlib.closing(get_conn()) as conn:
        df = pd.read_sql_query(
            "SELECT DISTINCT sessao_id FROM telemetria_logs ORDER BY id DESC", conn
        )
    return df["sessao_id"].tolist() if not df.empty else []


def buscar_logs_sessao(sessao_id: str, limite: int = 5000) -> pd.DataFrame:
    """
    Retorna logs de uma sessão, limitados a `limite` pontos.
    Para sessões grandes, aplica amostragem uniforme para evitar travamento.
    """
    with contextlib.closing(get_conn()) as conn:
        total = pd.read_sql_query(
            "SELECT COUNT(*) as n FROM telemetria_logs WHERE sessao_id = ?",
            conn, params=(sessao_id,)
        ).iloc[0]["n"]

        if total <= limite:
            df = pd.read_sql_query(
                "SELECT * FROM telemetria_logs WHERE sessao_id = ? ORDER BY id ASC",
                conn, params=(sessao_id,)
            )
        else:
            passo = max(1, total // limite)
            df = pd.read_sql_query(
                f"SELECT * FROM telemetria_logs WHERE sessao_id = ? AND (id % {passo}) = 0"
                f" ORDER BY id ASC LIMIT {limite}",
                conn, params=(sessao_id,)
            )
            logger.warning(
                "Sessão '%s': %d registros → amostra de %d pts (passo=%d)",
                sessao_id, total, len(df), passo
            )
    return df


def buscar_logs(limit: int = 500) -> pd.DataFrame:
    """Busca os registros mais recentes (para uso geral)."""
    with contextlib.closing(get_conn()) as conn:
        df = pd.read_sql_query(
            f"SELECT * FROM telemetria_logs ORDER BY id DESC LIMIT {limit}", conn
        )
    return df.iloc[::-1].reset_index(drop=True)


def buscar_historico_zero_cem() -> pd.DataFrame:
    """Busca todo o histórico de testes de aceleração 0-100 km/h."""
    with contextlib.closing(get_conn()) as conn:
        df = pd.read_sql_query("SELECT * FROM zero_a_cem ORDER BY id DESC", conn)
    return df
