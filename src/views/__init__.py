"""Pacote de views do dashboard Streamlit."""
from .cockpit import render_cockpit
from .race_dash import render_race_dash
from .health_monitor import render_health_monitor
from .data_analytics import render_data_analytics
from .diagnostics import render_diagnostics
from .sidebar import render_sidebar

__all__ = [
    "render_cockpit",
    "render_race_dash",
    "render_health_monitor",
    "render_data_analytics",
    "render_diagnostics",
    "render_sidebar",
]
