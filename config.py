import os

# Wi-Fi adapter (Vgate iCar Pro hotspot — fixed by firmware)
OBD_WIFI_HOST: str = "192.168.0.10"
OBD_WIFI_PORT: int  = 35000

OBD_PORT: str = "/tmp/ttyBLE"
OBD_BAUDRATE: int = 38400
OBD_TIMEOUT_CONNECT: float = 3.0
OBD_TIMEOUT_QUERY: float = 0.15

POLLING_RATE_HZ: float = 10.0
POLLING_INTERVAL_S: float = 1.0 / POLLING_RATE_HZ

# Flush batch to SQLite every ~5 seconds at 10 Hz
BATCH_SIZE: int = 50

BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH: str = os.path.join(BASE_DIR, "telemetria.db")

# Virtual HP sensor: HP = MAF (g/s) / HP_MAF_DIVISOR
# Empirical ratio for turbocharged direct injection engines (EA888 Gen.3)
HP_MAF_DIVISOR: float = 0.8

SHIFT_LIGHT_VERDE_MAX: int = 4500
SHIFT_LIGHT_AMARELO_MAX: int = 6000

THROTTLE_ARME_MIN: float = 10.0
VELOCIDADE_INICIO: float = 0.0
VELOCIDADE_FIM: float = 100.0

OIL_TEMP_OK_PISTA: float = 80.0

# Lambda approximation for Bosch LSU 4.9 (0–5V → Lambda 0.65–1.60)
LAMBDA_V_MAX: float = 5.0
LAMBDA_MIN: float = 0.65
LAMBDA_MAX: float = 1.60

OBD_PIDS: dict = {
    "rpm":                  "RPM",
    "velocidade":           "SPEED",
    "maf":                  "MAF",
    "throttle":             "THROTTLE_POS",
    "coolant_temp":         "COOLANT_TEMP",
    "intake_temp":          "INTAKE_TEMP",
    "timing_advance":       "TIMING_ADVANCE",
    "engine_load":          "ENGINE_LOAD",
    "fuel_rail_pressure":   "FUEL_RAIL_PRESSURE_DIRECT",
    "fuel_system_status":   "FUEL_STATUS",
    "stft_b1":              "SHORT_FUEL_TRIM_1",
    "ltft_b1":              "LONG_FUEL_TRIM_1",
    "voltagem":             "CONTROL_MODULE_VOLTAGE",
    "o2_b1s1":              "O2_B1S1",
    "engine_run_time":      "RUN_TIME",
    "distance_traveled":    "DISTANCE_SINCE_DTC_CLEAR",
    "ambient_temp":         "AMBIANT_AIR_TEMP",
    "oil_temp":             None,
    "catalyst_temp":        "CATALYST_TEMP_B1S1",
    "map_pressure":         "INTAKE_PRESSURE",
}

# Atmospheric pressure reference for boost calculation (bar)
PRESSAO_ATM_BAR: float = 1.013
