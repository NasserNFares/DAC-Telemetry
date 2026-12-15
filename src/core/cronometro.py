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
    Finite state machine for automatic and manual 0-100 km/h acceleration timing.
    Called every polling cycle by DataLogger.

    Transitions:
      IDLE → AGUARDANDO:          Manual trigger OR (speed == 0 AND throttle > THROTTLE_ARME_MIN)
      AGUARDANDO → CRONOMETRANDO: speed > 0 (launch detected)
      CRONOMETRANDO → REGISTRADO: speed >= 100 km/h
      REGISTRADO → IDLE:          after 4 seconds (auto-reset)
    """

    def __init__(self):
        self.estado: EstadoCronometro   = EstadoCronometro.IDLE
        self.t_inicio: Optional[float]  = None
        self.ts_inicio_str: Optional[str] = None
        self.rpms_buffer: List[float]   = []
        self.throttles_buffer: List[float] = []
        self.velocidade_max: float      = 0.0
        self._reset_timer: Optional[float] = None
        self._armado_manualmente: bool  = False

    def armar_manual(self) -> None:
        """Explicitly arms the timer via UI trigger."""
        self.estado = EstadoCronometro.AGUARDANDO
        self._armado_manualmente = True
        self.rpms_buffer.clear()
        self.throttles_buffer.clear()
        self.velocidade_max = 0.0
        _log.info("0-100 Timer manually armed via UI.")

    def resetar(self) -> None:
        """Resets the timer back to IDLE."""
        self.estado = EstadoCronometro.IDLE
        self.t_inicio = None
        self.ts_inicio_str = None
        self._armado_manualmente = False
        self.rpms_buffer.clear()
        self.throttles_buffer.clear()
        self.velocidade_max = 0.0
        _log.info("0-100 Timer reset to IDLE.")

    def forcar_inicio(self) -> None:
        """Forces immediate timer start."""
        self.t_inicio = time.perf_counter()
        self.ts_inicio_str = datetime.now().isoformat()
        self.estado = EstadoCronometro.CRONOMETRANDO
        self._armado_manualmente = False
        self.rpms_buffer.clear()
        self.throttles_buffer.clear()
        self.velocidade_max = 0.0
        _log.info("0-100 Timer started manually.")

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
            # Automatic arm on stationary launch readiness
            if velocidade <= config.VELOCIDADE_INICIO and throttle >= config.THROTTLE_ARME_MIN:
                self.estado = EstadoCronometro.AGUARDANDO
                self._armado_manualmente = False
                _log.info("Timer armed automatically (vel=%.1f, thr=%.1f%%)", velocidade, throttle)

        elif self.estado == EstadoCronometro.AGUARDANDO:
            # Launch detection
            if velocidade > 0.5:
                self.t_inicio = time.perf_counter()
                self.ts_inicio_str = datetime.now().isoformat()
                self.rpms_buffer.clear()
                self.throttles_buffer.clear()
                self.velocidade_max = velocidade
                self.estado = EstadoCronometro.CRONOMETRANDO
                self._armado_manualmente = False
                _log.info("Timer started at %s (vel=%.1f)", self.ts_inicio_str, velocidade)
            elif not self._armado_manualmente and throttle < config.THROTTLE_ARME_MIN:
                # If auto-armed and driver lifted throttle before launching
                self.estado = EstadoCronometro.IDLE

        elif self.estado == EstadoCronometro.CRONOMETRANDO:
            if velocidade >= config.VELOCIDADE_FIM:
                t_fim = time.perf_counter()
                ts_fim_str = datetime.now().isoformat()
                delta = round(t_fim - self.t_inicio, 3)
                self.estado = EstadoCronometro.REGISTRADO
                self._reset_timer = time.time()
                _log.info("0-100 km/h completed in %.3f s", delta)
                return delta, ts_fim_str
            elif velocidade < 2.0 and len(self.rpms_buffer) > 10:
                self.estado = EstadoCronometro.IDLE
                _log.warning("Timer cancelled (speed dropped to %.1f km/h)", velocidade)

        elif self.estado == EstadoCronometro.REGISTRADO:
            if self._reset_timer and (time.time() - self._reset_timer) >= 4.0:
                self.estado = EstadoCronometro.IDLE

        return None

    def get_tempo_decorrido(self) -> float:
        """Returns current elapsed seconds if timing."""
        if self.estado == EstadoCronometro.CRONOMETRANDO and self.t_inicio is not None:
            return round(time.perf_counter() - self.t_inicio, 2)
        return 0.0

    def get_estado_str(self) -> str:
        return {
            EstadoCronometro.IDLE:          "IDLE",
            EstadoCronometro.AGUARDANDO:    "ARMED ⚡",
            EstadoCronometro.CRONOMETRANDO: "TIMING 🏁",
            EstadoCronometro.REGISTRADO:    "RECORDED ✅",
        }.get(self.estado, "IDLE")
