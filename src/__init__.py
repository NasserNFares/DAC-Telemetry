"""
src/ — DAQ Telemetry root package

Subpackages:
  src/core/        — DAQ thread, OBD manager, shared state
  src/persistence/ — SQLite database layer (schema, reader, writer)
  src/views_ng/    — NiceGUI desktop UI components
"""
from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger

__all__ = ["ESTADO_ATUAL", "LOCK", "DataLogger"]
