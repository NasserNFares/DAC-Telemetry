"""src/database.py — SQLite persistence layer."""

import sqlite3
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

import pandas as pd

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s — %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("database")


def _get_connection() -> sqlite3.Connection:
    """
    Cria e retorna uma conexão SQLite configurada para multi-threading.

    Returns:
        sqlite3.Connection: Conexão com Row Factory para acesso por nome de coluna.
    """
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Habilita WAL (Write-Ahead Logging) para melhor performance em escrita concorrente
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db() -> None:
    """
    Inicializa o banco de dados SQLite criando as tabelas necessárias.

    Tabelas criadas:
        - telemetria_logs: Registros contínuos de todos os sensores OBD-II.
        - zero_a_cem: Histórico de medições do teste de 0-100 km/h.

    Esta função é idempotente — segura para chamar múltiplas vezes
    (utiliza CREATE TABLE IF NOT EXISTS).
    """
    conn = _get_connection()
    cursor = conn.cursor()

    # ----------------------------------------------------------
    # Tabela Principal: Logs de Telemetria Contínua
    # ----------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetria_logs (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            sessao_id           TEXT    NOT NULL,           -- Identificador da sessão de gravação
            timestamp           TEXT    NOT NULL,           -- ISO 8601 com microssegundos
            rpm                 REAL,                       -- Rotações por minuto (RPM)
            velocidade          REAL,                       -- Velocidade (km/h)
            maf                 REAL,                       -- Fluxo de massa de ar (g/s)
            hp_estimado         REAL,                       -- Potência estimada via MAF (cv)
            boost               REAL,                       -- Pressão de turbo (bar relativo)
            throttle            REAL,                       -- Posição do acelerador (%)
            coolant_temp        REAL,                       -- Temperatura do líquido de arrefecimento (°C)
            oil_temp            REAL,                       -- Temperatura do óleo (°C)
            iat                 REAL,                       -- Temperatura do ar de admissão (°C)
            catalyst_temp       REAL,                       -- Temperatura do catalisador (°C)
            ambient_temp        REAL,                       -- Temperatura ambiente (°C)
            timing_advance      REAL,                       -- Avanço de ignição (graus)
            engine_load         REAL,                       -- Carga do motor (%)
            voltagem            REAL,                       -- Tensão do módulo/bateria (V)
            fuel_rail_pressure  REAL,                       -- Pressão da linha de combustível (kPa)
            fuel_system_status  TEXT,                       -- Status do sistema de combustível (Closed/Open Loop)
            stft                REAL,                       -- Ajuste fino de combustível, Banco 1 (%)
            ltft                REAL,                       -- Ajuste longo de combustível, Banco 1 (%)
            o2_voltage          REAL,                       -- Tensão do sensor O2 Wideband (V)
            lambda_calculado    REAL,                       -- Lambda calculado a partir do O2 (adimensional)
            engine_run_time     REAL,                       -- Tempo de funcionamento do motor (s)
            distance_traveled   REAL                        -- Distância percorrida desde limpeza de DTC (km)
        )
    """)

    # ----------------------------------------------------------
    # Tabela de Histórico: Testes de 0-100 km/h
    # ----------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS zero_a_cem (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_inicio    TEXT    NOT NULL,           -- Momento em que o cronômetro foi armado
            timestamp_fim       TEXT    NOT NULL,           -- Momento em que 100 km/h foi atingida
            delta_segundos      REAL    NOT NULL,           -- Tempo total da corrida (segundos)
            rpm_medio           REAL,                       -- RPM médio durante o teste
            velocidade_max      REAL,                       -- Velocidade máxima registrada
            throttle_medio      REAL                        -- Posição média do acelerador durante o teste
        )
    """)

    try:
        cursor.execute("ALTER TABLE telemetria_logs ADD COLUMN sessao_id TEXT DEFAULT 'Sessao Antiga'")
    except sqlite3.OperationalError:
        pass # Coluna já existe

    conn.commit()
    conn.close()
    logger.info("Banco de dados inicializado com sucesso em: %s", config.DATABASE_PATH)


def inserir_lote(registros: List[Dict[str, Any]]) -> None:
    """
    Insere múltiplos registros de telemetria em uma única transação (batch write).

    A inserção em lote minimiza o overhead de I/O do SQLite, sendo ideal
    para sistemas de alta frequência de aquisição (≥ 10 Hz).

    Args:
        registros: Lista de dicionários onde cada dict representa uma linha
                   com as mesmas chaves que as colunas de telemetria_logs.
    """
    if not registros:
        return

    conn = _get_connection()
    cursor = conn.cursor()

    cursor.executemany("""
        INSERT INTO telemetria_logs (
            sessao_id, timestamp, rpm, velocidade, maf, hp_estimado, boost, throttle,
            coolant_temp, oil_temp, iat, catalyst_temp, ambient_temp,
            timing_advance, engine_load, voltagem, fuel_rail_pressure,
            fuel_system_status, stft, ltft, o2_voltage, lambda_calculado,
            engine_run_time, distance_traveled
        ) VALUES (
            :sessao_id, :timestamp, :rpm, :velocidade, :maf, :hp_estimado, :boost, :throttle,
            :coolant_temp, :oil_temp, :iat, :catalyst_temp, :ambient_temp,
            :timing_advance, :engine_load, :voltagem, :fuel_rail_pressure,
            :fuel_system_status, :stft, :ltft, :o2_voltage, :lambda_calculado,
            :engine_run_time, :distance_traveled
        )
    """, registros)

    conn.commit()
    conn.close()
    logger.debug("Lote de %d registros inserido no banco.", len(registros))


def inserir_zero_cem(
    timestamp_inicio: str,
    timestamp_fim: str,
    delta_segundos: float,
    rpm_medio: Optional[float] = None,
    velocidade_max: Optional[float] = None,
    throttle_medio: Optional[float] = None,
) -> None:
    """
    Registra o resultado de um teste de aceleração 0-100 km/h.

    Args:
        timestamp_inicio:  Momento de início do teste (ISO 8601).
        timestamp_fim:     Momento em que 100 km/h foi atingida (ISO 8601).
        delta_segundos:    Tempo total do teste em segundos.
        rpm_medio:         RPM médio registrado durante o teste.
        velocidade_max:    Velocidade máxima registrada durante o teste.
        throttle_medio:    Posição média do acelerador durante o teste (%).
    """
    conn = _get_connection()
    conn.execute("""
        INSERT INTO zero_a_cem (
            timestamp_inicio, timestamp_fim, delta_segundos,
            rpm_medio, velocidade_max, throttle_medio
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, (timestamp_inicio, timestamp_fim, delta_segundos,
          rpm_medio, velocidade_max, throttle_medio))
    conn.commit()
    conn.close()
    logger.info("Teste 0-100 registrado: %.3f segundos", delta_segundos)


def buscar_sessoes_logs() -> List[str]:
    """Retorna as sessões únicas registradas."""
    conn = _get_connection()
    df = pd.read_sql_query("SELECT DISTINCT sessao_id FROM telemetria_logs ORDER BY id DESC", conn)
    conn.close()
    return df['sessao_id'].tolist() if not df.empty else []


def buscar_logs_sessao(sessao_id: str, limite: int = 5000) -> pd.DataFrame:
    """Retorna os logs de uma sessão específica, limitados para evitar travamento com DB grande.
    
    Amostras uniformemente até `limite` registros para preservar o perfil dos dados.
    """
    conn = _get_connection()
    # Primeiro conta quantos registros há na sessão
    total = pd.read_sql_query(
        "SELECT COUNT(*) as n FROM telemetria_logs WHERE sessao_id = ?",
        conn, params=(sessao_id,)
    ).iloc[0]['n']
    
    if total <= limite:
        # Sessão pequena: carrega tudo
        df = pd.read_sql_query(
            "SELECT * FROM telemetria_logs WHERE sessao_id = ? ORDER BY id ASC",
            conn, params=(sessao_id,)
        )
    else:
        # Sessão grande: amostragem uniforme via ROWID modulo
        passo = max(1, total // limite)
        df = pd.read_sql_query(
            f"SELECT * FROM telemetria_logs WHERE sessao_id = ? AND (id % {passo}) = 0 ORDER BY id ASC LIMIT {limite}",
            conn, params=(sessao_id,)
        )
        logger.warning("Sessão '%s' tem %d registros — exibindo amostra de %d pontos (passo=%d)",
                       sessao_id, total, len(df), passo)
    conn.close()
    return df

def buscar_logs(limit: int = 500) -> pd.DataFrame:
    """
    Busca os registros mais recentes da tabela de telemetria.

    Args:
        limit: Número máximo de registros a retornar (padrão: 500).

    Returns:
        pd.DataFrame: DataFrame ordenado do mais antigo para o mais recente.
    """
    conn = _get_connection()
    df = pd.read_sql_query(
        f"SELECT * FROM telemetria_logs ORDER BY id DESC LIMIT {limit}",
        conn
    )
    conn.close()
    # Inverter para ordem cronológica ascendente para plotagem
    return df.iloc[::-1].reset_index(drop=True)


def buscar_historico_zero_cem() -> pd.DataFrame:
    """
    Busca todo o histórico de testes de aceleração 0-100 km/h.

    Returns:
        pd.DataFrame: Histórico completo ordenado cronologicamente.
    """
    conn = _get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM zero_a_cem ORDER BY id DESC",
        conn
    )
    conn.close()
    return df


# ----------------------------------------------------------------
# Execução direta para teste de inicialização
# ----------------------------------------------------------------
if __name__ == "__main__":
    print("Inicializando banco de dados...")
    init_db()
    print(f"✅ Banco de dados criado com sucesso em: {config.DATABASE_PATH}")
