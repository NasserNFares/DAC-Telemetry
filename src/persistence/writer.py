"""src/persistence/writer.py — Write operations for SQLite database."""
import contextlib
import logging
import sqlite3
from typing import Any, Dict, List, Optional

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.persistence._db import get_conn

logger = logging.getLogger("persistence.writer")


def inserir_lote(registros: List[Dict[str, Any]]) -> None:
    """Inserts multiple telemetry records in a single database transaction."""
    if not registros:
        return
    with contextlib.closing(get_conn()) as conn:
        conn.executemany("""
            INSERT INTO telemetria_logs (
                sessao_id, timestamp, rpm, velocidade, maf, hp_estimado, boost, throttle,
                coolant_temp, oil_temp, iat, catalyst_temp, ambient_temp,
                timing_advance, engine_load, voltagem, fuel_rail_pressure,
                fuel_system_status, stft, ltft, o2_voltage, lambda_calculado,
                engine_run_time, distance_traveled
            ) VALUES (
                :sessao_id, :timestamp, :rpm, :velocidade, :maf, :hp_estimado, :boost, :throttle,
                :coolant_temp, :oil_temp, :iat, :catalyst_temp, :ambient_temp,
                :timing_advance, :engine_load, :voltagem, :fuel_rail_pressure,
                :fuel_system_status, :stft, :ltft, :o2_voltage, :lambda_calculado,
                :engine_run_time, :distance_traveled
            )
        """, registros)
        conn.commit()
    logger.debug("Batch of %d records inserted.", len(registros))


def inserir_zero_cem(
    timestamp_inicio: str,
    timestamp_fim: str,
    delta_segundos: float,
    rpm_medio: Optional[float] = None,
    velocidade_max: Optional[float] = None,
    throttle_medio: Optional[float] = None,
) -> None:
    """Records the result of a 0-100 km/h acceleration test."""
    with contextlib.closing(get_conn()) as conn:
        conn.execute("""
            INSERT INTO zero_a_cem (
                timestamp_inicio, timestamp_fim, delta_segundos,
                rpm_medio, velocidade_max, throttle_medio
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (timestamp_inicio, timestamp_fim, delta_segundos,
              rpm_medio, velocidade_max, throttle_medio))
        conn.commit()
    logger.info("0-100 test recorded: %.3f s", delta_segundos)


def excluir_sessao(sessao_id: str) -> None:
    """Deletes all telemetry records of a specific session."""
    with contextlib.closing(get_conn()) as conn:
        conn.execute("DELETE FROM telemetria_logs WHERE sessao_id = ?", (sessao_id,))
        conn.commit()
    logger.info("Session '%s' deleted from database.", sessao_id)


def limpar_todo_banco() -> None:
    """Deletes all records and vacumms database file on disk (VACUUM)."""
    with contextlib.closing(get_conn()) as conn:
        conn.execute("DELETE FROM telemetria_logs")
        conn.execute("DELETE FROM zero_a_cem")
        conn.commit()
        conn.execute("VACUUM")
    logger.info("Database completely reset and vacuumed.")
