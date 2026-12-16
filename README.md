# Ossara: an agent that runs a tailings facility's water, for the whole life of the mine

A tailings dam fails because of what happens to the water in and behind it. The industry already knows how to
manage that water:
- a design basis (a maximum operating level and a storm allowance);
- the GISTM standard;
- an operating, maintenance and surveillance (OMS) manual with trigger-action plans;
- an engineer of record.

Failures still happen. Most had warning signs that went unseen, or were seen and not acted on in time (UNEP /
GRID-Arendal, *Mine Tailings Storage: Safety Is No Accident*, 2017). The gap is the time between checks, and the
checks that slip.

**What this is.** An agent in EcoStruxure Automation Expert (EAE) that carries out those standards continuously,
through all four life stages: operation, care & maintenance, closure, and post-closure. It replaces the person
walking the pond, not the engineer.
- **What it controls:** pumps and valves only. That means reclaim pumps, decant valve, discharge spigots, seepage
  sump pumps, the treatment feed valve and the plant make-up valve. The spillway is passive.
- **What it does:** watches every reading every 5 minutes, holds the pond inside the design basis, finds
  equipment faults and slow trends, schedules inspections and writes the audit trail.
- **What it leaves to people:** anything unusual. It asks a person before acting.

**What it changes, measured in the model** (manual routine vs agent, same weather, same faults):
- **Less routine work:** 25 → 14 h/week in operation, 12 → 4 in care & maintenance, 19 → 10 in closure.
- **Nothing waits for the next round:**
  - a failed seepage pump found in 0.1 h instead of 11 h (264 h with the crew away);
  - a blocked decant found in 0.5 h instead of 252 h;
  - a clogged drain after closure found in 4 days instead of 5 weeks.
- **Better inside the same design basis:** in an operating wet month, 25 h above the maximum operating level
  instead of 146 h, and 0 h lowering the pond faster than the slope limit instead of 72 h.
- **No untreated releases** in any of the 12 "routine slip" cases. The manual routine releases up to 41,000 m³.
- **Ahead of storms:** survives 220 mm of the real 2015 Atacama storm shape, against 173 mm for fixed rules.

Workload hours are model assumptions (`tsf/params.py`, `wk_*`), to be validated against an OMS manual before
anyone quotes them.

**What is in the folder:**
- **A Python model** of a mine's tailings facility:
  - pond water balance and geometry;
  - beach and spigots, decant tower, seepage to a toe sump, treatment plant with a discharge permit, spillway;
  - pore pressure in the dam wall (a labelled stand-in);
  - a 3-pump reclaim station;
  - the plant water tank with its make-up water valve;
  - a contingency pond;
  - fault injection.
- **A manual-routine baseline**: today's OMS rounds (shift checks, spigot rotation, daily sump checks, weekly data
  reviews, quarterly visits after closure), with the hours each task takes.
- **A forecast optimizer.** Every hour it plans 72 h ahead against 24 possible versions of the weather.
- **The EAE control application**, as 33 function blocks in Structured Text (`eae/fb/`), verified to reproduce
  the Python reference exactly. EAE drives the model over OPC UA (`eae/BUILD_GUIDE.md`). There are HMI mock-ups
  for every screen (`eae/HMI_SPEC.md`).
- **Real weather:** the March 2015 Atacama storm that flooded Copiapó, Tierra Amarilla and Chañaral
  (`docs/WHY_ATACAMA.md`).

## Part 1: the life of the mine (manual routine vs agent)

| Graph or file | What it shows |
|---|---|
| `results/life/life_workload.png` | **Headline.** People's hours per week in each life stage |
| `results/life/life_detection.png` | How long each slip goes unnoticed, routine vs agent |
| `results/life/life_design_basis.png` | Hours above the maximum operating level, hours over the slope limit, water held |
| `docs/FAILURE_CATALOGUE.md` | 12 ordinary slips (a blocked spigot, a sump pump failing at night, a crew away, a clogged drain after closure), with a card and a graph each in `docs/stories/` |
| `results/life/summary.md` | Every number |
| `eae/hmi/*.png` | The nine HMI screens, drawn from these runs |

| Slip | Found after: routine → agent | Extra harm under the routine |
|---|---|---|
| Duty seepage pump fails at night (OP3) | 11 h → 0.1 h | 605 m³ untreated release |
| Internal erosion in the wall (OP5) | 46 h → 20 h | 768 m³ untreated release |
| Crew away 12 days, then the sump pump fails (CM1) | 264 h → 0.1 h | 26,255 m³ untreated release |
| Decant blocked between weekly visits (CM2) | 252 h → 0.5 h | – |
| Closure schedule pushed past the slope limit (CL1) | n/a | 41,485 m³ untreated release; 272 h over the slope limit |
| Drain clogs years after closure (PC1) | 840 h → 106 h | 758 h with wall pressure above amber |
| Internal erosion after closure (PC2) | 720 h → 31 h | 27,887 m³ untreated release |

**What it does not claim:**
- **Not exotic events.** The slips are ordinary, and good maintenance makes each one rare. The agent's value is
  that the rare one is caught within minutes, at any staffing level.
- **Closure schedules.** When a closure schedule is pushed faster than the slope limit, the agent falls behind
  the schedule (539 h above the curve) rather than break the limit. It shows the delay on the HMI for the
  engineer to accept or re-plan.
- **Post-closure hours.** The agent costs slightly more people-time after closure (1.6 against 1.4 h/week),
  because it asks for remote reviews. Its value there is detection.
- **Early lowering.** Once the routine finds a slip, the engineer may order the pond lowered for the rest of the
  season. That run can then show fewer hours above MOL than the agent, which only takes 0.5 m of head off.

## Part 2: storms (the original demo)

Three strategies are compared, all starting at the same 6.0 m pond level:

| Strategy | How it works |
|---|---|
| **Fixed rules** (today's routine, the same manual baseline as Part 1) | Constant pumping. When the 7.5 m alarm sounds, an operator starts a full-capacity drawdown. If the weekly review finds the pond above its maximum operating level, the engineer orders it lowered. No other limits. |
| **EAE alone** | EAE holds the pond at 6.0 m with a standard control loop and enforces every limit and interlock. No forecast. |
| **EAE + optimizer** (ours) | The optimizer recommends a pumping plan from the forecast. EAE checks it against the hard limits, applies in-band moves itself and asks the operator for anything outside the band. |

All graphs are already in `results/`; you don't need to run anything to see them.

| Graph | What it shows |
|---|---|
| `results/storm_capacity.png` | **Headline.** The real 2015 storm scaled up until each strategy breaks the limit. Fixed rules survive 173 mm, EAE alone 178 mm, **EAE + optimizer 220 mm**. Only ours survives the 200 mm design storm. |
| `results/strengths_A1_atacama_2015.png` | The **real** March 2015 storm (105 mm): peak level, dam-wall pressure, early warning, water bought |
| `results/strengths_A2_atacama_2015_design.png` | The same storm's real shape, scaled to the 200 mm design storm |
| `results/strengths_S2_extreme_storm.png` | The synthetic 200 mm design storm |
| `results/S2_extreme_storm.png` and the other scenario graphs | The full time series: level, pumping, pore pressure and the dam-inspection band of each strategy |
| `results/overview_hours_above_limit.png` | Hours above the 8.0 m limit in all 16 storm scenarios |
| `results/summary.md` | Every number in one table (also `.csv` / `.json`) |

### Real March 2015 storm (A1, 105 mm in 48 h)

None of the strategies crosses the limit in this storm, but ours keeps far more margin:

| | Fixed rules | EAE alone | **EAE + optimizer** |
|---|---|---|---|
| Peak pond level (limit 8.0 m) | 7.29 m | 7.20 m | **6.80 m** |
| Hours dam-wall pressure above amber | 132 h | 129 h | **0 h** |
| First dam-inspection request | none | 12 h after the rain starts | **35 h before it** |
| Make-up water bought | 525 m³ | 3,031 m³ | **0 m³** |

### Design storm (A2: 2015 shape scaled to 200 mm; S2 is the synthetic version)

| | Fixed rules | EAE alone | **EAE + optimizer** |
|---|---|---|---|
| Hours above the 8.0 m limit | 74.7 h | 64.1 h | **0 h** |
| Hours dam-wall pressure above red | 126.5 h | 124.8 h | **0 h** |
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
| Forecast misses the storm (S3) | 59 h | 57 h | 57 h: no forecast, no benefit (but no harm) |
| Forecast 24 h late (S4) | 59 h | 57 h | 8 h |

### What it costs, and what it doesn't claim

- **Pump energy:** pumping ahead of a storm uses more of it. In the real 2015 storm, 563 MWh against 455 MWh for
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
runs the self-test (about 5 min) and all simulations with the graphs (about 2.5 min). Later runs reuse `.venv`.

### Option B: set up the virtual environment by hand

Open a terminal **in the unzipped `ossara_demo` folder** (the one containing `run_demo.py`), then:

**Windows (Command Prompt or PowerShell)**

```
1. python -m venv .venv
2. .venv\Scripts\activate
3. python -m pip install -r requirements.txt
4. python run_demo.py --selftest
5. python run_demo.py
6. python run_demo.py --life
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
6. python run_demo.py --life
```

After step 2 your prompt starts with `(.venv)`. Type `deactivate` to leave it. Next time only step 2 and then 5 or 6 are
needed. To start over, delete the `.venv` folder. Step 4 should end with `ALL PASS`.

### All commands

Add these after `python run_demo.py` (venv active), `run_windows.bat` or `sh run_mac_linux.sh`:

| Command | What it does |
|---|---|
| *(nothing)* | all 16 storm scenarios × 3 strategies, the storm-capacity test, all graphs and `results/summary.md` (the one-click scripts also run `--life`) |
| `--life` | life stages: 4 routine seasons, a stage change and 12 routine slips, manual routine vs agent; graphs in `results/life/`, `docs/FAILURE_CATALOGUE.md` and `docs/stories/` (about 1 min) |
| `A1_atacama_2015` (any scenario name) | just that scenario |
| `--selftest` | 99 checks: water balances (pond, tank, contingency pond, sump) in every life stage, interlocks, pumps and standby, overpressure, make-up valve, approvals, stage changes, slope limits, permit, sensor faults, SAFE mode, watchdog, inspections and earthquake, each slip found sooner by the agent, the workload accounting, and that the Structured Text in `eae/fb/` reproduces the reference on every scan |
| `--rehearse --live-scenario A2_atacama_2015_design --speed 1200` | live rehearsal: Python model server plus the Python EAE stand-in, one simulated day every 72 s |
| `--model-server --live-scenario A1_atacama_2015` | the Python model as an OPC UA server for the EAE application to drive |
| `--eae-standin` | the Python EAE stand-in against a running model server (fallback if EAE is unavailable) |
| `--compare-eae results/eae_run_<scenario>.csv --live-scenario <scenario>` | PASS/FAIL: does a recorded EAE run match the Python reference? |
| `--opcua-check` | S2 over OPC UA; every scan must match the offline run |
| `--st-check` | all 49 storm and life runs driven by the Structured Text files (about 3 min) |
| `--hmi-mockups` | redraw the HMI mock-ups in `eae/hmi/` from reference runs |
| `--port-kit` | regenerate the EAE port kit in `eae/` |
| `--sensitivity` | S2 and S11 at operating levels of 5.5, 6.0 and 6.5 m |
| `--weather FILE.csv` | replay any hourly weather record (`hour, rain_mm_h, evap_mm_d`) |

## How it fits together (the live demo)

```
EAE (Soft dPAC)                                           Python model (OPC UA server)
  DataReplay: steps through the weather/demand list  --->  Model.In    the list row, pump and valve commands
    and the life stage                               --->  Model.In2   spigots, decant, sump pumps, treatment,
  Storm layer: validation, limits, interlocks,                          status and alarm words
    approval gate, watchdog, SAFE mode, pump station,
    make-up valve, inspection scheduler              --->  Model.Step  advance 5 minutes
  Lifecycle layer: stage limits, design basis,       <---  Model.Out   instruments (levels, pressures, pumps, tank)
    outflow split, decant, spigots, seepage,         <---  Model.Out2  seepage, turbidity, sump, decant, beach,
    treatment, trends, surveillance, event log                         treatment, spillway, spigots, stage
  HMI: 9 screens (eae/HMI_SPEC.md)                   <---  Model.Rec   the optimizer's recommendation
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
| LifecycleManager | Life stage → maximum operating level, level target (closure dewatering curve), slope limit, inspection interval; stage changes need the operator's OK; takes 0.5 m of head off the dam on a piping or trend warning |
| DesignBasisGuard, GateBase, LevelControl | Above the maximum operating level: alarm and recovery flow; the plant demand only while the plant runs; level control to the stage's target |
| OutflowAllocator | Splits the outflow between reclaim pumps, decant and treatment by stage, capacity and permit |
| DecantControl, DepositionControl | Decant valve with blockage detection; spigot rotation to hold the beach, blocked-spigot swap |
| SeepageControl, SeepageMonitor, TrendMonitor | Sump pumps lead/lag with fault swap; measured vs expected seepage and turbidity (piping warning); 7-day pore-pressure and seepage trends, net of level and rain |
| TreatmentControl, SpillwayMonitor | Treatment feed within capacity and the daily permit; spillway blockage |
| SurveillanceStatus, EventLog, AlarmPack2 | Status per subsystem for the overview screen; the audit trail; the second alarm word |

## Files

| Path | Contents |
|---|---|
| `run_demo.py`, `run_windows.bat`, `run_mac_linux.sh` | entry point and setup scripts |
| `tsf/params.py` | every assumption in one place (also `eae/params.csv`, marked with who sets each one on a site) |
| `tsf/plant.py`, `tsf/model.py` | the Python model: physics plus optimizer, one step per call |
| `tsf/eae_fbs.py` | the EAE function blocks in Python (the reference) |
| `tsf/application.py`, `tsf/controller.py` | the EAE application as a whole, the fixed-rules baseline, the simulated operator (`tsf/control_room.py`) |
| `tsf/routine.py`, `tsf/life.py` | the manual OMS routine with its workload, and the life-stage results, catalogue and story cards |
| `tsf/hmi_mockups.py` | draws the HMI mock-ups from reference runs |
| `tsf/optimizer.py`, `tsf/weather.py`, `tsf/datalist.py` | forecast optimizer, weather and forecasts, the data list |
| `tsf/opcua_link.py`, `tsf/nodes.py` | model server, EAE stand-in, compare tool, OPC UA address space |
| `tsf/st_runtime.py` | runs the Structured Text files so the self-test can check them |
| `tsf/scenarios.py`, `tsf/analysis.py`, `tsf/plots.py` | scenarios and metrics, storm-capacity test, graphs |
| `eae/` | EAE port kit: `BUILD_GUIDE.md`, `HMI_SPEC.md` + `hmi/`, `fb/*.st`, `INTERFACES.md`, `opcua_nodes.csv`, `params.csv`, `data/`, `test_vectors/` |
| `data/` | the Atacama 2015 record (Open-Meteo / ERA5, CC BY 4.0) and `fetch_weather.py` |
| `docs/WHY_ATACAMA.md` | the human story, with sources |
| `docs/FAILURE_CATALOGUE.md`, `docs/stories/` | the routine-slips catalogue and a card per slip |
| `results/` | generated by `run_demo.py` (safe to delete) |
