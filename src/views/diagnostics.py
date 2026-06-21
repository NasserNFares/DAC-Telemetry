import time
import streamlit as st
import pandas as pd
from typing import Dict, Any
import textwrap


# ----------------------------------------------------------------
# SVG Icons
# ----------------------------------------------------------------

_SVG_SCAN = (
    '<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="6" cy="6" r="4.5" stroke="currentColor" stroke-width="1.4"/>'
    '<line x1="9.2" y1="9.2" x2="13" y2="13" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>'
    '</svg>'
)

_SVG_CLEAR = (
    '<svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<rect x="2" y="4" width="10" height="8" rx="1.5" stroke="currentColor" stroke-width="1.4"/>'
    '<path d="M1 4h12" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>'
    '<path d="M5 4V2.5a1 1 0 011-1h2a1 1 0 011 1V4" stroke="currentColor" stroke-width="1.2"/>'
    '<line x1="5.5" y1="7" x2="5.5" y2="10" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>'
    '<line x1="8.5" y1="7" x2="8.5" y2="10" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>'
    '</svg>'
)

_SVG_DTC_ALERT = (
    '<svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M9 1.5L16.5 15H1.5L9 1.5Z" stroke="#ff1744" stroke-width="1.5" stroke-linejoin="round" fill="rgba(255,23,68,0.12)"/>'
    '<line x1="9" y1="7" x2="9" y2="11" stroke="#ff1744" stroke-width="1.6" stroke-linecap="round"/>'
    '<circle cx="9" cy="13.5" r="0.85" fill="#ff1744"/>'
    '</svg>'
)

_SVG_OK = (
    '<svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="9" cy="9" r="7.5" stroke="#2e7d32" stroke-width="1.5" fill="rgba(46,125,50,0.12)"/>'
    '<path d="M5.5 9l2.5 2.5 5-5" stroke="#69ff47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
    '</svg>'
)


def render_diagnostics(estado: Dict[str, Any]) -> None:
    """
    Renders the Diagnostics screen.
    """
    st.markdown("##### OBD-II Diagnostic Module")

    logger = st.session_state.get("logger")
    if not logger:
        st.error("DataLogger not started.")
        return

    # Info banner about CLEAR_DTC behavior
    st.markdown(textwrap.dedent("""
        <div style="background:rgba(33,150,243,0.10); border:1px solid rgba(33,150,243,0.35);
                    border-radius:10px; padding:12px 16px; font-size:.82rem; color:#90caf9;
                    margin-bottom:16px; line-height:1.55;">
            <strong>How CLEAR_DTC works (OBD-II Mode $04):</strong>
            Erases all fault codes and Freeze Frame data from ECU memory.
            Ignition must be <strong>ON</strong> (engine on or off).
            DTCs caused by permanent conditions (e.g. missing catalyst) will
            <strong>return after a complete drive cycle</strong> — this is normal ECU behavior.
        </div>
    """), unsafe_allow_html=True)

    st.write("")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Scan Fault Codes", use_container_width=True):
            with st.spinner("Reading DTCs from ECU..."):
                dtcs = logger.scan_dtc()
                st.session_state["diagnostics_dtcs"] = dtcs
                st.session_state["diagnostics_last_scan"] = time.time()

    with col2:
        if st.button("Clear Codes  (Reset MIL)", type="primary", use_container_width=True):
            with st.spinner("Sending clear command to ECU..."):
                sucesso = logger.clear_dtc()
                if sucesso:
                    st.success("Clear command sent successfully.")
                    st.session_state["diagnostics_dtcs"] = []
                else:
                    st.error("Failed to clear codes. Check connection.")

    st.divider()

    # ---- DTC Results ----
    if "diagnostics_dtcs" in st.session_state:
        dtcs = st.session_state["diagnostics_dtcs"]
        if not dtcs:
            st.markdown(textwrap.dedent(f"""
                <div style="display:flex; align-items:center; gap:10px;
                            background:rgba(46,125,50,0.12); border:1px solid rgba(46,125,50,0.35);
                            border-radius:10px; padding:14px 16px;">
                    {_SVG_OK}
                    <span style="font-size:.9rem; color:#a5d6a7; font-weight:600;">
                        No fault codes found — ECU healthy.
                    </span>
                </div>
            """), unsafe_allow_html=True)
        else:
            st.markdown(textwrap.dedent(f"""
                <div style="display:flex; align-items:center; gap:10px;
                            background:rgba(255,23,68,0.08); border:1px solid rgba(255,23,68,0.35);
                            border-radius:10px; padding:14px 16px; margin-bottom:12px;">
                    {_SVG_DTC_ALERT}
                    <span style="font-size:.9rem; color:#ef9a9a; font-weight:600;">
                        {len(dtcs)} fault code(s) detected
                    </span>
                </div>
            """), unsafe_allow_html=True)

            dtc_data = []
            for dtc in dtcs:
                code    = dtc[0] if isinstance(dtc, tuple) and len(dtc) > 0 else str(dtc)
                desc    = dtc[1] if isinstance(dtc, tuple) and len(dtc) > 1 else "Description unavailable"
                dtc_data.append({"DTC Code": code, "Description": desc})

            df = pd.DataFrame(dtc_data)
            st.dataframe(df, use_container_width=True, hide_index=True)

            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Export DTCs (.csv)",
                data=csv,
                file_name="dtc_report.csv",
                mime="text/csv",
            )
    else:
        st.caption("No scan performed this session. Click 'Scan Fault Codes' to begin.")
