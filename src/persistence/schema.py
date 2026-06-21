"""src/persistence/schema.py — Definição e inicialização das tabelas SQLite."""
import logging
import sqlite3

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config

logger = logging.getLogger("persistence.schema")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db() -> None:
    """Cria as tabelas necessárias (idempotente — usa IF NOT EXISTS)."""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetria_logs (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            sessao_id           TEXT    NOT NULL,
            timestamp           TEXT    NOT NULL,
            rpm                 REAL, velocidade          REAL,
            maf                 REAL, hp_estimado         REAL,
            boost               REAL, throttle            REAL,
            coolant_temp        REAL, oil_temp            REAL,
            iat                 REAL, catalyst_temp       REAL,
            ambient_temp        REAL, timing_advance      REAL,
            engine_load         REAL, voltagem            REAL,
            fuel_rail_pressure  REAL, fuel_system_status  TEXT,
            stft                REAL, ltft                REAL,
            o2_voltage          REAL, lambda_calculado    REAL,
            engine_run_time     REAL, distance_traveled   REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS zero_a_cem (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_inicio    TEXT    NOT NULL,
            timestamp_fim       TEXT    NOT NULL,
            delta_segundos      REAL    NOT NULL,
            rpm_medio           REAL,
            velocidade_max      REAL,
            throttle_medio      REAL
        )
    """)

    # Migração: adiciona sessao_id se veio de versão antiga
    try:
        cursor.execute("ALTER TABLE telemetria_logs ADD COLUMN sessao_id TEXT DEFAULT 'Sessao Antiga'")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()
    logger.info("Banco inicializado: %s", config.DATABASE_PATH)
