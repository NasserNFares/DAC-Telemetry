import logging
import threading
from typing import Any, Dict, Optional

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
from src.core.state import ESTADO_ATUAL

_log = logging.getLogger("obd_reader")

logging.getLogger("obd").setLevel(logging.ERROR)
logging.getLogger("obd.elm327").setLevel(logging.ERROR)
logging.getLogger("obd.obd").setLevel(logging.ERROR)


def ler_obd_real(conn, obd_lock: threading.Lock, ciclo: int) -> Dict[str, Any]:
    """
    Poll OBD-II PIDs with a tiered priority strategy.

    Fast PIDs (RPM, speed, MAF, throttle) are read every cycle.
    Medium PIDs (trims, timing, voltage) every 5 cycles.
    Slow PIDs (temperatures, run time) every 20 cycles.
    """
    import obd

    def _query(cmd_name: str) -> Optional[Any]:
        try:
            cmd = getattr(obd.commands, cmd_name, None)
            if cmd is None:
                return None
            if not conn.supports(cmd):
                return None
            with obd_lock:
                resp = conn.query(cmd)
            if resp.is_null():
                return None
            return resp.value.magnitude if hasattr(resp.value, "magnitude") else resp.value
        except Exception:
            return None

    def _get_val(cmd_name: str, key_name: str, default: float = 0.0, update_now: bool = True) -> float:
        if update_now:
            val = _query(cmd_name)
            if val is not None:
                return float(val)
        return float(ESTADO_ATUAL.get(key_name, default))

    def _query_lambda(update_now: bool) -> float:
        if not update_now:
            return float(ESTADO_ATUAL.get("lambda_calculado", 1.0))
        try:
            cmd = getattr(obd.commands, "O2_S1_WR_CURRENT", None)
            if cmd is not None:
                with obd_lock:
                    resp = conn.query(cmd)
                if not resp.is_null() and resp.messages:
                    data = resp.messages[0].data
                    if len(data) >= 6:
                        return round((data[2] * 256 + data[3]) / 32768.0, 3)
        except Exception:
            pass
        return float(ESTADO_ATUAL.get("lambda_calculado", 1.0))

    atualizar_medio = (ciclo % 5 == 0)
    atualizar_lento = (ciclo % 20 == 0)

    rpm         = _get_val("RPM",          "rpm",         update_now=True)
    velocidade  = _get_val("SPEED",        "velocidade",  update_now=True)
    maf         = _get_val("MAF",          "maf",         update_now=True)
    throttle    = _get_val("THROTTLE_POS", "throttle",    update_now=True)
    engine_load = _get_val("ENGINE_LOAD",  "engine_load", update_now=True)
    lambda_calc = _query_lambda(update_now=True)

    val_map = _query("INTAKE_PRESSURE")
    boost = round((float(val_map) / 100) - config.PRESSAO_ATM_BAR, 3) if val_map else \
            float(ESTADO_ATUAL.get("boost", 0.0))

    timing_advance = _get_val("TIMING_ADVANCE",        "timing_advance", update_now=atualizar_medio)
    stft           = _get_val("SHORT_FUEL_TRIM_1",     "stft",           update_now=atualizar_medio)
    ltft           = _get_val("LONG_FUEL_TRIM_1",      "ltft",           update_now=atualizar_medio)
    voltagem       = _get_val("CONTROL_MODULE_VOLTAGE", "voltagem",       update_now=atualizar_medio)
    o2_voltage     = _get_val("O2_B1S2",               "o2_voltage",     update_now=atualizar_medio)

    if atualizar_medio:
        _frp_direct = _query("FUEL_RAIL_PRESSURE_DIRECT")
        if _frp_direct is not None and float(_frp_direct) > 1.0:
            fuel_rail_pressure = round(float(_frp_direct), 1)
        else:
            _frp_vac = _query("FUEL_RAIL_PRESSURE_VAC")
            if _frp_vac is not None and float(_frp_vac) > 1.0:
                fuel_rail_pressure = round(float(_frp_vac), 1)
            else:
                fuel_rail_pressure = float(ESTADO_ATUAL.get("fuel_rail_pressure", 0.0))
    else:
        fuel_rail_pressure = float(ESTADO_ATUAL.get("fuel_rail_pressure", 0.0))

    coolant_temp      = _get_val("COOLANT_TEMP",             "coolant_temp",     update_now=atualizar_lento)
    oil_temp          = _get_val("OIL_TEMP",                 "oil_temp",         update_now=atualizar_lento)
    iat               = _get_val("INTAKE_TEMP",              "iat",              update_now=atualizar_lento)
    ambient_temp      = _get_val("AMBIANT_AIR_TEMP",         "ambient_temp",     update_now=atualizar_lento)
    catalyst_temp     = _get_val("CATALYST_TEMP_B1S1",       "catalyst_temp",    update_now=atualizar_lento)
    engine_run_time   = _get_val("RUN_TIME",                 "engine_run_time",  update_now=atualizar_lento)
    distance_traveled = _get_val("DISTANCE_SINCE_DTC_CLEAR", "distance_traveled", update_now=atualizar_lento)

    if atualizar_lento:
        raw = _query("FUEL_STATUS")
        fuel_system_status = str(raw) if raw else str(ESTADO_ATUAL.get("fuel_system_status", "N/A"))
    else:
        fuel_system_status = str(ESTADO_ATUAL.get("fuel_system_status", "N/A"))

    hp_estimado = round(maf / config.HP_MAF_DIVISOR, 1) if maf else 0.0

    return {
        "rpm": rpm, "velocidade": velocidade, "maf": maf,
        "hp_estimado": hp_estimado, "boost": boost, "throttle": throttle,
        "coolant_temp": coolant_temp,
        "oil_temp": oil_temp,
        "iat": iat, "catalyst_temp": catalyst_temp, "ambient_temp": ambient_temp,
        "timing_advance": timing_advance, "engine_load": engine_load,
        "voltagem": voltagem, "fuel_rail_pressure": fuel_rail_pressure,
        "fuel_system_status": fuel_system_status,
        "stft": stft, "ltft": ltft,
        "o2_voltage": o2_voltage, "lambda_calculado": lambda_calc,
        "engine_run_time": engine_run_time, "distance_traveled": distance_traveled,
    }
