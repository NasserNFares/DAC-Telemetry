"""src/persistence/reader.py — Queries de leitura do banco SQLite."""
import logging
import sqlite3
from typing import List

import pandas as pd

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config

logger = logging.getLogger("persistence.reader")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def buscar_sessoes_logs() -> List[str]:
    """Retorna as sessões únicas registradas, da mais recente para a mais antiga."""
    conn = _get_conn()
    df = pd.read_sql_query("SELECT DISTINCT sessao_id FROM telemetria_logs ORDER BY id DESC", conn)
    conn.close()
    return df["sessao_id"].tolist() if not df.empty else []


def buscar_logs_sessao(sessao_id: str, limite: int = 5000) -> pd.DataFrame:
    """
    Retorna logs de uma sessão, limitados a `limite` pontos.
    Para sessões grandes, aplica amostragem uniforme para evitar travamento.
    """
    conn = _get_conn()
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
            f"SELECT * FROM telemetria_logs WHERE sessao_id = ? AND (id % {passo}) = 0 ORDER BY id ASC LIMIT {limite}",
            conn, params=(sessao_id,)
        )
        logger.warning("Sessão '%s': %d registros → amostra de %d pts (passo=%d)",
                       sessao_id, total, len(df), passo)
    conn.close()
    return df


def buscar_logs(limit: int = 500) -> pd.DataFrame:
    """Busca os registros mais recentes (para uso geral)."""
    conn = _get_conn()
    df = pd.read_sql_query(
        f"SELECT * FROM telemetria_logs ORDER BY id DESC LIMIT {limit}", conn
    )
    conn.close()
    return df.iloc[::-1].reset_index(drop=True)


def buscar_historico_zero_cem() -> pd.DataFrame:
    """Busca todo o histórico de testes de aceleração 0-100 km/h."""
    conn = _get_conn()
    df = pd.read_sql_query("SELECT * FROM zero_a_cem ORDER BY id DESC", conn)
    conn.close()
    return df
