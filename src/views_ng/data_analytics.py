"""Data Analytics — Interactive Telemetry Studio, Multi-Axis Synced Stripcharts, 2D Maps, KPI Summary, and Session Management."""
import contextlib
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px
from nicegui import ui

from src.core.datalogger import DataLogger
from src.persistence.reader import (
    buscar_sessoes_logs,
    buscar_logs_sessao,
    buscar_historico_zero_cem,
    obter_stats_banco,
)
from src.persistence.writer import excluir_sessao, limpar_todo_banco

# ── Sensor Metadata (Units, Groups, and High-Contrast Color Palette) ──────────
SENSOR_METADATA = {
    "rpm": {
        "name": "RPM",
        "unit": "rpm",
        "group": "engine",
        "color": "#ff3b30",  # Vibrant Red
    },
    "velocidade": {
        "name": "Speed",
        "unit": "km/h",
        "group": "engine",
        "color": "#00e5ff",  # Electric Cyan
    },
    "throttle": {
        "name": "Throttle (TPS)",
        "unit": "%",
        "group": "control",
        "color": "#00e676",  # Neon Green
    },
    "engine_load": {
        "name": "Engine Load",
        "unit": "%",
        "group": "engine",
        "color": "#aeea00",  # Lime
    },
    "boost": {
        "name": "Boost Pressure",
        "unit": "bar",
        "group": "control",
        "color": "#ff9100",  # Orange
    },
    "coolant_temp": {
        "name": "Coolant Temp",
        "unit": "°C",
        "group": "engine",
        "color": "#2979ff",  # Blue
    },
    "oil_temp": {
        "name": "Oil Temp",
        "unit": "°C",
        "group": "control",
        "color": "#ff6d00",  # Amber
    },
    "iat": {
        "name": "Intake Temp (IAT)",
        "unit": "°C",
        "group": "control",
        "color": "#00b0ff",  # Light Blue
    },
    "catalyst_temp": {
        "name": "Catalyst Temp",
        "unit": "°C",
        "group": "engine",
        "color": "#d500f9",  # Purple
    },
    "ambient_temp": {
        "name": "Ambient Temp",
        "unit": "°C",
        "group": "control",
        "color": "#1de9b6",  # Teal
    },
    "timing_advance": {
        "name": "Timing Advance",
        "unit": "°",
        "group": "engine",
        "color": "#ffd600",  # Yellow
    },
    "fuel_rail_pressure": {
        "name": "Fuel Rail Pressure",
        "unit": "bar",
        "group": "control",
        "color": "#ffab00",  # Gold
    },
    "lambda_calculado": {
        "name": "Lambda (AFR)",
        "unit": "λ",
        "group": "control",
        "color": "#e040fb",  # Magenta
    },
    "stft": {
        "name": "Short Term Fuel Trim",
        "unit": "%",
        "group": "control",
        "color": "#b388ff",  # Lavender
    },
    "ltft": {
        "name": "Long Term Fuel Trim",
        "unit": "%",
        "group": "control",
        "color": "#8c9eff",  # Indigo
    },
    "voltagem": {
        "name": "Battery Voltage",
        "unit": "V",
        "group": "control",
        "color": "#ffff00",  # Neon Yellow
    },
}

# ── Thematic Telemetry Presets ────────────────────────────────────────────────
PRESETS = {
    "performance": {
        "label": "🏎️ Performance & Turbo",
        "vars": ["rpm", "velocidade", "throttle", "boost"],
        "desc": "Acceleration, gear shifts, and turbo spool-up analysis",
    },
    "fuel": {
        "label": "⛽ Fuel & Injection",
        "vars": ["engine_load", "throttle", "lambda_calculado", "stft"],
        "desc": "Air/fuel ratio, lambda curve, and ECU fuel trim corrections",
    },
    "thermal": {
        "label": "🌡️ Thermal Stress",
        "vars": ["coolant_temp", "oil_temp", "iat", "catalyst_temp"],
        "desc": "Cooling efficiency, oil temperature, and heat soak monitoring",
    },
    "ignition": {
        "label": "⚡ Ignition & Load",
        "vars": ["rpm", "engine_load", "timing_advance", "boost"],
        "desc": "Spark advance under boost and engine load mapping",
    },
    "all": {
        "label": "📊 General Overview",
        "vars": ["rpm", "velocidade", "boost", "coolant_temp"],
        "desc": "Core unified powertrain telemetry metrics",
    },
}


class DataAnalyticsView:
    """Data Analytics — Interactive Telemetry Studio."""

    def __init__(self, logger: DataLogger):
        self._logger = logger
        self._sessao_atual: str | None = None
        self._ghost_sessao: str | None = None
        self._modo_eixo_x: str = "timestamp"   # "timestamp" or "elapsed"
        self._modo_layout: str = "synced"      # "synced" (2 MoTeC panels) or "single" (overlaid)
        self._active_preset: str = "performance"

        self._df = pd.DataFrame()
        self._df_ghost = pd.DataFrame()

        self._vars_disp: list = []
        self._selected_vars: list = PRESETS["performance"]["vars"]

        # UI Components
        self._kpi_row = None
        self._axis_badges_container = None
        self._chart_container = None
        self._maps_container = None
        self._table_container = None
        self._zero100_container = None
        self._ghost_select = None
        self._vars_select = None
        self._axis_toggle = None
        self._layout_toggle = None

        self._root_col = ui.column().classes("w-full").style("gap:16px;")
        self._build()

    def _build(self):
        self._root_col.clear()
        with self._root_col:
            self._render_view()

    def _render_view(self):
        # ── 1. Header & Database Metrics ─────────────────────────────────────
        stats = obter_stats_banco()
        size_str = (
            f"{stats['tamanho_mb'] / 1024:.2f} GB"
            if stats["tamanho_mb"] >= 1000
            else f"{stats['tamanho_mb']:.1f} MB"
        )

        with ui.row().classes("w-full justify-between items-center").style("margin-bottom:8px;"):
            with ui.column().style("gap:2px;"):
                ui.label("Data Analytics & Telemetry Studio").style(
                    "font-size:1.25rem;font-weight:800;color:#ffffff;letter-spacing:-0.5px;"
                )
                ui.label("Advanced multi-variable telemetry, 2D correlations, and session comparison").style(
                    "font-size:0.8rem;color:#8e8e93;"
                )

            with ui.row().classes("items-center gap-2"):
                ui.html(f"""
                <div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);
                            border-radius:8px;padding:5px 12px;font-size:0.75rem;color:#aaa;display:flex;align-items:center;gap:8px;">
                  <span>DB: <strong style="color:#ff9100;">{size_str}</strong></span>
                  <span style="opacity:0.4;">|</span>
                  <span>{stats['total_linhas']:,} pts</span>
                  <span style="opacity:0.4;">|</span>
                  <span>{stats['total_sessoes']} sessions</span>
                </div>
                """, sanitize=False)

                ui.button(
                    icon="cleaning_services",
                    on_click=self._confirm_purge_db,
                ).props("flat dense round color=grey-7").tooltip("Purge and optimize database (VACUUM)").style(
                    "font-size:.85rem;padding:6px;"
                )

        sessoes = buscar_sessoes_logs()

        if not sessoes:
            ui.html("""
            <div style="background:rgba(33,150,243,.10);border:1px solid rgba(33,150,243,.3);
                        border-radius:12px;padding:18px 20px;font-size:.88rem;color:#90caf9;margin-top:12px;">
              🏎️ <strong>No telemetry sessions recorded yet.</strong><br>
              Start the datalogger in the sidebar or complete a run to begin recording telemetry data.
            </div>
            """, sanitize=False)
            return

        # ── 2. Session Control & Display Mode Bar ────────────────────────────
        with ui.card().classes("w-full").style(
            "background:rgba(18,20,26,0.9);border:1px solid rgba(255,255,255,0.08);border-radius:12px;padding:14px 18px;"
        ):
            with ui.row().classes("w-full items-center gap-3"):
                # Primary Session Selector
                ui.select(
                    options=sessoes,
                    value=sessoes[0],
                    label="Active Session",
                    on_change=lambda e: self._on_session_change(e.value),
                ).classes("flex-1").style("font-size:.85rem;")

                ui.button(
                    icon="delete_outline",
                    on_click=self._confirm_delete_session,
                ).props("flat dense round color=red-4").tooltip("Delete this session").style(
                    "font-size:.9rem;padding:6px;"
                )

                # Ghost Session Selector (Comparison)
                ghost_opts = ["(None - Solo)"] + sessoes
                self._ghost_select = ui.select(
                    options=ghost_opts,
                    value="(None - Solo)",
                    label="Compare with Session (Ghost)",
                    on_change=lambda e: self._on_ghost_change(e.value),
                ).classes("flex-1").style("font-size:.85rem;")

                # Layout Mode Toggle: 2 Synced Panels vs Single Overlaid Panel
                with ui.row().classes("items-center gap-1").style("background:rgba(255,255,255,0.04);border-radius:8px;padding:4px 8px;"):
                    ui.label("Layout:").style("font-size:.75rem;color:#888;")
                    self._layout_toggle = ui.toggle(
                        {"synced": "📑 2 Panels (MoTeC)", "single": "📊 Overlaid"},
                        value=self._modo_layout,
                        on_change=lambda e: self._on_layout_mode_change(e.value),
                    ).props("dense no-caps toggle-color=amber-9").style("font-size:.75rem;")

                # Time Base X-Axis Toggle
                with ui.row().classes("items-center gap-1").style("background:rgba(255,255,255,0.04);border-radius:8px;padding:4px 8px;"):
                    ui.label("Time:").style("font-size:.75rem;color:#888;")
                    self._axis_toggle = ui.toggle(
                        {"timestamp": "Clock Time", "elapsed": "Elapsed Sec (0s+)"},
                        value=self._modo_eixo_x,
                        on_change=lambda e: self._on_axis_mode_change(e.value),
                    ).props("dense no-caps toggle-color=amber-9").style("font-size:.75rem;")

        # ── 3. Session KPI Summary Cards ──────────────────────────────────────
        self._kpi_row = ui.row().classes("w-full gap-3").style("margin:4px 0;")

        # ── 4. Telemetry Presets & Variables ──────────────────────────────────
        with ui.column().classes("w-full").style("gap:8px;margin-top:4px;"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Telemetry Presets (Quick Layouts)").style(
                    "font-size:0.9rem;font-weight:700;color:#e0e0e0;"
                )
                ui.label("Load pre-aligned sensor packages with matched scales and units").style(
                    "font-size:0.75rem;color:#777;"
                )

            with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                for p_key, p_data in PRESETS.items():
                    ui.button(
                        p_data["label"],
                        on_click=lambda k=p_key: self._apply_preset(k),
                    ).props("no-caps dense outline").classes("text-caption").tooltip(p_data["desc"]).style(
                        "border-radius:8px;font-size:.8rem;padding:4px 12px;border-color:rgba(255,255,255,0.15);"
                    )

                ui.button(
                    "🛠️ Custom",
                    on_click=lambda: self._apply_preset("custom"),
                ).props("no-caps dense outline").classes("text-caption").tooltip("Custom sensor selection").style(
                    "border-radius:8px;font-size:.8rem;padding:4px 12px;border-color:rgba(255,255,255,0.15);"
                )

            # Multivariable Dropdown for Fine-Grained Adjustments
            self._vars_select = ui.select(
                options=[],
                multiple=True,
                value=[],
                label="Active Sensors on Chart",
                on_change=lambda e: self._on_variables_change(list(e.value)),
            ).classes("w-full").style("font-size:.85rem;margin-top:4px;")

        # ── 5. Studio Tabs ───────────────────────────────────────────────────
        with ui.tabs().classes("w-full").style("margin-top:12px;border-bottom:1px solid rgba(255,255,255,0.08);") as tabs:
            tab_telemetry = ui.tab("📈 Synced Telemetry")
            tab_maps      = ui.tab("🎯 2D Maps & Spool")
            tab_table     = ui.tab("📋 Raw Data & CSV")
            tab_zero100   = ui.tab("⏱️ 0-100 km/h Tests")

        with ui.tab_panels(tabs, value=tab_telemetry).classes("w-full").style("background:transparent;padding:12px 0;"):
            with ui.tab_panel(tab_telemetry):
                # Visual Axis Guide Badges
                self._axis_badges_container = ui.row().classes("w-full flex-wrap gap-2 items-center").style("margin-bottom:8px;")
                # Master Plotly Chart Container
                self._chart_container = ui.column().classes("w-full")

            with ui.tab_panel(tab_maps):
                self._maps_container = ui.column().classes("w-full")

            with ui.tab_panel(tab_table):
                self._table_container = ui.column().classes("w-full")

            with ui.tab_panel(tab_zero100):
                self._zero100_container = ui.column().classes("w-full")
                self._build_0100_tab()

        # Trigger initial session load
        self._on_session_change(sessoes[0])

    # ── Session & Data Handling ───────────────────────────────────────────────

    def _on_session_change(self, sessao: str):
        self._sessao_atual = sessao

        if self._chart_container:
            self._chart_container.clear()
            with self._chart_container:
                with ui.row().classes("items-center gap-2"):
                    ui.spinner(size="sm", color="amber")
                    ui.label(f"Loading session {sessao}...").style("font-size:.82rem;color:#9e9e9e;")

        df = buscar_logs_sessao(sessao)
        self._df = df

        if df.empty:
            if self._chart_container:
                self._chart_container.clear()
                with self._chart_container:
                    ui.html('<div style="color:#ffea00;font-size:.85rem;">Session has no records in database.</div>', sanitize=False)
            if self._kpi_row:
                self._kpi_row.clear()
            if self._axis_badges_container:
                self._axis_badges_container.clear()
            return

        self._preparar_dataframe(self._df)

        # Update available variables
        exclude_cols = {
            "id", "sessao_id", "timestamp", "timestamp_dt", "_idx", "_elapsed_s",
            "fuel_system_status", "maf", "hp_estimado",
            "distance_traveled", "engine_run_time", "o2_voltage"
        }
        self._vars_disp = [c for c in df.columns if c not in exclude_cols and c in SENSOR_METADATA]

        if self._vars_select is not None:
            opts = {c: f"{SENSOR_METADATA.get(c, {}).get('name', c)} ({SENSOR_METADATA.get(c, {}).get('unit', '')})"
                    for c in self._vars_disp}
            self._vars_select.options = opts
            self._selected_vars = [v for v in self._selected_vars if v in self._vars_disp]
            if not self._selected_vars:
                self._selected_vars = [v for v in PRESETS["performance"]["vars"] if v in self._vars_disp]
            self._vars_select.value = self._selected_vars
            self._vars_select.update()

        # Render sections
        self._render_kpis()
        self._redraw_master_chart()
        self._redraw_2d_maps()
        self._redraw_table()

    def _on_ghost_change(self, ghost_val: str):
        if not ghost_val or ghost_val == "(None - Solo)" or ghost_val == self._sessao_atual:
            self._ghost_sessao = None
            self._df_ghost = pd.DataFrame()
        else:
            self._ghost_sessao = ghost_val
            df_g = buscar_logs_sessao(ghost_val)
            if not df_g.empty:
                self._preparar_dataframe(df_g)
                self._df_ghost = df_g
                # When ghost is activated, auto-switch to elapsed seconds to sync curves
                self._modo_eixo_x = "elapsed"
                if hasattr(self, "_axis_toggle") and self._axis_toggle:
                    self._axis_toggle.value = "elapsed"
            else:
                self._df_ghost = pd.DataFrame()

        self._redraw_master_chart()

    def _on_layout_mode_change(self, mode: str):
        self._modo_layout = mode
        self._redraw_master_chart()

    def _on_axis_mode_change(self, mode: str):
        self._modo_eixo_x = mode
        self._redraw_master_chart()

    def _apply_preset(self, preset_key: str):
        self._active_preset = preset_key
        if preset_key in PRESETS:
            target_vars = [v for v in PRESETS[preset_key]["vars"] if v in self._vars_disp]
            self._selected_vars = target_vars
            if self._vars_select:
                self._vars_select.value = target_vars
                self._vars_select.update()
            self._redraw_master_chart()

    def _on_variables_change(self, vars_list: list):
        self._selected_vars = vars_list
        self._redraw_master_chart()

    def _preparar_dataframe(self, df: pd.DataFrame):
        if "timestamp" in df.columns:
            df["timestamp_dt"] = pd.to_datetime(df["timestamp"])
            t0 = df["timestamp_dt"].iloc[0]
            df["_elapsed_s"] = (df["timestamp_dt"] - t0).dt.total_seconds()
        else:
            df["_idx"] = range(len(df))
            df["_elapsed_s"] = df["_idx"] * 0.1

    # ── 3. Session KPI Summary Cards ──────────────────────────────────────────

    def _render_kpis(self):
        if self._kpi_row is None or self._df.empty:
            return

        df = self._df
        self._kpi_row.clear()

        # Maximum and average calculations
        v_max = df["velocidade"].max() if "velocidade" in df.columns and not df["velocidade"].dropna().empty else 0.0
        rpm_max = df["rpm"].max() if "rpm" in df.columns and not df["rpm"].dropna().empty else 0.0
        boost_max = df["boost"].max() if "boost" in df.columns and not df["boost"].dropna().empty else 0.0

        oil_max = df["oil_temp"].max() if "oil_temp" in df.columns and not df["oil_temp"].dropna().empty else None
        coolant_max = df["coolant_temp"].max() if "coolant_temp" in df.columns and not df["coolant_temp"].dropna().empty else None
        iat_max = df["iat"].max() if "iat" in df.columns and not df["iat"].dropna().empty else None

        # Duration
        dur_str = "—"
        if "_elapsed_s" in df.columns and len(df) > 1:
            total_sec = int(df["_elapsed_s"].iloc[-1])
            m = total_sec // 60
            s = total_sec % 60
            dur_str = f"{m:02d}m {s:02d}s"

        temps_str = ""
        if oil_max is not None and pd.notna(oil_max):
            temps_str += f"Oil: <strong>{oil_max:.0f}°C</strong> &nbsp;"
        if coolant_max is not None and pd.notna(coolant_max):
            temps_str += f"Coolant: <strong>{coolant_max:.0f}°C</strong> &nbsp;"
        if iat_max is not None and pd.notna(iat_max):
            temps_str += f"IAT: <strong>{iat_max:.0f}°C</strong>"
        if not temps_str:
            temps_str = "—"

        cards_data = [
            {"title": "TOP SPEED", "val": f"{v_max:.1f} <span style='font-size:0.8rem;color:#888;'>km/h</span>", "color": "#00e5ff"},
            {"title": "PEAK RPM", "val": f"{rpm_max:,.0f} <span style='font-size:0.8rem;color:#888;'>RPM</span>", "color": "#ff3b30"},
            {"title": "PEAK BOOST", "val": f"{boost_max:.2f} <span style='font-size:0.8rem;color:#888;'>bar</span>", "color": "#ff9100"},
            {"title": "PEAK TEMPS", "val": temps_str, "color": "#2979ff"},
            {"title": "DURATION & SAMPLES", "val": f"{dur_str} <span style='font-size:0.8rem;color:#888;'>({len(df):,} pts)</span>", "color": "#00e676"},
        ]

        with self._kpi_row:
            for c in cards_data:
                ui.html(f"""
                <div style="flex:1;min-width:180px;background:rgba(20,24,33,0.85);border:1px solid rgba(255,255,255,0.06);
                            border-top:2px solid {c['color']};border-radius:10px;padding:12px 14px;box-shadow:0 4px 12px rgba(0,0,0,0.3);">
                  <div style="font-size:0.68rem;font-weight:700;color:#8e8e93;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;">
                    {c['title']}
                  </div>
                  <div style="font-size:1.15rem;font-weight:800;color:#ffffff;line-height:1.2;">
                    {c['val']}
                  </div>
                </div>
                """, sanitize=False)

    # ── 4. Master Chart with Dedicated Colored Axes (MoTeC Style) ─────────────

    def _render_axis_guide_badges(self, vars_assignment: list):
        """Renders badges above the chart mapping each sensor explicitly to its axis and color."""
        if self._axis_badges_container is None:
            return

        self._axis_badges_container.clear()
        df = self._df
        with self._axis_badges_container:
            for item in vars_assignment:
                var = item["var"]
                meta = item["meta"]
                axis_label = item["axis_label"]
                color = meta["color"]

                min_val, max_val = "—", "—"
                if var in df.columns and not df[var].dropna().empty:
                    s = df[var].dropna()
                    min_val = f"{s.min():.1f}" if s.min() < 100 else f"{s.min():.0f}"
                    max_val = f"{s.max():.1f}" if s.max() < 100 else f"{s.max():.0f}"

                ui.html(f"""
                <div style="display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,0.04);
                            border:1px solid {color}44;border-left:3px solid {color};border-radius:6px;
                            padding:4px 10px;font-size:0.75rem;color:#e0e0e0;">
                  <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:{color};box-shadow:0 0 6px {color};"></span>
                  <strong style="color:#ffffff;">{meta['name']}</strong>
                  <span style="color:{color};font-weight:600;">[{axis_label}]</span>
                  <span style="color:#888;font-size:0.7rem;">({min_val} to {max_val} {meta['unit']})</span>
                </div>
                """, sanitize=False)

    def _redraw_master_chart(self):
        if self._chart_container is None:
            return

        self._chart_container.clear()
        with self._chart_container:
            if not self._selected_vars:
                if self._axis_badges_container:
                    self._axis_badges_container.clear()
                ui.html("""
                <div style="background:rgba(255,255,255,0.04);border-radius:8px;padding:16px;text-align:center;color:#888;font-size:0.85rem;">
                  Select at least one sensor above or choose a Preset to display the graph.
                </div>
                """, sanitize=False)
                return

            df = self._df
            if df.empty:
                return

            # X-Axis
            x_col = "_elapsed_s" if self._modo_eixo_x == "elapsed" else "timestamp_dt"
            x_label = "Elapsed Time (seconds)" if self._modo_eixo_x == "elapsed" else "Time (HH:MM:SS)"

            vars_to_plot = [v for v in self._selected_vars if v in df.columns]
            if not vars_to_plot:
                return

            n_vars = len(vars_to_plot)
            vars_assignment = []

            # ── MODE A: 2 Synchronized Panels (MoTeC / AiM Style) ─────────────
            if self._modo_layout == "synced" and n_vars >= 2:
                n_top = (n_vars + 1) // 2
                vars_top = vars_to_plot[:n_top]
                vars_bot = vars_to_plot[n_top:]

                title_top = "Panel 1 (Upper) — " + " & ".join([SENSOR_METADATA.get(v, {}).get("name", v) for v in vars_top])
                title_bot = "Panel 2 (Lower) — " + " & ".join([SENSOR_METADATA.get(v, {}).get("name", v) for v in vars_bot])

                fig = make_subplots(
                    rows=2, cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.10,
                    subplot_titles=[title_top, title_bot],
                    specs=[[{"secondary_y": True}], [{"secondary_y": True}]]
                )

                # Panel 1 (Upper) Traces & Axes
                for idx, v in enumerate(vars_top):
                    meta = SENSOR_METADATA.get(v, {"name": v, "unit": "", "color": "#00e5ff"})
                    is_sec = (idx > 0)
                    side_name = "▶ Upper Right Axis" if is_sec else "◀ Upper Left Axis"
                    vars_assignment.append({"var": v, "meta": meta, "axis_label": side_name})

                    fig.add_trace(
                        go.Scatter(
                            x=df[x_col], y=df[v],
                            name=f"{meta['name']} ({meta['unit']})",
                            line=dict(color=meta["color"], width=2.4),
                            hovertemplate=f"<b>{meta['name']}</b>: %{{y:.2f}} {meta['unit']}<extra></extra>",
                        ),
                        row=1, col=1, secondary_y=is_sec
                    )

                    fig.update_yaxes(
                        title_text=f"<b>{meta['name']}</b> ({meta['unit']})",
                        title_font=dict(color=meta["color"], size=11),
                        tickfont=dict(color=meta["color"], size=10),
                        gridcolor="rgba(255,255,255,0.06)" if not is_sec else "rgba(0,0,0,0)",
                        zerolinecolor="rgba(255,255,255,0.12)",
                        showticklabels=True,
                        row=1, col=1, secondary_y=is_sec
                    )

                # Panel 2 (Lower) Traces & Axes
                for idx, v in enumerate(vars_bot):
                    meta = SENSOR_METADATA.get(v, {"name": v, "unit": "", "color": "#ff9100"})
                    is_sec = (idx > 0)
                    side_name = "▶ Lower Right Axis" if is_sec else "◀ Lower Left Axis"
                    vars_assignment.append({"var": v, "meta": meta, "axis_label": side_name})

                    fig.add_trace(
                        go.Scatter(
                            x=df[x_col], y=df[v],
                            name=f"{meta['name']} ({meta['unit']})",
                            line=dict(color=meta["color"], width=2.4),
                            hovertemplate=f"<b>{meta['name']}</b>: %{{y:.2f}} {meta['unit']}<extra></extra>",
                        ),
                        row=2, col=1, secondary_y=is_sec
                    )

                    fig.update_yaxes(
                        title_text=f"<b>{meta['name']}</b> ({meta['unit']})",
                        title_font=dict(color=meta["color"], size=11),
                        tickfont=dict(color=meta["color"], size=10),
                        gridcolor="rgba(255,255,255,0.06)" if not is_sec else "rgba(0,0,0,0)",
                        zerolinecolor="rgba(255,255,255,0.12)",
                        showticklabels=True,
                        row=2, col=1, secondary_y=is_sec
                    )

                # Ghost Run Comparison (if active)
                if self._ghost_sessao and not self._df_ghost.empty:
                    df_g = self._df_ghost
                    x_col_g = "_elapsed_s" if self._modo_eixo_x == "elapsed" else "timestamp_dt"

                    for idx, v in enumerate(vars_top):
                        if v in df_g.columns:
                            meta = SENSOR_METADATA.get(v, {"name": v, "unit": "", "color": "#888888"})
                            fig.add_trace(
                                go.Scatter(
                                    x=df_g[x_col_g], y=df_g[v],
                                    name=f"[Ghost] {meta['name']}",
                                    line=dict(color=meta["color"], width=1.8, dash="dash"),
                                    opacity=0.6,
                                    hovertemplate=f"<b>[Ghost] {meta['name']}</b>: %{{y:.2f}} {meta['unit']}<extra></extra>",
                                ),
                                row=1, col=1, secondary_y=(idx > 0)
                            )

                    for idx, v in enumerate(vars_bot):
                        if v in df_g.columns:
                            meta = SENSOR_METADATA.get(v, {"name": v, "unit": "", "color": "#888888"})
                            fig.add_trace(
                                go.Scatter(
                                    x=df_g[x_col_g], y=df_g[v],
                                    name=f"[Ghost] {meta['name']}",
                                    line=dict(color=meta["color"], width=1.8, dash="dash"),
                                    opacity=0.6,
                                    hovertemplate=f"<b>[Ghost] {meta['name']}</b>: %{{y:.2f}} {meta['unit']}<extra></extra>",
                                ),
                                row=2, col=1, secondary_y=(idx > 0)
                            )

                altura_total = 640

            # ── MODE B: Single Overlaid Panel ─────────────────────────────────
            else:
                fig = make_subplots(specs=[[{"secondary_y": True}]])

                v_primary = vars_to_plot[0]
                m_prim = SENSOR_METADATA.get(v_primary, {"name": v_primary, "unit": "", "color": "#ff3b30"})
                vars_assignment.append({"var": v_primary, "meta": m_prim, "axis_label": "◀ Left Axis"})

                fig.add_trace(
                    go.Scatter(
                        x=df[x_col], y=df[v_primary],
                        name=f"{m_prim['name']} ({m_prim['unit']})",
                        line=dict(color=m_prim["color"], width=2.4),
                        hovertemplate=f"<b>{m_prim['name']}</b>: %{{y:.2f}} {m_prim['unit']}<extra></extra>",
                    ),
                    secondary_y=False
                )

                fig.update_yaxes(
                    title_text=f"<b>{m_prim['name']}</b> ({m_prim['unit']})",
                    title_font=dict(color=m_prim["color"], size=12),
                    tickfont=dict(color=m_prim["color"], size=11),
                    gridcolor="rgba(255,255,255,0.06)",
                    zerolinecolor="rgba(255,255,255,0.12)",
                    secondary_y=False
                )

                if n_vars > 1:
                    sec_vars = vars_to_plot[1:]
                    m_sec_first = SENSOR_METADATA.get(sec_vars[0], {"name": sec_vars[0], "unit": "", "color": "#00e5ff"})

                    for v in sec_vars:
                        m = SENSOR_METADATA.get(v, {"name": v, "unit": "", "color": "#00e5ff"})
                        vars_assignment.append({"var": v, "meta": m, "axis_label": "Right Axis ▶"})
                        fig.add_trace(
                            go.Scatter(
                                x=df[x_col], y=df[v],
                                name=f"{m['name']} ({m['unit']})",
                                line=dict(color=m["color"], width=2.4),
                                hovertemplate=f"<b>{m['name']}</b>: %{{y:.2f}} {m['unit']}<extra></extra>",
                            ),
                            secondary_y=True
                        )

                    sec_title = f"<b>{m_sec_first['name']}</b> ({m_sec_first['unit']})" if len(sec_vars) == 1 else "Secondary Axis"
                    fig.update_yaxes(
                        title_text=sec_title,
                        title_font=dict(color=m_sec_first["color"], size=12),
                        tickfont=dict(color=m_sec_first["color"], size=11),
                        gridcolor="rgba(0,0,0,0)",
                        zerolinecolor="rgba(255,255,255,0.12)",
                        secondary_y=True
                    )

                altura_total = 520

            # Update Axis Guide Badges
            self._render_axis_guide_badges(vars_assignment)

            # Chart General Layout
            fig.update_layout(
                template="plotly_dark",
                height=altura_total,
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Inter, sans-serif", color="#d1d5db", size=11),
                hovermode="x unified",
                margin=dict(l=35, r=35, t=30, b=30),
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="left",
                    x=0,
                    bgcolor="rgba(0,0,0,0)",
                    font=dict(size=11),
                ),
            )

            # X-Axis & Range Slider
            fig.update_xaxes(
                title_text=x_label,
                gridcolor="rgba(255,255,255,0.06)",
                zerolinecolor="rgba(255,255,255,0.1)",
                rangeslider=dict(
                    visible=(self._modo_layout == "single"),
                    thickness=0.08,
                    bgcolor="rgba(20,24,33,0.6)",
                    bordercolor="rgba(255,255,255,0.1)",
                ),
            )

            ui.plotly(fig).classes("w-full")

            with ui.row().classes("w-full justify-between items-center").style("margin-top:6px;font-size:0.75rem;color:#777;"):
                ui.label("💡 Tip: Axes have identical colors to sensor lines. In 2-panel mode, X-axis zoom and cursor are 100% synchronized.")
                if self._ghost_sessao:
                    ui.html(f"<span style='color:#ff9100;'>⚡ Comparing: Solid Line = {self._sessao_atual} | Dashed Line = {self._ghost_sessao}</span>", sanitize=False)

    # ── 5. 2D Maps & Telemetry Correlations (Spool & Injection) ───────────────

    def _redraw_2d_maps(self):
        if self._maps_container is None:
            return

        self._maps_container.clear()
        with self._maps_container:
            df = self._df
            if df.empty:
                return

            with ui.row().classes("w-full items-center justify-between").style("margin-bottom:8px;"):
                ui.label("Two-Dimensional Analysis & Physical Correlations").style(
                    "font-size:0.95rem;font-weight:700;color:#e0e0e0;"
                )
                ui.label("Turbo spool characteristics and fueling calibration maps").style(
                    "font-size:0.75rem;color:#777;"
                )

            with ui.row().classes("w-full gap-4"):
                # Map 1: Turbo Spool Curve (RPM vs Boost colored by Throttle)
                with ui.column().classes("flex-1").style(
                    "background:rgba(20,24,33,0.5);border:1px solid rgba(255,255,255,0.06);border-radius:12px;padding:12px;"
                ):
                    ui.label("🌪️ Turbo Spool Curve (RPM × Boost)").style(
                        "font-size:0.85rem;font-weight:700;color:#ff9100;margin-bottom:4px;"
                    )
                    if "rpm" in df.columns and "boost" in df.columns:
                        c_var = "throttle" if "throttle" in df.columns else None
                        labels_map = {"rpm": "RPM", "boost": "Boost (bar)"}
                        if c_var:
                            labels_map[c_var] = "Throttle (%)"

                        fig_spool = px.scatter(
                            df,
                            x="rpm",
                            y="boost",
                            color=c_var,
                            template="plotly_dark",
                            color_continuous_scale="Turbo",
                            labels=labels_map,
                        )
                        fig_spool.update_layout(
                            height=360,
                            plot_bgcolor="rgba(0,0,0,0)",
                            paper_bgcolor="rgba(0,0,0,0)",
                            font=dict(family="Inter, sans-serif", color="#d1d5db", size=10),
                            margin=dict(l=20, r=20, t=20, b=20),
                        )
                        fig_spool.update_xaxes(gridcolor="rgba(255,255,255,0.06)")
                        fig_spool.update_yaxes(gridcolor="rgba(255,255,255,0.06)")
                        ui.plotly(fig_spool).classes("w-full")
                    else:
                        ui.label("RPM and Boost sensors required to plot turbo spool curve.").style("font-size:0.8rem;color:#888;")

                # Map 2: Engine Load vs Lambda Mapping (Injection)
                with ui.column().classes("flex-1").style(
                    "background:rgba(20,24,33,0.5);border:1px solid rgba(255,255,255,0.06);border-radius:12px;padding:12px;"
                ):
                    ui.label("⛽ Fueling & Load Map (RPM × Lambda)").style(
                        "font-size:0.85rem;font-weight:700;color:#00e5ff;margin-bottom:4px;"
                    )
                    if "rpm" in df.columns and "lambda_calculado" in df.columns:
                        c_var = "engine_load" if "engine_load" in df.columns else ("throttle" if "throttle" in df.columns else None)
                        labels_map = {"rpm": "RPM", "lambda_calculado": "Lambda (λ)"}
                        if c_var:
                            labels_map[c_var] = "Engine Load (%)"

                        fig_afr = px.scatter(
                            df,
                            x="rpm",
                            y="lambda_calculado",
                            color=c_var,
                            template="plotly_dark",
                            color_continuous_scale="Viridis",
                            labels=labels_map,
                        )
                        fig_afr.update_layout(
                            height=360,
                            plot_bgcolor="rgba(0,0,0,0)",
                            paper_bgcolor="rgba(0,0,0,0)",
                            font=dict(family="Inter, sans-serif", color="#d1d5db", size=10),
                            margin=dict(l=20, r=20, t=20, b=20),
                        )
                        fig_afr.update_xaxes(gridcolor="rgba(255,255,255,0.06)")
                        fig_afr.update_yaxes(gridcolor="rgba(255,255,255,0.06)")
                        ui.plotly(fig_afr).classes("w-full")
                    else:
                        ui.label("RPM and Lambda sensors required to plot fueling map.").style("font-size:0.8rem;color:#888;")

    # ── 6. Raw Data Table & CSV Export ────────────────────────────────────────

    def _redraw_table(self):
        if self._table_container is None:
            return

        self._table_container.clear()
        with self._table_container:
            df = self._df
            if df.empty:
                return

            cols_remover = [
                "id", "sessao_id", "fuel_system_status", "maf", "hp_estimado",
                "distance_traveled", "engine_run_time", "o2_voltage",
                "timestamp_dt", "_idx", "_elapsed_s",
            ]
            df_show = df.drop(columns=cols_remover, errors="ignore").copy()
            if "timestamp" in df_show.columns:
                try:
                    df_show["timestamp"] = pd.to_datetime(df_show["timestamp"]).dt.strftime("%H:%M:%S.%f").str[:-3]
                except Exception:
                    pass

            def _format_header(col_name: str) -> str:
                if col_name == "timestamp":
                    return "Time"
                if col_name in SENSOR_METADATA:
                    m = SENSOR_METADATA[col_name]
                    u = f" ({m['unit']})" if m.get("unit") else ""
                    return f"{m['name']}{u}"
                return col_name.replace("_", " ").title()

            cols = [{"name": c, "label": _format_header(c), "field": c, "sortable": True} for c in df_show.columns]
            rows = df_show.head(500).to_dict("records")
            row_key = cols[0]["name"] if cols else "timestamp"

            ui.table(columns=cols, rows=rows, row_key=row_key).classes("w-full").style(
                "font-size:.78rem;"
            )

            with ui.row().classes("w-full justify-between items-center").style("margin-top:8px;"):
                ui.label(f"{len(df):,} records recorded in this session (showing up to 500 in table)").style(
                    "font-size:.72rem;color:#666;"
                )

                csv = df_show.to_csv(index=False).encode("utf-8")
                fname = f"telemetry_{self._sessao_atual}.csv".replace(" ", "_").replace("/", "-")
                ui.button(
                    "Export Session Data (.csv)",
                    icon="download",
                    on_click=lambda: ui.download(csv, fname),
                ).props("no-caps outline").style(
                    "color:#ff9100;border-color:#ff9100;font-size:0.8rem;"
                )

    # ── 7. 0-100 km/h Test History Tab ────────────────────────────────────────

    def _build_0100_tab(self):
        if not hasattr(self, "_zero100_container") or self._zero100_container is None:
            return

        self._zero100_container.clear()
        with self._zero100_container:
            # Launch Control & Trigger Panel
            with ui.card().classes("w-full").style(
                "background:rgba(20,24,33,0.85);border:1px solid rgba(255,255,255,0.08);border-radius:12px;padding:14px 18px;margin-bottom:12px;"
            ):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                    with ui.column().style("gap:2px;"):
                        ui.label("🏁 0–100 km/h Launch Control & Acceleration").style(
                            "font-size:0.95rem;font-weight:800;color:#ffffff;"
                        )
                        ui.label("Manual triggers to arm, test, or simulate drag pulls on desktop").style(
                            "font-size:0.75rem;color:#888;"
                        )

                    with ui.row().classes("items-center gap-2"):
                        ui.button(
                            "⚡ Arm 0-100 Test",
                            on_click=self._on_armar_0100_tab,
                        ).props("no-caps dense outline").style(
                            "color:#ff9100;border-color:#ff9100;font-size:0.8rem;padding:5px 14px;border-radius:8px;"
                        ).tooltip("Arm timer to trigger automatically on vehicle launch")

                        ui.button(
                            "⏹ Reset",
                            on_click=self._on_resetar_0100_tab,
                        ).props("no-caps dense flat color=grey-6").style(
                            "font-size:0.8rem;padding:5px 10px;"
                        ).tooltip("Reset timer to IDLE")

                        ui.button(
                            "🧪 Simulate Pull",
                            on_click=self._on_simular_0100_tab,
                        ).props("no-caps dense outline").style(
                            "color:#00e5ff;border-color:#00e5ff;font-size:0.8rem;padding:5px 14px;border-radius:8px;"
                        ).tooltip("Simulate a 0-100 km/h acceleration run and save to database")

            df0 = buscar_historico_zero_cem()
            if df0.empty:
                ui.html("""
                <div style="background:rgba(255,255,255,0.03);border:1px dashed rgba(255,255,255,0.12);
                            border-radius:10px;padding:24px;text-align:center;color:#888;font-size:0.85rem;margin-top:8px;">
                  No 0-100 km/h tests recorded yet.<br>
                  Click <strong style="color:#00e5ff;">🧪 Simulate Pull</strong> above to test the system or <strong style="color:#ff9100;">⚡ Arm 0-100 Test</strong> for a track launch.
                </div>
                """, sanitize=False)
                return

            df_d = df0.copy()
            if "delta_segundos" in df_d.columns:
                df_d["delta_segundos"] = df_d["delta_segundos"].apply(lambda x: f"{x:.3f}s")
            if "rpm_medio" in df_d.columns:
                df_d["rpm_medio"] = df_d["rpm_medio"].apply(
                    lambda x: f"{x:.0f}" if pd.notna(x) else "—"
                )
            if "throttle_medio" in df_d.columns:
                df_d["throttle_medio"] = df_d["throttle_medio"].apply(
                    lambda x: f"{x:.1f}%" if pd.notna(x) else "—"
                )
            df_d.columns = ["ID", "Start", "End", "Time (s)", "Avg RPM", "Max Speed (km/h)", "Avg Throttle"]
            cols = [{"name": c, "label": c, "field": c} for c in df_d.columns]
            ui.table(columns=cols, rows=df_d.to_dict("records"), row_key="ID").classes("w-full")

            melhor = df0["delta_segundos"].min() if "delta_segundos" in df0.columns else 0.0

            with ui.row().classes("w-full justify-between items-center").style("margin-top:12px;"):
                ui.html(
                    f'<div style="background:rgba(46,125,50,.18);border:1px solid rgba(76,175,80,.5);'
                    f'border-radius:8px;padding:8px 16px;color:#a5d6a7;font-weight:600;font-size:0.85rem;">'
                    f'🏆 Best Recorded Time: <strong>{melhor:.3f}s</strong></div>',
                    sanitize=False,
                )

                csv = df0.to_csv(index=False).encode("utf-8")
                ui.button(
                    "Export 0-100 History (.csv)",
                    icon="download",
                    on_click=lambda: ui.download(csv, "history_0_100.csv"),
                ).props("no-caps outline").style("color:#ff9100;border-color:#ff9100;font-size:0.8rem;")

    def _on_armar_0100_tab(self):
        if self._logger:
            self._logger.armar_0_100()
            ui.notify("⚡ 0-100 Timer ARMED! Ready for launch.", type="warning", position="top-right")

    def _on_resetar_0100_tab(self):
        if self._logger:
            self._logger.resetar_0_100()
            ui.notify("0-100 Timer reset.", type="info", position="top-right")

    def _on_simular_0100_tab(self):
        if self._logger:
            import random
            delta_sorteado = round(random.uniform(5.05, 5.75), 3)
            self._logger.simular_0_100(delta=delta_sorteado)
            ui.notify(f"🏆 Simulated 0-100 run: {delta_sorteado:.3f}s recorded successfully!", type="positive", position="top-right")
            self._build_0100_tab()

    # ── 8. Database Management Dialogs ────────────────────────────────────────

    def _confirm_delete_session(self):
        if not self._sessao_atual:
            return
        session_id = self._sessao_atual
        pts = len(self._df)
        with ui.dialog() as dialog, ui.card().style(
            "background:#141414;border:1px solid rgba(255,255,255,0.12);color:#e0e0e0;padding:20px;border-radius:12px;min-width:320px;"
        ):
            ui.label("Delete Session?").style("font-size:1rem;font-weight:700;color:#ff5252;margin-bottom:4px;")
            ui.label(
                f"Permanently delete '{session_id}' ({pts:,} records)? This action cannot be undone."
            ).style("font-size:.82rem;color:#9e9e9e;")
            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps").style("color:#888;")
                ui.button("Delete", on_click=lambda: self._do_delete_session(dialog, session_id)).props("flat no-caps").style(
                    "color:#ff5252;font-weight:700;"
                )
        dialog.open()

    def _do_delete_session(self, dialog, session_id: str):
        dialog.close()
        excluir_sessao(session_id)
        ui.notify(f"Session '{session_id}' deleted.", type="info", position="top-right")
        self._build()

    def _confirm_purge_db(self):
        with ui.dialog() as dialog, ui.card().style(
            "background:#141414;border:1px solid rgba(255,255,255,0.12);color:#e0e0e0;padding:20px;border-radius:12px;min-width:340px;"
        ):
            ui.label("Purge Entire Database?").style("font-size:1rem;font-weight:700;color:#ff5252;margin-bottom:4px;")
            ui.label(
                "This will permanently delete all recorded sessions and free up disk space (VACUUM). This action is irreversible."
            ).style("font-size:.82rem;color:#9e9e9e;")
            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancel", on_click=dialog.close).props("flat no-caps").style("color:#888;")
                ui.button("Purge & Reclaim", on_click=lambda: self._do_purge_db(dialog)).props("flat no-caps").style(
                    "color:#ff5252;font-weight:700;"
                )
        dialog.open()

    def _do_purge_db(self, dialog):
        dialog.close()
        ui.notify("Purging database and reclaiming disk space...", type="warning", position="top-right")
        limpar_todo_banco()
        ui.notify("Database successfully purged and reclaimed.", type="positive", position="top-right")
        self._build()
