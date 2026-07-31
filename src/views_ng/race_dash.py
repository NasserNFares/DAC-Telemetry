"""
Race Dash NiceGUI — grid 3x2 de métricas brutas em tempo real.
Substitui src/views/race_dash.py (Streamlit).
HTML dos cards reutilizado do original.
"""
from nicegui import ui
from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger


def _card_html(label: str, value: str, unit: str, color: str) -> str:
    return f"""
    <div style="background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.10);
                border-radius:14px;padding:20px 16px;text-align:center;flex:1;min-width:160px;">
      <div style="font-size:.72rem;color:#9e9e9e;letter-spacing:.12em;text-transform:uppercase;">{label}</div>
      <div style="font-size:2.4rem;font-weight:800;line-height:1.1;margin:6px 0 2px;color:{color};">{value}</div>
      <div style="font-size:.80rem;color:#9e9e9e;">{unit}</div>
    </div>
    """


class RaceDashView:
    """Race Dash — parâmetros avançados em tempo real."""

    def __init__(self, logger: DataLogger):
        self._logger = logger
        self._row1_el = None
        self._row2_el = None
        self._fuel_caption = None
        self._build()

    def _build(self):
        ui.label("Real-Time Telemetry — Advanced Parameters").style(
            "font-size:1rem;font-weight:700;color:#e0e0e0;margin-bottom:12px;"
        )
        estado = self._snapshot()
        self._row1_el = ui.html(self._row1_html(estado), sanitize=False).classes("w-full")
        ui.element("div").style("height:12px;")
        self._row2_el = ui.html(self._row2_html(estado), sanitize=False).classes("w-full")
        self._fuel_caption = ui.label(f"Fuel System Status: {estado.get('fuel_system_status','N/A')}").style(
            "font-size:.75rem;color:#9e9e9e;margin-top:8px;"
        )
        self._timer = ui.timer(1.0, self._refresh)

    def _snapshot(self) -> dict:
        with LOCK:
            return dict(ESTADO_ATUAL)

    def _row1_html(self, e: dict) -> str:
        timing   = float(e.get("timing_advance", 0) or 0)
        lam      = float(e.get("lambda_calculado", 1.0) or 1.0)
        eng_load = float(e.get("engine_load", 0) or 0)
        o2_v     = float(e.get("o2_voltage", 0) or 0)
        lam_color = "#69ff47" if 0.95 <= lam <= 1.05 else ("#ff4081" if lam < 0.95 else "#00e5ff")
        cards = (
            _card_html("Timing Advance", f"{timing:.1f}", "degrees BTDC", "#ff9100") +
            _card_html("Lambda (λ)", f"{lam:.4f}", f"O2 = {o2_v:.3f} V", lam_color) +
            _card_html("Engine Load", f"{eng_load:.1f}", "%", "#ffea00")
        )
        return f'<div style="display:flex;gap:12px;width:100%;flex-wrap:wrap;">{cards}</div>'

    def _row2_html(self, e: dict) -> str:
        volt     = float(e.get("voltagem", 0) or 0)
        fp       = float(e.get("fuel_rail_pressure", 0) or 0)
        boost    = float(e.get("boost", 0) or 0)
        v_color  = "#69ff47" if 13.5 <= volt <= 14.8 else "#ff4081"
        fp_bar   = fp / 100 if fp > 0 else 0
        b_color  = "#69ff47" if boost > 0.1 else "#ffea00"
        cards = (
            _card_html("Voltage", f"{volt:.2f}", "V", v_color) +
            _card_html("Fuel Rail Pressure", f"{fp_bar:.1f}", "bar (direct)", "#d500f9") +
            _card_html("Boost", f"{boost:+.3f}", "bar rel.", b_color)
        )
        return f'<div style="display:flex;gap:12px;width:100%;flex-wrap:wrap;">{cards}</div>'

    def _refresh(self):
        estado = self._snapshot()
        if self._row1_el:
            self._row1_el.content = self._row1_html(estado)
        if self._row2_el:
            self._row2_el.content = self._row2_html(estado)
        if self._fuel_caption:
            self._fuel_caption.text = f"Fuel System Status: {estado.get('fuel_system_status', 'N/A')}"
