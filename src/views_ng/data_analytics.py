"""
Data Analytics NiceGUI — sessão selecionável, gráfico Plotly, tabela e export CSV.
Reescrito para corrigir o problema de seleção de sessão que não atualizava.
"""
import pandas as pd
import plotly.express as px
from nicegui import ui

from src.core.datalogger import DataLogger
from src.persistence.reader import buscar_sessoes_logs, buscar_logs_sessao, buscar_historico_zero_cem


class DataAnalyticsView:
    """Data Analytics — sessões gravadas, gráficos e export."""

    def __init__(self, logger: DataLogger):
        self._logger = logger
        self._sessao_atual: str | None = None
        self._chart_col    = None
        self._table_col    = None
        self._vars_select  = None
        self._df           = pd.DataFrame()
        self._eixo_x       = ""
        self._vars_disp: list = []
        self._build()

    def _build(self):
        ui.label("Data Analysis — Datalogger Sessions").style(
            "font-size:1rem;font-weight:700;color:#e0e0e0;margin-bottom:16px;"
        )

        sessoes = buscar_sessoes_logs()

        if not sessoes:
            ui.html("""
            <div style="background:rgba(33,150,243,.10);border:1px solid rgba(33,150,243,.3);
                        border-radius:10px;padding:14px 16px;font-size:.85rem;color:#90caf9;">
              No sessions recorded yet. Go to the sidebar and click <strong>&#9654; Start Datalogger</strong>.
            </div>
            """, sanitize=False)
        else:
            ui.label("Dynamic Variable Comparison").style(
                "font-size:1.05rem;font-weight:700;color:#e0e0e0;margin-bottom:8px;"
            )

            # ── Session selector ──────────────────────────────────────────────
            ui.select(
                options=sessoes,
                value=sessoes[0],
                label="Select Session",
                on_change=lambda e: self._on_session_change(e.value),
            ).classes("w-full").style("font-size:.85rem;margin-bottom:12px;")

            # ── Variable selector ─────────────────────────────────────────────
            self._vars_select = ui.select(
                options=[],
                multiple=True,
                value=[],
                label="Select variables to plot",
                on_change=lambda e: self._redraw_chart(list(e.value)),
            ).classes("w-full").style("font-size:.85rem;margin-bottom:12px;")

            # ── Chart area ────────────────────────────────────────────────────
            self._chart_col = ui.column().classes("w-full")

            ui.separator().style("border-color:rgba(255,255,255,.08);margin:14px 0;")

            # ── Table area ────────────────────────────────────────────────────
            self._table_col = ui.column().classes("w-full")

            # Load first session
            self._on_session_change(sessoes[0])

        # ── 0-100 history ─────────────────────────────────────────────────────
        ui.separator().style("border-color:rgba(255,255,255,.08);margin:16px 0;")
        ui.label("0-100 km/h Test History").style(
            "font-size:1.05rem;font-weight:700;color:#e0e0e0;margin-bottom:8px;"
        )
        self._build_0100_table()

    # ── Session change ────────────────────────────────────────────────────────

    def _on_session_change(self, sessao: str):
        """Carrega nova sessão e atualiza chart + tabela."""
        self._sessao_atual = sessao

        # Loading indicator
        self._chart_col.clear()
        with self._chart_col:
            with ui.row().classes("items-center gap-2"):
                ui.spinner(size="sm")
                ui.label(f"Loading {sessao}...").style("font-size:.82rem;color:#9e9e9e;")

        # Load data (can be slow for large sessions)
        df = buscar_logs_sessao(sessao)
        self._df = df

        if df.empty:
            self._chart_col.clear()
            with self._chart_col:
                ui.html('<div style="color:#ffea00;font-size:.85rem;">Session is empty.</div>',
                        sanitize=False)
            self._table_col.clear()
            return

        # Prepare X axis
        if "timestamp" in df.columns:
            df["timestamp_dt"] = pd.to_datetime(df["timestamp"])
            self._eixo_x = "timestamp_dt"
        else:
            df["_idx"] = range(len(df))
            self._eixo_x = "_idx"

        # Available variables
        excluir = {"id", "sessao_id", "timestamp", "fuel_system_status",
                   "timestamp_dt", "_idx"}
        self._vars_disp = [c for c in df.columns if c not in excluir]

        # Update variable selector
        default = [v for v in ["rpm", "throttle", "boost"] if v in self._vars_disp]
        if self._vars_select is not None:
            self._vars_select.options = self._vars_disp
            self._vars_select.value   = default
            self._vars_select.update()

        self._redraw_chart(default)
        self._redraw_table()

    # ── Chart ─────────────────────────────────────────────────────────────────

    def _redraw_chart(self, selected: list):
        if self._chart_col is None:
            return
        self._chart_col.clear()
        with self._chart_col:
            if not selected:
                ui.label("Select at least one variable to view the graph.").style(
                    "font-size:.85rem;color:#9e9e9e;"
                )
                return

            df = self._df
            if df.empty:
                return

            if len(df) >= 4999:
                ui.html("""<div style="background:rgba(255,145,0,.12);border:1px solid rgba(255,145,0,.3);
                            border-radius:8px;padding:8px 14px;font-size:.82rem;color:#ffcc80;margin-bottom:8px;">
                            Large session — showing up to 5,000 points.</div>""", sanitize=False)

            df_m = df.melt(id_vars=[self._eixo_x], value_vars=selected)
            fig  = px.line(
                df_m, x=self._eixo_x, y="value",
                facet_row="variable", color="variable",
                title=f"Telemetry — {self._sessao_atual}",
                template="plotly_dark",
                labels={"value": "Value", "variable": "Sensor", "timestamp_dt": "Time"},
            )
            altura = max(400, 200 * len(selected))
            fig.update_layout(
                height=altura,
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#e0e0e0"),
                showlegend=False,
                hovermode="x unified",
                margin=dict(l=20, r=20, t=50, b=20),
            )
            fig.update_yaxes(matches=None, showticklabels=True)
            fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
            ui.plotly(fig).classes("w-full")

    # ── Table ─────────────────────────────────────────────────────────────────

    def _redraw_table(self):
        if self._table_col is None:
            return
        self._table_col.clear()
        with self._table_col:
            df = self._df
            if df.empty:
                return

            ui.label(f"Raw Data — {self._sessao_atual}").style(
                "font-size:.95rem;font-weight:700;color:#e0e0e0;margin-bottom:8px;"
            )

            df_show = df.drop(columns=["timestamp_dt", "_idx"], errors="ignore")
            cols    = [{"name": c, "label": c, "field": c, "sortable": True}
                       for c in df_show.columns]
            rows    = df_show.head(500).to_dict("records")
            row_key = "id" if "id" in df_show.columns else cols[0]["name"]

            ui.table(columns=cols, rows=rows, row_key=row_key).classes("w-full").style(
                "font-size:.78rem;"
            )
            ui.label(f"{len(df):,} records | showing up to 500 in table").style(
                "font-size:.72rem;color:#555;margin-top:4px;"
            )

            csv = df_show.to_csv(index=False).encode("utf-8")
            fname = f"telemetry_{self._sessao_atual}.csv".replace(" ", "_").replace("/", "-")
            ui.button(
                "Export Session Data (.csv)",
                on_click=lambda: ui.download(csv, fname),
            ).props("no-caps outline").style(
                "color:#ff9100;border-color:#ff9100;margin-top:8px;"
            )

    # ── 0-100 table ───────────────────────────────────────────────────────────

    def _build_0100_table(self):
        df0 = buscar_historico_zero_cem()
        if df0.empty:
            ui.label("No 0-100 km/h tests recorded yet.").style(
                "font-size:.85rem;color:#9e9e9e;"
            )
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

        melhor = df0["delta_segundos"].min()
        ui.html(
            f'<div style="background:rgba(46,125,50,.18);border:1px solid rgba(76,175,80,.5);'
            f'border-radius:8px;padding:10px 14px;color:#a5d6a7;font-weight:600;margin-top:8px;">'
            f'Best time: <strong>{melhor:.3f}s</strong></div>',
            sanitize=False,
        )
        csv = df0.to_csv(index=False).encode("utf-8")
        ui.button(
            "Export 0-100 History (.csv)",
            on_click=lambda: ui.download(csv, "history_0_100.csv"),
        ).props("no-caps outline").style("color:#ff9100;border-color:#ff9100;margin-top:8px;")
