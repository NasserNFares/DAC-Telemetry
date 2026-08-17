"""src/persistence/writer.py — Operações de escrita no banco SQLite."""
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
    """Insere múltiplos registros de telemetria em uma única transação."""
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
    logger.debug("Lote de %d registros inserido.", len(registros))


def inserir_zero_cem(
    timestamp_inicio: str,
    timestamp_fim: str,
    delta_segundos: float,
    rpm_medio: Optional[float] = None,
    velocidade_max: Optional[float] = None,
    throttle_medio: Optional[float] = None,
) -> None:
    """Registra o resultado de um teste de aceleração 0-100 km/h."""
    with contextlib.closing(get_conn()) as conn:
        conn.execute("""
            INSERT INTO zero_a_cem (
                timestamp_inicio, timestamp_fim, delta_segundos,
                rpm_medio, velocidade_max, throttle_medio
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (timestamp_inicio, timestamp_fim, delta_segundos,
              rpm_medio, velocidade_max, throttle_medio))
        conn.commit()
    logger.info("Teste 0-100 registrado: %.3f s", delta_segundos)
