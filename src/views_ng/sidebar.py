"""
Sidebar NiceGUI — Side drawer with navigation, OBD-II connection, and datalogger controls.
Backend: DataLogger, ESTADO_ATUAL, LOCK.
"""
import time
import os
import datetime as dt
from typing import Callable
from nicegui import ui

from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger

# ---------------------------------------------------------------------------
# SVG Assets (reutilizados do sidebar.py original)
# ---------------------------------------------------------------------------

_SVG_LOGO = """
<svg viewBox="0 0 96 48" width="96" height="48" xmlns="http://www.w3.org/2000/svg">
  <rect x="4" y="22" width="88" height="17" rx="5" fill="#ff6f00"/>
  <path d="M22 22 L30 8 L66 8 L74 22Z" fill="#ff9100"/>
  <path d="M32 21 L38 10 L58 10 L64 21Z" fill="#0d0d1a" opacity="0.7"/>
  <circle cx="72" cy="39" r="8.5" fill="#111" stroke="#555" stroke-width="1.8"/>
  <circle cx="72" cy="39" r="3.8" fill="#2a2a2a"/>
  <circle cx="72" cy="39" r="1.4" fill="#555"/>
  <circle cx="24" cy="39" r="8.5" fill="#111" stroke="#555" stroke-width="1.8"/>
  <circle cx="24" cy="39" r="3.8" fill="#2a2a2a"/>
  <circle cx="24" cy="39" r="1.4" fill="#555"/>
  <rect x="88" y="24" width="6" height="6" rx="2" fill="#fffde7" opacity="0.95"/>
  <rect x="2" y="24" width="5" height="6" rx="2" fill="#ff1744" opacity="0.85"/>
  <rect x="2" y="21" width="8" height="2" rx="1" fill="#e65100"/>
</svg>
"""

_NAV_ICONS = {
    "Cockpit":        "speed",
    "Race Dash":      "bar_chart",
    "Health Monitor": "monitor_heart",
    "Data Analytics": "timeline",
    "Diagnostics":    "build",
}

SCREENS = ["Cockpit", "Race Dash", "Health Monitor", "Data Analytics", "Diagnostics"]


def build_sidebar(logger: DataLogger, on_navigate: Callable[[str], None]) -> None:
    """Builds the sidebar drawer with navigation, OBD connection, and datalogger controls."""

    # Internal sidebar state
    _state = {
        "active_screen": "Cockpit",
        "portas": [],
        "porta_sel": "",
        "nav_buttons": {},
        "status_label": None,
        "protocolo_label": None,
        "ciclo_label": None,
        "erro_label": None,
        "rec_row": None,
        "rec_timer_label": None,
        "rec_dot": None,
        "start_btn": None,
        "port_select": None,
        "rec_inicio": None,
        "refresh_hz": 4.0,
    }

    def _carregar_portas():
        portas = logger.get_portas_disponiveis()
        _state["portas"] = portas
        ultima = logger.get_ultima_porta()
        caminhos = [p["caminho"] for p in portas]
        if ultima and ultima not in caminhos:
            portas.append({"caminho": ultima, "nome": f"{ultima} (last used)"})
        if portas:
            _state["porta_sel"] = portas[0]["caminho"]
        return portas

    def _nav_click(screen: str):
        # Deselect previous button, select new one
        for name, btn in _state["nav_buttons"].items():
            if name == screen:
                btn.style("background: rgba(255,145,0,0.18); color:#ff9100; font-weight:700;")
            else:
                btn.style("background: transparent; color:#9e9e9e; font-weight:500;")
        _state["active_screen"] = screen
        on_navigate(screen)

    def _conectar():
        porta = _state["porta_sel"] or "Automatic"
        logger.reconectar(porta)
        ui.notify(f"Connecting to {porta}...", type="info", position="top-right")

    def _rescan():
        portas = _carregar_portas()
        opcoes = {p["caminho"]: p["nome"] for p in portas}
        if _state["port_select"]:
            _state["port_select"].options = opcoes
            _state["port_select"].update()
        ui.notify("Ports rescanned", type="positive", position="top-right")

    def _start_datalogger():
        with LOCK:
            ESTADO_ATUAL["datalogger_ativo"] = True
            ESTADO_ATUAL["inicio_gravacao"] = time.time()
            ESTADO_ATUAL["sessao_pontos"] = 0
            ESTADO_ATUAL["sessao_id"] = f"Session {dt.datetime.now().strftime('%d/%m %H:%M:%S')}"
        _state["rec_inicio"] = time.time()

    def _stop_datalogger():
        with LOCK:
            ESTADO_ATUAL["datalogger_ativo"] = False
            ESTADO_ATUAL["inicio_gravacao"] = None

    def _update_sidebar():
        """Updates status, protocol, cycle count, and datalogger controls every cycle."""
        with LOCK:
            status_cx       = ESTADO_ATUAL.get("status_conexao", "—")
            protocolo       = ESTADO_ATUAL.get("protocolo_obd", "—")
            ciclo           = ESTADO_ATUAL.get("ciclo", 0)
            erro_cx         = ESTADO_ATUAL.get("erro_conexao", "")
            datalogger_ativo= ESTADO_ATUAL.get("datalogger_ativo", False)
            inicio_gravacao = ESTADO_ATUAL.get("inicio_gravacao")
            sessao_pontos   = ESTADO_ATUAL.get("sessao_pontos", 0)

        cor = "#69ff47" if ("Connected" in status_cx or "Conectado" in status_cx) else ("#ffea00" if ("Connecting" in status_cx or "Conectando" in status_cx) else "#ff4444")

        if _state["status_label"]:
            _state["status_label"].text = status_cx
            _state["status_label"].style(f"color:{cor}; font-size:.85rem;")
        if _state["protocolo_label"]:
            _state["protocolo_label"].text = f"Protocol: {protocolo}"
        if _state["ciclo_label"]:
            _state["ciclo_label"].text = f"Cycle: {ciclo:,}"
        if _state["erro_label"]:
            _state["erro_label"].text = erro_cx or ""
            _state["erro_label"].set_visibility(bool(erro_cx))

        # Datalogger controls
        if _state["start_btn"]:
            _state["start_btn"].set_visibility(not datalogger_ativo)
        if _state["rec_row"]:
            _state["rec_row"].set_visibility(datalogger_ativo)
            if datalogger_ativo and inicio_gravacao:
                dec = time.time() - inicio_gravacao
                mins, secs = int(dec // 60), int(dec % 60)
                if _state["rec_timer_label"]:
                    _state["rec_timer_label"].text = f"REC {mins:02d}:{secs:02d} ({sessao_pontos:,} pts)"

    # -----------------------------------------------------------------------
    # Build drawer
    # -----------------------------------------------------------------------
    with ui.left_drawer(elevated=True).style(
        "background: rgba(10,10,20,0.98);"
        "border-right: 1px solid rgba(255,255,255,0.08);"
        "width: 240px; padding: 0;"
    ):
        # Header / Logo
        with ui.column().classes("items-center w-full").style("padding:20px 0 16px;"):
            ui.html(_SVG_LOGO, sanitize=False)
            ui.label("DAQ TELEMETRY").style(
                "font-size:1.05rem; font-weight:800; color:#ff6f00;"
                "letter-spacing:.08em; margin-top:8px;"
            )
            ui.label("OBD-II DATA ACQUISITION").style(
                "font-size:.65rem; color:#9e9e9e; letter-spacing:.06em;"
            )

        ui.separator().style("border-color: rgba(255,255,255,0.08);")

        # Navigation buttons
        with ui.column().classes("w-full").style("padding: 8px 0; gap:2px;"):
            ui.label("NAVIGATION").style(
                "font-size:.65rem; color:#9e9e9e; letter-spacing:.1em;"
                "padding: 4px 16px 2px;"
            )
            for screen in SCREENS:
                btn = ui.button(
                    screen,
                    on_click=lambda s=screen: _nav_click(s),
                ).classes("w-full").props("flat align=left no-caps").style(
                    "padding: 8px 16px; border-radius: 8px;"
                    "color:#9e9e9e; font-weight:500; font-size:.9rem;"
                    "text-transform: none;"
                )
                _state["nav_buttons"][screen] = btn

        # Highlight initial screen
        _nav_click("Cockpit")

        ui.separator().style("border-color: rgba(255,255,255,0.08);")

        # System status
        with ui.column().classes("w-full").style("padding: 8px 16px; gap:3px;"):
            ui.label("SYSTEM STATUS").style(
                "font-size:.65rem; color:#9e9e9e; letter-spacing:.1em; margin-bottom:4px;"
            )
            _state["status_label"] = ui.label("—").style(
                "color:#9e9e9e; font-size:.85rem;"
            )
            _state["protocolo_label"] = ui.label("Protocol: —").style(
                "color:#9e9e9e; font-size:.72rem;"
            )
            _state["ciclo_label"] = ui.label("Cycle: 0").style(
                "color:#9e9e9e; font-size:.72rem;"
            )
            _state["erro_label"] = ui.label("").style(
                "color:#ff6f6f; font-size:.68rem; word-break:break-word;"
            )
            _state["erro_label"].set_visibility(False)

        ui.separator().style("border-color: rgba(255,255,255,0.08);")

        # OBD Connection
        with ui.column().classes("w-full").style("padding: 8px 16px; gap:6px;"):
            ui.label("OBD-II CONNECTION").style(
                "font-size:.65rem; color:#9e9e9e; letter-spacing:.1em; margin-bottom:2px;"
            )

            portas = _carregar_portas()
            opcoes = {p["caminho"]: p["nome"] for p in portas}
            primeiro = next(iter(opcoes), "Automatic")

            port_sel = ui.select(
                options=opcoes,
                value=primeiro,
                on_change=lambda e: _state.update({"porta_sel": e.value}),
            ).classes("w-full").style(
                "background:rgba(255,255,255,0.04); border-radius:8px; font-size:.85rem;"
            )
            _state["port_select"] = port_sel

            with ui.row().classes("w-full gap-2"):
                ui.button("Connect", on_click=_conectar).classes("flex-1").props(
                    "no-caps"
                ).style(
                    "background:#ff6f00; color:#fff; border-radius:8px;"
                    "font-weight:700; font-size:.85rem;"
                )
                ui.button(icon="refresh", on_click=_rescan).props("flat dense").style(
                    "color:#9e9e9e;"
                )

            # BLE hint
            ble_ok = os.path.exists("/tmp/ttyBLE")
            ble_color = "#a5d6a7" if ble_ok else "#ef9a9a"
            ble_txt   = "ble-serial bridge: active" if ble_ok else "ble-serial bridge: not found"
            ui.label(ble_txt).style(f"font-size:.65rem; color:{ble_color};")

        ui.separator().style("border-color: rgba(255,255,255,0.08);")

        # Datalogger controls
        with ui.column().classes("w-full").style("padding: 8px 16px; gap:6px;"):
            ui.label("DATALOGGER").style(
                "font-size:.65rem; color:#9e9e9e; letter-spacing:.1em; margin-bottom:2px;"
            )

            start_btn = ui.button("▶ Start Datalogger", on_click=_start_datalogger).classes(
                "w-full"
            ).props("no-caps").style(
                "background:rgba(105,255,71,0.12); color:#69ff47;"
                "border:1px solid rgba(105,255,71,0.3); border-radius:8px; font-size:.85rem;"
            )
            _state["start_btn"] = start_btn

            with ui.row().classes("items-center gap-2 w-full") as rec_row:
                ui.html("""
                <svg width="12" height="12" viewBox="0 0 12 12">
                  <circle cx="6" cy="6" r="5" fill="#ff1744">
                    <animate attributeName="opacity" values="1;0.2;1" dur="1.4s" repeatCount="indefinite"/>
                  </circle>
                </svg>""", sanitize=False)
                _state["rec_timer_label"] = ui.label("REC 00:00").style(
                    "font-weight:bold; color:#ff1744; font-size:.9rem;"
                )
                ui.button(icon="stop", on_click=_stop_datalogger).props(
                    "flat dense"
                ).style("color:#ff4444;")
            _state["rec_row"] = rec_row
            rec_row.set_visibility(False)

        ui.separator().style("border-color: rgba(255,255,255,0.08);")

        with ui.column().classes("w-full").style("padding:8px 16px 16px;"):
            ui.label("REFRESH RATE").style(
                "font-size:.65rem; color:#9e9e9e; letter-spacing:.1em; margin-bottom:4px;"
            )
            hz_label = ui.label("4.0 Hz").style("font-size:.72rem;color:#ff9100;")
            def _on_hz_change(e):
                val = float(e.value)
                _state["refresh_hz"] = val
                with LOCK:
                    ESTADO_ATUAL["refresh_hz"] = val
                hz_label.text = f"{val:.1f} Hz"
            ui.slider(
                min=0.5, max=10.0, step=0.5,
                value=4.0,
                on_change=_on_hz_change,
            ).classes("w-full").props("label color='orange'")

        ui.separator().style("border-color: rgba(255,255,255,0.08);")

        with ui.column().classes("w-full").style("padding:8px 16px 16px;"):
            ui.label("DAQ Telemetry — Nasser N. Fares").style(
                "font-size:.62rem; color:#555;"
            )

    # Sidebar update timer (1 Hz)
    ui.timer(1.0, _update_sidebar)
