# TailingsGuard: an agent that runs a tailings facility's water, for the whole life of the mine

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
walking the pond, not the engineer. GISTM itself asks operators to adopt new and emerging technologies and
approaches (Requirement 6.6).

**To run it:** TailingsGuard runs only in EAE; there is no other way to run it. The EAE solution comes ready in
`EAE_Solution/`, set up for the simulated storm. `SETUP.md` takes a new computer from nothing to the storm running
on EAE (about 30 minutes, most of it installing EAE): install the dependencies, open the solution, deploy and run.
The Python in this folder runs the pond model that EAE calls, and the reference model the results below come from.
- **What it controls:** pumps and valves only. That means reclaim pumps, decant valve, discharge spigots, seepage
  sump pumps, the treatment feed valve and the plant make-up valve. The spillway is passive.
- **What it does:** watches every reading every 5 minutes, holds the pond inside the design basis, finds
  equipment faults and slow trends, schedules inspections and writes the audit trail.
- **What it leaves to people:** anything unusual. It asks a person before acting.

**What it changes, measured in the model** (manual routine vs agent, same weather, same faults):
- **Less routine work:** 25 → 14 h/week in operation, 12 → 3 in care & maintenance, 19 → 10 in closure.
- **Nothing waits for the next round:**
  - a failed seepage pump found in 0.1 h instead of 11 h (264 h with the crew away);
  - a blocked decant found in 0.5 h instead of 252 h;
  - a clogged drain after closure found in 4 days instead of 5 weeks.
- **Better inside the same design basis:** in an operating wet month, 25 h above the maximum operating level
  instead of 146 h, and 0 h lowering the pond faster than the slope limit instead of 72 h. Less water held:
  2.91 → 2.76 Mm³ in operation, 2.48 → 2.37 Mm³ in care & maintenance (about equal in closure).
- **Three real failures replayed, one per life stage** (Sino-Metals in operation, Brumadinho in care &
  maintenance, Chinchorro in closure; Part 1): in each one, today's routine reproduces the condition that came
  before the real failure and the agent does not. About 237,000 m³ of untreated release is avoided, worth
  US$0.5-25 M at real clean-up costs.
- **No untreated releases** in any of the 12 "routine slip" cases. The manual routine releases up to 41,000 m³.
- **Ahead of storms:** survives about 220 mm of the real 2015 Atacama storm shape (216-221 mm over 20 forecast
  seeds), against 173 mm for fixed rules.
  In the storm scenarios the forecast is the rain that actually fell, with added error in amount (exact timing, one random seed); S3 and S4 show a missed and a 24 h late forecast. The Chinchorro replay is the test on a forecast as actually issued.

Workload hours are model assumptions (`tsf/params.py`, `wk_*`), to be validated with a site's OMS manual.
**Cost and payback** (planning estimates, not quotes): about US$33-98 k one-off and US$2-9 k a year per facility;
the routine work saved alone pays it back in about 0.6-7.5 years (`docs/COSTS.md`).

**What is in the folder:**
- **The EAE solution** (`EAE_Solution/TailingsGuard.sln`), ready to open, deploy and run: the control application,
  its OPC UA link to the model and its HMI, set up for the simulated storm. **This is the product.** The control
  application is 38 function blocks in Structured Text (`eae/fb/`), verified to reproduce the Python reference
  exactly, and also generated as native EAE blocks (`eae/project/`). EAE drives the model over OPC UA
  (`eae/BUILD_GUIDE.md`). There are HMI mock-ups for every screen (`eae/HMI_SPEC.md`).
- **A Python model** of a mine's tailings facility, which stands in for the real pond and its instruments (EAE
  calls it), and which the analysis uses:
  - pond water balance and geometry;
  - beach and spigots, decant tower, seepage to a toe sump, treatment plant with a discharge permit, spillway;
  - pore pressure in the dam wall (a labelled stand-in);
  - a 3-pump reclaim station;
  - the plant water tank with its make-up water valve;
  - a contingency pond;
  - fault injection.
- **A manual-routine baseline**: today's OMS rounds (shift checks, spigot rotation, daily sump checks, weekly data
  reviews, quarterly visits after closure), with the hours each task takes.
- **A forecast optimizer.** Every hour it plans 72 h ahead against 24 possible versions of the weather. EAE calls
  it and decides what is applied.
- **A Python reference** of the EAE blocks (`tsf/eae_fbs.py`), so the results and checks can be run on any
  computer. It is the measuring tool, not a second way to run the product.
- **Real weather:** the March 2015 Atacama storm that flooded Copiapó, Tierra Amarilla and Chañaral
  (`docs/WHY_ATACAMA.md`).

## Part 1: three real failures, replayed

`docs/INCIDENTS.md` (`python run_demo.py --incidents`, about 40 s). Each real failure is replayed on **our**
facility, not the real dam. Each replay uses the real weather of the weeks before the failure (ERA5 via
Open-Meteo) and the documented triggers and routine slips. Each one asks: when the conditions that came before
the real failure happen under today's routine, does the agent see them sooner and stop them developing? It does
not claim the real dams would have survived.

| Replay | Condition before the real failure | Today's routine | Agent |
|---|---|---|---|
| **Brumadinho, Brazil (2019), care & maintenance:** an idle dam with a high water level in the wall. The dewatering line is disconnected for 2 weeks and the wet season raises the pressure. Piezometers are read monthly and the emergency readings are not passed on. | Wall pressure at the red (emergency) level with no one told | **Reproduced:** red from 18 Jan, 179 h, never reported | **Not reproduced:** pressure rise **reported** 7 days after it starts; never red at the chosen rate (at a faster rise it reaches red too, but has reported it days before); part of the margin is its lower care & maintenance level (5.0 m vs 5.5 m) |
| **Sino-Metals, Zambia (2025), operation:** internal erosion through a wall in the wet season. The lower compartment is already 95 % full and no inspection records are kept. | Erosion running more than 3 days before anyone knows | **Reproduced:** found after 6.8 days; 108,828 m³ released | **Not reproduced:** found in 22 h; 9,344 m³ released (about 90 % less; found within 1.5 days at every erosion rate tried) |
| **Chinchorro, Chile (2024), closure:** a frontal storm, 87 mm on 13 June, while the pond is being dewatered (no plant; decant, permit-limited treatment and the contingency pond are the only outlets). The agent gets the forecast **as it was actually issued** 1-3 days ahead. | The dam overtops | **Reproduced:** overtops at 03:35 on 14 June (the real dam: about 20:00 on 13 June); 137,389 m³ | **Not reproduced** at the chosen catchment: peak 8.36 m, 0.64 m below the crest (still 96 h above the 8 m level limit, against 105 h); no release. The gain is continuous level control: with no forecast at all, peak 8.47 m and no release. At an 18 % larger catchment today's routine releases 576,147 m³ and the agent still releases nothing (peak 8.96 m); at 41 % larger both overtop and the agent releases half as much. Weakness: it lowers the pond faster than the closure slope limit for 56 h (up to 0.30 m/day against 0.15) |

**Projected environmental damages prevented** (`tsf/damages.py`). There are two layers, and neither is a
prediction:
1. **Measured release × real clean-up cost.** The model measures how much untreated water each run releases. We
   multiply that by a cost per m³ from real releases: US$2/m³ (Mount Polley 2014) to US$104/m³ (Piney Point
   2021; that figure also covers managing the site afterwards, so it is an upper end). The water avoided is 99,484 m³ at Sino-Metals and 137,389 m³ at Chinchorro, about US$0.5-25 M
   together. The 12 routine slips (Part 2) avoid another 97,000 m³, US$0.2-10 M.
2. **At stake.** We list a real incident's documented consequences only when today's routine reproduces the
   condition that came before it and the agent does not:

   | Incident | Documented consequences |
   |---|---|
   | Brumadinho | 270 deaths; a US$7 bn settlement; US$19 bn of market value lost in a day |
   | Sino-Metals | US$420 M of emergency compensation claimed; Kitwe's water supply cut |
   | Chinchorro | Regulator charges and fines (about US$55 k) |

   "At stake" is never added to the damages avoided. It shows what the condition preceded in the real event,
   not what the agent prevents.

   The replays depend on settings chosen to reproduce each real trigger. `docs/INCIDENTS.md` shows each result
   at other values ("How sensitive is this?"). In the replays the agent costs more people-time (Brumadinho 14.8
   vs 10.1 h/week, Sino-Metals 16.5 vs 12.2, Chinchorro 27.5 vs 20.9), because today's routine there skips its tasks, as the real sites
   did, and the agent sends people to look.

## Part 2: the life of the mine (manual routine vs agent)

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

## Part 3: storms (the original demo)

Three strategies are compared, all starting at the same 6.0 m pond level:

| Strategy | How it works |
|---|---|
| **Fixed rules** (today's routine, the same manual baseline as Part 2) | Constant pumping. When the 7.5 m alarm sounds, an operator starts a full-capacity drawdown. If the weekly review finds the pond above its maximum operating level, the engineer orders it lowered. No other limits. |
| **EAE alone** | EAE holds the pond at 6.0 m with a standard control loop and enforces every limit and interlock. No forecast. |
| **EAE + optimizer** (ours) | The optimizer recommends a pumping plan from the forecast. EAE checks it against the hard limits, applies in-band moves itself and asks the operator for anything outside the band. |

All graphs are already in `results/`; you don't need to run anything to see them.

**What the optimizer knows.** Every hour it gets a 72 h rain forecast. In the storm scenarios (Part 3) that forecast is the rain that will actually fall, with an amount error that grows with lead time (30 % one hour ahead to 70 % three days ahead) but with exact timing, from one random seed. That is kinder than a real forecast, so two scenarios test the opposite: S3 (the forecast misses the storm) and S4 (24 h late). It also never trusts a dry forecast: each of its 24 ensemble members adds a 40 mm storm at a random time. These settings date from the first version, before any real failure was added. The Chinchorro replay (Part 1) is the test on a forecast as it was actually issued.

| Graph | What it shows |
|---|---|
| `results/storm_capacity.png` | **Headline.** The real 2015 storm scaled up until each strategy breaks the limit. Fixed rules survive 173 mm, EAE alone 177 mm, **EAE + optimizer 220 mm**. Only ours survives the 200 mm design storm. |
| `results/strengths_A1_atacama_2015.png` | The **real** March 2015 storm (105 mm): peak level, dam-wall pressure, early warning, water bought |
| `results/strengths_A2_atacama_2015_design.png` | The same storm's real shape, scaled to the 200 mm design storm |
| `results/strengths_S2_extreme_storm.png` | The synthetic 200 mm design storm |
| `results/S2_extreme_storm.png` and the other scenario graphs | The full time series: level, pumping, pore pressure and the dam-inspection band of each strategy |
| `results/overview_hours_above_limit.png` | Hours above the 8.0 m limit in all 17 storm scenarios |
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
| Hours above the 8.0 m limit | 74.7 h | 65.8 h | **0 h** |
| Hours dam-wall pressure above red | 126.5 h | 125.0 h | **0 h** |
| First dam-inspection request | none | 9 h after | **54 h before** |

### Faults and people (S2 storm plus one problem; hours above the limit)

| Scenario | Fixed rules | EAE alone | EAE + optimizer |
|---|---|---|---|
| Level sensor freezes (S5) | 180 h | 59 h | **0 h**: frozen value detected in 2 h, the other sensor used |
| Both level signals lost (S6) | 59 h | 58 h | **0 h**: SAFE mode estimates the level from a water balance |
| Two of three pumps trip (S12) | 180 h | 180 h | **0 h** |
| Discharge valve shut (S13) | 63 h | 66 h | **0 h**: overpressure trip; the make-up valve keeps the plant supplied |
| Earthquake 0.15 g (S14) | 59 h | 58 h | **0 h**: Red inspection demanded at once, done within 0.5 h |
| Optimizer crashes (S8) | 59 h | 59 h | 17 h: falls back to EAE level control within 1.1 h |
| Optimizer keeps running but outputs 0 (S15) | 59 h | 59 h | 18 h: `REC_LOW` alarm at once; falls back to EAE level control after 1 h |
| Operator answers 24 h late (S9) | 81 h | 59 h | **0 h**; 95 h of overdue inspections flagged |
| Operator rejects the drawdown (S10) | 59 h | 59 h | 179 h: the human decision is respected, and with no very-high-level trip nothing pumps harder once the level passes 7.7 m |
| Forecast misses the storm (S3) | 59 h | 59 h | 57 h: no forecast, no benefit (but no harm) |
| Forecast 24 h late (S4) | 59 h | 59 h | 8 h |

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

## Reproduce the analysis (Python, any computer)

**This does not run TailingsGuard.** The product runs only in EAE: see `SETUP.md`. The steps below reproduce the
analysis, the simulations and graphs in `results/` and `docs/`, on Windows, macOS or Linux, with the Python
reference model.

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
runs the self-test, all simulations, the life stages and the real failures with the graphs (about 10 min in all on 4 cores). Later runs reuse `.venv`.

### Option B: set up the virtual environment by hand

Open a terminal **in the `tailings-guard` folder** (the one containing `run_demo.py`), then:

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

Add these after `python run_demo.py` (venv active), `run_windows.bat` or `sh run_mac_linux.sh`.

**With EAE** (Windows, `SETUP.md`; the solution itself is ready in `EAE_Solution/`):

| Command | What it does |
|---|---|
| `--model-install FOLDER` | installs the pond model and planner as a background program (no window) that EAE starts and calls (`SETUP.md`, step 2) |
| `--compare-eae FOLDER\results\eae_run_S2_demo.csv --live-scenario S2_demo` | PASS/FAIL: does the EAE run match the Python reference? |

**Analysis and checks** (any computer; these run the Python reference, not TailingsGuard):

| Command | What it does |
|---|---|
| *(nothing)* | all 17 storm scenarios × 3 strategies, the storm-capacity test, all graphs and `results/summary.md` (the one-click scripts also run `--life` and `--incidents`) |
| `--incidents` | Brumadinho 2019, Sino-Metals 2025 and Chinchorro 2024 replayed on our facility, manual routine vs agent, with the damages prevented; graphs in `results/incidents/`, write-up in `docs/INCIDENTS.md` (about 40 s) |
| `--life` | life stages: 4 routine seasons, a stage change and 12 routine slips, manual routine vs agent; graphs in `results/life/`, `docs/FAILURE_CATALOGUE.md` and `docs/stories/` (about 1 min) |
| `A1_atacama_2015` (any scenario name) | just that scenario |
| `--selftest` | 143 checks: water balances (pond, tank, contingency pond, sump) in every life stage and real-failure replay, interlocks, pumps and standby, overpressure, make-up valve, approvals, stage changes, slope limits, permit, sensor faults, SAFE mode, watchdog, inspections and earthquake, each slip found sooner by the agent, the workload accounting, less water held, each real failure's trigger reproduced by the routine and not by the agent, the issued forecast, broken optimizer outputs (NaN, negative, zero, too low, too high) never worse than EAE alone, and that the Structured Text in `eae/fb/` reproduces the reference on every scan |
| `--eae-project` | generates the native EAE blocks and import packages in `eae/project/`, and checks them with EAE's own compiler if EAE is installed |
| `--eae-check` | runs the generated EAE network through all 37 scenarios, plus both level sensors lost during the storm, and the life-stage and real-failure runs again with the HMI reset buttons (58 runs); every output must equal the reference on every scan (about 1 min) |
| `--opcua-check` | tests the model server's OPC UA interface: a test client makes EAE's calls through S2, and every scan must match the offline run |
| `--st-check` | all 54 storm, life and real-failure runs driven by the Structured Text files (about 2.5 min) |
| `--hmi-mockups` | redraw the HMI mock-ups in `eae/hmi/` from reference runs |
| `--port-kit` | regenerate the EAE port kit in `eae/` |
| `--sensitivity` | S2 and S11 at operating levels of 5.5, 6.0 and 6.5 m |
| `--weather FILE.csv` | replay any hourly weather record (`hour, rain_mm_h, evap_mm_d`) |

## How it fits together (running in EAE)

```
EAE (Soft dPAC)                                           Model on the computer (background, OPC UA server)
  DataReplay: steps through the weather/demand list  --->  Model.Start_x  EAE starts a run from its first step
    and the life stage                               --->  Model.In    the list row, what the pumps and valves did,
  Storm layer: validation, limits, interlocks,                         EAE's status and alarm words
    approval gate, watchdog, SAFE mode, pump station,
    make-up valve, inspection scheduler                                (then the pond advances 5 minutes)
  Lifecycle layer: stage limits, design basis,       <---  Model.Out   the pond's instruments (levels, pressures,
    outflow split, decant, spigots, seepage,                           seepage, beach, tank) and what is broken
    treatment, trends, surveillance, event log       <---  Model.Rec   the planner's recommendation
  Pumps, valves and spigots (the ...Device blocks)
  HMI (eae/HMI_SPEC.md)
```

The optimizer never touches equipment. It only sees what EAE publishes, and EAE decides what is applied. Set it up
with `SETUP.md`; `eae/BUILD_GUIDE.md` explains the EAE side block by block. Without EAE nothing runs: the model
waits until EAE starts a run.

**The EAE function blocks**

| Block | What it does |
|---|---|
| LevelSensorCheck, LevelSelect | Bad-quality, range, spike and frozen-value checks on both level transmitters. Use their average, or the higher one if they disagree. |
| SafeModeEstimator | Both level signals lost: estimate the level from a water balance and the rain gauge |
| PiezoCheck | Pore-pressure ratio, with amber and red triggers. Red raises at once and clears only after an hour of valid readings below its deadband, so sensor noise cannot make it flicker |
| InflowEstimator | Net inflow from a 12 h least-squares mass balance |
| Watchdog, ModeSelect | Optimizer stale for 2 h: fall back to level control |
| HighLevelAlarm | Alarm LEVEL_HH above 7.7 m, off below 7.6 m. Warns only: no trip, the pumps are not forced to full speed |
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
| `SETUP.md` | setting TailingsGuard up on a new computer and running it in EAE |
| `EAE_Solution/` | **the product**: the EAE solution, ready to open, deploy and run (`SETUP.md`) |
| `run_demo.py` | installs the model EAE calls (`--model-install`), checks EAE runs, and runs the analysis |
| `run_windows.bat`, `run_mac_linux.sh` | one-click scripts that reproduce the analysis (they do not run TailingsGuard) |
| `tsf/params.py` | every assumption in one place (also `eae/params.csv`, marked with who sets each one on a site) |
| `tsf/plant.py`, `tsf/model.py` | the Python model: physics plus optimizer, one step per call |
| `tsf/eae_fbs.py` | the EAE function blocks in Python: the reference the EAE blocks are checked against |
| `tsf/application.py`, `tsf/controller.py` | the EAE application as a whole, the fixed-rules baseline, the simulated operator (`tsf/control_room.py`) |
| `tsf/routine.py`, `tsf/life.py` | the manual OMS routine with its workload, and the life-stage results, catalogue and story cards |
| `tsf/incidents.py`, `tsf/damages.py` | the three real failures replayed, and the two-layer damages calculation with its sources |
| `tsf/hmi_mockups.py` | draws the HMI mock-ups from reference runs |
| `tsf/optimizer.py`, `tsf/weather.py`, `tsf/datalist.py` | forecast optimizer, weather and forecasts, the data list |
| `tsf/opcua_link.py`, `tsf/nodes.py` | the model server EAE calls, its test client (`--opcua-check`), the compare tool, the OPC UA address space |
| `tsf/eae_wiring.py`, `tsf/eae_project.py`, `tsf/eae_app.py` | generate the native EAE blocks, their wiring and the OPC UA application |
| `tsf/eae_network.py` | runs the generated EAE network in Python for `--eae-check` |
| `tsf/st_runtime.py` | runs the Structured Text files so the self-test can check them |
| `tsf/scenarios.py`, `tsf/analysis.py`, `tsf/plots.py` | scenarios and metrics, storm-capacity test, graphs |
| `eae/` | EAE port kit: `BUILD_GUIDE.md`, `HMI_SPEC.md` + `hmi/`, `fb/*.st`, `INTERFACES.md`, `opcua_nodes.csv`, `params.csv`, `data/`, `test_vectors/` |
| `data/` | the Atacama 2015 record and the weather before the three failures, with the Chinchorro forecast as issued (Open-Meteo / ERA5, CC BY 4.0); `fetch_weather.py`, `fetch_incidents.py` |
| `docs/WHY_ATACAMA.md` | the human story, with sources |
| `docs/FAILURE_CATALOGUE.md`, `docs/stories/` | the routine-slips catalogue and a card per slip |
| `docs/INCIDENTS.md` | the three real failures: what happened, how each is replayed, results, damages, sources |
| `results/` | generated by `run_demo.py` (safe to delete) |
