"""
src/ — Pacote raiz do sistema DAQ Telemetria

Subpacotes:
  src/core/        — DAQ thread, OBD manager, estado compartilhado
  src/persistence/ — banco de dados SQLite (schema, reader, writer)
  src/views_ng/    — componentes UI NiceGUI (desktop)
"""
from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger

__all__ = ["ESTADO_ATUAL", "LOCK", "DataLogger"]
