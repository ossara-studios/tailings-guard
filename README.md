# Ossara: closed-loop tailings water management demo

A tailings dam fails because of what happens to the water in and behind it. This demo shows EcoStruxure
Automation Expert (EAE) taking direct control of that water. It acts before a storm instead of alarming
during it, enforces the dam engineer's limits automatically, and asks a person before any unusual move.

**What is in the folder:**
- **A Python model** of a mine's tailings pond:
  - pond water balance and geometry;
  - pore pressure in the dam wall (a labelled stand-in);
  - a 3-pump reclaim station;
  - the plant water tank with its make-up water valve;
  - a contingency pond;
  - fault injection.
- **A forecast optimizer.** Every hour it plans 72 h ahead against 24 possible versions of the weather.
- **The EAE control application**, as 20 function blocks in Structured Text (`eae/fb/`), verified to reproduce
  the Python reference exactly. EAE drives the model over OPC UA (`eae/BUILD_GUIDE.md`).
- **Real weather:** the March 2015 Atacama storm that flooded Copiapó, Tierra Amarilla and Chañaral
  (`docs/WHY_ATACAMA.md`).

Three strategies are compared, all starting at the same 6.0 m pond level:

| Strategy | How it works |
|---|---|
| **Fixed rules** (today's baseline) | Constant pumping. When the 7.5 m alarm sounds, an operator starts a manual drawdown. No other limits. |
| **EAE alone** | EAE holds the pond at 6.0 m with a standard control loop and enforces every limit and interlock. No forecast. |
| **EAE + optimizer** (ours) | The optimizer recommends a pumping plan from the forecast. EAE checks it against the hard limits, applies in-band moves itself and asks the operator for anything outside the band. |

## The results to show

All graphs are already in `results/`; you don't need to run anything to see them.

| Graph | What it shows |
|---|---|
| `results/storm_capacity.png` | **Headline.** The real 2015 storm scaled up until each strategy breaks the limit. Fixed rules survive 173 mm, EAE alone 178 mm, **EAE + optimizer 220 mm**. Only ours survives the 200 mm design storm. |
| `results/strengths_A1_atacama_2015.png` | The **real** March 2015 storm (105 mm): peak level, dam-wall pressure, early warning, water bought |
| `results/strengths_A2_atacama_2015_design.png` | The same storm's real shape, scaled to the 200 mm design storm |
| `results/strengths_S2_extreme_storm.png` | The synthetic 200 mm design storm |
| `results/S2_extreme_storm.png` and the other scenario graphs | The full time series: level, pumping, pore pressure and the dam-inspection band of each strategy |
| `results/overview_hours_above_limit.png` | Hours above the 8.0 m limit in all 16 scenarios |
| `results/summary.md` | Every number in one table (also `.csv` / `.json`) |

### Real March 2015 storm (A1, 105 mm in 48 h)

None of the strategies crosses the limit in this storm, but ours keeps far more margin:

| | Fixed rules | EAE alone | **EAE + optimizer** |
|---|---|---|---|
| Peak pond level (limit 8.0 m) | 7.30 m | 7.20 m | **6.80 m** |
| Hours dam-wall pressure above amber | 132 h | 129 h | **0 h** |
| First dam-inspection request | none | 12 h after the rain starts | **35 h before it** |
| Make-up water bought | 525 m³ | 2,974 m³ | **0 m³** |

### Design storm (A2: 2015 shape scaled to 200 mm; S2 is the synthetic version)

| | Fixed rules | EAE alone | **EAE + optimizer** |
|---|---|---|---|
| Hours above the 8.0 m limit | 74.8 h | 64.2 h | **0 h** |
| Hours dam-wall pressure above red | 126.5 h | 124.9 h | **0 h** |
| First dam-inspection request | none | 9 h after | **54 h before** |

### Faults and people (S2 storm plus one problem; hours above the limit)

| Scenario | Fixed rules | EAE alone | EAE + optimizer |
|---|---|---|---|
| Level sensor freezes (S5) | 180 h | 57 h | **0 h**: frozen value detected in 2 h, the other sensor used |
| Both level signals lost (S6) | 59 h | 57 h | **0 h**: SAFE mode estimates the level from a water balance |
| Two of three pumps trip (S12) | 180 h | 180 h | **0 h** |
| Discharge valve shut (S13) | 63 h | 63 h | **0 h**: overpressure trip; the make-up valve keeps the plant supplied |
| Earthquake 0.15 g (S14) | 59 h | 57 h | **0 h**: Red inspection demanded at once, done within 0.5 h |
| Optimizer crashes (S8) | 59 h | 57 h | 15 h: falls back to EAE level control within 1.1 h |
| Operator answers 24 h late (S9) | 81 h | 57 h | **0 h**; 95 h of overdue inspections flagged |
| Operator rejects the drawdown (S10) | 59 h | 57 h | 48 h: the human decision is respected |
| Forecast misses the storm (S3) | 59 h | 57 h | 58 h: no forecast, no benefit (but no harm) |
| Forecast 24 h late (S4) | 59 h | 57 h | 8 h |

### What it costs, and what it doesn't claim

- **Pump energy:** pumping ahead of a storm uses more of it. In the real 2015 storm, 563 MWh against 334 MWh for
  fixed rules.
- **Water savings:** make-up water differences in a 14-day window mostly come from where the water is stored,
  not from water saved. We do not claim the 2/5/10 % savings from these results.
- **Pore pressure** is a lagged stand-in (pond level, rain infiltration, earthquakes), not a geotechnical model.
- **The inspection score** prioritises surveillance. It is not a liquefaction model, and its weights are
  placeholders for the engineer of record.
- **Pumping capacity** is a hard limit. With a pond normally held at 6.5 m, ours still crosses the limit in the
  200 mm storm (64 h against 138 h; `results/sensitivity.md`).

## Setup and run

### Step 0: install Python (once)

You need **Python 3.9 or newer**. Check in a terminal (Windows: *Command Prompt* or *PowerShell*; macOS:
*Terminal*):

```
python --version        (Windows)
python3 --version       (macOS / Linux)
```

If it's missing or older than 3.9, install it from [python.org/downloads](https://www.python.org/downloads/).
On Windows, tick **"Add python.exe to PATH"** in the installer. On Linux you may also need the venv package
(Debian/Ubuntu: `sudo apt install python3-venv`).

### Option A: one-click scripts

| System | Do this |
|---|---|
| Windows | Unzip the folder, then double-click `run_windows.bat` |
| macOS / Linux | Unzip, open a terminal in the folder, run `sh run_mac_linux.sh` |

The first run creates the virtual environment `.venv` and installs three packages (needs internet once). It then
runs the self-test (about 1 min) and all simulations with the graphs (about 1.5 min). Later runs reuse `.venv`.

### Option B: set up the virtual environment by hand

Open a terminal **in the unzipped `ossara_demo` folder** (the one containing `run_demo.py`), then:

**Windows (Command Prompt or PowerShell)**

```
1. python -m venv .venv
2. .venv\Scripts\activate
3. python -m pip install -r requirements.txt
4. python run_demo.py --selftest
5. python run_demo.py
```

In PowerShell, if step 2 is blocked with "running scripts is disabled", run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activation and call
`.venv\Scripts\python.exe` instead of `python` in steps 3-5.

**macOS / Linux (Terminal)**

```
1. python3 -m venv .venv
2. source .venv/bin/activate
3. python -m pip install -r requirements.txt
4. python run_demo.py --selftest
5. python run_demo.py
```

After step 2 your prompt starts with `(.venv)`. Type `deactivate` to leave it. Next time only steps 2 and 5 are
needed. To start over, delete the `.venv` folder. Step 4 should end with `ALL PASS`.

### All commands

Add these after `python run_demo.py` (venv active), `run_windows.bat` or `sh run_mac_linux.sh`:

| Command | What it does |
|---|---|
| *(nothing)* | all 16 scenarios × 3 strategies, the storm-capacity test, all graphs and `results/summary.md` |
| `A1_atacama_2015` (any scenario name) | just that scenario |
| `--selftest` | 36 checks: water balances, interlocks, pumps and standby, overpressure, make-up valve, approvals, sensor faults, SAFE mode, watchdog, inspections and earthquake, and that the Structured Text in `eae/fb/` reproduces the reference on every scan |
| `--rehearse --live-scenario A2_atacama_2015_design --speed 1200` | live rehearsal: Python model server plus the Python EAE stand-in, one simulated day every 72 s |
| `--model-server --live-scenario A1_atacama_2015` | the Python model as an OPC UA server for the EAE application to drive |
| `--eae-standin` | the Python EAE stand-in against a running model server (fallback if EAE is unavailable) |
| `--compare-eae results/eae_run_<scenario>.csv --live-scenario <scenario>` | PASS/FAIL: does a recorded EAE run match the Python reference? |
| `--opcua-check` | S2 over OPC UA; every scan must match the offline run |
| `--st-check` | every scenario driven by the Structured Text files (about 2 min) |
| `--port-kit` | regenerate the EAE port kit in `eae/` |
| `--sensitivity` | S2 and S11 at operating levels of 5.5, 6.0 and 6.5 m |
| `--weather FILE.csv` | replay any hourly weather record (`hour, rain_mm_h, evap_mm_d`) |

## How it fits together (the live demo)

```
EAE (Soft dPAC)                                           Python model (OPC UA server)
  DataReplay: steps through the weather/demand list  --->  Model.In    the list row, pump and valve commands
  20 function blocks: validation, limits, interlocks,
    approval gate, watchdog, SAFE mode, pump station,
    make-up valve, inspection scheduler              --->  Model.Step  advance 5 minutes
  HMI: overview, approvals, pumps, tank, inspections  <---  Model.Out   instruments (levels, pressures, pumps, tank)
                                                       <---  Model.Rec   the optimizer's recommendation
```

The optimizer never touches equipment. It only sees what EAE publishes, and EAE decides what is applied. The
Python EAE stand-in follows exactly this protocol, so the demo also runs end to end before the EAE application
is finished. Build the EAE side with `eae/BUILD_GUIDE.md`.

**The EAE function blocks**

| Block | What it does |
|---|---|
| LevelSensorCheck, LevelSelect | Bad-quality, range, spike and frozen-value checks on both level transmitters. Use their average, or the higher one if they disagree. |
| SafeModeEstimator | Both level signals lost: estimate the level from a water balance and the rain gauge |
| PiezoCheck | Pore-pressure ratio, with amber and red triggers |
| InflowEstimator | Net inflow from a 12 h least-squares mass balance |
| Watchdog, ModeSelect | Optimizer stale for 2 h: fall back to level control |
| HighLevelInterlock | Above 7.7 m, full pumping; resets at 7.6 m |
| ApprovalGate | Moves more than 0.15 m³/s above demand wait for the operator to approve or reject |
| ContingencyPondGuard, DrawdownGuard, PorePressureGuard | Contingency pond full; maximum drawdown rate (enforced as a flow ceiling); at red, the pond may not rise |
| RampLimiter, PumpInterlocks | Smooth setpoints; dry-run stop |
| PumpStation | 3 pumps (2 duty + 1 standby), lead/lag by run hours, automatic standby start, overpressure trip with HMI reset |
| MakeupValveControl | PI control of the plant water tank, using banked water before bought water |
| InspectionScheduler | 0-100 score from the warning signs (pore pressure and its 24 h rise, beach length, recent and forecast rain, loading, sensor health). Earthquake forces Red. Required inspection: weekly, daily, every shift, or within 1 h. Overdue alarm; HMI "inspection done". |
| AlarmPack, DataReplay | Alarm word and display mode; the data list |

## Files

| Path | Contents |
|---|---|
| `run_demo.py`, `run_windows.bat`, `run_mac_linux.sh` | entry point and setup scripts |
| `tsf/params.py` | every assumption in one place (also `eae/params.csv`, marked with who sets each one on a site) |
| `tsf/plant.py`, `tsf/model.py` | the Python model: physics plus optimizer, one step per call |
| `tsf/eae_fbs.py` | the EAE function blocks in Python (the reference) |
| `tsf/application.py`, `tsf/controller.py` | the EAE application as a whole, the fixed-rules baseline, the simulated operator (`tsf/control_room.py`) |
| `tsf/optimizer.py`, `tsf/weather.py`, `tsf/datalist.py` | forecast optimizer, weather and forecasts, the data list |
| `tsf/opcua_link.py`, `tsf/nodes.py` | model server, EAE stand-in, compare tool, OPC UA address space |
| `tsf/st_runtime.py` | runs the Structured Text files so the self-test can check them |
| `tsf/scenarios.py`, `tsf/analysis.py`, `tsf/plots.py` | scenarios and metrics, storm-capacity test, graphs |
| `eae/` | EAE port kit: `BUILD_GUIDE.md`, `fb/*.st`, `INTERFACES.md`, `opcua_nodes.csv`, `params.csv`, `data/`, `test_vectors/` |
| `data/` | the Atacama 2015 record (Open-Meteo / ERA5, CC BY 4.0) and `fetch_weather.py` |
| `docs/WHY_ATACAMA.md` | the human story, with sources |
| `results/` | generated by `run_demo.py` (safe to delete) |
