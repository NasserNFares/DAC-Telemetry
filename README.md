# DAQ Telemetry — Automotive Telemetry & Diagnostics System

Desktop automotive data acquisition (DAQ), real-time telemetry, and diagnostics application developed as a Capstone Project (TCC — Information Systems). Built in Python with NiceGUI, it connects to any OBD-II compliant vehicle via an ELM327 adapter (Wi-Fi, Bluetooth Classic, or BLE), persists telemetry sessions locally in SQLite, and provides real-time dashboards and post-drive analytics.

---

## Overview

The system is structured into three decoupled layers running in a single-process, multithreaded desktop architecture:

- **Core / DAQ (`src/core/`)** — A dedicated background thread (`DataLogger`) polls the vehicle's ECU at **10 Hz** through `OBDManager` (`python-obd`). PIDs follow a tiered priority polling strategy:
  - **Fast (10 Hz):** RPM, speed, throttle position, engine load, intake pressure (boost), wideband Lambda ($\lambda$).
  - **Medium (2 Hz):** Timing advance, fuel trims (STFT/LTFT), battery voltage, O2 voltage, fuel rail pressure.
  - **Slow (0.5 Hz):** Coolant, oil, intake air (IAT), ambient, and catalyst temperatures, plus fuel system status.
  - Thread-safe memory sharing is enforced via `threading.Lock`, and hardware access is serialized with a dedicated query mutex to prevent collisions between live polling and on-demand diagnostics.

- **Persistence (`src/persistence/`)** — Uses embedded **SQLite** configured in **WAL (Write-Ahead Logging)** mode for concurrent reads and writes. On-demand telemetry sessions are buffered in memory and flushed in batches (50 samples / ~5 s) to minimize disk I/O. Long sessions use uniform downsampling when queried for charting, and database maintenance routines support per-session deletion and full `VACUUM` compaction.

- **Desktop Interface (`src/views_ng/`)** — Native desktop window powered by **NiceGUI** and **pywebview** (no external browser required), organized into 5 screens:
  - **Cockpit** — SVG speedometer, progressive RPM shift light bar, core metric cards (RPM, engine temp, boost, voltage), throttle bar, and interactive 0–100 km/h Launch Timer controls (Arm, Reset, Simulate).
  - **Race Dash** — High-contrast live grid with advanced parameters (timing advance, wideband Lambda, engine load, voltage, direct fuel rail pressure, boost, and fuel system status).
  - **Health Monitor** — Thermal progress bars (oil, coolant, IAT, catalyst), fuel trim indicators (STFT/LTFT), reference thresholds table, and an automated pre-track readiness checklist.
  - **Data Analytics (Telemetry Studio)** — Post-drive analysis featuring session KPI summary cards, thematic sensor presets, MoTeC-style 2-panel synchronized charts or overlaid mode, **Ghost Session** comparison, 2D physical correlation maps (Turbo Spool & Fueling), raw data table, 0–100 km/h history, CSV export, and storage management.
  - **Diagnostics** — On-demand OBD-II fault code scan (Mode `$03`), MIL / DTC clearing (Mode `$04`), and CSV diagnostic report export.

---

## Key Features

- **Universal OBD-II Support:** Works with OBD-II compliant vehicles via standard ELM327 adapters over **Wi-Fi** (TCP socket), **Bluetooth Classic**, or **Bluetooth LE** (via `ble-serial` virtual serial port).
- **10 Hz Tiered Acquisition:** Prioritizes high-frequency engine dynamics while conserving bus bandwidth on slow-changing thermal sensors.
- **0–100 km/h Acceleration Timer:** Finite State Machine (FSM) supporting automatic and manual arming, launch detection, validation metrics (average RPM, average throttle, peak speed), and immediate persistence.
- **Computed Metrics:** Relative boost pressure derived from MAP minus atmospheric reference, and wideband Lambda ($\lambda$) decoded from `O2_S1_WR_CURRENT`.
- **Configurable UI Refresh Rate:** Independent visual refresh rate slider (0.5–10 Hz) decoupled from the 10 Hz acquisition loop.
- **Last-Port Memory & Diagnostics:** Persists the last successfully used adapter port and monitors virtual BLE bridge availability.

---

## Requirements & Setup

**Requirements:** Python 3.10+, macOS or Linux, and an ELM327-compatible OBD-II adapter.

```bash
# Clone the repository and create a virtual environment
git clone https://github.com/NasserNFares/TCC.git
cd TCC
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Connecting an ELM327 Adapter

- **Wi-Fi Adapter:** Connect your computer to the adapter's Wi-Fi hotspot (default `192.168.0.10:35000`, configurable in `config.py`), select **Wi-Fi Adapter** in the sidebar, and click **Connect**.
- **Bluetooth Classic / USB Serial:** Pair or plug in the adapter, select its serial port (or **Automatic Search**) in the sidebar, and click **Connect**.
- **Bluetooth LE (BLE):** Create a virtual serial bridge using `ble-serial` before connecting:
  ```bash
  ble-serial -d XX:XX:XX:XX:XX:XX
  ```
  Then select **Virtual Adapter (ble-serial)** in the sidebar and click **Connect**.

---

## Running

```bash
python app_desktop.py
```

The application launches in a native desktop window (`1280×800`) via NiceGUI + `pywebview`.

---

## Project Structure

```
TCC/
├── app_desktop.py              # Entry point — NiceGUI native desktop application
├── config.py                   # Centralized constants, network/serial defaults, and thresholds
├── requirements.txt            # Python dependencies
├── DAQTelemetry.spec           # PyInstaller build specification
└── src/
    ├── core/
    │   ├── state.py            # Thread-safe shared memory state (ESTADO_ATUAL + LOCK)
    │   ├── datalogger.py       # Background 10 Hz acquisition & batch persistence orchestrator
    │   ├── obd_manager.py      # ELM327 connection lifecycle (Wi-Fi / Serial / BLE) & DTCs
    │   ├── obd_reader.py       # Tiered priority OBD-II PID polling
    │   └── cronometro.py       # 0–100 km/h acceleration timer (FSM)
    ├── persistence/
    │   ├── _db.py              # SQLite connection factory (WAL mode)
    │   ├── schema.py           # Table definitions and composite indexes
    │   ├── writer.py           # Batch inserts, 0–100 records, session deletion & VACUUM
    │   └── reader.py           # Session queries, downsampling, and DB statistics
    └── views_ng/
        ├── sidebar.py          # Navigation, OBD connection, datalogger & refresh rate controls
        ├── cockpit.py          # Screen 1: Cockpit & 0–100 Launch Timer
        ├── race_dash.py        # Screen 2: Race Dash
        ├── health_monitor.py   # Screen 3: Health Monitor
        ├── data_analytics.py   # Screen 4: Data Analytics (Telemetry Studio)
        └── diagnostics.py      # Screen 5: OBD-II Diagnostics (DTCs)
```

---

## Author

Nasser N. Fares — Capstone Project (TCC), Information Systems
