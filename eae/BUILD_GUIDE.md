# Building the EAE application (EcoStruxure Automation Expert 25)

EAE runs the whole application: the data, the control logic, the pumps and valves, the alarms, the approvals and the
HMI. To set it up on a new computer, follow `../SETUP.md`; this guide explains the application block by block.
The pond and the pumping planner are the model. It runs in the background on a computer (this PC in the demo), and
EAE starts it and calls it on every scan over OPC UA. Nobody works in a terminal.

```
EAE (Soft dPAC, Simulation)                                   Model on the computer (OPC UA server, port 48410)
  DataReplay (weather, demand, life stage)  --OPCUA_CALL--->    Model.Start_x  go to the first step of this run
  TSF_WaterControl, LifecycleManager,       <--OPCUA_READ x2--  Model.Out.*  the pond's instruments, what is broken
  PumpStation, Decant, Deposition, ...      <--OPCUA_READ---    Model.Rec.*  the planner's recommendation
  Pumps, valves, spigots (the ...Device     --OPCUA_WRITE x2->  Model.In.*   data-list row, flows, EAE's status
  blocks) and the HMI                                         When both writes are in, the pond advances 5 minutes
```

On a real site the `PumpsDevice`, `DecantDevice`, `SumpPumpsDevice`, `SpigotsDevice` and `ValveDevice` blocks give way to
the I/O of the equipment, and the pond to the real instruments. The planner stays where it is.

The application has two layers:
- **Water control** (Steps 2–4): the original storm-ready block set, unchanged in behaviour during operation.
- **Lifecycle layer** (Step 4b): the life stage decides the limits and which equipment runs, and the monitoring blocks
  do the routine checks a crew does on its rounds: spigots, decant, toe sump, seepage, slow trends, spillway,
  treatment permit.

You can build and prove the water-control layer first (S2 storm), then add the lifecycle layer.

**Why you can trust the kit:**
- Every block's Structured Text in `fb/` is executed by the self-test (`python run_demo.py --selftest`).
- It reproduces the Python reference exactly, on every 5-minute scan, in every closed-loop run: the 17 storm
  scenarios with and without the optimizer, the 17 life-stage runs and the 3 real failures, 54 runs in all
  (`python run_demo.py --st-check`).
- The same holds over OPC UA with the split node groups (`--opcua-check`).
- If EAE runs the same algorithms, it will produce the same numbers. `--compare-eae` proves it at the end.

## Quick path: import the generated project

Steps 2, 3, 4 and 4b below describe the application block by block. You do not have to type it in:
`python run_demo.py --eae-project` generates it as native EAE blocks in `project/`.

| Folder in `project/` (one zip per block) | Contents |
|---|---|
| `TailingsGuard_TSF` | the 38 blocks of `fb/`, 5 small glue blocks (`glue/`), and the composites `TSF_WaterControl` (Step 3) and `TSF_Site` (Steps 4 and 4b: the whole scan, wired) |
| `TailingsGuard_DataReplay_S2`, `_T_PHASE` | the data lists of the S2 storm and the life-stage run |
| `TailingsGuard_DataReplay_Z1`, `_B1`, `_C1` | the three real failures: Sino-Metals, Brumadinho, Chinchorro |

`../SETUP.md` gives every click. In short:
1. In EAE, create a solution with the **Full Solution (Windows HMI)** template, in a local folder (not OneDrive). It has
   one application (`APP1`) and one Soft dPAC (`EcoRT_0`), which is what the installer expects.
2. **Close the solution**, then write the wired application into it:

   ```
   python run_demo.py --eae-install "C:\path\to\YourSolution" --live-scenario S2_demo
   ```

   Add `--auto-approve` for the exact check of Step 6 only: it approves every prompt, so no operator is in the loop.
   The installer:
   - adds or refreshes the blocks (to import them by hand instead, select all the zips of `project/TailingsGuard_TSF/`
     and of one data list; keep the file names: EAE reads the block type from them, and reports a missing licence if
     one does not match);
   - places the OPC UA blocks, the data list, `TSF_Site` and the scan loop on the Soft dPAC;
   - references `Standard.OPCUAClient` and switches on its editor (Step 1, items 2 and 3). The library comes with
     EAE 25.0 and runs on Soft dPAC, not on M580, M251, M262 or HA Soft dPAC;
   - sets the connection (namespace, security None), **Enable Client**, and `CATCH` for a real failure;
   - moves Runtime Simulation to port 51599 when 51499 is taken (an installed Soft dPAC service listens there);
   - writes the HMI (below).

   It only writes to a new application or one it made itself. Run it again to change scenario.
3. Open the solution. On **Deploy and Diagnostic**, profile **(Local Test)**: tick `EcoRT_0`, **Action > Runtime
   Simulation > Start**, then the green action button, **Login**, and in the Deploy To Run assistant **Clean**, **Deploy
   device configuration** (the first time; without it Enable Client stays off) and **Run**, then **Deploy**.
4. Prove the run with Step 6. To run again, deploy again: EAE puts the model back to the first step itself.

**To wire it by hand instead** of step 4, build the OPC UA link of Step 1, place one `TSF_Site` and one `DataReplay_x`,
and connect pins by name:

| `TSF_Site` pin | Connect to |
|---|---|
| `Out_x`, `Rec_x` | the `OPCUA_READ` value of `Model.Out.x`, `Model.Rec.x` |
| `Out_Level`, `Out_Flt...` | the same: the true pond level and what is broken, for the device blocks only |
| `Out_RepSpigot` ... `Out_RepSpillway` | the same: the site crew's six repair pulses. `TSF_Site` ORs each with its `Hmi_RESET_x` button |
| `In_x` | the `OPCUA_WRITE` value of `Model.In.x` (all are converted to the node's type) |
| `Data_Step`, `Data_Rain`, ... | `DataReplay_x.STEP_NO`, `.RAIN`, `.EVAP`, `.DEMAND`, `.SLURRY`, `.PHASE` (no SYMLINKs needed) |
| `Hmi_x` inputs | operator buttons. `TSF_Site` reads them once per scan: hold each press until the next `CNF`, then clear it |
| `Hmi_x` outputs | HMI displays |

```
start-up:  ... CALL.INITO -> DataReplay_x.INIT -> TSF_Site.INIT -> CALL Model.Start_x -> READ #1.REQ
first:     both reads
loop:      both reads and both writes confirmed -> E_SWITCH.EI (G = DataReplay_x.DONE; EO1: end of the list)
           E_SWITCH.EO0 -> DataReplay_x.REQ -> TSF_Site.REQ -> TSF_Hmi.REQ
           -> WRITE #1.REQ, WRITE #2.REQ, READ #1.REQ, READ #2.REQ, fired together in this order
```

There is no call that advances the model: it takes one step when both writes have arrived, and answers the reads behind them
with the new values. One connection keeps its requests in order, so a scan costs one round trip (about 49 ms in EAE's client).

Switch on `QO` after every OPC UA call and repeat a failed one after a second: a skipped call would lose a scan. For a real
failure, set `CATCH` on `TSF_Site` (it reaches SafeModeEstimator from there):

| Data list | `CATCH` |
|---|---|
| `DataReplay_Z1` (Sino-Metals) | 1500000.0 |
| `DataReplay_B1` (Brumadinho) | 3000000.0 |
| `DataReplay_C1` (Chinchorro) | 34000000.0 |
| all others | 12000000.0 |

**What is checked, and what is not**
- `--eae-project` compiles every block with EAE's own compiler (`FBTypeCompiler.exe`) when EAE is installed: no
  errors or warnings on EAE 25.0, with its 64 KB instance-memory limit on. This is a type check; the Studio makes
  the deployable build.
- `--eae-check` runs the generated files themselves, in Python, through all 37 scenarios, a storm with both
  level sensors lost, and the 20 life-stage and real-failure runs again with repairs reset from the HMI buttons
  instead of the `Rep` pulses: every `Model.In` value and HMI output equals the reference on every scan.
- **On EAE's own runtime** (EAE 25.0 Studio, simulated Soft dPAC on the same PC, 16 December 2026): the packages import,
  the Studio compiles the application with no errors or warnings, and it drives the Python model over OPC UA. The S2
  storm (4,032 scans) and the life-stage run T_PHASE (5,760 scans), hands-off as in Step 6, both gave a level and
  setpoint difference of 0.0000 from the reference on every scan (with an earlier loop of five round trips, 0.25 s per scan).
  S2 was run again after the red pressure alarm got its off-delay: still 0.0000, and the alarm is raised once (37 times before).
- **In normal mode** (same setup, S2): the prompt held the pumping until it was approved from the Studio, 6.8 simulated
  hours later. Peak 7.913 m, the same as the reference with that delay (`--operator-delay-h 6.83`: level within 0.0006 m).
- **With the HMI and the present loop** (same setup, `S2_demo`, days 2 to 14, 3,456 scans, no very-high-level trip,
  17 December 2026): nobody approving, and approved with the HMI's **Approve** button 15.6 simulated hours after the
  prompt. Both gave a level and setpoint difference of 0.0000 from the reference with the same operator on every scan.
  Approved: peak 7.96 m, the red pressure alarm clears on day 13.7. Not approved: peak 8.28 m, still red on day 14.
- **From a new solution** (same day): a fresh **Full Solution (Windows HMI)** solution, set up only with `SETUP.md`
  (the installer added the client library, its editor and the simulation port), with the renamed model address. Approved
  from the HMI 9.9 simulated hours after the prompt: 0.0000 level and setpoint difference on all 3,456 scans, peak 7.93 m.
- **Not checked yet:** the three real failures and the `T_PHASE` demo on EAE's runtime (their packages pass the EAE compiler
  and the generated network matches the reference in `--eae-check`), the HMI buttons other than Approve, a physical
  controller, and an encrypted OPC UA link.

**The HMI.** `--eae-install` writes three screens into the solution: Overview, Approval and Pumps.
1. Once per solution: create an HMI user in the Studio (**View > User Management**, **<new user>**; the password needs 8
   or more characters with an uppercase letter, a lowercase letter and a symbol). The HMI asks for it at every start.
2. After every install: **Build** in the HMI group of the Home tab, before you deploy.
3. With the application running: in the Solution Explorer, right-click **Canvases > 1280x980** and choose
   **Start Local HMI**. It can also be started late: it shows the latest values at once.
4. When Overview says "WAITS FOR YOU", open **Approval** and press **Approve** or **Reject**.

In `S2_demo` the prompt comes at day 3.2, about 17 seconds after the start. If nobody answers, the extra pumping stays off
for the whole run: there is no very-high-level trip to take over, only the LEVEL_HH alarm. The pond then peaks at 8.28 m
and is still at 8.10 m, with the pressure alarm red, on day 14 (approved after 1 h: peak 7.89 m, red clears on day 13.3).
To run without a person, install with `--auto-approve`.

The `.fbt` files are generated. Change `fb/*.st`, `glue/*.st` or `tsf/eae_wiring.py`, then run `--eae-project`.

## What is in this folder

| File | Use |
|---|---|
| `fb/*.st` | Structured Text for each Basic FB: interface declarations plus one `ALGORITHM` per event |
| `project/` | **Generated native EAE blocks and import packages** (quick path above) |
| `glue/*.st` | The sums, comparisons, resets and type conversions between the blocks, used by `TSF_Site` |
| `INTERFACES.md` | The same interfaces as tables, ready to type into the EAE interface editor |
| `params.csv` | Parameter values (CAT parameters), with units and who sets them on a real site |
| `opcua_nodes.csv` | Every OPC UA node as the server numbers it (`ns=2`; in EAE write `nsdi=X`, Step 1), its type, and the EAE pin it connects to |
| `data/DataReplay_S2_extreme_storm.st` | The data list as a DataReplay FB: 4,032 scans of the 200 mm storm scenario |
| `data/DataReplay_T_PHASE.st` | 20 days, operation → closure on day 5: the shortest run that exercises every lifecycle block |
| `data/DataReplay_R_CL.st` | 90-day closure season with two storms (25,920 scans; large) |
| `data/DataReplay_Z1_.., B1_.., C1_...st` | The three real failures: Sino-Metals (operation), Brumadinho (care & maintenance), Chinchorro (closure); see "Replay the three real failures" |
| `data/*.csv` | The same data lists as CSV |
| `test_vectors/<FB>.csv` | Every call of every block in the S2 reference run: inputs and outputs, for debugging one block at a time |
| `test_vectors/T_PHASE/<FB>.csv` | The same for the life-stage run (every lifecycle block active) |
| `test_vectors/{Z1,B1,C1}_*/<FB>.csv` | The same for the three real failures (Sino-Metals and Brumadinho: first 14 days) |
| `HMI_SPEC.md` | HMI screens, every element mapped to a block output, with mock-ups in `hmi/` |

## Conventions in the .st files

- **`VAR_INPUT`**: data inputs.
- **`VAR_INPUT (* PARAMETERS *)`**: inputs with constant values. Set them as constants on the instance, or as CAT
  parameters. Values are in `params.csv`.
- **`VAR_OUTPUT`**: outputs. **`VAR`**: internal variables (keep their initial values). **`VAR_TEMP`**: temporaries,
  which you can declare as internal variables if your EAE version has no temp section.
- **Algorithms**: each `ALGORITHM X ... END_ALGORITHM` is one ST algorithm. ECC: `START --(X)--> state X` runs
  algorithm X and fires the output event in the header comment, then returns to START.
  - Most blocks have `REQ -> CNF`.
  - Some also have `INIT -> INITO`.
  - `PumpStation` also has `STATUS -> STATUSO`.
- **Statements**: plain IEC 61131-3 ST, one per line. Only MIN, MAX, ABS, SQRT, LIMIT and INT_TO_LREAL. No
  RETURN; no reliance on short-circuit AND/OR.
- **Arrays**: sizes are fixed (24-scan frozen window, 144-scan inflow window, 25 hourly and 72 hourly histories,
  168 hourly trend samples, 32-event log). Keep them if you change parameters.
- **DWORD packing** (`AlarmPack`, `AlarmPack2`, `SurveillanceStatus`, `EventLog`) is done in UDINT and converted:
  EAE has no arithmetic on DWORDs.
- **Names**: EAE reserves `DT`, `WORD` and `STEP`, and rejects a trailing underscore. The scan period is `DT_S`
  (`DT` in `params.csv`) and the alarm words are `ALARM_WORD`.

---

## Step 0: the model on the computer

```
python run_demo.py --model-install C:\Users\<you>\TailingsGuardModel
```

This copies the pond model and the planner to a folder of their own and starts them in the background, without a window.
It runs on the main Python install (not a virtual environment), so install the packages there first:
`python -m pip install -r requirements.txt`.
Run it once, and again after a change to the code. From then on EAE does everything: it starts a run, calls each step
and can start over at any time.

- **Start with Windows:** run `autostart_on.ps1` from that folder once (no admin rights; `autostart_off.ps1` undoes it).
  Without it, double-click `Start TailingsGuard model.cmd` after a restart of the PC.
- **What it listens on:** `opc.tcp://127.0.0.1:48410/tailingsguard/model`, this PC only, security None, anonymous.
- **What it did:** `model.log`. Each finished run is in `results/eae_run_<scenario>.csv`.

**Done when:** `model.log` says "Waiting for EAE". Optional check: browse the server with any OPC UA client (for example
UaExpert). You should see `Objects/Model/In|Out|Rec|Fault|Info` and the methods `Start_S2`, `Start_T_PHASE`, ...

For development, `--model-server` runs the same server in a terminal.

## Step 1: OPC UA link (proposal phase 2)

`--eae-install` does items 2 to 5 itself; this is how to do them by hand.

1. Create a new solution and add a **Soft dPAC** device (the Simulation dPAC runs on this PC).
2. Reference the client library: Solution Explorer → right-click the solution → **References** → **Installed
   Libraries** → **Standard.OPCUAClient** → **Add** → **OK**.
3. Enable the client editor: right-click the project → **Options → IEC61499 → Settings** → tick **Enable OPCUA
   Client configuration** → **Save**.
4. Check the device's client is on: Logical Devices editor → Properties → **Runtime Configuration →
   Communication → OPCUA → Enable Client** = **True**. It is False in a new solution.
5. Add an **OPCUA_CONNECT** block:
   - `ID` = `'MODEL'`, `URI` = `'opc.tcp://127.0.0.1:48410/tailingsguard/model'` (EAE strings take single quotes).
   - In the OPC UA Client editor, open its **Security Configuration**: Security Policy **None**, Security Mode
     **None**, Authentication **Anonymous**. A Soft dPAC for Windows client can only connect unsecured.
   - Add the namespace URI `'urn:tailingsguard:tsf'` and note the index **EAE** gives it (call it `X`; 1 if it is the first).
     Write node IDs with `nsdi=X`, EAE's own index. `ns=` means the server's index, which can change on a restart.
6. Fire `INIT`, then `CONNECT`. **Done when** `STATUS = Connected`.
7. Add an **OPCUA_READ** with `CONNECTION_ID` from `OPCUA_CONNECT.CONNECTION`, one node `NODE_ID1 =
   'nsdi=X;s=Model.Out.L1'` and `VALUE1` of type LREAL. Fire `INIT`, then `REQ`. **Done when** `VALUE1` shows about
   6.0. If it errors, check the namespace index first.
8. Add an **OPCUA_CALL** with `OBJECT_ID = 'nsdi=X;s=Model'`, `METHOD_ID = 'nsdi=X;s=Model.Start_S2_DEMO'` and 0
   arguments. Fire `REQ`. **Done when** the model's log says `EAE starts S2_demo`. The model then takes one step each time
   both halves of `Model.In` have been written (Step 4).

## Step 2: the Basic FBs

Create one Basic FB per file in `fb/`, in this order (each builds on what you have just checked):

| # | Block | Check with `test_vectors/<FB>.csv` |
|---|---|---|
| 1 | LevelSensorCheck | set X / QUALITY_OK from a row, fire REQ, compare OK, STATUS |
| 2 | LevelSelect | stateless: any row |
| 3 | SafeModeEstimator | INIT, then the rows in order |
| 4 | LevelControl | INIT, then the rows in order |
| 5 | PiezoCheck | rows in order (the trigger states latch; RED clears after an hour below its deadband) |
| 6 | InflowEstimator | rows in order; outputs become VALID after 36 calls |
| 7 | Watchdog, 8 ModeSelect | stateless |
| 9 | HighLevelAlarm | rows in order |
| 10 | ApprovalGate | rows in order |
| 11 | ContingencyPondGuard, 12 DrawdownGuard, 13 PorePressureGuard, 14 RampLimiter | stateless |
| 15 | PumpInterlocks | INIT sets Q_OUT = 0.95 |
| 16 | AlarmPack | stateless |
| 17 | PumpStation | INIT; then STATUS and REQ rows in order (the event column tells you which) |
| 18 | MakeupValveControl | rows in order |
| 19 | InspectionScheduler | INIT, then rows in order |
| 20 | DataReplay | from `data/DataReplay_S2_extreme_storm.st` |
| 21 | GateBase | stateless (used inside TSF_WaterControl) |

Lifecycle layer (Step 4b), checked with `test_vectors/T_PHASE/<FB>.csv`:

| # | Block | Notes |
|---|---|---|
| 22 | LifecycleManager | rows in order; PHASE starts at −1 and takes the first PHASE_REQ without a prompt |
| 23 | DesignBasisGuard | rows in order (0.05 m reset band) |
| 24 | OutflowAllocator | STATUS then REQ, like PumpStation |
| 25 | DecantControl | rows in order |
| 26 | DepositionControl | INIT, then rows in order (12 h spigot alternation) |
| 27 | SeepageControl | rows in order (lead/lag sump pumps) |
| 28 | SeepageMonitor | rows in order |
| 29 | SpillwayMonitor | rows in order |
| 30 | TrendMonitor | rows in order; outputs change once an hour, after 72 hourly samples |
| 31 | TreatmentControl | stateless |
| 32 | AlarmPack2 | stateless |
| 33 | SurveillanceStatus | stateless |
| 34 | EventLog | rows in order |

For stateless blocks a few rows are enough. For blocks with memory, the test vectors are mainly for debugging:
the end-to-end check in Step 6 is the real test.

**DataReplay.** Use the generated `DataReplay_x` composites. The single block in `data/*.st` does not fit in EAE: the
S2 list needs 137 KB in one instance and the limit is 64 KB, so the generated version splits it over several blocks.

## Step 3: composite TSF_WaterControl

Create a **Composite FB** `TSF_WaterControl`. Interface:

- **Event in:** REQ. **Event out:** CNF.
- **Data in:** T, L1, L1_OK, L2, L2_OK, PP1, PP1_OK, PP2, PP2_OK, QPUMP, RAIN, CAP, DEMAND, CP_FRAC, REC_T,
  REC_VALID (wire TRUE), REC_Q, REC_INFEASIBLE, APPROVE, REJECT, and from LifecycleManager H_SP, DD_MAX, PLANT_ON,
  Q_FF. For the storm-only build wire H_SP = 6.0, DD_MAX = 0.30, PLANT_ON = TRUE, Q_FF = 0.
- **Data out:**
  - setpoint and mode: Q_SP, DISPLAY_MODE, ALARMS (DWORD);
  - process values: H, RU, RATE, QIN, QIN_VALID;
  - approval: PENDING, PROMPT_ACTIVE, PROMPT_T, PROMPTS, APPROVALS, REJECTIONS;
  - for the inspection scheduler: LEVEL_OK, L1_FAULT, L2_FAULT, PP_LOST, AMBER, HH, FRESH.

Instances: V1, V2 (LevelSensorCheck), LSEL, SAFE, LC, PIEZO, INFLOW, WD, MODE (`USE_OPT` = TRUE), HHI, GBASE
(GateBase), GATE, CPG, DDG, PPG, RAMP, PIL, PACK.

**Event chain (the priority order):** REQ → V1 → V2 → LSEL → SAFE → LC → PIEZO → INFLOW → WD → MODE → HHI → GBASE →
GATE → CPG → DDG → PPG → RAMP → PIL → PACK → CNF. Connect each block's CNF to the next block's REQ, and INIT/INITO the
same way for the blocks that have INIT.

**Data connections**

| Block | Input ← source |
|---|---|
| V1 | X ← L1, QUALITY_OK ← L1_OK |
| V2 | X ← L2, QUALITY_OK ← L2_OK |
| LSEL | L1 ← L1, L2 ← L2, OK1 ← V1.OK, OK2 ← V2.OK |
| SAFE | LEVEL_OK ← LSEL.LEVEL_OK, H_MEAS ← LSEL.H_MEAS, RAIN ← RAIN, QPUMP ← QPUMP |
| LC | H ← SAFE.H, DEMAND ← DEMAND, H_SP ← H_SP, Q_FF ← Q_FF |
| PIEZO | T ← T, PP1 ← PP1, Q1_OK ← PP1_OK, PP2 ← PP2, Q2_OK ← PP2_OK |
| INFLOW | T ← T, H ← SAFE.H, QPUMP ← QPUMP, LEVEL_OK ← LSEL.LEVEL_OK, QIN_MODEL ← SAFE.QIN_MODEL |
| WD | T ← T, REC_T ← REC_T, REC_VALID ← REC_VALID, REC_Q ← REC_Q |
| MODE | LEVEL_OK ← LSEL.LEVEL_OK, FRESH ← WD.FRESH, REC_Q ← REC_Q, REC_INFEASIBLE ← REC_INFEASIBLE, Q_LEVEL ← LC.Q, DEMAND ← DEMAND, CAP ← CAP, T ← T |
| HHI | H ← SAFE.H |
| GBASE | DEMAND ← DEMAND, LQ ← LC.Q, PLANT_ON ← PLANT_ON |
| GATE | MODE ← MODE.MODE, Q_IN ← MODE.Q_REQ, DEMAND ← GBASE.Q, T ← T, APPROVE ← APPROVE, REJECT ← REJECT |
| CPG | Q_IN ← GATE.Q_OUT, CP_FRAC ← CP_FRAC, DEMAND ← DEMAND |
| DDG | Q_IN ← CPG.Q_OUT, RATE ← INFLOW.RATE, QIN ← INFLOW.QIN, VALID ← INFLOW.VALID, AMBER ← PIEZO.AMBER, HH ← HHI.HH, H ← SAFE.H, DD_MAX ← DD_MAX |
| PPG | Q_IN ← DDG.Q_OUT, RED ← PIEZO.RED, QIN ← INFLOW.QIN, VALID ← INFLOW.VALID, CAP ← CAP |
| RAMP | Q_IN ← PPG.Q_OUT, **Q_LAST ← PIL.Q_OUT** (feedback) |
| PIL | Q_IN ← RAMP.Q_OUT, LEVEL_OK ← LSEL.LEVEL_OK, H ← SAFE.H, CAP ← CAP |
| PACK | A0 ← LSEL.DISAGREE, A1 ← LSEL.L1_FAULT, A2 ← LSEL.L2_FAULT, A3 ← SAFE.LEVEL_LOST, A4 ← PIEZO.PP_LOST, A5 ← MODE.FORECAST_CAPACITY, A6 ← MODE.OPTIMIZER_STALE, A7 ← HHI.HH, A8 ← GATE.A_PENDING, A9 ← GATE.A_REJECTED, A10 ← CPG.CP_FULL, A11 ← DDG.LIMITING, A12 ← PIEZO.AMBER, A13 ← PIEZO.RED, A14 ← PIL.DRY_RUN, A15 ← WD.REC_BAD, A16 ← MODE.REC_LOW, MODE ← MODE.MODE |

**Outputs**

| Group | Composite output ← source |
|---|---|
| Setpoint, mode, alarms | Q_SP ← PIL.Q_OUT, DISPLAY_MODE ← PACK.DISPLAY_MODE, ALARMS ← PACK.ALARM_WORD |
| Process values | H ← SAFE.H, RU ← PIEZO.RU, RATE ← INFLOW.RATE, QIN ← INFLOW.QIN, QIN_VALID ← INFLOW.VALID |
| Approval | PENDING ← GATE.PENDING, PROMPT_ACTIVE ← GATE.PROMPT_ACTIVE, PROMPT_T ← GATE.PROMPT_T, PROMPTS ← GATE.PROMPTS, APPROVALS ← GATE.APPROVALS, REJECTIONS ← GATE.REJECTIONS |
| For InspectionScheduler | LEVEL_OK ← LSEL.LEVEL_OK, L1_FAULT ← LSEL.L1_FAULT, L2_FAULT ← LSEL.L2_FAULT, PP_LOST ← PIEZO.PP_LOST, AMBER ← PIEZO.AMBER, HH ← HHI.HH, FRESH ← WD.FRESH |

This is exactly `TSF_WaterControl.run()` in `tsf/eae_fbs.py`, if you want to read it as code.

### Checks on the optimizer's recommendation

The optimizer's only output that reaches equipment is `REC_Q`, the total reclaim flow. Too high a value was
always bounded (approval gate, guards, ramp, pump capacity). Too low or invalid values are now caught as well:
- **Watchdog**: a NaN, negative or above-capacity value counts as invalid (`REC_QMAX` = installed outflow:
  three pumps plus the decant at the crest; in closure the recommendation is total outflow, not pumping only). It is handled like a
  stale recommendation (FALLBACK to level control) and raises alarm `REC_INVALID`; `BAD_COUNT` counts them. The
  NaN test is `REC_Q <> REC_Q`. **Check on the target runtime** that this is TRUE for NaN (IEEE 754): write NaN
  to `Model.Rec.Q` from the model server (`--model-server` has no switch for it; set it in a Python shell) and
  watch the alarm.
- **ModeSelect**: a valid recommendation is never applied below a floor: the smaller of level control's flow and
  plant demand, less `REC_FLOOR_TOL`, never above `CAP`. Under the floor it is raised and alarm `REC_LOW` is set.
  Under it for `REC_LOW_S` (1 h), EAE falls back to level control.
- In every committed run the working optimizer stays above the floor (closest: 0.018 m³/s under level control or
  demand, inside the 0.05 tolerance). One run changed: in S13 (discharge valve shut), the recommendation made
  while the pumps were tripped (pump nothing) is no longer applied for up to an hour after they restart. It
  is still 0 h above the limit, and make-up water bought falls from 1,357 to 253 m³.
- Not added: a floor at level control's flow above the maximum operating level. Above MOL the optimizer often
  pumps less than level control on purpose (the contingency pond is nearly full, and overflowing it is a
  release). A floor there changed real results, so the check above is the one used. With the
  optimizer forced to NaN, −1, 0, 0.3, 5.0 or +inf, the 200 mm storms give exactly the EAE-alone result
  (self-test, Python and Structured Text).

### Valve travel

Valve positions (decant, treatment feed, make-up) can step from 0 to 100 % in one 5-minute scan in the model.
Real actuators have a travel time and a site may limit it further (water hammer, treatment plant inflow). Add a
per-valve travel-rate limit in EAE when porting (site settings: `DEC_RATE`, `TREAT_RATE`, `MAKEUP_RATE`, %/min),
set from the valve datasheets. Not modelled here.

## Step 4: the scan cycle (application network)

One scan = one 5-minute step. EAE triggers the next scan only when the previous one has finished:

```
start-up:  OPCUA_CONNECT.INIT -> CONNECT -> CONNECTO -> READ.INIT -> WRITE.INIT -> CALL.INIT -> blocks' INIT
           -> CALL Model.Start_x -> READ.REQ
loop:      READ.CNF and WRITE.CNF (E_REND) -> DataReplay.REQ -> (SYMLINK source REQ) -> PumpStation.STATUS
           -> TSF_WaterControl.REQ -> PumpStation.REQ -> MakeupValveControl.REQ -> InspectionScheduler.REQ
           -> WRITE.REQ, then READ.REQ straight behind it
stop:      when DataReplay.DONE, gate the loop (E_SWITCH on DONE)
```

There is no delay in the loop: it runs as fast as the link allows, about 49 ms per 5-minute scan (one day in 14 s). To slow it
down for a talk, put an `E_DELAY` between the `E_REND` and `DataReplay.REQ`.

**OPCUA_READ (one block, 23 values).** `NODE_ID1..23` follow `opcua_nodes.csv` in order: `Model.Out.*` (17) then
`Model.Rec.*` (6). Types: Double → LREAL, Boolean → BOOL.

| Read value | Goes to |
|---|---|
| SimTime | TSF.T, PumpStation.T, InspectionScheduler.T |
| L1, L2, PP1, PP2 + their `_OK` | TSF |
| PP3, PP3_OK | InspectionScheduler |
| Level, FltPumpTrip, FltValveClosed | PumpsDevice.H, TRIP, VALVE_CLOSED (and DecantDevice.H) |
| PGA | InspectionScheduler.PGA |
| TankFrac | MakeupValveControl.TANK |
| CPFrac | TSF.CP_FRAC |
| Rec.T, Rec.Q, Rec.Infeasible | TSF.REC_T, REC_Q, REC_INFEASIBLE |
| Rec.FcRain72 | InspectionScheduler.FC_RAIN72 |
| Rec.Emergency, Rec.P90 | HMI |

**Other inputs**

| Block | Input ← source |
|---|---|
| TSF_WaterControl | RAIN, DEMAND ← SYMLINK `TSF.Rain`, `TSF.Demand`; CAP ← PumpStation.CAP (lifecycle build: OutflowAllocator.CAP); APPROVE / REJECT ← HMI buttons |
| PumpStation | Q_SP ← TSF.Q_SP (lifecycle build: OutflowAllocator.Q_PUMP_SP); RUN_FB1..3, AVAIL1..3, P_DISCH ← PumpsDevice **(prev)**; RESET ← HMI button |
| PumpsDevice | RUN1..3, SPEED1..3 ← PumpStation. Its Q is TSF.QPUMP (lifecycle build: + Out.DecFlow) on the next scan |
| ValveDevice (make-up) | POS ← MakeupValveControl.POS; Q_MAX = 1.2 |
| InspectionScheduler | RU, H, LEVEL_OK, L1_FAULT, L2_FAULT, PP_LOST, AMBER, HH ← TSF outputs; RATE ← TSF.RATE; RATE_VALID ← TSF.QIN_VALID; FC_FRESH ← TSF.FRESH; RAIN ← `TSF.Rain`; DONE ← HMI button; lifecycle inputs in Step 4b (storm-only build: BEACH = 220 − 20 × H, DD_MAX = 0.30, GREEN_S = 604800, warnings FALSE) |

**OPCUA_WRITE (one block, 18 values).** `Model.In.*` in the order of `opcua_nodes.csv`:

| Node(s) | ← source |
|---|---|
| Step, Rain, Evap, Demand, Slurry | DataReplay (via SYMLINK) |
| Run1..3, QPump, PDisch | PumpsDevice.RUN_FB1..3, Q, P_DISCH |
| QMakeup | ValveDevice (make-up).Q |
| QSet | TSF.Q_SP |
| EAELevel | TSF.H |
| EAECap | PumpStation.CAP |
| Mode | TSF.DISPLAY_MODE |
| AlarmWord | TSF.ALARMS |
| InspScore | InspectionScheduler.SCORE |
| InspBand | InspectionScheduler.BAND |

**SYMLINKs.** DataReplay's outputs go to one `SYMLINKMULTIVARSRC` (library Runtime.Base) with
`NAME1..5 = 'TSF.Rain', 'TSF.Evap', 'TSF.Demand', 'TSF.Slurry', 'TSF.Step'`. Fire its REQ after DataReplay.CNF.
Every place that needs these values uses a `SYMLINKMULTIVARDST` with the same names; its CNF tells you the value
arrived. Right-click the block body to set the number of values and their types (LREAL; Step DINT).

**Done when:**
- the simulated day advances on the HMI (and in `model.log` of the model's folder);
- `Info.DataMismatch` stays **0**, which proves EAE's data list equals the model's.

## Step 4b: the lifecycle layer

For a life-stage run EAE calls `Model.Start_T_PHASE` instead of `Model.Start_S2`. Replace
DataReplay with `data/DataReplay_T_PHASE.st`, which adds a `PHASE` output; add `'TSF.Phase'` (INT) to the SYMLINK
source.

**Scan order.** The new blocks go around the water-control blocks. Each line is an event chain (CNF → next REQ):

```
both reads and both writes confirmed -> DataReplay.REQ -> SYMLINK
-> LifecycleManager.REQ -> PumpStation.STATUS -> OutflowAllocator.STATUS -> TSF_WaterControl.REQ
-> OutflowAllocator.REQ -> PumpStation.REQ -> DecantControl.REQ -> MakeupValveControl.REQ
-> DepositionControl.REQ -> SeepageControl.REQ -> SeepageMonitor.REQ -> SpillwayMonitor.REQ -> TrendMonitor.REQ
-> TreatmentControl.REQ -> DesignBasisGuard.REQ -> InspectionScheduler.REQ -> AlarmPack2.REQ
-> SurveillanceStatus.REQ -> EventLog.REQ -> PumpsDevice.REQ -> DecantDevice.REQ -> SumpPumpsDevice.REQ
-> SpigotsDevice.REQ -> ValveDevice.REQ (make-up, treatment)
-> WRITE #1.REQ, WRITE #2.REQ, READ #1.REQ, READ #2.REQ (fired together; the model steps when both writes are in)
```

This order is `Site.status()` then `Site._scan_agent()` in `tsf/application.py`. Where a block reads another block's
output from later in the scan (a feedback), it gets the previous scan's value. Those wires are marked **(prev)**.

**OPCUA_READ #2 (21 values)**: `Model.Out.SeepFlow … RepSpillway` in the order of `opcua_nodes.csv`. The six
`Rep…` values are the site crew (on the model side): TRUE for one scan when it has repaired that fault, so the
block that latched it resets, exactly as in the offline reference. The crew goes out a fixed time after EAE
alarms on a fault (it reads the alarm words EAE writes), as offline.
**OPCUA_WRITE #2 (19 values)**: `Model.In.Phase … EventCount`. Each block stays at or under 32 nodes.

| Block | Input ← source |
|---|---|
| LifecycleManager | T ← SimTime; PHASE_REQ ← `TSF.Phase`; H ← TSF.H **(prev)**; CONFIRM ← HMI "Confirm stage change"; MOL_REDUCE ← SeepageMonitor.WARN OR TrendMonitor.WARN **(prev)**; CLEAR ← HMI "Clear head reduction" (engineer) |
| OutflowAllocator (STATUS) | PUMP_CAP ← PumpStation.CAP; H ← TSF.H **(prev)**; PUMPS_ON, DECANT_ON, PLANT_ON ← LifecycleManager; DEC_FACTOR ← DecantControl.DEC_FACTOR **(prev)** |
| TSF_WaterControl | CAP ← OutflowAllocator.CAP; QPUMP ← PumpsDevice.Q **(prev)** + Out.DecFlow; H_SP, DD_MAX, PLANT_ON, Q_FF ← LifecycleManager |
| OutflowAllocator (REQ) | Q_REQ ← TSF.Q_SP |
| PumpStation (REQ) | Q_SP ← OutflowAllocator.Q_PUMP_SP |
| DecantControl | Q_SP ← OutflowAllocator.Q_DEC_SP; DEC_FLOW ← Out.DecFlow; H ← TSF.H; RESET ← Out.RepDecant OR HMI button |
| DepositionControl | T ← SimTime; ENABLE ← LifecycleManager.DEPOSITION_ON; BEACH_SURVEY ← Out.BeachSurvey; H ← TSF.H; SFB1..4 ← SpigotsDevice.FB1..4 **(prev)**; RESET ← Out.RepSpigot OR HMI button |
| SeepageControl | SUMP ← Out.SumpFrac; RFB1/2, AV1/2 ← SumpPumpsDevice **(prev)**; RESET ← Out.RepSump OR HMI button |
| SeepageMonitor | H ← TSF.H; LEVEL_OK ← TSF.LEVEL_OK; SEEP ← Out.SeepFlow; TURB ← Out.Turb; RESET ← Out.RepPiping OR HMI button (engineer accepts the repaired seepage) |
| SpillwayMonitor | H ← TSF.H; SPILL_FLOW ← Out.SpillFlow; ENABLE ← LifecycleManager.PHASE = 3; RESET ← Out.RepSpillway OR HMI button |
| TrendMonitor | ENABLE ← LifecycleManager.TREND_ON; RU ← TSF.RU; H ← TSF.H; SEEP_RATIO, SEEP_OK ← SeepageMonitor.RATIO, RATIO_OK; RAIN ← `TSF.Rain`; RESET ← Out.RepPiping OR Out.RepPressure OR HMI button |
| TreatmentControl | ENABLE ← LifecycleManager.TREAT_ON; CP_FRAC ← Out.CPFrac; TREATED_TODAY ← Out.TreatedToday |
| DesignBasisGuard | H ← TSF.H; MOL ← LifecycleManager.MOL; LEVEL_OK ← TSF.LEVEL_OK |
| InspectionScheduler (new inputs) | BEACH ← DepositionControl.BEACH_EST; DD_MAX, GREEN_S ← LifecycleManager.DD_MAX, INSP_GREEN_S; SEEP_WARN ← SeepageMonitor.WARN; TREND_WARN ← TrendMonitor.WARN; ABOVE_MOL ← DesignBasisGuard.ABOVE_MOL |
| AlarmPack2 | A0..A19 in the bit order of `AlarmPack2.st`: LifecycleManager.PHASE_PENDING, DesignBasisGuard.ABOVE_MOL, DepositionControl.SPIGOT_BLOCKED, .BEACH_LOW, DecantControl.BLOCKED, SeepageControl.PUMP_FAULT, .SUMP_HIGH, .OVERFLOW, SeepageMonitor.ANOMALY, .TURB_HIGH, .PIPING, TrendMonitor.WARN, TreatmentControl.PERMIT_REACHED, SpillwayMonitor.BLOCKED, PumpStation.OVERPRESSURE, .PUMP_FAULT, InspectionScheduler.OVERDUE, .EQ_LATCH, BAND = 2, BAND = 3 |
| SurveillanceStatus | the matching outputs above, plus TSF.H, L1_FAULT, L2_FAULT, LEVEL_LOST (SAFE), PP_LOST, AMBER, RED (PIEZO), InspectionScheduler.BAND |
| EventLog | T ← SimTime; WORD1 ← TSF.ALARMS; WORD2 ← AlarmPack2.ALARM_WORD |

**WRITE #2 sources**:
- `Phase` ← `TSF.Phase`;
- `Spig1..4` ← SpigotsDevice.OPEN1..4 (commands from DepositionControl.S1..S4, faults from `Out.FltSpig1..4`);
- `DecPos`, `QDec` ← DecantDevice.POS_FB, Q (command DecantControl.POS, fault `Out.FltDecant`);
- `SumpRun1/2`, `QSump` ← SumpPumpsDevice.RUN_FB1/2, Q (commands SeepageControl.P1/P2, faults `Out.FltSump1/2`);
- `QTreat` ← ValveDevice (treatment, Q_MAX = 0.4).Q (command TreatmentControl.POS);
- `EAEPhase`, `EAEHsp`, `EAEMol`, `EAEQff`, `EAEOptOn` ← LifecycleManager.PHASE, H_SP, MOL, Q_FF, OPT_ON (the
  optimizer works to the same targets);
- `AlarmWord2` ← AlarmPack2.ALARM_WORD;
- `StatusWord` ← SurveillanceStatus.STATUS_WORD;
- `EventCount` ← EventLog.COUNT.

In the lifecycle build, `EAECap` in WRITE #1 is OutflowAllocator.CAP.

**Done when:**
- the run passes day 5 and the HMI shows "Stage change requested: closure";
- after you press Confirm, LifecycleManager.PHASE = 2, the reclaim plant stops (PLANT_ON FALSE), the decant opens,
  and the level follows the closure curve (H_SP falls 0.05 m/day);
- `--compare-eae` passes on T_PHASE (Step 6).

## Step 5: HMI

The full lifecycle HMI is specified in **`HMI_SPEC.md`**, with a mock-up per screen. The storm-only build needs
just these screens:

1. **Overview**:
   - pond level bar with lines at the very-high alarm level (7.7 m) and the limit (8.0 m);
   - beach length (= 220 − 20 × level) and freeboard (= 10 − level);
   - pore-pressure ratio with amber/red lines;
   - mode (DISPLAY_MODE: 0 level control, 1 predictive, 2 fallback, 3 SAFE);
   - active alarms decoded from ALARMS (bit order in `AlarmPack.st`).
2. **Approval panel**:
   - visible while PROMPT_ACTIVE and PENDING;
   - shows the recommended flow (Rec.Q), the plan's p90 peak level (Rec.P90) and the forecast rain (Rec.FcRain72);
   - **Approve** and **Reject** buttons pulse TSF.APPROVE / TSF.REJECT.
3. **Pump station**: per pump, run command and feedback, speed, availability; discharge pressure; **Reset trip**
   button (PumpStation.RESET).
4. **Water supply**: tank level and make-up valve position.
5. **Inspection**:
   - score gauge 0-100 and the band colour (green / yellow / orange / red);
   - time to DUE_T; OVERDUE alarm;
   - **Inspection done** button (InspectionScheduler.DONE).
6. **Presenter panel**: buttons that write TRUE to `Model.Fault.PumpTrip`, `L1Freeze`, `LevelsLost`, `ValveClosed`,
   `Earthquake`, `KillOptimizer` (a separate OPCUA_WRITE, fired by the button). The lifecycle build adds
   `SpigotBlock`, `SumpPumpFail`, `DecantBlock`, `Piping`, `PressureCreep`, `SpillwayDebris` and `CrewRepair`
   (the crew fixes everything found; then press the matching RESET buttons).

Buttons should give a one-scan pulse: the blocks latch what they need.

## Step 6: prove EAE matches the reference

1. Deploy the EAE application and let it run to the end of the data list. The model then writes
   `results/eae_run_S2_extreme_storm.csv` in its own folder (`TailingsGuardModel`).
2. Compare:
   ```
   python run_demo.py --compare-eae C:\Users\<you>\TailingsGuardModel\results/eae_run_S2_extreme_storm.csv --live-scenario S2_extreme_storm
   ```

**Done when:** PASS, meaning a peak level within 0.02 m and the same mode sequence as the reference.

For the lifecycle build, do the same with `--live-scenario T_PHASE` and confirm the stage change about 6 scans
after the prompt (the reference operator answers after 30 minutes).

The operator's timing matters, because approvals change pumping (inspections don't):

- **Hands-off check (exact).** Temporarily wire `TSF_WaterControl.APPROVE` to TRUE (`--eae-install ... --auto-approve` does it, and confirms a change of stage), run, then compare with
  `--operator-delay-h 0`. Expect differences of 0.
- **Live operator.** The default reference approves 30 minutes (6 scans) after each prompt. Pressing Approve
  roughly 6 scans after the prompt gives a near-identical run.

### Replay the three real failures (one per life stage)

Each replay is a DataReplay block in `eae/data/` with the real weather before the failure, and the life stage in
its `phase` column, so LifecycleManager adopts the stage on the first scan (no prompt). All three need the
lifecycle layer (Step 4b). The faults (pressure rise, erosion, blocked line) and the starting pond are on the
model-server side, and so is the site crew: it repairs a fault a set time after EAE alarms on it and
pulses `Out.Rep…` so EAE resets the block (OPCUA_READ #2). In EAE only `CATCH` changes (Chinchorro's lower 9.0 m crest is on the model side):

| Replay | Stage | DataReplay block | Length (5-min scans) | `CATCH` (SafeModeEstimator) |
|---|---|---|---|---|
| Sino-Metals, Feb 2025 | operation (0) | `DataReplay_Z1_sino_metals_2025.st` | 49 days (14,112) | **1,500,000 m²** |
| Brumadinho, Jan 2019 | care & maintenance (1) | `DataReplay_B1_brumadinho_2018.st` | 117 days (33,696) | **3,000,000 m²** |
| Chinchorro, Jun 2024 | closure (2) | `DataReplay_C1_chinchorro_2024.st` | 17 days (4,896) | **34,000,000 m²** |

For each one:

1. Set the parameters, swap in the DataReplay block (the generated `DataReplay_Z1`, `_B1` or `_C1` from `project/`:
   the single blocks named above do not fit in EAE), with its own `Model.Start_Z1`, `_B1` or `_C1` call. `--eae-install`
   with `--live-scenario <name>` does all of this (`Z1_sino_metals_2025`, `B1_brumadinho_2018` or `C1_chinchorro_2024`).
   For Chinchorro the server gives the optimizer the forecast as it was actually issued.
2. Run to the end of the list, then compare:
   `python run_demo.py --compare-eae C:\Users\<you>\TailingsGuardModel\results\eae_run_<name>.csv --live-scenario <name>`.
3. Expected (reference, `docs/INCIDENTS.md`):
   - Sino-Metals: erosion found after 21.8 h; 9,344 m³ released (today's routine: 6.8 days, 108,828 m³).
   - Brumadinho: pressure rise reported after 6.9 days; never red (today's routine: 179 h at red, never reported).
     The 6.9 days belong to this run's sensor noise. Over 12 other noise patterns the rise was always reported, after
     6.9 to 14.0 days, and never without a rise.
   - Chinchorro: peak 8.36 m, no overtopping (today's routine overtops on 14 June, 137,389 m³).
4. Test vectors: `eae/test_vectors/C1_chinchorro_2024/` (whole run), `Z1_sino_metals_2025/` and
   `B1_brumadinho_2018/` (first 14 days, to keep the files small; the whole run is checked by step 2).

**Demo speed.** About 49 ms per scan on the simulated Soft dPAC. For a presentation use the short versions: they start a few
days before the event and stop after it.

| Story | Short version | Days shown | Scans | Time | Whole run |
|---|---|---|---|---|---|
| Extreme storm | `S2_demo` | 2 to 14 | 3,456 | about 2.8 min (days 2 to 10: 1.9 min, measured) | about 3.5 min |
| Operation to closure | `T_PHASE_demo` | 4 to 14.5 | 3,024 | about 2.5 min | about 5 min |
| Sino-Metals | `Z1_demo` | 28 to 36 | 2,304 | about 1.9 min | about 12 min |
| Brumadinho | `B1_demo` | 59 to 76.5 | 5,040 | about 4.1 min | about 28 min |
| Chinchorro | `C1_demo` | 9 to 16 | 2,016 | about 1.6 min | about 4 min |

Install one with `--eae-install SOLUTION_FOLDER --live-scenario <short version>`. To switch stories without a command, keep
one copy of the solution per story and open the one you want in the Studio.

A short version starts with its own settled pond and an empty trend history, so its times differ a little from the whole run.
The Brumadinho trend warning comes on day 75.0 instead of 66.9, and the Sino-Metals sump overflows about a day earlier. Quote
results from the whole runs. `--compare-eae` compares a short version with the same short version of the reference.

`DataReplay_B1_brumadinho_2018.st` is far over EAE's 64 KB instance limit as one block. The generated `DataReplay_B1` splits it
over 23 blocks, which EAE's compiler accepts; check early that the Soft dPAC has the memory for it (about 1.1 MB of data).

Rehearse any of them on one PC without EAE:
`python run_demo.py --rehearse --live-scenario <name> --speed 20000`.

## Security: IEC 62443 zones and conduits

The demo runs OPC UA with security mode **None** on one PC. A site deployment would use this structure:

| Zone | What is in it | Security level target |
|---|---|---|
| Control | EAE (Soft dPAC or dPAC), I/O, pump and valve drives, the interlocks | highest: no direct path from IT |
| Supervisory | EAE HMI, operator approvals, event log | high |
| IT | optimizer, forecast ingest, reporting | medium |
| External | weather forecast service | untrusted |

| Conduit | Carries | Protection on site |
|---|---|---|
| OPC UA READ group | readings and the optimizer's recommendation into EAE | Sign&Encrypt, X.509 certificates, read-only role |
| OPC UA WRITE group | EAE's commands and status out | Sign&Encrypt, certificates, the only writer to the equipment nodes |
| Forecast feed | weather service → optimizer | outbound HTTPS from IT only, via a DMZ |

What the design already gives:
- The optimizer never touches equipment. Its single output, a flow recommendation, goes through EAE's Watchdog
  (age and value checks), ModeSelect (floor, fallback), the approval gate, the guards and the pump interlocks.
- Interlocks (dry run, overpressure), the very-high-level alarm and the watchdog run in EAE, independent of the IT zone.
  There is no very-high-level trip: above 7.7 m EAE raises LEVEL_HH and allows twice the drawdown rate, but the pump
  setpoint still comes from the planner (after approval), the level controller and the guards.
- Losing the IT zone entirely is a tested case: S8 (optimizer stops) and S15 (optimizer outputs nonsense) fall
  back to level control.

What a deployment adds: Sign&Encrypt with certificates on both OPC UA groups, user roles for approvals on the HMI,
a firewall or DMZ between the IT and supervisory zones, and logging of OPC UA sessions.

## Troubleshooting

| Symptom | Check |
|---|---|
| OPCUA_CONNECT never Connected | model server running; URI uses 127.0.0.1 and port 48410; security None / Anonymous; Windows firewall allows python on private networks |
| OPC UA blocks give -100 | the client is off: set **Enable Client** to True, then deploy with **Deploy device configuration** ticked |
| READ gives -355, "node does not exist" (the log also says "Datatype mismatch") | write `nsdi=X`, with the index EAE gave `urn:tailingsguard:tsf` in the client editor. `ns=X` is the server's index |
| "Invalid component name" on compile | a block instance has the name of an ST keyword or function (seen: `IN`, `SEL`). `FBTypeCompiler.exe` accepts these, the Studio does not |
| An OPC UA block shows "Can't load element" | its node list changed, so the Studio gives it a new type name: see `HASH` in `tsf/eae_app.py` |
| Runtime log | `%LOCALAPPDATA%\Schneider Electric\LocalTest\<solution>\EcoRT_0\log\log.txt` |
| Step count does not advance | both OPCUA_WRITE blocks must confirm: the model steps when both halves of `Model.In` are in |
| `unread` in the model's log rises | the reads are not fired straight behind the writes, so a step's readings were missed |
| HMI stops with `IndexOutOfRangeException` in `CallCallbacks` | a symbol's `.cnv.xml` lists only part of the event: list every value of `UPD` in each symbol, then rebuild the HMI |
| Info.DataMismatch > 0 | DataReplay generated for a different scenario than the model server was started with |
| Run diverges from the reference | find the first different step in the recorded CSV, then check that block's inputs and outputs in `test_vectors/` |
