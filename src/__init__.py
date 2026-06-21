"""
================================================================
src/__init__.py — Pacote raiz do sistema DAQ Telemetria
================================================================
Expõe os símbolos essenciais para importação no app.py.
A lógica está organizada em subpacotes:
  src/core/        — DAQ, OBD, estado compartilhado
  src/persistence/ — banco de dados SQLite
  src/views/       — componentes UI Streamlit
================================================================
"""
from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger

__all__ = ["ESTADO_ATUAL", "LOCK", "DataLogger"]
