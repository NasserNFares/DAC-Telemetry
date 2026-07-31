"""
Diagnostics NiceGUI — scan DTC, clear MIL, tabela de códigos e export CSV.
Substitui src/views/diagnostics.py (Streamlit).
"""
import time
import pandas as pd
from nicegui import ui

from src.core.datalogger import DataLogger


class DiagnosticsView:
    """Diagnostics — leitura e limpeza de DTCs via OBD-II Mode $04."""

    def __init__(self, logger: DataLogger):
        self._logger = logger
        self._result_area = None
        self._build()

    def _build(self):
        ui.label("OBD-II Diagnostic Module").style(
            "font-size:1rem;font-weight:700;color:#e0e0e0;margin-bottom:12px;"
        )

        # Info banner
        ui.html("""
        <div style="background:rgba(33,150,243,.10);border:1px solid rgba(33,150,243,.35);
                    border-radius:10px;padding:12px 16px;font-size:.82rem;color:#90caf9;
                    margin-bottom:16px;line-height:1.55;">
          <strong>How CLEAR_DTC works (OBD-II Mode $04):</strong><br>
          Erases all fault codes and Freeze Frame data from ECU memory.
          Ignition must be <strong>ON</strong> (engine on or off).<br>
          DTCs caused by permanent conditions will <strong>return after a complete drive cycle</strong> — this is normal ECU behavior.
        </div>
        """, sanitize=False)

        with ui.row().classes("w-full gap-3"):
            ui.button(
                "Scan Fault Codes",
                on_click=self._scan,
            ).props("no-caps").style(
                "background:rgba(255,255,255,.06);color:#e0e0e0;"
                "border:1px solid rgba(255,255,255,.15);border-radius:8px;"
                "font-size:.88rem;flex:1;"
            )
            ui.button(
                "Clear Codes (Reset MIL)",
                on_click=self._clear,
            ).props("no-caps").style(
                "background:rgba(255,23,68,.12);color:#ff4444;"
                "border:1px solid rgba(255,23,68,.35);border-radius:8px;"
                "font-size:.88rem;flex:1;"
            )

        ui.separator().style("border-color:rgba(255,255,255,.08);margin:12px 0;")

        self._result_area = ui.column().classes("w-full")
        with self._result_area:
            ui.label("No scan performed this session. Click 'Scan Fault Codes' to begin.").style(
                "font-size:.82rem;color:#555;"
            )

    def _scan(self):
        self._result_area.clear()
        with self._result_area:
            with ui.row().classes("items-center gap-2"):
                ui.spinner(size="sm")
                ui.label("Reading DTCs from ECU...").style("font-size:.85rem;color:#9e9e9e;")

        dtcs = self._logger.scan_dtc()

        self._result_area.clear()
        with self._result_area:
            self._render_dtcs(dtcs)

    def _clear(self):
        self._result_area.clear()
        with self._result_area:
            with ui.row().classes("items-center gap-2"):
                ui.spinner(size="sm")
                ui.label("Sending clear command to ECU...").style("font-size:.85rem;color:#9e9e9e;")

        sucesso = self._logger.clear_dtc()

        self._result_area.clear()
        with self._result_area:
            if sucesso:
                ui.html("""<div style="display:flex;align-items:center;gap:10px;
                            background:rgba(46,125,50,.12);border:1px solid rgba(46,125,50,.35);
                            border-radius:10px;padding:14px 16px;">
                            <span style="font-size:.9rem;color:#a5d6a7;font-weight:600;">
                            ✓ Clear command sent successfully. DTCs erased from ECU.
                            </span></div>""", sanitize=False)
                self._render_dtcs([])
            else:
                ui.html("""<div style="display:flex;align-items:center;gap:10px;
                            background:rgba(255,23,68,.08);border:1px solid rgba(255,23,68,.35);
                            border-radius:10px;padding:14px 16px;">
                            <span style="font-size:.9rem;color:#ef9a9a;font-weight:600;">
                            ✗ Failed to clear codes. Check OBD connection.
                            </span></div>""", sanitize=False)

    def _render_dtcs(self, dtcs: list):
        if not dtcs:
            ui.html("""
            <div style="display:flex;align-items:center;gap:10px;
                        background:rgba(46,125,50,.12);border:1px solid rgba(46,125,50,.35);
                        border-radius:10px;padding:14px 16px;">
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
                <circle cx="9" cy="9" r="7.5" stroke="#2e7d32" stroke-width="1.5" fill="rgba(46,125,50,0.12)"/>
                <path d="M5.5 9l2.5 2.5 5-5" stroke="#69ff47" stroke-width="1.8"
                      stroke-linecap="round" stroke-linejoin="round" fill="none"/>
              </svg>
              <span style="font-size:.9rem;color:#a5d6a7;font-weight:600;">
                No fault codes found — ECU healthy.
              </span>
            </div>
            """, sanitize=False)
            return

        # DTC alert banner
        ui.html(f"""
        <div style="display:flex;align-items:center;gap:10px;
                    background:rgba(255,23,68,.08);border:1px solid rgba(255,23,68,.35);
                    border-radius:10px;padding:14px 16px;margin-bottom:12px;">
          <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
            <path d="M9 1.5L16.5 15H1.5L9 1.5Z" stroke="#ff1744" stroke-width="1.5"
                  stroke-linejoin="round" fill="rgba(255,23,68,0.12)"/>
            <line x1="9" y1="7" x2="9" y2="11" stroke="#ff1744" stroke-width="1.6" stroke-linecap="round"/>
            <circle cx="9" cy="13.5" r="0.85" fill="#ff1744"/>
          </svg>
          <span style="font-size:.9rem;color:#ef9a9a;font-weight:600;">
            {len(dtcs)} fault code(s) detected
          </span>
        </div>
        """, sanitize=False)

        dtc_data = []
        for dtc in dtcs:
            code = dtc[0] if isinstance(dtc, tuple) and len(dtc) > 0 else str(dtc)
            desc = dtc[1] if isinstance(dtc, tuple) and len(dtc) > 1 else "Description unavailable"
            dtc_data.append({"DTC Code": code, "Description": desc})

        df = pd.DataFrame(dtc_data)
        columns = [{"name": c, "label": c, "field": c} for c in df.columns]
        ui.table(columns=columns, rows=df.to_dict("records"), row_key="DTC Code").classes("w-full").style(
            "font-size:.82rem;"
        )

        csv = df.to_csv(index=False).encode("utf-8")
        ui.button(
            "Export DTCs (.csv)",
            on_click=lambda: ui.download(csv, "dtc_report.csv"),
        ).props("no-caps outline").style(
            "color:#ff9100;border-color:#ff9100;margin-top:8px;"
        )
