"""src/logger.py — Legacy DAQ core (superseded by src/core/). Kept for compatibility."""

import time
import logging
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum, auto

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s — %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
_log = logging.getLogger("logger")

# ================================================================
# SHARED MEMORY — Buffer de Memória Compartilhada
# ================================================================
# Dicionário global que armazena o estado mais recente de TODOS os
# sensores. É atualizado pela thread de background a cada ciclo de
# polling e lido pelo Streamlit na main thread sem bloqueio.
#
# O uso de LOCK garante atomicidade na atualização, prevenindo leituras
# parcialmente inconsistentes (race condition).
# ================================================================
LOCK: threading.Lock = threading.Lock()

ESTADO_ATUAL: Dict[str, Any] = {
    # --- Identificação do ciclo ---
    "timestamp":            None,
    "ciclo":                0,

    # --- Sensores Primários ---
    "rpm":                  0.0,
    "velocidade":           0.0,
    "maf":                  0.0,

    # --- Sensor Virtual ---
    "hp_estimado":          0.0,

    # --- Turbo e Acelerador ---
    "boost":                0.0,
    "throttle":             0.0,

    # --- Temperaturas ---
    "coolant_temp":         0.0,
    "oil_temp":             0.0,
    "iat":                  0.0,
    "catalyst_temp":        0.0,
    "ambient_temp":         0.0,

    # --- Ignição e Carga ---
    "timing_advance":       0.0,
    "engine_load":          0.0,

    # --- Elétrica e Combustível ---
    "voltagem":             0.0,
    "fuel_rail_pressure":   0.0,
    "fuel_system_status":   "N/A",

    # --- Trims de Combustível ---
    "stft":                 0.0,
    "ltft":                 0.0,

    # --- Sonda Lambda ---
    "o2_voltage":           0.0,
    "lambda_calculado":     1.0,

    # --- Tempo e Distância ---
    "engine_run_time":      0.0,
    "distance_traveled":    0.0,

    "status_conexao":       "Desconectado",
    "modo":                 "OBD Real",

    # --- Estado do Cronômetro 0-100 ---
    "estado_0_100":         "IDLE",
    "ultimo_delta_0_100":   None,   # Último tempo registrado (segundos)

    # --- Controle do Datalogger ---
    "datalogger_ativo":     False,
    "sessao_id":            None,
    "inicio_gravacao":      None,
}


# ================================================================
# MÁQUINA DE ESTADOS — Cronômetro 0-100 km/h
# ================================================================
class EstadoCronometro(Enum):
    """
    Estados possíveis do cronômetro de aceleração 0-100 km/h.

    Transições:
      IDLE → AGUARDANDO: velocidade == 0 AND throttle > THROTTLE_ARME_MIN
      AGUARDANDO → CRONOMETRANDO: velocidade começa a subir (> 0)
      CRONOMETRANDO → REGISTRADO: velocidade >= 100 km/h
      REGISTRADO → IDLE: após gravar no banco (reset automático em 2s)
    """
    IDLE          = auto()   # Sistema em espera
    AGUARDANDO    = auto()   # Parado com acelerador pressionado — cronômetro armado
    CRONOMETRANDO = auto()   # Veículo em aceleração — cronômetro rodando
    REGISTRADO    = auto()   # 100 km/h atingida — resultado gravado


class Cronometro0a100:
    """
    Cronômetro de precisão para medição de aceleração 0-100 km/h.

    Implementa uma máquina de estados finita para detectar automaticamente
    o início e o fim do teste de aceleração, registrando o resultado
    no banco de dados SQLite com precisão de microssegundos.

    Attributes:
        estado (EstadoCronometro): Estado atual da máquina de estados.
        t_inicio (float):          Timestamp do início da aceleração (epoch).
        ts_inicio_str (str):       Timestamp de início formatado (ISO 8601).
        rpms_buffer (list):        Buffer de RPMs durante o teste para cálculo de média.
        throttles_buffer (list):   Buffer de throttle durante o teste.
        velocidade_max (float):    Velocidade máxima registrada durante o teste.
    """

    def __init__(self):
        self.estado: EstadoCronometro = EstadoCronometro.IDLE
        self.t_inicio: Optional[float] = None
        self.ts_inicio_str: Optional[str] = None
        self.rpms_buffer: List[float] = []
        self.throttles_buffer: List[float] = []
        self.velocidade_max: float = 0.0
        self._reset_timer: Optional[float] = None

    def atualizar(
        self,
        velocidade: float,
        throttle: float,
        rpm: float,
    ) -> Optional[float]:
        """
        Atualiza o estado do cronômetro com os valores do ciclo atual.

        Este método deve ser chamado a cada ciclo de polling.

        Args:
            velocidade: Velocidade atual em km/h.
            throttle:   Posição do acelerador em percentual (0-100).
            rpm:        RPM atual do motor.

        Returns:
            Optional[float]: Delta em segundos se o teste foi concluído neste ciclo,
                             None caso contrário.
        """
        # Acumula dados durante a corrida
        if self.estado == EstadoCronometro.CRONOMETRANDO:
            self.rpms_buffer.append(rpm)
            self.throttles_buffer.append(throttle)
            self.velocidade_max = max(self.velocidade_max, velocidade)

        # --- Transições de Estado ---
        if self.estado == EstadoCronometro.IDLE:
            # Arma o cronômetro quando parado com acelerador pressionado
            if velocidade <= config.VELOCIDADE_INICIO and throttle >= config.THROTTLE_ARME_MIN:
                self.estado = EstadoCronometro.AGUARDANDO
                _log.info("Cronômetro 0-100 ARMADO (velocidade=%.1f, throttle=%.1f%%)", velocidade, throttle)

        elif self.estado == EstadoCronometro.AGUARDANDO:
            if velocidade > 0:
                # Veículo começou a mover — inicia cronometragem
                self.t_inicio = time.perf_counter()
                self.ts_inicio_str = datetime.now().isoformat()
                self.rpms_buffer.clear()
                self.throttles_buffer.clear()
                self.velocidade_max = 0.0
                self.estado = EstadoCronometro.CRONOMETRANDO
                _log.info("Cronômetro 0-100 INICIADO em %s", self.ts_inicio_str)
            elif throttle < config.THROTTLE_ARME_MIN:
                # Pedal solto antes de sair — cancela armamento
                self.estado = EstadoCronometro.IDLE

        elif self.estado == EstadoCronometro.CRONOMETRANDO:
            if velocidade >= config.VELOCIDADE_FIM:
                # 100 km/h atingida — finaliza e registra
                t_fim = time.perf_counter()
                ts_fim_str = datetime.now().isoformat()
                delta = round(t_fim - self.t_inicio, 3)

                self.estado = EstadoCronometro.REGISTRADO
                self._reset_timer = time.time()

                _log.info("✅ 0-100 km/h em %.3f segundos!", delta)
                return delta, ts_fim_str

            elif velocidade < 5.0 and len(self.rpms_buffer) > 5:
                # Veículo freou abruptamente — cancela teste
                self.estado = EstadoCronometro.IDLE
                _log.warning("Cronômetro 0-100 CANCELADO (velocidade caiu para %.1f km/h)", velocidade)

        elif self.estado == EstadoCronometro.REGISTRADO:
            # Aguarda 3 segundos antes de resetar para novo teste
            if self._reset_timer and (time.time() - self._reset_timer) >= 3.0:
                self.estado = EstadoCronometro.IDLE
                _log.info("Cronômetro 0-100 resetado para IDLE.")

        return None

    def get_estado_str(self) -> str:
        """Retorna o estado atual como string para exibição no dashboard."""
        mapa = {
            EstadoCronometro.IDLE:          "IDLE",
            EstadoCronometro.AGUARDANDO:    "ARMADO ⚡",
            EstadoCronometro.CRONOMETRANDO: "CRONOMETRANDO 🏁",
            EstadoCronometro.REGISTRADO:    "REGISTRADO ✅",
        }
        return mapa.get(self.estado, "IDLE")


# ================================================================
# DATA LOGGER — Thread de Background (Produtor)
# ================================================================
class DataLogger:
    """
    Núcleo do sistema DAQ. Thread daemon que gerencia o ciclo de vida
    completo da aquisição de dados.

    Responsabilidades:
      1. Conectar ao adaptador OBD-II (modo real) ou inicializar simulador
      2. Fazer polling dos PIDs em intervalos regulares
      3. Calcular sensores virtuais (HP via MAF)
      4. Gerenciar o cronômetro 0-100
      5. Atualizar o ESTADO_ATUAL (buffer de memória compartilhada)
      6. Realizar flush em lote para o SQLite a cada BATCH_SIZE ciclos

    Usage:
        logger = DataLogger()
        logger.start()  # Inicia a thread daemon em background
        # O Streamlit pode ler ESTADO_ATUAL a qualquer momento
    """

    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._cronometro: Cronometro0a100 = Cronometro0a100()
        self._batch_buffer: List[Dict[str, Any]] = []
        self._ciclos: int = 0
        self._obd_connection = None
        self._obd_lock = threading.Lock()
        self._porta_desejada: Optional[str] = None
        self._obd_reconectar: bool = False

    @staticmethod
    def get_portas_disponiveis() -> List[Dict[str, str]]:
        """Retorna uma lista de portas seriais disponíveis com nomes amigáveis."""
        portas_formatadas = [{"caminho": "Automático", "nome": "Busca Automática"}]
        
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                caminho = p.device
                nome = p.description if p.description and p.description != "n/a" else None
                
                if not nome:
                    # Limpeza para portas macOS (ex: /dev/cu.Vgate-iCar -> Vgate iCar)
                    if "cu." in caminho or "tty." in caminho:
                        partes = caminho.split(".")
                        if len(partes) > 1:
                            nome_limpo = partes[-1].replace("-", " ")
                            nome = f"{nome_limpo} (Bluetooth)"
                        else:
                            nome = caminho
                    else:
                        nome = caminho

                portas_formatadas.append({"caminho": caminho, "nome": nome})
        except Exception:
            try:
                import obd
                for p in obd.scan_serial():
                    portas_formatadas.append({"caminho": p, "nome": p})
            except Exception:
                pass
        
        # Adicionar ponte Bluetooth virtual (macOS/Linux) se não listada
        caminhos_existentes = [p["caminho"] for p in portas_formatadas]
        if "/tmp/ttyBLE" not in caminhos_existentes and os.path.exists("/tmp/ttyBLE"):
            portas_formatadas.append({"caminho": "/tmp/ttyBLE", "nome": "Adaptador Virtual (ble-serial)"})
            
        return portas_formatadas

    def reconectar(self, porta: str) -> None:
        """Sinaliza para a thread de background reconectar usando uma nova porta."""
        self._porta_desejada = None if porta == "Automático" else porta
        self._obd_reconectar = True
        with LOCK:
            ESTADO_ATUAL["status_conexao"] = "Conectando..."

    def start(self) -> None:
        """
        Inicializa e inicia a thread daemon de captura de dados.

        A thread opera como daemon para garantir que seja encerrada
        automaticamente quando o processo principal (Streamlit) terminar.
        """
        if self._running:
            _log.warning("DataLogger já está em execução.")
            return

        # Inicializar banco de dados
        from .database import init_db
        init_db()

        self._running = True
        self._thread = threading.Thread(
            target=self._loop_captura,
            name="DAQ-DataLogger",
            daemon=True  # Thread daemon: encerra automaticamente com o processo principal
        )
        self._thread.start()
        _log.info("DataLogger iniciado | Modo: OBD Real | Taxa: %.1f Hz | Batch: %d ciclos",
                  config.POLLING_RATE_HZ,
                  config.BATCH_SIZE)

    def stop(self) -> None:
        """Sinaliza a thread de captura para encerrar graciosamente."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=3.0)
        if self._obd_connection:
            self._obd_connection.close()
        _log.info("DataLogger encerrado.")

    def _inicializar_obd(self) -> None:
        """
        Estabelece conexão com o adaptador OBD-II via Bluetooth.

        Em caso de falha de conexão, o sistema recai em modo simulação
        automaticamente (graceful degradation).
        """
        if self._obd_connection:
            try:
                self._obd_connection.close()
            except:
                pass
            self._obd_connection = None

        try:
            import obd
            porta = self._porta_desejada if self._porta_desejada else (config.OBD_PORT if config.OBD_PORT else None)
            
            with LOCK:
                ESTADO_ATUAL["status_conexao"] = f"Conectando {porta or 'Auto'}..."
                
            self._obd_connection = obd.OBD(
                portstr=porta,
                baudrate=config.OBD_BAUDRATE,
                timeout=config.OBD_TIMEOUT,
                fast=False,
            )
            if self._obd_connection.is_connected():
                _log.info("✅ Conectado ao adaptador OBD-II em: %s", porta or "auto-detecção")
                with LOCK:
                    ESTADO_ATUAL["status_conexao"] = "Conectado"
            else:
                raise ConnectionError("Adaptador OBD não respondeu.")
        except Exception as e:
            _log.error("Falha ao conectar ao OBD-II: %s.", e)
            with LOCK:
                ESTADO_ATUAL["status_conexao"] = "Falha de Conexão"

    def _ler_obd_real(self, ciclo: int) -> Dict[str, Any]:
        """
        Realiza o polling dos PIDs OBD-II com estratégia de priorização.
        PIDs críticos (RPM, Throttle, Boost) são lidos a cada ciclo.
        PIDs lentos (Temperaturas, Trims) são lidos a cada N ciclos.
        """
        import obd

        def _query(cmd_name: str) -> Any:
            """Helper para query segura com tratamento de resposta nula."""
            try:
                cmd = getattr(obd.commands, cmd_name, None)
                if cmd is None:
                    return None
                with self._obd_lock:
                    resp = self._obd_connection.query(cmd)
                if resp.is_null():
                    return None
                return resp.value.magnitude if hasattr(resp.value, 'magnitude') else resp.value
            except Exception:
                return None

        def _get_val(cmd_name: str, key_name: str, default: float = 0.0, update_now: bool = True) -> float:
            """Obtém o valor do sensor ou mantém o último estado conhecido."""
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
                    with self._obd_lock:
                        resp = self._obd_connection.query(cmd)
                    if not resp.is_null() and resp.messages:
                        data = resp.messages[0].data
                        if len(data) >= 6:
                            A = data[2]
                            B = data[3]
                            return round((A * 256 + B) / 32768.0, 3)
            except Exception:
                pass
            return float(ESTADO_ATUAL.get("lambda_calculado", 1.0))

        # --- ESTRATÉGIA DE POLLING (Priorização) ---
        atualizar_medio = (ciclo % 5 == 0)
        atualizar_lento = (ciclo % 20 == 0)

        # Rápidos (Alta prioridade - a cada ciclo)
        rpm = _get_val("RPM", "rpm", update_now=True)
        velocidade = _get_val("SPEED", "velocidade", update_now=True)
        maf = _get_val("MAF", "maf", update_now=True)
        throttle = _get_val("THROTTLE_POS", "throttle", update_now=True)
        engine_load = _get_val("ENGINE_LOAD", "engine_load", update_now=True)
        lambda_calculado = _query_lambda(update_now=True)
        
        val_map = _query("INTAKE_PRESSURE")
        if val_map is not None:
            boost = round((float(val_map) / 100) - config.PRESSAO_ATM_BAR, 3)
        else:
            boost = float(ESTADO_ATUAL.get("boost", 0.0))

        # Médios (Média prioridade - a cada 5 ciclos)
        timing_advance = _get_val("TIMING_ADVANCE", "timing_advance", update_now=atualizar_medio)
        fuel_rail_pressure = _get_val("FUEL_RAIL_PRESSURE_DIRECT", "fuel_rail_pressure", update_now=atualizar_medio)
        stft = _get_val("SHORT_FUEL_TRIM_1", "stft", update_now=atualizar_medio)
        ltft = _get_val("LONG_FUEL_TRIM_1", "ltft", update_now=atualizar_medio)
        voltagem = _get_val("CONTROL_MODULE_VOLTAGE", "voltagem", update_now=atualizar_medio)
        o2_voltage = _get_val("O2_B1S2", "o2_voltage", update_now=atualizar_medio)

        # Lentos (Baixa prioridade - a cada 20 ciclos)
        coolant_temp = _get_val("COOLANT_TEMP", "coolant_temp", update_now=atualizar_lento)
        iat = _get_val("INTAKE_TEMP", "iat", update_now=atualizar_lento)
        ambient_temp = _get_val("AMBIANT_AIR_TEMP", "ambient_temp", update_now=atualizar_lento)
        catalyst_temp = _get_val("CATALYST_TEMP_B1S1", "catalyst_temp", update_now=atualizar_lento)
        engine_run_time = _get_val("RUN_TIME", "engine_run_time", update_now=atualizar_lento)
        distance_traveled = _get_val("DISTANCE_SINCE_DTC_CLEAR", "distance_traveled", update_now=atualizar_lento)

        if atualizar_lento:
            fuel_status_raw = _query("FUEL_STATUS")
            if fuel_status_raw is not None:
                fuel_system_status = str(fuel_status_raw)
            else:
                fuel_system_status = str(ESTADO_ATUAL.get("fuel_system_status", "N/A"))
        else:
            fuel_system_status = str(ESTADO_ATUAL.get("fuel_system_status", "N/A"))

        # Cálculos derivados
        hp_estimado = round(maf / config.HP_MAF_DIVISOR, 1) if maf else 0.0

        return {
            "rpm": rpm, "velocidade": velocidade, "maf": maf,
            "hp_estimado": hp_estimado, "boost": boost, "throttle": throttle,
            "coolant_temp": coolant_temp, "oil_temp": float(ESTADO_ATUAL.get("oil_temp", 0.0)),
            "iat": iat, "catalyst_temp": catalyst_temp,
            "ambient_temp": ambient_temp, "timing_advance": timing_advance,
            "engine_load": engine_load, "voltagem": voltagem,
            "fuel_rail_pressure": fuel_rail_pressure,
            "fuel_system_status": fuel_system_status,
            "stft": stft, "ltft": ltft,
            "o2_voltage": o2_voltage, "lambda_calculado": lambda_calculado,
            "engine_run_time": engine_run_time,
            "distance_traveled": distance_traveled,
        }

    def _loop_captura(self) -> None:
        """
        Loop principal da thread de background. Executa continuamente até
        `self._running` ser False.

        A cada iteração:
          1. Captura dados (simulador ou OBD real)
          2. Atualiza o ESTADO_ATUAL (memória compartilhada)
          3. Atualiza o cronômetro 0-100
          4. Acumula no buffer de batch
          5. Realiza flush para SQLite a cada BATCH_SIZE ciclos
          6. Dorme até o próximo ciclo (controle de taxa de polling)
        """
        from .database import inserir_lote, inserir_zero_cem

        # O sistema inicia em modo Desconectado.
        # A conexão OBD só será tentada quando o usuário clicar em "Conectar" na UI.
        
        while self._running:
            if getattr(self, '_obd_reconectar', False):
                self._obd_reconectar = False
                self._inicializar_obd()

            t_ciclo_inicio = time.perf_counter()

            # Se não há conexão ativa, apenas aguarda sem tentar ler OBD
            if not self._obd_connection or not self._obd_connection.is_connected():
                time.sleep(config.POLLING_INTERVAL_S)
                continue

            try:
                # --- 1. Capturar Dados ---
                dados = self._ler_obd_real(self._ciclos)

                self._ciclos += 1
                ts_atual = datetime.now().isoformat()

                # --- 2. Atualizar Shared Memory (thread-safe) ---
                with LOCK:
                    ESTADO_ATUAL.update(dados)
                    ESTADO_ATUAL["timestamp"] = ts_atual
                    ESTADO_ATUAL["ciclo"] = self._ciclos
                    ESTADO_ATUAL["status_conexao"] = "Conectado"

                # --- 3. Atualizar Cronômetro 0-100 ---
                resultado_0_100 = self._cronometro.atualizar(
                    velocidade=dados["velocidade"],
                    throttle=dados["throttle"],
                    rpm=dados["rpm"],
                )

                with LOCK:
                    ESTADO_ATUAL["estado_0_100"] = self._cronometro.get_estado_str()

                # Se o teste de 0-100 foi concluído neste ciclo, persistir
                if resultado_0_100 is not None:
                    delta, ts_fim = resultado_0_100
                    rpm_medio = (
                        sum(self._cronometro.rpms_buffer) / len(self._cronometro.rpms_buffer)
                        if self._cronometro.rpms_buffer else None
                    )
                    throttle_medio = (
                        sum(self._cronometro.throttles_buffer) / len(self._cronometro.throttles_buffer)
                        if self._cronometro.throttles_buffer else None
                    )
                    inserir_zero_cem(
                        timestamp_inicio=self._cronometro.ts_inicio_str,
                        timestamp_fim=ts_fim,
                        delta_segundos=delta,
                        rpm_medio=rpm_medio,
                        velocidade_max=self._cronometro.velocidade_max,
                        throttle_medio=throttle_medio,
                    )
                    with LOCK:
                        ESTADO_ATUAL["ultimo_delta_0_100"] = delta

                # --- 4. Acumular no Batch Buffer (Somente se ativo) ---
                datalogger_ativo = ESTADO_ATUAL.get("datalogger_ativo", False)
                if datalogger_ativo:
                    sessao_id = ESTADO_ATUAL.get("sessao_id", "Sem Sessão")
                    registro = {**dados, "timestamp": ts_atual, "sessao_id": sessao_id}
                    self._batch_buffer.append(registro)

                    # --- 5. Flush em Lote para SQLite ---
                    if len(self._batch_buffer) >= config.BATCH_SIZE:
                        inserir_lote(self._batch_buffer)
                        self._batch_buffer.clear()
                else:
                    # Se desligou, faz flush do que sobrou
                    if self._batch_buffer:
                        inserir_lote(self._batch_buffer)
                        self._batch_buffer.clear()

            except Exception as e:
                _log.error("Erro no ciclo de captura #%d: %s", self._ciclos, e, exc_info=True)

            # --- 6. Controle de Taxa de Polling ---
            # Desconta o tempo gasto no ciclo para manter a frequência precisa
            t_elapsed = time.perf_counter() - t_ciclo_inicio
            sleep_time = max(0, config.POLLING_INTERVAL_S - t_elapsed)
            time.sleep(sleep_time)

        # Flush final ao encerrar
        if self._batch_buffer:
            try:
                from .database import inserir_lote
                inserir_lote(self._batch_buffer)
                _log.info("Flush final: %d registros gravados.", len(self._batch_buffer))
            except Exception as e:
                _log.error("Falha no flush final: %s", e)

    def scan_dtc(self) -> List[tuple]:
        """
        Escaneia códigos de falha (DTC) na ECU de forma thread-safe.
        Retorna uma lista de tuplas [(codigo, descricao), ...]
        """
        if not self._obd_connection or not self._obd_connection.is_connected():
            return []
            
        import obd
        with self._obd_lock:
            try:
                resp = self._obd_connection.query(obd.commands.GET_DTC)
                if not resp.is_null() and resp.value:
                    return resp.value
            except Exception as e:
                _log.error("Erro ao escanear DTCs: %s", e)
        return []

    def clear_dtc(self) -> bool:
        """
        Envia o comando para apagar códigos de falha (CLEAR_DTC).
        Retorna True se o comando foi enviado com sucesso.
        """
        if not self._obd_connection or not self._obd_connection.is_connected():
            return False
            
        import obd
        with self._obd_lock:
            try:
                self._obd_connection.query(obd.commands.CLEAR_DTC)
                return True
            except Exception as e:
                _log.error("Erro ao apagar DTCs: %s", e)
                return False
