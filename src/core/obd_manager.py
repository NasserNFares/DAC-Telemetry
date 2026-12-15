import json
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
from src.core.state import ESTADO_ATUAL, LOCK

_log = logging.getLogger("obd_manager")

_LAST_PORT_FILE = Path.home() / ".tcc_daq_last_port.json"


class OBDManager:
    """Manages the OBD-II connection lifecycle: port discovery, connect, reconnect, DTC scan."""

    def __init__(self):
        self._connection = None
        self._query_lock = threading.Lock()
        self._porta_desejada: Optional[str] = None
        self._reconectar_flag: bool = False

    @property
    def connection(self):
        return self._connection

    @property
    def query_lock(self) -> threading.Lock:
        return self._query_lock

    def is_connected(self) -> bool:
        return self._connection is not None and self._connection.is_connected()

    def get_protocol_str(self) -> str:
        if not self.is_connected():
            return "—"
        try:
            return str(self._connection.protocol())
        except Exception:
            return "—"

    @staticmethod
    def carregar_ultima_porta() -> Optional[str]:
        try:
            if _LAST_PORT_FILE.exists():
                data = json.loads(_LAST_PORT_FILE.read_text())
                porta = data.get("porta")
                if porta and os.path.exists(porta):
                    return porta
        except Exception:
            pass
        return None

    @staticmethod
    def _salvar_ultima_porta(porta: str) -> None:
        try:
            _LAST_PORT_FILE.write_text(json.dumps({"porta": porta}))
        except Exception:
            pass

    @staticmethod
    def _check_wifi_adapter() -> bool:
        """Quick TCP probe to see if the Wi-Fi adapter hotspot is reachable."""
        import socket
        try:
            with socket.create_connection((config.OBD_WIFI_HOST, config.OBD_WIFI_PORT), timeout=1.0):
                return True
        except Exception:
            return False

    @staticmethod
    def get_portas_disponiveis() -> List[Dict[str, str]]:
        portas = [{"caminho": "Automatic", "nome": "Automatic Search"}]

        # Wi-Fi adapter (always listed; status reflects current reachability)
        wifi_ok   = OBDManager._check_wifi_adapter()
        wifi_nome = (
            f"Wi-Fi Adapter ({config.OBD_WIFI_HOST}) ✓"
            if wifi_ok else
            f"Wi-Fi Adapter ({config.OBD_WIFI_HOST}) — not found"
        )
        portas.append({"caminho": "WIFI", "nome": wifi_nome})

        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                caminho = p.device
                nome = p.description if p.description and p.description != "n/a" else None
                if not nome:
                    if "cu." in caminho or "tty." in caminho:
                        partes = caminho.split(".")
                        nome = f"{partes[-1].replace('-', ' ')} (Bluetooth)" if len(partes) > 1 else caminho
                    else:
                        nome = caminho
                portas.append({"caminho": caminho, "nome": nome})
        except Exception:
            try:
                import obd
                for p in obd.scan_serial():
                    portas.append({"caminho": p, "nome": p})
            except Exception:
                pass

        existentes = {p["caminho"] for p in portas}
        if "/tmp/ttyBLE" not in existentes and os.path.exists("/tmp/ttyBLE"):
            portas.append({"caminho": "/tmp/ttyBLE", "nome": "Virtual Adapter (ble-serial)"})

        return portas

    @staticmethod
    def scan_portas_background(on_complete: Callable[[List[Dict[str, str]]], None]) -> None:
        def _worker():
            try:
                portas = OBDManager.get_portas_disponiveis()
                on_complete(portas)
            except Exception as e:
                _log.warning("Background port scan failed: %s", e)

        threading.Thread(target=_worker, daemon=True, name="OBD-PortScan").start()

    def solicitar_reconexao(self, porta: Optional[str]) -> None:
        self._porta_desejada = porta
        self._reconectar_flag = True
        with LOCK:
            ESTADO_ATUAL["status_conexao"] = "Connecting..."
            ESTADO_ATUAL["erro_conexao"] = ""

    def processar_reconexao_pendente(self) -> None:
        if self._reconectar_flag:
            self._reconectar_flag = False
            self._inicializar()

    def _inicializar(self) -> None:
        self._desconectar()

        try:
            import obd
            porta = self._porta_desejada or (config.OBD_PORT if config.OBD_PORT else None)

            is_wifi = (porta == "WIFI")

            if is_wifi:
                display_name = f"Wi-Fi ({config.OBD_WIFI_HOST})"
                with LOCK:
                    ESTADO_ATUAL["status_conexao"] = f"Connecting {display_name}..."

                # Pre-flight: check if adapter is reachable on its hotspot
                if not OBDManager._check_wifi_adapter():
                    raise ConnectionError(
                        f"Wi-Fi adapter not reachable at {config.OBD_WIFI_HOST}:{config.OBD_WIFI_PORT}. "
                        f"Connect your Mac to the adapter's Wi-Fi network first."
                    )

                porta_serial = f"socket://{config.OBD_WIFI_HOST}:{config.OBD_WIFI_PORT}"

            else:
                porta_serial = porta
                display_name = porta or "Auto"
                with LOCK:
                    ESTADO_ATUAL["status_conexao"] = f"Connecting {display_name}..."

                if porta and porta not in ("Automatic", "Automático") and not os.path.exists(porta):
                    if "ttyBLE" in porta or "tmp" in porta:
                        raise FileNotFoundError(
                            f"Port {porta} does not exist. "
                            "Execute 'ble-serial' in terminal before connecting."
                        )
                    raise FileNotFoundError(f"Port {porta} not found on the system.")

            self._connection = obd.OBD(
                portstr=porta_serial,
                baudrate=None,
                timeout=config.OBD_TIMEOUT_CONNECT,
                fast=False,
                check_voltage=False,
            )

            if self._connection.is_connected():
                protocolo = self.get_protocol_str()
                if porta:
                    self._salvar_ultima_porta(porta)
                with LOCK:
                    ESTADO_ATUAL["status_conexao"] = "Connected"
                    ESTADO_ATUAL["protocolo_obd"] = protocolo
                    ESTADO_ATUAL["erro_conexao"]  = ""
                _log.info("Connected | Port: %s | Protocol: %s", display_name, protocolo)
            else:
                status_str = str(self._connection.status())
                if is_wifi:
                    hint = "Verify: (1) adapter is on, (2) ignition is ON, (3) Mac is connected to adapter Wi-Fi."
                else:
                    hint = "Verify: (1) adapter is on, (2) ignition is ON, (3) ble-serial active if using Bluetooth."
                raise ConnectionError(
                    f"ELM327 did not respond. OBD Status: {status_str}. {hint}"
                )

        except FileNotFoundError as e:
            self._registrar_erro(str(e))
        except ConnectionError as e:
            self._registrar_erro(str(e))
        except Exception as e:
            msg = str(e)
            if "Permission denied" in msg or "Access denied" in msg:
                self._registrar_erro(f"Permission denied. Run: sudo chmod 666 {self._porta_desejada}")
            elif "could not open port" in msg.lower() or "busy" in msg.lower():
                self._registrar_erro(f"Port busy or unavailable: {self._porta_desejada}")
            elif "no data" in msg.lower() or "unable to connect" in msg.lower():
                self._registrar_erro("ECU not responding. Confirm ignition is ON.")
            else:
                self._registrar_erro(f"Unexpected error: {msg[:150]}")

    def _desconectar(self) -> None:
        if self._connection:
            try:
                self._connection.close()
            except Exception:
                pass
            self._connection = None

    def _registrar_erro(self, mensagem: str) -> None:
        _log.error("OBD Failure: %s", mensagem)
        with LOCK:
            ESTADO_ATUAL["status_conexao"] = "Connection Failed"
            ESTADO_ATUAL["protocolo_obd"]  = "—"
            ESTADO_ATUAL["erro_conexao"]   = mensagem

    def close(self) -> None:
        self._desconectar()

    def scan_dtc(self) -> List[tuple]:
        if not self.is_connected():
            return []
        import obd
        with self._query_lock:
            try:
                resp = self._connection.query(obd.commands.GET_DTC)
                if not resp.is_null() and resp.value:
                    return resp.value
            except Exception as e:
                _log.error("DTC scan error: %s", e)
        return []

    def clear_dtc(self) -> bool:
        if not self.is_connected():
            return False
        import obd
        with self._query_lock:
            try:
                self._connection.query(obd.commands.CLEAR_DTC)
                return True
            except Exception as e:
                _log.error("DTC clear error: %s", e)
                return False
