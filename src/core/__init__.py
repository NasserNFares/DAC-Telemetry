"""src/core — Lógica de negócio do sistema DAQ (sem UI)."""
from .state import ESTADO_ATUAL, LOCK
from .datalogger import DataLogger

__all__ = ["ESTADO_ATUAL", "LOCK", "DataLogger"]
