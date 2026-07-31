import sys
import os
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nicegui import ui, app as ng_app

from src.core.state import ESTADO_ATUAL, LOCK
from src.core.datalogger import DataLogger
from src.views_ng.sidebar import build_sidebar
from src.views_ng.cockpit import CockpitView
from src.views_ng.race_dash import RaceDashView
from src.views_ng.health_monitor import HealthMonitorView
from src.views_ng.data_analytics import DataAnalyticsView
from src.views_ng.diagnostics import DiagnosticsView

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------
_logger: Optional[DataLogger] = None
_current_screen: str = "Cockpit"

SCREENS = ["Cockpit", "Race Dash", "Health Monitor", "Data Analytics", "Diagnostics"]

VIEW_CLASSES = {
    "Cockpit":        CockpitView,
    "Race Dash":      RaceDashView,
    "Health Monitor": HealthMonitorView,
    "Data Analytics": DataAnalyticsView,
    "Diagnostics":    DiagnosticsView,
}


@ui.page("/")
def main_page():
    global _logger

    # ---- Start DataLogger once ----
    if _logger is None:
        _logger = DataLogger()
        _logger.start()

    # ---- Global CSS ----
    ui.add_head_html("""
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
    <style>
      *, body { font-family: 'Inter', sans-serif !important; }
      body { background: #0d0d0d !important; color: #e0e0e0; margin: 0; padding: 0; }
      .nicegui-content { padding: 0 !important; }
      ::-webkit-scrollbar { width: 6px; background: #111; }
      ::-webkit-scrollbar-thumb { background: #333; border-radius: 3px; }
      @keyframes pisca_rpm { from { opacity: 1; } to { opacity: 0.25; } }
      @keyframes pisca_rec { 0%,100% { opacity:1; } 50% { opacity:0.2; } }
      @keyframes fadeIn { from { opacity: 0; transform: translateY(8px); }
                          to   { opacity: 1; transform: translateY(0); } }
      .screen-content { animation: fadeIn .18s ease; }

      /* ---- FIX: Quasar icons aparecem como texto quando font não carrega ---- */
      /* Esconde o texto raw do q-icon e usa unicode no lugar */
      .q-icon { font-size: 0 !important; line-height: 0; }
      .q-icon::after { font-size: 16px; font-family: sans-serif; line-height: 1; }

      /* Dropdown arrow nos selects */
      .q-select__dropdown-icon::after { content: ' ▾'; }

      /* Ícone de expansão (accordion) */
      .q-expansion-item__toggle-icon::after { content: '▾'; }
      .q-expansion-item--expanded .q-expansion-item__toggle-icon::after { content: '▴'; }

      /* Ícone de refresh no sidebar */
      .q-btn .q-icon[data-icon]::after { content: '↺'; }

      /* Stop button no datalogger */
      .q-btn--flat .q-icon::after { content: '■'; }
    </style>
    """)

    ui.dark_mode().enable()

    # ---- Layout: drawer + content area ----
    active_view: dict = {"instance": None, "name": None}

    content_col = ui.column().classes("w-full h-screen overflow-auto").style(
        "padding: 24px 32px; box-sizing: border-box;"
    )

    def switch_screen(screen_name: str):
        if active_view["name"] == screen_name:
            return
        active_view["name"] = screen_name
        content_col.clear()
        with content_col:
            with ui.column().classes("w-full screen-content"):
                cls = VIEW_CLASSES[screen_name]
                active_view["instance"] = cls(_logger)

    # ---- Build sidebar (drawer) ----
    build_sidebar(_logger, switch_screen)

    # ---- Start on Cockpit ----
    switch_screen("Cockpit")


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title="DAQ Telemetry",
        native=True,
        window_size=(1280, 800),
        fullscreen=False,
        reload=False,
    )
