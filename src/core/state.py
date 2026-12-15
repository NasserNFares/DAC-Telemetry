import threading
from typing import Dict, Any

LOCK: threading.Lock = threading.Lock()

ESTADO_ATUAL: Dict[str, Any] = {
    "timestamp":            None,
    "ciclo":                0,

    "rpm":                  0.0,
    "velocidade":           0.0,
    "maf":                  0.0,

    "hp_estimado":          0.0,

    "boost":                0.0,
    "throttle":             0.0,

    "coolant_temp":         0.0,
    "oil_temp":             0.0,
    "iat":                  0.0,
    "catalyst_temp":        0.0,
    "ambient_temp":         0.0,

    "timing_advance":       0.0,
    "engine_load":          0.0,

    "voltagem":             0.0,
    "fuel_rail_pressure":   0.0,
    "fuel_system_status":   "N/A",

    "stft":                 0.0,
    "ltft":                 0.0,

    "o2_voltage":           0.0,
    "lambda_calculado":     1.0,

    "engine_run_time":      0.0,
    "distance_traveled":    0.0,

    "status_conexao":       "Disconnected",
    "protocolo_obd":        "—",
    "erro_conexao":         "",

    "modo":                 "Real OBD",

    "estado_0_100":         "IDLE",
    "ultimo_delta_0_100":   None,

    "datalogger_ativo":     False,
    "sessao_id":            None,
    "inicio_gravacao":      None,
    "sessao_pontos":        0,
}
