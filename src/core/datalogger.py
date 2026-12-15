import logging
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
from src.core.state import ESTADO_ATUAL, LOCK
from src.core.cronometro import Cronometro0a100
from src.core.obd_manager import OBDManager
from src.core.obd_reader import ler_obd_real

_log = logging.getLogger("datalogger")


class DataLogger:
    """Background DAQ thread. Polls OBD-II, updates shared state, and persists data in batches."""

    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._obd_manager: OBDManager = OBDManager()
        self._cronometro: Cronometro0a100 = Cronometro0a100()
        self._batch_buffer: List[Dict[str, Any]] = []
        self._ciclos: int = 0

    def start(self) -> None:
        if self._running:
            _log.warning("DataLogger is already running.")
            return
        from src.persistence.schema import init_db
        init_db()
        self._running = True
        self._thread = threading.Thread(
            target=self._loop_captura,
            name="DAQ-DataLogger",
            daemon=True,
        )
        self._thread.start()
        _log.info("DataLogger started | %.1f Hz | Batch: %d cycles",
                  config.POLLING_RATE_HZ, config.BATCH_SIZE)

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=3.0)
        self._obd_manager.close()
        _log.info("DataLogger stopped.")

    def reconectar(self, porta: str) -> None:
        porta_real = None if porta in ("Automatic", "Automático") else porta
        self._obd_manager.solicitar_reconexao(porta_real)

    def get_portas_disponiveis(self) -> List[Dict[str, str]]:
        return OBDManager.get_portas_disponiveis()

    def scan_portas_background(self, on_complete) -> None:
        OBDManager.scan_portas_background(on_complete)

    def get_ultima_porta(self) -> Optional[str]:
        return OBDManager.carregar_ultima_porta()

    def scan_dtc(self) -> List[tuple]:
        return self._obd_manager.scan_dtc()

    def clear_dtc(self) -> bool:
        return self._obd_manager.clear_dtc()

    def armar_0_100(self) -> None:
        """Manually arms the 0-100 acceleration timer."""
        self._cronometro.armar_manual()
        with LOCK:
            ESTADO_ATUAL["estado_0_100"] = self._cronometro.get_estado_str()
        _log.info("0-100 armed by user.")

    def resetar_0_100(self) -> None:
        """Cancels or resets the 0-100 timer."""
        self._cronometro.resetar()
        with LOCK:
            ESTADO_ATUAL["estado_0_100"] = "IDLE"
        _log.info("0-100 reset by user.")

    def simular_0_100(self, delta: float = 5.24) -> None:
        """Simulates a completed 0-100 test and records it into the SQLite database."""
        from src.persistence.writer import inserir_zero_cem
        from datetime import timedelta
        now = datetime.now()
        t_inicio = (now - timedelta(seconds=delta)).isoformat()
        t_fim = now.isoformat()
        inserir_zero_cem(
            timestamp_inicio=t_inicio,
            timestamp_fim=t_fim,
            delta_segundos=delta,
            rpm_medio=5600.0,
            velocidade_max=102.8,
            throttle_medio=98.5,
        )
        with LOCK:
            ESTADO_ATUAL["ultimo_delta_0_100"] = delta
            ESTADO_ATUAL["estado_0_100"] = "RECORDED ✅"
        _log.info("0-100 simulation completed: %.3fs recorded to database.", delta)

    def _loop_captura(self) -> None:
        from src.persistence.writer import inserir_lote, inserir_zero_cem

        while self._running:
            self._obd_manager.processar_reconexao_pendente()

            if not self._obd_manager.is_connected():
                time.sleep(config.POLLING_INTERVAL_S)
                continue

            t_ciclo_inicio = time.perf_counter()

            try:
                dados = ler_obd_real(
                    conn=self._obd_manager.connection,
                    obd_lock=self._obd_manager.query_lock,
                    ciclo=self._ciclos,
                )
                self._ciclos += 1
                ts_atual = datetime.now().isoformat()

                with LOCK:
                    ESTADO_ATUAL.update(dados)
                    ESTADO_ATUAL["timestamp"]      = ts_atual
                    ESTADO_ATUAL["ciclo"]          = self._ciclos
                    ESTADO_ATUAL["status_conexao"] = "Connected"

                resultado_0_100 = self._cronometro.atualizar(
                    velocidade=dados["velocidade"],
                    throttle=dados["throttle"],
                    rpm=dados["rpm"],
                )
                with LOCK:
                    ESTADO_ATUAL["estado_0_100"] = self._cronometro.get_estado_str()

                if resultado_0_100 is not None:
                    delta, ts_fim = resultado_0_100
                    crono = self._cronometro
                    rpm_medio      = sum(crono.rpms_buffer) / len(crono.rpms_buffer) if crono.rpms_buffer else None
                    throttle_medio = sum(crono.throttles_buffer) / len(crono.throttles_buffer) if crono.throttles_buffer else None
                    inserir_zero_cem(
                        timestamp_inicio=crono.ts_inicio_str,
                        timestamp_fim=ts_fim,
                        delta_segundos=delta,
                        rpm_medio=rpm_medio,
                        velocidade_max=crono.velocidade_max,
                        throttle_medio=throttle_medio,
                    )
                    with LOCK:
                        ESTADO_ATUAL["ultimo_delta_0_100"] = delta

                with LOCK:
                    datalogger_ativo = ESTADO_ATUAL.get("datalogger_ativo", False)
                    sessao_id = ESTADO_ATUAL.get("sessao_id", "No Session")

                if datalogger_ativo:
                    self._batch_buffer.append({**dados, "timestamp": ts_atual, "sessao_id": sessao_id})
                    with LOCK:
                        ESTADO_ATUAL["sessao_pontos"] = ESTADO_ATUAL.get("sessao_pontos", 0) + 1

                    if len(self._batch_buffer) >= config.BATCH_SIZE:
                        inserir_lote(self._batch_buffer)
                        self._batch_buffer.clear()
                else:
                    if self._batch_buffer:
                        inserir_lote(self._batch_buffer)
                        self._batch_buffer.clear()

            except Exception as e:
                _log.error("Error in cycle #%d: %s", self._ciclos, e, exc_info=True)

            elapsed = time.perf_counter() - t_ciclo_inicio
            time.sleep(max(0.0, config.POLLING_INTERVAL_S - elapsed))

        if self._batch_buffer:
            try:
                from src.persistence.writer import inserir_lote
                inserir_lote(self._batch_buffer)
                _log.info("Final flush: %d records.", len(self._batch_buffer))
            except Exception as e:
                _log.error("Failed final flush: %s", e)
