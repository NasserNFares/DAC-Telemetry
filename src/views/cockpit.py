import streamlit as st
import streamlit.components.v1 as components
from typing import Dict, Any


_CSS = """
<style>
/* ---- Shift Light (RPM Bar) ---- */
.rpm-bar-container {
    width: 100%;
    height: 56px;
    background-color: #111;
    border-radius: 12px;
    position: relative;
    overflow: hidden;
    border: 1px solid #2a2a2a;
    box-shadow: inset 0 0 10px rgba(0,0,0,0.8);
    margin-bottom: 20px;
}
.rpm-bar-fill {
    height: 100%;
    transition: width 0.25s cubic-bezier(0.4, 0, 0.2, 1),
                background-color 0.2s ease;
}
.rpm-bar-text {
    position: absolute;
    top: 0; left: 0; right: 0; bottom: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'Inter', 'Arial Black', sans-serif;
    font-size: 1.6rem;
    font-weight: 800;
    color: white;
    text-shadow: 0 0 8px rgba(0,0,0,0.9);
    letter-spacing: 0.12em;
}
.rpm-shift { animation: pisca_rpm 0.15s infinite alternate; }
@keyframes pisca_rpm {
    from { opacity: 1; }
    to   { opacity: 0.25; }
}

/* ---- Secondary Metric Cards ---- */
.ck-card {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 14px;
    padding: 16px 12px 12px;
    text-align: center;
}
.ck-label {
    font-size: .68rem;
    color: #9e9e9e;
    text-transform: uppercase;
    letter-spacing: .08em;
    margin-bottom: 6px;
}
.ck-value {
    font-size: 1.75rem;
    font-weight: 800;
    color: #ffffff;
    line-height: 1;
}
.ck-unit {
    font-size: .68rem;
    color: #9e9e9e;
    margin-top: 4px;
}

/* ---- Throttle bar ---- */
.thr-label { font-size:.72rem; color:#9e9e9e; margin-bottom:2px; }
</style>
"""


def _rpm_bar_html(rpm: float) -> str:
    """Dynamic RPM Bar / Shift Light."""
    rpm = max(0.0, min(float(rpm), 7000.0))
    pct = (rpm / 7000.0) * 100.0

    if rpm < 4500:
        color = "#00e676"
        text  = f"{int(rpm)} RPM"
        extra = ""
    elif rpm < 6000:
        color = "#ffea00"
        text  = f"{int(rpm)} RPM"
        extra = ""
    else:
        color = "#ff1744"
        text  = "SHIFT!"
        extra = " rpm-shift"

    return f"""
    <div class="rpm-bar-container">
        <div class="rpm-bar-fill{extra}"
             style="width:{pct:.1f}%; background-color:{color};"></div>
        <div class="rpm-bar-text">{text}</div>
    </div>
    """


def _speedometer_html(speed: float) -> str:
    """
    Pure SVG speedometer gauge.
    - 240° arc, min 0 km/h, max 260 km/h
    - Animated orange needle
    - Major/minor tick marks
    - Centered monospace text
    """
    speed = max(0.0, min(float(speed), 260.0))

    # Arc geometry
    cx, cy, r = 200, 200, 155   # center and radius
    min_angle = 150             # degrees
    max_angle = 30              # final angle (240° arc: 150° -> 390°)
    total_arc = 240             # degrees

    # Needle angle
    needle_angle = 150 + (speed / 260.0) * 240.0
    import math
    na_rad = math.radians(needle_angle)
    nx = cx + r * 0.88 * math.cos(na_rad)
    ny = cy + r * 0.88 * math.sin(na_rad)
    
    # Needle base triangle
    b1x = cx + 10 * math.cos(na_rad + math.pi / 2)
    b1y = cy + 10 * math.sin(na_rad + math.pi / 2)
    b2x = cx + 10 * math.cos(na_rad - math.pi / 2)
    b2y = cy + 10 * math.sin(na_rad - math.pi / 2)

    needle_color = "#FF6200" if speed <= 200 else "#ff1744"

    def arc_path(cx, cy, r, start_deg, end_deg):
        s_rad = math.radians(start_deg)
        e_rad = math.radians(end_deg)
        sx, sy = cx + r * math.cos(s_rad), cy + r * math.sin(s_rad)
        ex, ey = cx + r * math.cos(e_rad), cy + r * math.sin(e_rad)
        large = 1 if (end_deg - start_deg) % 360 > 180 else 0
        return f"M {sx:.2f} {sy:.2f} A {r} {r} 0 {large} 1 {ex:.2f} {ey:.2f}"

    bg_arc  = arc_path(cx, cy, r, 150, 390)
    prog_end = 150 + (speed / 260.0) * 240.0
    prog_arc = arc_path(cx, cy, r, 150, max(150.01, prog_end))

    # Tick marks
    ticks_svg = ""
    labels_svg = ""
    for v in range(0, 261, 20):
        angle_deg = 150 + (v / 260.0) * 240.0
        angle_rad = math.radians(angle_deg)
        is_major = (v % 40 == 0)
        tick_outer = r
        tick_inner = r - (14 if is_major else 7)
        ox = cx + tick_outer * math.cos(angle_rad)
        oy = cy + tick_outer * math.sin(angle_rad)
        ix = cx + tick_inner * math.cos(angle_rad)
        iy = cy + tick_inner * math.sin(angle_rad)
        stroke_w = "2.5" if is_major else "1.2"
        stroke_c = "#888888" if is_major else "#444444"
        ticks_svg += f'<line x1="{ox:.2f}" y1="{oy:.2f}" x2="{ix:.2f}" y2="{iy:.2f}" stroke="{stroke_c}" stroke-width="{stroke_w}" stroke-linecap="round"/>\n'

        if is_major:
            lx = cx + (r - 30) * math.cos(angle_rad)
            ly = cy + (r - 30) * math.sin(angle_rad)
            labels_svg += f'<text x="{lx:.2f}" y="{ly:.2f}" text-anchor="middle" dominant-baseline="central" font-family="\'Courier New\', monospace" font-size="13" fill="#aaaaaa" font-weight="600">{v}</text>\n'

    speed_int = int(speed)
    speed_str = str(speed_int)

    html = f"""
    <div style="display:flex; justify-content:center; align-items:center; padding:0; margin:0;">
      <svg width="400" height="400" viewBox="0 0 400 400"
           style="filter: drop-shadow(0 4px 24px rgba(0,0,0,0.7));">

        <!-- Circular background -->
        <circle cx="{cx}" cy="{cy}" r="190" fill="#0d0d0d"/>

        <!-- Subtle border ring -->
        <circle cx="{cx}" cy="{cy}" r="190" fill="none"
                stroke="rgba(255,255,255,0.06)" stroke-width="1.5"/>

        <!-- Background arc -->
        <path d="{bg_arc}" fill="none"
              stroke="#1e1e1e" stroke-width="18" stroke-linecap="round"/>

        <!-- Progress arc -->
        <path d="{prog_arc}" fill="none"
              stroke="{needle_color}" stroke-width="18"
              stroke-linecap="round" opacity="0.55"/>

        <!-- Tick marks -->
        {ticks_svg}

        <!-- Labels -->
        {labels_svg}

        <!-- Needle -->
        <polygon points="{nx:.2f},{ny:.2f} {b1x:.2f},{b1y:.2f} {b2x:.2f},{b2y:.2f}"
                 fill="{needle_color}"
                 style="filter: drop-shadow(0 0 6px {needle_color})"/>

        <!-- Central hub -->
        <circle cx="{cx}" cy="{cy}" r="12" fill="{needle_color}"
                style="filter: drop-shadow(0 0 8px {needle_color})"/>
        <circle cx="{cx}" cy="{cy}" r="5"  fill="#1a1a1a"/>

        <!-- Unit label -->
        <text x="{cx}" y="{cy + 52}"
              text-anchor="middle" dominant-baseline="central"
              font-family="'Inter', 'Arial', sans-serif"
              font-size="13" fill="#888888" font-weight="500"
              letter-spacing="0.12em">km/h</text>

        <!-- Main numerical value -->
        <text x="{cx}" y="{cy + 78}"
              text-anchor="middle" dominant-baseline="central"
              font-family="'Courier New', monospace"
              font-size="52" fill="#ffffff" font-weight="700"
              letter-spacing="-0.02em">{speed_str}</text>

      </svg>
    </div>
    """
    return html


def _metric_card_html(label: str, value: str, unit: str) -> str:
    return f"""
    <div class="ck-card">
      <div class="ck-label">{label}</div>
      <div class="ck-value">{value}</div>
      <div class="ck-unit">{unit}</div>
    </div>
    """


def render_cockpit(estado: Dict[str, Any]) -> None:
    """Renders the Cockpit screen."""
    st.markdown(_CSS, unsafe_allow_html=True)

    # --- Shift Light (RPM Bar) ---
    rpm = float(estado.get("rpm", 0) or 0)
    st.markdown(_rpm_bar_html(rpm), unsafe_allow_html=True)

    # --- Central Speedometer Gauge ---
    vel = float(estado.get("velocidade", 0) or 0)

    _, col_gauge, _ = st.columns([0.5, 3, 0.5])
    with col_gauge:
        components.html(_speedometer_html(vel), height=410, scrolling=False)

    # --- Secondary Metrics ---
    coolant  = float(estado.get("coolant_temp", 0) or 0)
    boost    = float(estado.get("boost", 0) or 0)
    voltagem = float(estado.get("voltagem", 0) or 0)

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.markdown(
            _metric_card_html("RPM", f"{int(rpm):,}", "rpm"),
            unsafe_allow_html=True
        )
    with c2:
        st.markdown(
            _metric_card_html("Engine Temp", f"{coolant:.0f}", "°C"),
            unsafe_allow_html=True
        )
    with c3:
        boost_str = f"{boost:+.2f}" if boost != 0 else "0.00"
        st.markdown(
            _metric_card_html("Boost", boost_str, "bar"),
            unsafe_allow_html=True
        )
    with c4:
        st.markdown(
            _metric_card_html("Voltage", f"{voltagem:.1f}", "V"),
            unsafe_allow_html=True
        )

    st.write("")

    # --- 0-100 km/h Timer ---
    estado_0_100 = estado.get("estado_0_100", "IDLE")
    ultimo_delta = estado.get("ultimo_delta_0_100")
    if ultimo_delta:
        st.info(f"Last 0-100 km/h: {ultimo_delta:.3f}s | State: {estado_0_100}")
    else:
        st.caption(f"0-100 Timer: {estado_0_100}")

    st.write("")

    # --- Throttle Position ---
    throttle = float(estado.get("throttle", 0) or 0)
    st.markdown('<div class="thr-label">Throttle Position (%)</div>', unsafe_allow_html=True)
    st.progress(int(min(100, max(0, throttle))) / 100)
    st.caption(f"{throttle:.1f}%")
