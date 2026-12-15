"""src/persistence/reader.py — Read queries for SQLite database."""
import contextlib
import logging
from typing import List

import pandas as pd

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
from src.persistence._db import get_conn

logger = logging.getLogger("persistence.reader")


def buscar_sessoes_logs() -> List[str]:
    """Returns unique recorded sessions, newest to oldest."""
    with contextlib.closing(get_conn()) as conn:
        df = pd.read_sql_query(
            "SELECT sessao_id FROM telemetria_logs GROUP BY sessao_id ORDER BY max(id) DESC", conn
        )
    return df["sessao_id"].tolist() if not df.empty else []


def buscar_logs_sessao(sessao_id: str, limite: int = 5000) -> pd.DataFrame:
    """
    Returns logs for a session, limited to `limite` records.
    For large sessions, applies uniform downsampling to prevent UI lag.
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
                "Session '%s': %d records → sample of %d pts (step=%d)",
                sessao_id, total, len(df), passo
            )
    return df


def buscar_logs(limit: int = 500) -> pd.DataFrame:
    """Fetches the most recent telemetry records."""
    with contextlib.closing(get_conn()) as conn:
        df = pd.read_sql_query(
            f"SELECT * FROM telemetria_logs ORDER BY id DESC LIMIT {limit}", conn
        )
    return df.iloc[::-1].reset_index(drop=True)


def buscar_historico_zero_cem() -> pd.DataFrame:
    """Fetches full history of 0-100 km/h acceleration tests."""
    with contextlib.closing(get_conn()) as conn:
        df = pd.read_sql_query("SELECT * FROM zero_a_cem ORDER BY id DESC", conn)
    return df


def obter_stats_banco() -> dict:
    """Returns database file size in MB, total rows, and unique session count."""
    caminho = config.DATABASE_PATH
    tamanho_bytes = os.path.getsize(caminho) if os.path.exists(caminho) else 0
    tamanho_mb = tamanho_bytes / (1024 * 1024)
    with contextlib.closing(get_conn()) as conn:
        linhas = conn.execute("SELECT count(*) FROM telemetria_logs").fetchone()[0]
        sessoes = conn.execute("SELECT count(DISTINCT sessao_id) FROM telemetria_logs").fetchone()[0]
    return {
        "tamanho_mb": tamanho_mb,
        "total_linhas": linhas,
        "total_sessoes": sessoes,
    }
