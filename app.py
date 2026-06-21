import time
import streamlit as st

st.set_page_config(
    page_title="DAQ Telemetry",
    layout="wide",
    initial_sidebar_state="expanded",
)

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger
from src.views import (
    render_cockpit, render_race_dash, render_health_monitor,
    render_data_analytics, render_diagnostics, render_sidebar,
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

header, [data-testid="stHeader"] { display: none; }

.stApp {
    background: linear-gradient(135deg, #0d0d0d 0%, #111827 100%);
    color: #e0e0e0;
}

[data-testid="stSidebar"] {
    background: rgba(10, 10, 20, 0.95) !important;
    border-right: 1px solid rgba(255,255,255,0.08);
}

[data-testid="stSidebar"] .stRadio > div { gap: 4px; }
[data-testid="stSidebar"] .stRadio label {
    padding: 8px 12px; border-radius: 8px; transition: background .2s;
}
[data-testid="stSidebar"] .stRadio label:hover { background: rgba(255,255,255,0.06); }

[data-testid="stMetricValue"] { font-weight: 800 !important; font-size: 1.6rem !important; }

hr { border-color: rgba(255,255,255,0.08) !important; }

@keyframes pisca_rec {
    0%   { opacity: 1; }
    50%  { opacity: 0.3; }
    100% { opacity: 1; }
}
</style>
""", unsafe_allow_html=True)


if "logger_iniciado" not in st.session_state:
    logger = DataLogger()
    logger.start()
    st.session_state["logger_iniciado"] = True
    st.session_state["logger"] = logger

_logger: DataLogger = st.session_state["logger"]

for key in list(st.session_state.keys()):
    val = st.session_state[key]
    if isinstance(val, str) and any(emoji in val for emoji in ["🏎️", "🏁", "🏥", "📊", "🛠️"]):
        del st.session_state[key]

tela, refresh_ms = render_sidebar(_logger)

_titulo_map = {
    "Cockpit":        ("Cockpit",        "Real-time essential display"),
    "Race Dash":      ("Race Dash",      "Raw telemetry — Track Mode"),
    "Health Monitor": ("Health Monitor", "Thermal and injection health monitor"),
    "Data Analytics": ("Data Analytics", "Post-track analytics and CSV export"),
    "Diagnostics":    ("Diagnostics",    "OBD-II DTC reading and clearing"),
}
titulo, subtitulo = _titulo_map.get(tela, ("Dashboard", ""))
st.markdown(f"## {titulo}")
st.caption(subtitulo)
st.write("")

with LOCK:
    estado_snapshot = dict(ESTADO_ATUAL)

try:
    if tela == "Cockpit":
        render_cockpit(estado_snapshot)
    elif tela == "Race Dash":
        render_race_dash(estado_snapshot)
    elif tela == "Health Monitor":
        render_health_monitor(estado_snapshot)
    elif tela == "Data Analytics":
        render_data_analytics(estado_snapshot)
    elif tela == "Diagnostics":
        render_diagnostics(estado_snapshot)
except Exception as _err:
    st.error(f"Error rendering screen: {_err}")
    st.info("Try switching screens or wait for the automatic rerun.")

if tela in ["Cockpit", "Race Dash", "Health Monitor"]:
    try:
        time.sleep(refresh_ms / 1000)
        st.rerun()
    except Exception:
        time.sleep(2)
        st.rerun()
