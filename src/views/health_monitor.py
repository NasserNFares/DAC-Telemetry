import streamlit as st
from typing import Dict, Any
import textwrap

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config

_CSS = """
<style>
.hm-card {
    border-radius: 14px; padding: 18px 20px;
    margin-bottom: 8px; font-weight: 600;
}
.hm-frio { background: rgba(33,150,243,0.18); border: 1px solid #2196f3; color:#90caf9; }
.hm-ok   { background: rgba(76,175,80,0.18);  border: 1px solid #4caf50; color:#a5d6a7; }

.temp-bar-wrap { margin: 6px 0 16px; }
.temp-label { font-size:.75rem; color:#9e9e9e; display:flex; justify-content:space-between; }
.trim-row { display:flex; gap:16px; margin-bottom:6px; }
.trim-box { flex:1; background:rgba(255,255,255,0.04); border:1px solid rgba(255,255,255,0.10);
            border-radius:10px; padding:12px; text-align:center; }
.trim-lbl { font-size:.7rem; color:#9e9e9e; text-transform:uppercase; }
.trim-val { font-size:1.8rem; font-weight:800; }
.trim-ok  { color:#69ff47; }
.trim-warn{ color:#ffea00; }
.trim-err { color:#ff1744; }
</style>
"""


def _trim_color(val: float) -> str:
    """Returns CSS class based on fuel trim deviation."""
    if abs(val) <= 5:   return "trim-ok"
    elif abs(val) <= 10: return "trim-warn"
    return "trim-err"


def _temp_bar(label: str, valor: float, t_min: float, t_max: float, unidade: str = "°C") -> None:
    """Renders a temperature progress bar with label and value."""
    progresso = max(0.0, min(1.0, (valor - t_min) / (t_max - t_min)))
    st.markdown(
        f'<div class="temp-label"><span>{label}</span><span>{valor:.1f} {unidade}</span></div>',
        unsafe_allow_html=True
    )
    st.progress(progresso)


def render_health_monitor(estado: Dict[str, Any]) -> None:
    """
    Renders the Health Monitor screen.

    Args:
        estado: ESTADO_ATUAL snapshot.
    """
    st.markdown(_CSS, unsafe_allow_html=True)

    oil_temp     = estado.get("oil_temp", 0) or 0
    coolant_temp = estado.get("coolant_temp", 0) or 0
    iat          = estado.get("iat", 0) or 0
    catalyst_temp= estado.get("catalyst_temp", 0) or 0
    stft         = estado.get("stft", 0) or 0
    st.session_state["diagnostics_dtcs"] = estado.get("diagnostics_dtcs", [])
    ltft         = estado.get("ltft", 0) or 0
    fs_status    = estado.get("fuel_system_status", "N/A")

    # ---- Pre-Track Checklist ----
    st.subheader("Pre-Track Checklist")
    if oil_temp < config.OIL_TEMP_OK_PISTA:
        st.markdown(
            f'<div class="hm-card hm-frio">ENGINE COLD &nbsp;—&nbsp; '
            f'Wait for oil to reach {config.OIL_TEMP_OK_PISTA:.0f}°C &nbsp;|&nbsp; '
            f'Current: <strong>{oil_temp:.1f}°C</strong></div>',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            f'<div class="hm-card hm-ok">READY FOR TRACK &nbsp;—&nbsp; '
            f'Oil at operating temperature: <strong>{oil_temp:.1f}°C</strong></div>',
            unsafe_allow_html=True
        )

    st.divider()

    # ---- Temperatures ----
    st.subheader("Thermal Monitoring")
    _temp_bar("Engine Oil",      oil_temp,      20,  140)
    _temp_bar("Engine Coolant",  coolant_temp,  20,  110)
    _temp_bar("Intake Air (IAT)", iat,           10,   80)
    _temp_bar("Catalyst Temp",   catalyst_temp, 200, 900)

    st.divider()

    # ---- Fuel Injection Diagnostics ----
    st.subheader("Injection Diagnostics")

    c1, c2, c3 = st.columns(3)
    with c1:
        sc = _trim_color(stft)
        st.markdown(
            f'<div class="trim-box"><div class="trim-lbl">STFT B1</div>'
            f'<div class="trim-val {sc}">{stft:+.2f}%</div></div>',
            unsafe_allow_html=True
        )
    with c2:
        lc = _trim_color(ltft)
        st.markdown(
            f'<div class="trim-box"><div class="trim-lbl">LTFT B1</div>'
            f'<div class="trim-val {lc}">{ltft:+.2f}%</div></div>',
            unsafe_allow_html=True
        )
    with c3:
        status_color = "#69ff47" if "Closed" in str(fs_status) else "#ff1744"
        st.markdown(
            f'<div class="trim-box"><div class="trim-lbl">Fuel Status</div>'
            f'<div class="trim-val" style="font-size:1.1rem; color:{status_color}; margin-top:8px;">'
            f'{fs_status}</div></div>',
            unsafe_allow_html=True
        )

    st.write("")
    with st.expander("Reference Values"):
        st.markdown(textwrap.dedent("""
            | Parameter | Normal Range | Alert Threshold |
            |-----------|-------------|-----------------|
            | STFT | ±5% | > ±10% |
            | LTFT | ±5% | > ±10% |
            | Engine Oil | 90–110°C | > 130°C |
            | Coolant | 85–95°C | > 105°C |
            | IAT | 20–50°C | > 65°C |
            | Catalyst | 400–800°C | > 850°C |
        """))
