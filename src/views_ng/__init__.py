"""NiceGUI views package."""
from .cockpit import CockpitView
from .race_dash import RaceDashView
from .health_monitor import HealthMonitorView
from .data_analytics import DataAnalyticsView
from .diagnostics import DiagnosticsView
from .sidebar import build_sidebar

__all__ = [
    "CockpitView",
    "RaceDashView",
    "HealthMonitorView",
    "DataAnalyticsView",
    "DiagnosticsView",
    "build_sidebar",
]
