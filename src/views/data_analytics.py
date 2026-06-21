import streamlit as st
import pandas as pd
import plotly.express as px
from typing import Dict, Any

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.persistence.reader import buscar_sessoes_logs, buscar_logs_sessao, buscar_historico_zero_cem


def render_data_analytics(estado: Dict[str, Any]) -> None:
    """
    Renders the Data Analytics screen.
    """
    st.markdown("##### Data Analysis — Datalogger Sessions")

    # ---- Session Selection ----
    sessoes = buscar_sessoes_logs()
    
    if not sessoes:
        st.info("No sessions recorded yet. Go to the sidebar and click 'Start Datalogger' to record data.")
    else:
        st.subheader("Dynamic Variable Comparison")
        sessao_selecionada = st.selectbox("Select Session:", sessoes)
        
        with st.spinner("Loading session data..."):
            df_sessao = buscar_logs_sessao(sessao_selecionada)
            
        # Warning if session is extremely large
        if len(df_sessao) >= 4999:
            st.warning("Large session detected — displaying up to 5,000 points to preserve performance. Full data can be exported via CSV.")
            
        if df_sessao.empty:
            st.warning("Session is empty or contains no data.")
        else:
            colunas_excluidas = ['id', 'sessao_id', 'timestamp', 'fuel_system_status']
            variaveis_disponiveis = [col for col in df_sessao.columns if col not in colunas_excluidas]
            
            # Format timestamp for X axis
            if 'timestamp' in df_sessao.columns:
                df_sessao['timestamp_dt'] = pd.to_datetime(df_sessao['timestamp'])
                eixo_x = 'timestamp_dt'
            else:
                eixo_x = df_sessao.index

            vars_selecionadas = st.multiselect(
                "Select variables to plot on the graph:",
                options=variaveis_disponiveis,
                default=["rpm", "throttle", "boost"] if all(x in variaveis_disponiveis for x in ["rpm", "throttle", "boost"]) else []
            )

            if vars_selecionadas:
                df_melted = df_sessao.melt(id_vars=[eixo_x], value_vars=vars_selecionadas)
                
                # Plotly Express Line Chart
                fig = px.line(
                    df_melted,
                    x=eixo_x,
                    y="value",
                    facet_row="variable",
                    color="variable",
                    title=f"Telemetry — {sessao_selecionada}",
                    template="plotly_dark",
                    labels={'value': 'Value', 'variable': 'Sensor', 'timestamp_dt': 'Time'}
                )
                
                altura_grafico = max(400, 200 * len(vars_selecionadas))
                
                fig.update_layout(
                    height=altura_grafico,
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#e0e0e0"),
                    showlegend=False,
                    hovermode="x unified",
                    margin=dict(l=20, r=20, t=50, b=20)
                )
                
                fig.update_yaxes(matches=None, showticklabels=True)
                fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
                
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Select at least one variable to view the graph.")

            # ---- Raw Session Logs Table ----
            st.divider()
            st.subheader(f"Raw Data — {sessao_selecionada}")
            
            st.dataframe(df_sessao.drop(columns=['timestamp_dt'], errors='ignore'), use_container_width=True, hide_index=True)

            csv_logs = df_sessao.drop(columns=['timestamp_dt'], errors='ignore').to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Export Session Data (.csv)",
                data=csv_logs,
                file_name=f"telemetry_{sessao_selecionada}.csv".replace(" ", "_").replace("/", "-"),
                mime="text/csv",
            )
            st.caption(f"{len(df_sessao):,} records displayed")

    st.divider()

    # ---- 0-100 History ----
    st.subheader("0-100 km/h Test History")
    df_0100 = buscar_historico_zero_cem()

    if df_0100.empty:
        st.info("No 0-100 km/h tests recorded yet.")
    else:
        df_display = df_0100.copy()
        if "delta_segundos" in df_display.columns:
            df_display["delta_segundos"] = df_display["delta_segundos"].apply(lambda x: f"{x:.3f}s")
        if "rpm_medio" in df_display.columns:
            df_display["rpm_medio"] = df_display["rpm_medio"].apply(
                lambda x: f"{x:.0f}" if pd.notna(x) else "—"
            )
        if "throttle_medio" in df_display.columns:
            df_display["throttle_medio"] = df_display["throttle_medio"].apply(
                lambda x: f"{x:.1f}%" if pd.notna(x) else "—"
            )

        df_display.columns = [
            "ID", "Start", "End", "Time (s)", "Avg RPM", "Max Speed (km/h)", "Avg Throttle"
        ]
        st.dataframe(df_display, use_container_width=True, hide_index=True)

        melhor = df_0100["delta_segundos"].min()
        st.success(f"Best time: **{melhor:.3f}s**")

        csv_0100 = df_0100.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Export 0-100 History (.csv)",
            data=csv_0100,
            file_name="history_0_100.csv",
            mime="text/csv",
        )
