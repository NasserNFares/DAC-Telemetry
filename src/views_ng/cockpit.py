"""Cockpit NiceGUI — SVG Speedometer, RPM Bar, metric cards, throttle bar, and 0-100 Launch Control."""
import math
from nicegui import ui

from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger


def _rpm_bar_html(rpm: float) -> str:
    """RPM Bar / Shift Light component."""
    rpm = max(0.0, min(float(rpm), 7000.0))
    pct = (rpm / 7000.0) * 100.0
    if rpm < 4500:
        color, text, extra = "#00e676", f"{int(rpm)} RPM", ""
    elif rpm < 6000:
        color, text, extra = "#ffea00", f"{int(rpm)} RPM", ""
    else:
        color, text, extra = "#ff1744", "SHIFT!", " rpm-shift"
    return f"""
    <div style="width:100%;height:56px;background:#111;border-radius:12px;position:relative;
                overflow:hidden;border:1px solid #2a2a2a;box-shadow:inset 0 0 10px rgba(0,0,0,0.8);
                margin-bottom:16px;">
      <div style="height:100%;width:{pct:.1f}%;background:{color};
                  transition:width .25s cubic-bezier(.4,0,.2,1), background-color .2s ease;
                  {'animation:pisca_rpm .15s infinite alternate;' if extra else ''}"></div>
      <div style="position:absolute;top:0;left:0;right:0;bottom:0;display:flex;align-items:center;
                  justify-content:center;font-family:'Inter',sans-serif;font-size:1.6rem;
                  font-weight:800;color:white;text-shadow:0 0 8px rgba(0,0,0,.9);
                  letter-spacing:.12em;">{text}</div>
    </div>
    """


def _speedometer_html(speed: float) -> str:
    """SVG speedometer component."""
    speed = max(0.0, min(float(speed), 260.0))
    cx, cy, r = 200, 200, 155
    needle_angle = 150 + (speed / 260.0) * 240.0
    na_rad = math.radians(needle_angle)
    nx = cx + r * 0.88 * math.cos(na_rad)
    ny = cy + r * 0.88 * math.sin(na_rad)
    b1x = cx + 10 * math.cos(na_rad + math.pi / 2)
    b1y = cy + 10 * math.sin(na_rad + math.pi / 2)
    b2x = cx + 10 * math.cos(na_rad - math.pi / 2)
    b2y = cy + 10 * math.sin(na_rad - math.pi / 2)
    needle_color = "#FF6200" if speed <= 200 else "#ff1744"

    def arc_path(cx, cy, r, s, e):
        sr, er = math.radians(s), math.radians(e)
        sx, sy = cx + r * math.cos(sr), cy + r * math.sin(sr)
        ex, ey = cx + r * math.cos(er), cy + r * math.sin(er)
        large = 1 if (e - s) % 360 > 180 else 0
        return f"M {sx:.2f} {sy:.2f} A {r} {r} 0 {large} 1 {ex:.2f} {ey:.2f}"

    bg_arc = arc_path(cx, cy, r, 150, 390)
    prog_end = 150 + (speed / 260.0) * 240.0
    prog_arc = arc_path(cx, cy, r, 150, max(150.01, prog_end))

    ticks_svg = labels_svg = ""
    for v in range(0, 261, 20):
        ad = 150 + (v / 260.0) * 240.0
        ar = math.radians(ad)
        is_major = (v % 40 == 0)
        ti = r - (14 if is_major else 7)
        ox, oy = cx + r * math.cos(ar), cy + r * math.sin(ar)
        ix, iy = cx + ti * math.cos(ar), cy + ti * math.sin(ar)
        sw = "2.5" if is_major else "1.2"
        sc = "#888888" if is_major else "#444444"
        ticks_svg += f'<line x1="{ox:.2f}" y1="{oy:.2f}" x2="{ix:.2f}" y2="{iy:.2f}" stroke="{sc}" stroke-width="{sw}" stroke-linecap="round"/>\n'
        if is_major:
            lx, ly = cx + (r - 30) * math.cos(ar), cy + (r - 30) * math.sin(ar)
            labels_svg += f'<text x="{lx:.2f}" y="{ly:.2f}" text-anchor="middle" dominant-baseline="central" font-family="\'Courier New\',monospace" font-size="13" fill="#aaaaaa" font-weight="600">{v}</text>\n'

    return f"""
    <div style="display:flex;justify-content:center;align-items:center;">
      <svg width="400" height="400" viewBox="0 0 400 400"
           style="filter:drop-shadow(0 4px 24px rgba(0,0,0,.7));">
        <circle cx="{cx}" cy="{cy}" r="190" fill="#0d0d0d"/>
        <circle cx="{cx}" cy="{cy}" r="190" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="1.5"/>
        <path d="{bg_arc}" fill="none" stroke="#1e1e1e" stroke-width="18" stroke-linecap="round"/>
        <path d="{prog_arc}" fill="none" stroke="{needle_color}" stroke-width="18" stroke-linecap="round" opacity="0.55"/>
        {ticks_svg}
        {labels_svg}
        <polygon points="{nx:.2f},{ny:.2f} {b1x:.2f},{b1y:.2f} {b2x:.2f},{b2y:.2f}"
                 fill="{needle_color}" style="filter:drop-shadow(0 0 6px {needle_color})"/>
        <circle cx="{cx}" cy="{cy}" r="12" fill="{needle_color}" style="filter:drop-shadow(0 0 8px {needle_color})"/>
        <circle cx="{cx}" cy="{cy}" r="5" fill="#1a1a1a"/>
        <text x="{cx}" y="{cy+52}" text-anchor="middle" dominant-baseline="central"
              font-family="'Inter','Arial',sans-serif" font-size="13" fill="#888888"
              font-weight="500" letter-spacing="0.12em">km/h</text>
        <text x="{cx}" y="{cy+78}" text-anchor="middle" dominant-baseline="central"
              font-family="'Courier New',monospace" font-size="52" fill="#ffffff"
              font-weight="700" letter-spacing="-0.02em">{int(speed)}</text>
      </svg>
    </div>
    """


def _metric_card_html(label: str, value: str, unit: str) -> str:
    return f"""
    <div style="background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);
                border-radius:14px;padding:16px 12px 12px;text-align:center;min-width:120px;flex:1;">
      <div style="font-size:.68rem;color:#9e9e9e;text-transform:uppercase;letter-spacing:.08em;margin-bottom:6px;">{label}</div>
      <div style="font-size:1.75rem;font-weight:800;color:#fff;line-height:1;">{value}</div>
      <div style="font-size:.68rem;color:#9e9e9e;margin-top:4px;">{unit}</div>
    </div>
    """


class CockpitView:
    """Cockpit screen — speedometer, RPM bar, cards, throttle, and 0-100 Launch Control."""

    def __init__(self, logger: DataLogger):
        self._logger = logger
        self._rpm_bar_el = None
        self._gauge_el   = None
        self._cards_el   = None
        self._throttle_el = None
        self._timer_el   = None
        self._build()

    def _build(self):
        estado = self._snapshot()

        # RPM Bar
        self._rpm_bar_el = ui.html(_rpm_bar_html(estado.get("rpm", 0)), sanitize=False).classes("w-full")

        # Speedometer — centrado
        with ui.row().classes("w-full justify-center"):
            self._gauge_el = ui.html(_speedometer_html(estado.get("velocidade", 0)), sanitize=False)

        # Secondary metric cards
        with ui.row().classes("w-full gap-3 flex-wrap"):
            self._cards_el = ui.html(self._build_cards_html(estado), sanitize=False).classes("w-full")

        # Launch Control & 0-100 Timer Card Interativo
        with ui.card().classes("w-full").style(
            "background:rgba(18,20,26,0.95);border:1px solid rgba(255,255,255,0.08);border-radius:12px;padding:12px 18px;margin-top:4px;"
        ):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                with ui.row().classes("items-center gap-3"):
                    ui.label("🏁 0–100 km/h Launch Timer").style(
                        "font-size:0.95rem;font-weight:800;color:#ffffff;"
                    )
                    self._timer_badge = ui.html(self._build_timer_badge_html(estado), sanitize=False)

                with ui.row().classes("items-center gap-2"):
                    ui.button(
                        "⚡ Arm Timer",
                        on_click=self._on_armar_0_100,
                    ).props("no-caps dense outline").style(
                        "color:#ff9100;border-color:#ff9100;font-size:0.8rem;padding:4px 12px;border-radius:8px;"
                    ).tooltip("Arm timer to trigger automatically on vehicle launch")

                    ui.button(
                        "⏹ Reset",
                        on_click=self._on_resetar_0_100,
                    ).props("no-caps dense flat color=grey-6").style(
                        "font-size:0.8rem;padding:4px 10px;"
                    ).tooltip("Cancel or reset the active test")

                    ui.button(
                        "🧪 Simulate Pull",
                        on_click=self._on_simular_0_100,
                    ).props("no-caps dense outline").style(
                        "color:#00e5ff;border-color:#00e5ff;font-size:0.8rem;padding:4px 12px;border-radius:8px;"
                    ).tooltip("Simulate a 0-100 km/h acceleration run for testing")

        # Throttle
        with ui.column().classes("w-full").style("gap:4px; margin-top:8px;"):
            thr_val = float(estado.get("throttle", 0) or 0)
            self._throttle_el = ui.html(self._throttle_html(thr_val), sanitize=False).classes("w-full")

        # Auto-refresh
        self._timer = ui.timer(0.25, self._refresh)

    def _adapt_timer(self):
        """Ajusta intervalo do timer conforme refresh_hz do sidebar."""
        with LOCK:
            hz = float(ESTADO_ATUAL.get("refresh_hz", 1.0))
        interval = round(1.0 / hz, 3)
        if abs(self._timer.interval - interval) > 0.01:
            self._timer.interval = interval

    def _snapshot(self) -> dict:
        with LOCK:
            return dict(ESTADO_ATUAL)

    def _build_cards_html(self, estado: dict) -> str:
        rpm      = float(estado.get("rpm", 0) or 0)
        coolant  = float(estado.get("coolant_temp", 0) or 0)
        boost    = float(estado.get("boost", 0) or 0)
        voltagem = float(estado.get("voltagem", 0) or 0)
        boost_str = f"{boost:+.2f}" if boost != 0 else "0.00"
        cards = (
            _metric_card_html("RPM", f"{int(rpm):,}", "rpm") +
            _metric_card_html("Engine Temp", f"{coolant:.0f}", "°C") +
            _metric_card_html("Boost", boost_str, "bar") +
            _metric_card_html("Voltage", f"{voltagem:.1f}", "V")
        )
        return f'<div style="display:flex;gap:12px;width:100%;flex-wrap:wrap;">{cards}</div>'

    def _on_armar_0_100(self):
        if self._logger:
            self._logger.armar_0_100()
            ui.notify("⚡ 0-100 Timer ARMED! Accelerate to begin timing.", type="warning", position="top-right")

    def _on_resetar_0_100(self):
        if self._logger:
            self._logger.resetar_0_100()
            ui.notify("0-100 Timer reset.", type="info", position="top-right")

    def _on_simular_0_100(self):
        if self._logger:
            import random
            delta_sorteado = round(random.uniform(5.1, 5.8), 3)
            self._logger.simular_0_100(delta=delta_sorteado)
            ui.notify(f"🏆 Simulated 0-100 run: {delta_sorteado:.3f}s recorded to database!", type="positive", position="top-right")

    def _build_timer_badge_html(self, estado: dict) -> str:
        estado_0_100 = estado.get("estado_0_100", "IDLE")
        ultimo_delta = estado.get("ultimo_delta_0_100")
        
        last_str = f"&nbsp;|&nbsp; Last: <strong style='color:#00e5ff;'>{ultimo_delta:.3f}s</strong>" if ultimo_delta else ""

        if "ARMED" in estado_0_100 or "AGUARDANDO" in estado_0_100:
            return f'<span style="background:rgba(255,145,0,0.18);border:1px solid rgba(255,145,0,0.5);color:#ff9100;padding:4px 12px;border-radius:6px;font-size:0.78rem;font-weight:700;animation:pisca_rec 0.6s infinite;">⚡ ARMED (Ready for Launch)</span>'
        elif "TIMING" in estado_0_100 or "CRONOMETRANDO" in estado_0_100:
            return f'<span style="background:rgba(0,230,118,0.18);border:1px solid rgba(0,230,118,0.5);color:#00e676;padding:4px 12px;border-radius:6px;font-size:0.78rem;font-weight:700;animation:pisca_rec 0.3s infinite;">🏁 TIMING IN PROGRESS (0 → 100 km/h)</span>'
        elif "RECORDED" in estado_0_100 or "REGISTRADO" in estado_0_100:
            return f'<span style="background:rgba(41,121,255,0.18);border:1px solid rgba(41,121,255,0.5);color:#90caf9;padding:4px 12px;border-radius:6px;font-size:0.78rem;font-weight:700;">✅ RECORDED {last_str}</span>'
        else:
            return f'<span style="background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.1);color:#888;padding:4px 12px;border-radius:6px;font-size:0.78rem;font-weight:600;">⚪ IDLE (Ready) {last_str}</span>'

    def _throttle_html(self, val: float) -> str:
        pct = min(100.0, max(0.0, val))
        color = "#69ff47" if pct < 50 else ("#ffea00" if pct < 80 else "#ff4444")
        return f"""
        <div style="margin-top:4px;">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
            <span style="font-size:.72rem;color:#9e9e9e;">Throttle Position</span>
            <span style="font-size:.72rem;color:#ccc;font-weight:600;">{pct:.1f}%</span>
          </div>
          <div style="height:12px;border-radius:6px;background:rgba(255,255,255,.08);overflow:hidden;">
            <div style="height:100%;width:{pct:.1f}%;background:{color};border-radius:6px;
                        transition:width .2s ease;"></div>
          </div>
        </div>
        """

    def _refresh(self):
        self._adapt_timer()
        estado = self._snapshot()
        rpm      = float(estado.get("rpm", 0) or 0)
        vel      = float(estado.get("velocidade", 0) or 0)
        throttle = float(estado.get("throttle", 0) or 0)
        if self._rpm_bar_el:
            self._rpm_bar_el.content = _rpm_bar_html(rpm)
        if self._gauge_el:
            self._gauge_el.content = _speedometer_html(vel)
        if self._cards_el:
            self._cards_el.content = self._build_cards_html(estado)
        if self._throttle_el:
            self._throttle_el.content = self._throttle_html(throttle)
        if hasattr(self, "_timer_badge") and self._timer_badge:
            self._timer_badge.content = self._build_timer_badge_html(estado)
