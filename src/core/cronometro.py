import time
import logging
from datetime import datetime
from enum import Enum, auto
from typing import Optional, List, Tuple

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config

_log = logging.getLogger("cronometro")


class EstadoCronometro(Enum):
    IDLE          = auto()
    AGUARDANDO    = auto()
    CRONOMETRANDO = auto()
    REGISTRADO    = auto()


class Cronometro0a100:
    """
    Finite state machine for automatic 0-100 km/h acceleration timing.
    Called every polling cycle by DataLogger.

    Transitions:
      IDLE → AGUARDANDO:    speed == 0 AND throttle > THROTTLE_ARME_MIN
      AGUARDANDO → CRONOMETRANDO: speed > 0 (launch detected)
      CRONOMETRANDO → REGISTRADO: speed >= 100 km/h
      REGISTRADO → IDLE:    after 3 seconds (auto-reset)
    """

    def __init__(self):
        self.estado: EstadoCronometro   = EstadoCronometro.IDLE
        self.t_inicio: Optional[float]  = None
        self.ts_inicio_str: Optional[str] = None
        self.rpms_buffer: List[float]   = []
        self.throttles_buffer: List[float] = []
        self.velocidade_max: float      = 0.0
        self._reset_timer: Optional[float] = None

    def atualizar(
        self,
        velocidade: float,
        throttle: float,
        rpm: float,
    ) -> Optional[Tuple[float, str]]:
        """
        Update state with current sensor values.

        Returns:
            (delta_seconds, ts_end_str) when a test completes, None otherwise.
        """
        if self.estado == EstadoCronometro.CRONOMETRANDO:
            self.rpms_buffer.append(rpm)
            self.throttles_buffer.append(throttle)
            self.velocidade_max = max(self.velocidade_max, velocidade)

        if self.estado == EstadoCronometro.IDLE:
            if velocidade <= config.VELOCIDADE_INICIO and throttle >= config.THROTTLE_ARME_MIN:
                self.estado = EstadoCronometro.AGUARDANDO
                _log.info("Timer armed (vel=%.1f, thr=%.1f%%)", velocidade, throttle)

        elif self.estado == EstadoCronometro.AGUARDANDO:
            if velocidade > 0:
                self.t_inicio = time.perf_counter()
                self.ts_inicio_str = datetime.now().isoformat()
                self.rpms_buffer.clear()
                self.throttles_buffer.clear()
                self.velocidade_max = 0.0
                self.estado = EstadoCronometro.CRONOMETRANDO
                _log.info("Timer started at %s", self.ts_inicio_str)
            elif throttle < config.THROTTLE_ARME_MIN:
                self.estado = EstadoCronometro.IDLE

        elif self.estado == EstadoCronometro.CRONOMETRANDO:
            if velocidade >= config.VELOCIDADE_FIM:
                t_fim = time.perf_counter()
                ts_fim_str = datetime.now().isoformat()
                delta = round(t_fim - self.t_inicio, 3)
                self.estado = EstadoCronometro.REGISTRADO
                self._reset_timer = time.time()
                _log.info("0-100 km/h in %.3f s", delta)
                return delta, ts_fim_str
            elif velocidade < 5.0 and len(self.rpms_buffer) > 5:
                self.estado = EstadoCronometro.IDLE
                _log.warning("Timer cancelled (speed dropped to %.1f km/h)", velocidade)

        elif self.estado == EstadoCronometro.REGISTRADO:
            if self._reset_timer and (time.time() - self._reset_timer) >= 3.0:
                self.estado = EstadoCronometro.IDLE

        return None

    def get_estado_str(self) -> str:
        return {
            EstadoCronometro.IDLE:          "IDLE",
            EstadoCronometro.AGUARDANDO:    "ARMED ⚡",
            EstadoCronometro.CRONOMETRANDO: "TIMING 🏁",
            EstadoCronometro.REGISTRADO:    "RECORDED ✅",
        }.get(self.estado, "IDLE")
