"""src/persistence — Camada de persistência SQLite."""
from .schema import init_db
from .writer import inserir_lote, inserir_zero_cem
from .reader import buscar_logs, buscar_sessoes_logs, buscar_logs_sessao, buscar_historico_zero_cem

__all__ = [
    "init_db",
    "inserir_lote", "inserir_zero_cem",
    "buscar_logs", "buscar_sessoes_logs", "buscar_logs_sessao", "buscar_historico_zero_cem",
]
