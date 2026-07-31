"""
Health Monitor NiceGUI — barras de temperatura, fuel trims e checklist pré-pista.
Usa HTML puro para barras (sem o bug do "0" do ui.linear_progress).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
from nicegui import ui
from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger


def _trim_color(val: float) -> str:
    if abs(val) <= 5:    return "#69ff47"
    elif abs(val) <= 10: return "#ffea00"
    return "#ff1744"


def _bar_html(label: str, val: float, unit: str, t_min: float, t_max: float) -> str:
    pct = max(0.0, min(1.0, (val - t_min) / (t_max - t_min))) * 100
    # Cor muda conforme proximidade do limite
    if pct < 60:
        color = "#ff9100"
    elif pct < 85:
        color = "#ffea00"
    else:
        color = "#ff1744"
    return f"""
    <div style="margin-bottom:14px;">
      <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
        <span style="font-size:.75rem;color:#9e9e9e;">{label}</span>
        <span style="font-size:.75rem;color:#ccc;font-weight:600;">{val:.1f} {unit}</span>
      </div>
      <div style="height:10px;border-radius:5px;background:rgba(255,255,255,.08);overflow:hidden;">
        <div style="height:100%;width:{pct:.1f}%;background:{color};border-radius:5px;
                    transition:width .4s ease;"></div>
      </div>
    </div>
    """


class HealthMonitorView:
    """Health Monitor — thermal bars, fuel trims, checklist pré-pista."""

    def __init__(self, logger: DataLogger):
        self._logger = logger
        self._checklist_el = None
        self._bars_el      = None
        self._trims_el     = None
        self._ref_visible  = False
        self._ref_container = None
        self._build()

    def _build(self):
        estado = self._snapshot()

        # ---- Pre-Track Checklist ----
        ui.label("Pre-Track Checklist").style(
            "font-size:1.05rem;font-weight:700;color:#e0e0e0;margin-bottom:8px;"
        )
        self._checklist_el = ui.html(self._checklist_html(estado), sanitize=False).classes("w-full")

        ui.separator().style("border-color:rgba(255,255,255,.08);margin:14px 0;")

        # ---- Thermal Monitoring ----
        ui.label("Thermal Monitoring").style(
            "font-size:1.05rem;font-weight:700;color:#e0e0e0;margin-bottom:10px;"
        )
        self._bars_el = ui.html(self._bars_html(estado), sanitize=False).classes("w-full")

        ui.separator().style("border-color:rgba(255,255,255,.08);margin:14px 0;")

        # ---- Injection Diagnostics ----
        ui.label("Injection Diagnostics").style(
            "font-size:1.05rem;font-weight:700;color:#e0e0e0;margin-bottom:10px;"
        )
        self._trims_el = ui.html(self._trims_html(estado), sanitize=False).classes("w-full")

        # ---- Reference Table (toggle manual, sem ui.expansion) ----
        ui.separator().style("border-color:rgba(255,255,255,.08);margin:14px 0;")

        def _toggle_ref():
            self._ref_visible = not self._ref_visible
            self._ref_container.set_visibility(self._ref_visible)

        ui.button("▼ Reference Values", on_click=_toggle_ref).props("flat no-caps").style(
            "color:#9e9e9e;font-size:.82rem;padding:0;"
        )

        self._ref_container = ui.html("""
        <table style="width:100%;border-collapse:collapse;font-size:.78rem;color:#ccc;margin-top:8px;">
          <tr style="color:#9e9e9e;">
            <th style="text-align:left;padding:4px 8px;">Parameter</th>
            <th style="text-align:center;">Normal Range</th>
            <th style="text-align:center;">Alert</th>
          </tr>
          <tr><td style="padding:3px 8px;">STFT</td><td style="text-align:center;">±5%</td><td style="text-align:center;">&gt;±10%</td></tr>
          <tr><td style="padding:3px 8px;">LTFT</td><td style="text-align:center;">±5%</td><td style="text-align:center;">&gt;±10%</td></tr>
          <tr><td style="padding:3px 8px;">Engine Oil</td><td style="text-align:center;">90–110°C</td><td style="text-align:center;">&gt;130°C</td></tr>
          <tr><td style="padding:3px 8px;">Coolant</td><td style="text-align:center;">85–95°C</td><td style="text-align:center;">&gt;105°C</td></tr>
          <tr><td style="padding:3px 8px;">IAT</td><td style="text-align:center;">20–50°C</td><td style="text-align:center;">&gt;65°C</td></tr>
          <tr><td style="padding:3px 8px;">Catalyst</td><td style="text-align:center;">400–800°C</td><td style="text-align:center;">&gt;850°C</td></tr>
        </table>
        """, sanitize=False)
        self._ref_container.set_visibility(False)

        ui.timer(2.0, self._refresh)

    def _snapshot(self) -> dict:
        with LOCK:
            return dict(ESTADO_ATUAL)

    def _checklist_html(self, e: dict) -> str:
        oil_temp = float(e.get("oil_temp", 0) or 0)
        if oil_temp < config.OIL_TEMP_OK_PISTA:
            return (f'<div style="background:rgba(33,150,243,.18);border:1px solid rgba(33,150,243,.5);'
                    f'border-radius:12px;padding:16px 20px;color:#90caf9;font-weight:600;font-size:.9rem;">'
                    f'⚠ ENGINE COLD — Wait for oil to reach {config.OIL_TEMP_OK_PISTA:.0f}°C'
                    f'&nbsp;|&nbsp;Current: <strong>{oil_temp:.1f}°C</strong></div>')
        return (f'<div style="background:rgba(76,175,80,.18);border:1px solid rgba(76,175,80,.5);'
                f'border-radius:12px;padding:16px 20px;color:#a5d6a7;font-weight:600;font-size:.9rem;">'
                f'✓ READY FOR TRACK — Oil at operating temperature: <strong>{oil_temp:.1f}°C</strong></div>')

    def _bars_html(self, e: dict) -> str:
        oil_t     = float(e.get("oil_temp", 0) or 0)
        coolant_t = float(e.get("coolant_temp", 0) or 0)
        iat_t     = float(e.get("iat", 0) or 0)
        cat_t     = float(e.get("catalyst_temp", 0) or 0)
        return (
            _bar_html("Engine Oil",       oil_t,     "°C", 20,  140) +
            _bar_html("Engine Coolant",   coolant_t, "°C", 20,  110) +
            _bar_html("Intake Air (IAT)", iat_t,     "°C", 10,   80) +
            _bar_html("Catalyst Temp",    cat_t,     "°C", 200, 900)
        )

    def _trims_html(self, e: dict) -> str:
        stft = float(e.get("stft", 0) or 0)
        ltft = float(e.get("ltft", 0) or 0)
        fs   = e.get("fuel_system_status", "N/A")
        fs_color = "#69ff47" if "Closed" in str(fs) else "#ff1744"
        return f"""
        <div style="display:flex;gap:12px;width:100%;flex-wrap:wrap;">
          <div style="flex:1;min-width:100px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.10);
                      border-radius:10px;padding:14px;text-align:center;">
            <div style="font-size:.68rem;color:#9e9e9e;text-transform:uppercase;letter-spacing:.08em;">STFT B1</div>
            <div style="font-size:1.9rem;font-weight:800;color:{_trim_color(stft)};line-height:1.1;margin-top:4px;">{stft:+.2f}%</div>
          </div>
          <div style="flex:1;min-width:100px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.10);
                      border-radius:10px;padding:14px;text-align:center;">
            <div style="font-size:.68rem;color:#9e9e9e;text-transform:uppercase;letter-spacing:.08em;">LTFT B1</div>
            <div style="font-size:1.9rem;font-weight:800;color:{_trim_color(ltft)};line-height:1.1;margin-top:4px;">{ltft:+.2f}%</div>
          </div>
          <div style="flex:1;min-width:100px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.10);
                      border-radius:10px;padding:14px;text-align:center;">
            <div style="font-size:.68rem;color:#9e9e9e;text-transform:uppercase;letter-spacing:.08em;">Fuel Status</div>
            <div style="font-size:1rem;font-weight:800;color:{fs_color};margin-top:8px;">{fs}</div>
          </div>
        </div>
        """

    def _refresh(self):
        estado = self._snapshot()
        if self._checklist_el:
            self._checklist_el.content = self._checklist_html(estado)
        if self._bars_el:
            self._bars_el.content = self._bars_html(estado)
        if self._trims_el:
            self._trims_el.content = self._trims_html(estado)
