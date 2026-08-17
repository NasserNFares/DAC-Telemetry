# DAQ Telemetry — Automotive Telemetry System

Real-time automotive telemetry dashboard built for a 2024 Volkswagen Jetta GLI (EA888 Gen.3 2.0 TSI). Reads live data from the ECU via OBD-II, persists it locally in SQLite, and displays it on an interactive dashboard.

---

## Overview

The system is structured in three layers:

- **DAQ (Data Acquisition)** — A background thread polls the OBD-II adapter at 10 Hz using the `python-obd` library. PIDs are read with a tiered priority strategy: critical sensors (RPM, speed, MAF, throttle) every cycle; secondary sensors (fuel trims, timing, voltage) every 5 cycles; thermal sensors (temperatures, run time) every 20 cycles.

- **Persistence** — Telemetry data is accumulated in a batch buffer and flushed to a local SQLite database every ~5 seconds. The 0–100 km/h timer results are written immediately on completion.

- **Dashboard** — 5 screens available in both frontends:
  - **Cockpit** — Speed gauge (SVG), RPM shift light bar, throttle position, and secondary metrics.
  - **Race Dash** — Raw live values for track use.
  - **Health Monitor** — Thermal bars (oil, coolant, IAT, catalyst), fuel trim indicators (STFT/LTFT), and a pre-track readiness checklist.
  - **Data Analytics** — Session selector, interactive Plotly charts with multi-variable overlay, raw data table, and CSV export.
  - **Diagnostics** — DTC scan (OBD-II Mode $04), fault code table with descriptions, MIL reset, and CSV export.

---

## Features

- Live OBD-II data at 10 Hz via ELM327 adapter (Bluetooth Classic or BLE via `ble-serial`)
- Automatic 0–100 km/h timer using a finite state machine — arms on throttle input, starts on launch, records on target speed
- Virtual HP estimate derived from MAF (g/s) using an empirical ratio for turbocharged DI engines
- Boost pressure calculated from MAP sensor reading minus atmospheric reference
- Lambda approximation from the wideband O2 sensor (Bosch LSU 4.9)
- Batch SQLite persistence with WAL mode for write performance
- Last used port persisted across sessions
- Connection diagnostics panel with BLE bridge detection

---

## Hardware

| Component | Spec |
|-----------|------|
| Vehicle | VW Jetta GLI 2024 |
| Engine | EA888 Gen.3 — 2.0 TSI 230 hp |
| OBD Adapter | Vgate iCar Pro (Bluetooth LE) |
| BLE Bridge | `ble-serial` (macOS virtual serial port) |
| Protocol | ISO 15765-4 CAN (detected automatically) |

---

## Setup

**Requirements:** Python 3.10+, macOS or Linux.

```bash
# Clone and create virtual environment
git clone https://github.com/NasserNFares/TCC.git
cd TCC
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

**Connecting via BLE (Vgate iCar Pro):**

```bash
# 1. Pair the adapter in System Settings → Bluetooth
# 2. Run ble-serial (replace with your adapter MAC address)
ble-serial -d XX:XX:XX:XX:XX:XX

# 3. In the dashboard sidebar, select "Virtual Adapter (ble-serial)" and click Connect
```

---

## Running

There are two available frontends. **NiceGUI is the primary interface** and is actively maintained. The Streamlit version is kept as a legacy fallback.

### ▶ NiceGUI (Primary)

Native desktop app built with [NiceGUI](https://nicegui.io) and pywebview. Opens as a standalone window — no browser needed.

```bash
python app_desktop.py
```

The app also exposes a local server at `http://127.0.0.1:8000` if you prefer to use the browser instead of the native window.

### ▶ Streamlit (Legacy)

Web-based interface. Requires Streamlit to be installed (`pip install streamlit`).

```bash
streamlit run app.py
```

> **Note:** The Streamlit version uses the original `src/views/` module set and is no longer receiving updates. For the latest screens and features, use the NiceGUI version.

---

## Project Structure

```
TCC/
├── app_desktop.py            # Entry point — NiceGUI native desktop app (primary)
├── app.py                    # Entry point — Streamlit web app (legacy)
├── config.py                 # Centralized constants and thresholds
├── requirements.txt
└── src/
    ├── core/
    │   ├── state.py          # Shared memory buffer (thread-safe)
    │   ├── datalogger.py     # Background DAQ thread
    │   ├── obd_manager.py    # Connection lifecycle and port discovery
    │   ├── obd_reader.py     # PID polling with priority tiers
    │   └── cronometro.py     # 0–100 km/h FSM timer
    ├── persistence/
    │   ├── schema.py         # SQLite table definitions
    │   ├── writer.py         # Batch inserts
    │   └── reader.py         # Session queries
    └── views_ng/             # NiceGUI frontend (primary)
        ├── sidebar.py        # Navigation, connection controls, datalogger
        ├── cockpit.py        # Screen 1: Cockpit
        ├── race_dash.py      # Screen 2: Race Dash
        ├── health_monitor.py # Screen 3: Health Monitor
        ├── data_analytics.py # Screen 4: Data Analytics
        └── diagnostics.py   # Screen 5: Diagnostics
```

> The original Streamlit views live in `src/views/` (not shown above) and are used exclusively by `app.py`.

---

## Author

Nasser N. Fares — 2024/2025
