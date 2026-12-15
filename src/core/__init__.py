"""src/core — Business logic of DAQ system (UI-independent)."""
from .state import ESTADO_ATUAL, LOCK
from .datalogger import DataLogger

__all__ = ["ESTADO_ATUAL", "LOCK", "DataLogger"]
