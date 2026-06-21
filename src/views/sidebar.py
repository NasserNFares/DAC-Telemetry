import time
import streamlit as st
from typing import Tuple
import textwrap

from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger


# ----------------------------------------------------------------
# SVG Icon Library
# ----------------------------------------------------------------

_SVG_LOGO = """
<svg viewBox="0 0 96 48" width="96" height="48" xmlns="http://www.w3.org/2000/svg">
  <!-- Body -->
  <rect x="4" y="22" width="88" height="17" rx="5" fill="#ff6f00"/>
  <!-- Cabin roof -->
  <path d="M22 22 L30 8 L66 8 L74 22Z" fill="#ff9100"/>
  <!-- Windshield -->
  <path d="M32 21 L38 10 L58 10 L64 21Z" fill="#0d0d1a" opacity="0.7"/>
  <!-- Front wheel -->
  <circle cx="72" cy="39" r="8.5" fill="#111" stroke="#555" stroke-width="1.8"/>
  <circle cx="72" cy="39" r="3.8" fill="#2a2a2a"/>
  <circle cx="72" cy="39" r="1.4" fill="#555"/>
  <!-- Rear wheel -->
  <circle cx="24" cy="39" r="8.5" fill="#111" stroke="#555" stroke-width="1.8"/>
  <circle cx="24" cy="39" r="3.8" fill="#2a2a2a"/>
  <circle cx="24" cy="39" r="1.4" fill="#555"/>
  <!-- Headlight -->
  <rect x="88" y="24" width="6" height="6" rx="2" fill="#fffde7" opacity="0.95"/>
  <!-- Taillight -->
  <rect x="2" y="24" width="5" height="6" rx="2" fill="#ff1744" opacity="0.85"/>
  <!-- Spoiler hint -->
  <rect x="2" y="21" width="8" height="2" rx="1" fill="#e65100"/>
</svg>
"""

_SVG_NAV = {
    "Cockpit": """<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="7" cy="7" r="6" stroke="#ff9100" stroke-width="1.4"/>
        <circle cx="7" cy="7" r="2" fill="#ff9100"/>
        <line x1="7" y1="1" x2="7" y2="3.5" stroke="#ff9100" stroke-width="1.2" stroke-linecap="round"/>
        <line x1="7" y1="10.5" x2="7" y2="13" stroke="#ff9100" stroke-width="1.2" stroke-linecap="round"/>
        <line x1="1" y1="7" x2="3.5" y2="7" stroke="#ff9100" stroke-width="1.2" stroke-linecap="round"/>
        <line x1="10.5" y1="7" x2="13" y2="7" stroke="#ff9100" stroke-width="1.2" stroke-linecap="round"/>
    </svg>""",
    "Race Dash": """<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="1" y="4" width="3" height="8" rx="1" fill="#ff9100"/>
        <rect x="5.5" y="1.5" width="3" height="10.5" rx="1" fill="#ff9100"/>
        <rect x="10" y="6" width="3" height="6" rx="1" fill="#ff9100"/>
    </svg>""",
    "Health Monitor": """<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M1 6.5 L4 6.5 L5.5 2.5 L7 10.5 L8.5 5 L10 6.5 L13 6.5" stroke="#ff9100" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>""",
    "Data Analytics": """<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polyline points="1,11 4.5,6 7,8.5 10,3.5 13,5" stroke="#ff9100" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
        <line x1="1" y1="13" x2="13" y2="13" stroke="#9e9e9e" stroke-width="1"/>
    </svg>""",
    "Diagnostics": """<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="7" cy="7" r="6" stroke="#ff9100" stroke-width="1.4"/>
        <line x1="7" y1="4" x2="7" y2="7.5" stroke="#ff9100" stroke-width="1.6" stroke-linecap="round"/>
        <circle cx="7" cy="10" r="0.9" fill="#ff9100"/>
    </svg>""",
}

def _svg_check_small(ok: bool) -> str:
    if ok:
        return ('<svg width="11" height="11" viewBox="0 0 11 11" xmlns="http://www.w3.org/2000/svg">'
                '<circle cx="5.5" cy="5.5" r="5" fill="#2e7d32"/>'
                '<path d="M3 5.5l2 2 3.5-3.5" stroke="white" stroke-width="1.4" '
                'stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>')
    return ('<svg width="11" height="11" viewBox="0 0 11 11" xmlns="http://www.w3.org/2000/svg">'
            '<circle cx="5.5" cy="5.5" r="5" fill="#c62828"/>'
            '<path d="M3.5 3.5l4 4M7.5 3.5l-4 4" stroke="white" stroke-width="1.4" '
            'stroke-linecap="round"/></svg>')


# ----------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------

def _obter_portas(logger: DataLogger) -> None:
    """
    Populates st.session_state["portas_obd"] on first run.
    Pre-selects the last successfully used port if available.
    """
    if "portas_obd" not in st.session_state:
        portas = logger.get_portas_disponiveis()
        st.session_state["portas_obd"] = portas

        ultima = logger.get_ultima_porta()
        if ultima:
            caminhos = [p["caminho"] for p in portas]
            if ultima not in caminhos:
                portas.append({"caminho": ultima, "nome": f"{ultima} (last used)"})
            st.session_state["porta_preselect"] = ultima


def _render_connection_diagnostics(porta_selecionada: str) -> None:
    """
    Compact diagnostics panel: shows pre-connection requirement states
    (ble-serial, port, ignition) to aid troubleshooting.
    """
    import os

    ble_ativo = os.path.exists("/tmp/ttyBLE")
    porta_ok  = porta_selecionada == "Automatic" or porta_selecionada == "Automático" or os.path.exists(porta_selecionada)
    usa_ble   = "ttyBLE" in porta_selecionada or "tmp" in porta_selecionada

    st.divider()
    st.markdown(
        "<div style='font-size:.72rem; color:#9e9e9e; margin-bottom:6px; letter-spacing:.08em;'>CONNECTION DIAGNOSTICS</div>",
        unsafe_allow_html=True,
    )

    def _item(ok: bool, text: str) -> str:
        color = "#a5d6a7" if ok else "#ef9a9a"
        return (f'<div style="display:flex;align-items:center;gap:6px;font-size:.72rem;'
                f'color:{color};margin-bottom:4px;">'
                f'{_svg_check_small(ok)}<span>{text}</span></div>')

    linhas = []
    if usa_ble or porta_selecionada in ("Automático", "Automatic"):
        linhas.append(_item(
            ble_ativo,
            f"ble-serial bridge (/tmp/ttyBLE {'found' if ble_ativo else 'not found'})"
        ))

    if porta_selecionada not in ("Automático", "Automatic"):
        linhas.append(_item(porta_ok, f"Port found: {porta_selecionada}"))

    if usa_ble and not ble_ativo:
        linhas.append(
            '<div style="font-size:.68rem; color:#ffcc80; margin-top:4px;">'
            '&#9651; Run ble-serial before connecting</div>'
        )

    st.markdown("".join(linhas), unsafe_allow_html=True)

    with st.expander("Bluetooth Setup Guide"):
        st.markdown("""
**Vgate iCar Pro (BLE) — Step by step:**

1. **Turn on ignition** (key to ON position or engine running)
2. **Pair adapter** on Mac → System Settings → Bluetooth
3. **Open a terminal** and run:
   ```
   ble-serial -d XX:XX:XX:XX:XX:XX
   ```
   *(replace with your adapter MAC address)*
4. Wait for `Connected to ...`
5. **In this app**: select `Virtual Adapter (ble-serial)` and click **Connect**

**Alternative (Classic Bluetooth):**
- Select the port `/dev/cu.ADAPTER_NAME` directly

**Port not showing?**
- Click the ↺ button next to the selector to re-scan
        """)


# ----------------------------------------------------------------
# Main Renderer
# ----------------------------------------------------------------

def render_sidebar(logger: DataLogger) -> Tuple[str, int]:
    """
    Renders the full sidebar and returns (screen, refresh_ms).

    Args:
        logger: DataLogger instance (from st.session_state).

    Returns:
        screen:      Selected screen string from radio.
        refresh_ms:  Auto-refresh interval in milliseconds.
    """
    _obter_portas(logger)

    with st.sidebar:
        # ---- Logo / Header ----
        # ---- Logo / Header ----
        st.markdown(f"""<div style="text-align:center; padding: 20px 0 24px;">
{_SVG_LOGO}
<div style="font-size:1.05rem; font-weight:800; color:#ff6f00; letter-spacing:.08em; margin-top:8px;">
DAQ TELEMETRY
</div>
<div style="font-size:.68rem; color:#9e9e9e; letter-spacing:.06em; margin-top:2px;">
OBD-II DATA ACQUISITION
</div>
</div>""", unsafe_allow_html=True)

        # ---- Navigation ----
        valid_options = ["Cockpit", "Race Dash", "Health Monitor", "Data Analytics", "Diagnostics"]
        if "nav_screen" in st.session_state and st.session_state["nav_screen"] not in valid_options:
            del st.session_state["nav_screen"]

        # Inject CSS to style the radio menu items with SVG icons
        # Inject CSS to style the radio menu items with SVG icons
        st.markdown(textwrap.dedent(f"""
            <style>
            /* Target Streamlit radio items inside sidebar */
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(1) p::before,
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(1) span::before {{
                content: "";
                display: inline-block;
                width: 14px;
                height: 14px;
                margin-right: 8px;
                background-image: url('data:image/svg+xml;utf8,<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="7" cy="7" r="6" stroke="%23ff9100" stroke-width="1.4"/><circle cx="7" cy="7" r="2" fill="%23ff9100"/><line x1="7" y1="1" x2="7" y2="3.5" stroke="%23ff9100" stroke-width="1.2" stroke-linecap="round"/><line x1="7" y1="10.5" x2="7" y2="13" stroke="%23ff9100" stroke-width="1.2" stroke-linecap="round"/><line x1="1" y1="7" x2="3.5" y2="7" stroke="%23ff9100" stroke-width="1.2" stroke-linecap="round"/><line x1="10.5" y1="7" x2="13" y2="7" stroke="%23ff9100" stroke-width="1.2" stroke-linecap="round"/></svg>');
                background-size: contain;
                background-repeat: no-repeat;
                vertical-align: middle;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(2) p::before,
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(2) span::before {{
                content: "";
                display: inline-block;
                width: 14px;
                height: 14px;
                margin-right: 8px;
                background-image: url('data:image/svg+xml;utf8,<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="1" y="4" width="3" height="8" rx="1" fill="%23ff9100"/><rect x="5.5" y="1.5" width="3" height="10.5" rx="1" fill="%23ff9100"/><rect x="10" y="6" width="3" height="6" rx="1" fill="%23ff9100"/></svg>');
                background-size: contain;
                background-repeat: no-repeat;
                vertical-align: middle;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(3) p::before,
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(3) span::before {{
                content: "";
                display: inline-block;
                width: 14px;
                height: 14px;
                margin-right: 8px;
                background-image: url('data:image/svg+xml;utf8,<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M1 6.5 L4 6.5 L5.5 2.5 L7 10.5 L8.5 5 L10 6.5 L13 6.5" stroke="%23ff9100" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>');
                background-size: contain;
                background-repeat: no-repeat;
                vertical-align: middle;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(4) p::before,
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(4) span::before {{
                content: "";
                display: inline-block;
                width: 14px;
                height: 14px;
                margin-right: 8px;
                background-image: url('data:image/svg+xml;utf8,<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg"><polyline points="1,11 4.5,6 7,8.5 10,3.5 13,5" stroke="%23ff9100" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/><line x1="1" y1="13" x2="13" y2="13" stroke="%239e9e9e" stroke-width="1"/></svg>');
                background-size: contain;
                background-repeat: no-repeat;
                vertical-align: middle;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(5) p::before,
            [data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(5) span::before {{
                content: "";
                display: inline-block;
                width: 14px;
                height: 14px;
                margin-right: 8px;
                background-image: url('data:image/svg+xml;utf8,<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="7" cy="7" r="6" stroke="%23ff9100" stroke-width="1.4"/><line x1="7" y1="4" x2="7" y2="7.5" stroke="%23ff9100" stroke-width="1.6" stroke-linecap="round"/><circle cx="7" cy="10" r="0.9" fill="%23ff9100"/></svg>');
                background-size: contain;
                background-repeat: no-repeat;
                vertical-align: middle;
            }}
            </style>
        """), unsafe_allow_html=True)

        tela = st.radio(
            "Navigation",
            options=valid_options,
            key="nav_screen",
            label_visibility="collapsed",
        )

        st.divider()

        # ---- System Status ----
        with LOCK:
            status_cx         = ESTADO_ATUAL.get("status_conexao", "—")
            protocolo         = ESTADO_ATUAL.get("protocolo_obd", "—")
            erro_cx           = ESTADO_ATUAL.get("erro_conexao", "")
            ciclo             = ESTADO_ATUAL.get("ciclo", 0)
            datalogger_ativo  = ESTADO_ATUAL.get("datalogger_ativo", False)
            inicio_gravacao   = ESTADO_ATUAL.get("inicio_gravacao")

        status_cor = "#69ff47" if "Conectado" in status_cx else \
                     "#ffea00" if "Conectando" in status_cx else "#ff1744"

        st.markdown(textwrap.dedent(f"""
            <div style="font-size:.72rem; color:#9e9e9e; margin-bottom:6px; letter-spacing:.08em;">SYSTEM STATUS</div>
            <div style="font-size:.85rem; margin-bottom:3px;">
                <span style="color:{status_cor};">&#9679;</span> &nbsp; {status_cx}
            </div>
            <div style="font-size:.72rem; color:#9e9e9e;">Protocol: {protocolo}</div>
            <div style="font-size:.72rem; color:#9e9e9e;">Cycle: {ciclo:,}</div>
        """), unsafe_allow_html=True)

        if erro_cx:
            st.markdown(
                f'<div style="font-size:.68rem; color:#ff6f6f; margin-top:6px; '
                f'word-break:break-word;">{erro_cx}</div>',
                unsafe_allow_html=True,
            )

        st.divider()

        # ---- OBD-II Connection ----
        st.markdown(
            "<div style='font-size:.72rem; color:#9e9e9e; margin-bottom:6px; letter-spacing:.08em;'>OBD-II CONNECTION</div>",
            unsafe_allow_html=True,
        )

        portas_dicts = st.session_state.get("portas_obd", [])
        opcoes       = [p["caminho"] for p in portas_dicts]
        mapa_nomes   = {p["caminho"]: p["nome"] for p in portas_dicts}
        preselect    = st.session_state.get("porta_preselect")
        idx_default  = opcoes.index(preselect) if preselect and preselect in opcoes else 0

        col_sel, col_btn = st.columns([4, 1])
        with col_sel:
            porta_selecionada = st.selectbox(
                "Port",
                options=opcoes,
                index=idx_default,
                format_func=lambda x: mapa_nomes.get(x, x),
                label_visibility="collapsed",
            )
        with col_btn:
            if st.button("↺", help="Re-scan serial ports"):
                with st.spinner("Scanning..."):
                    st.session_state["portas_obd"] = logger.get_portas_disponiveis()
                    st.session_state.pop("porta_preselect", None)
                st.rerun()

        if st.button("Connect", use_container_width=True):
            logger.reconectar(porta_selecionada)
            st.session_state["porta_preselect"] = porta_selecionada
            st.rerun()

        # ---- Connection Diagnostics Panel ----
        _render_connection_diagnostics(porta_selecionada)

        # ---- Datalogger Control ----
        if not datalogger_ativo:
            if st.button("&#9654; Start Datalogger", use_container_width=True):
                import datetime as dt
                with LOCK:
                    ESTADO_ATUAL["datalogger_ativo"] = True
                    ESTADO_ATUAL["inicio_gravacao"]  = time.time()
                    ESTADO_ATUAL["sessao_id"] = f"Session {dt.datetime.now().strftime('%d/%m %H:%M:%S')}"
        else:
            decorrido = time.time() - (inicio_gravacao or time.time())
            mins, secs = int(decorrido // 60), int(decorrido % 60)
            # REC indicator: animated dot drawn via CSS
            st.markdown(textwrap.dedent(f"""
                <div style="display:flex; align-items:center; justify-content:center;
                            gap:8px; margin-bottom:10px;">
                    <svg width="12" height="12" viewBox="0 0 12 12">
                        <circle cx="6" cy="6" r="5" fill="#ff1744">
                            <animate attributeName="opacity" values="1;0.2;1"
                                     dur="1.4s" repeatCount="indefinite"/>
                        </circle>
                    </svg>
                    <span style="font-weight:bold; color:#ff1744;">REC {mins:02d}:{secs:02d}</span>
                </div>
            """), unsafe_allow_html=True)
            if st.button("&#9632; Stop Datalogger", type="primary", use_container_width=True):
                with LOCK:
                    ESTADO_ATUAL["datalogger_ativo"] = False
                    ESTADO_ATUAL["inicio_gravacao"]  = None

        st.divider()

        # ---- Refresh Rate ----
        refresh_ms = st.select_slider(
            "Refresh Rate (ms)",
            options=[200, 500, 1000, 2000],
            value=1000,
        )

        st.caption("DAQ Telemetry — Nasser N. Fares")

    return tela, refresh_ms
