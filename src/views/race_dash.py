import streamlit as st
from typing import Dict, Any

_CSS = """
<style>
.rd-card {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: 14px;
    padding: 20px 16px;
    text-align: center;
    margin-bottom: 4px;
}
.rd-label { font-size:.72rem; color:#9e9e9e; letter-spacing:.12em; text-transform:uppercase; }
.rd-value { font-size:2.4rem; font-weight:800; line-height:1.1; margin:6px 0 2px; }
.rd-unit  { font-size:.80rem; color:#9e9e9e; }
.color-orange { color:#ff9100; }
.color-cyan   { color:#00e5ff; }
.color-green  { color:#69ff47; }
.color-purple { color:#d500f9; }
.color-yellow { color:#ffea00; }
.color-pink   { color:#ff4081; }
</style>
"""


def _card(label: str, value: str, unit: str, color_class: str) -> str:
    return f"""
    <div class="rd-card">
        <div class="rd-label">{label}</div>
        <div class="rd-value {color_class}">{value}</div>
        <div class="rd-unit">{unit}</div>
    </div>"""


def render_race_dash(estado: Dict[str, Any]) -> None:
    """
    Renders the Race Dash screen with a 3x2 grid of raw metrics.

    Args:
        estado: ESTADO_ATUAL snapshot.
    """
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown("##### Real-Time Telemetry — Advanced Parameters")

    timing      = estado.get("timing_advance", 0) or 0
    lam         = estado.get("lambda_calculado", 1.0) or 1.0
    eng_load    = estado.get("engine_load", 0) or 0
    voltagem    = estado.get("voltagem", 0) or 0
    fuel_press  = estado.get("fuel_rail_pressure", 0) or 0
    boost       = estado.get("boost", 0) or 0
    o2_v        = estado.get("o2_voltage", 0) or 0
    fs_status   = estado.get("fuel_system_status", "N/A")

    # Row 1
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(_card("Timing Advance", f"{timing:.1f}", "degrees BTDC", "color-orange"), unsafe_allow_html=True)
    with c2:
        # Lambda: green ~1.0, blue lean >1.05, red rich <0.95
        lam_color = "color-green" if 0.95 <= lam <= 1.05 else ("color-pink" if lam < 0.95 else "color-cyan")
        st.markdown(_card("Lambda (λ)", f"{lam:.4f}", f"O2 = {o2_v:.3f} V", lam_color), unsafe_allow_html=True)
    with c3:
        st.markdown(_card("Engine Load", f"{eng_load:.1f}", "%", "color-yellow"), unsafe_allow_html=True)

    st.write("")

    # Row 2
    c4, c5, c6 = st.columns(3)
    with c4:
        v_color = "color-green" if 13.5 <= voltagem <= 14.8 else "color-pink"
        st.markdown(_card("Voltage", f"{voltagem:.2f}", "V", v_color), unsafe_allow_html=True)
    with c5:
        # Convert kPa to bar if needed (1 kPa = 0.01 bar, 100,000 Pa = 1 bar)
        # Jetta high-pressure direct fuel rail usually reports in kPa
        # Let's show in bar
        fp_bar = fuel_press / 100 if fuel_press > 0 else 0
        st.markdown(_card("Fuel Rail Pressure", f"{fp_bar:.1f}", "bar (direct)", "color-purple"), unsafe_allow_html=True)
    with c6:
        boost_str = f"{boost:+.3f}"
        boost_color = "color-green" if boost > 0.1 else "color-yellow"
        st.markdown(_card("Boost", boost_str, "bar rel.", boost_color), unsafe_allow_html=True)

    st.caption(f"Fuel System Status: {fs_status}")
