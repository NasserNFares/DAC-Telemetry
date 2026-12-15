"""Database schema definition and initialization for SQLite tables."""
import contextlib
import logging
import sqlite3

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
from src.persistence._db import get_conn

logger = logging.getLogger("persistence.schema")


def init_db() -> None:
    """Initializes required SQLite tables (idempotent — uses IF NOT EXISTS)."""
    with contextlib.closing(get_conn()) as conn:
        conn.execute("""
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
        conn.execute("""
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
        try:
            conn.execute("ALTER TABLE telemetria_logs ADD COLUMN sessao_id TEXT DEFAULT 'Legacy Session'")
        except sqlite3.OperationalError:
            pass
        conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetria_sessao_id ON telemetria_logs (sessao_id, id)")
        conn.commit()
    logger.info("Database initialized: %s", config.DATABASE_PATH)
