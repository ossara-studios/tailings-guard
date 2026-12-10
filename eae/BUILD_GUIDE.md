# Building the EAE application (EcoStruxure Automation Expert 25)

This kit turns the verified Python reference into an EAE application. EAE then drives the Python model over
OPC UA and gates every command the model's optimizer recommends.

```
EAE (Soft dPAC, Simulation)                                   Python model (OPC UA server, this PC)
  DataReplay --SYMLINK--> blocks            --OPCUA_WRITE-->    Model.In.*   data-list row, pump/valve commands
  TSF_WaterControl (ported blocks)          --OPCUA_CALL--->    Model.Step   advance 5 minutes
  PumpStation, MakeupValveControl,          <--OPCUA_READ---    Model.Out.*  instruments
  InspectionScheduler                       <--OPCUA_READ---    Model.Rec.*  optimizer recommendation
  HMI: overview, pumps, tank, approvals, inspections, presenter buttons
```

**Why you can trust the kit:**
- Every block's Structured Text in `fb/` is executed by the self-test (`python run_demo.py --selftest`).
- It reproduces the Python reference exactly, on every 5-minute scan, in 28 closed-loop runs
  (`python run_demo.py --st-check`).
- If EAE runs the same algorithms, it will produce the same numbers. `--compare-eae` proves it at the end.

## What is in this folder

| File | Use |
|---|---|
| `fb/*.st` | Structured Text for each Basic FB: interface declarations plus one `ALGORITHM` per event |
| `INTERFACES.md` | The same interfaces as tables, ready to type into the EAE interface editor |
| `params.csv` | Parameter values (CAT parameters), with units and who sets them on a real site |
| `opcua_nodes.csv` | Every OPC UA node, its type, and the EAE pin it connects to |
| `data/DataReplay_S2_extreme_storm.st` | The data list as a DataReplay FB: 4,032 scans of the 200 mm storm scenario |
| `data/*.csv` | The same data list as CSV |
| `test_vectors/<FB>.csv` | Every call of every block in the S2 reference run: inputs and outputs, for debugging one block at a time |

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
- **Arrays**: sizes are fixed (24-scan frozen window, 144-scan inflow window, 25 hourly and 72 hourly histories).
  Keep them if you change parameters.

---

## Step 0: start the Python model

```
run_windows.bat --model-server
```

You can also use `python run_demo.py --model-server --live-scenario S2_extreme_storm` with the venv active.
The window prints:
- the endpoint: `opc.tcp://<this-pc>:48410/ossara/model`, security None, anonymous;
- the namespace index;
- one line per simulated hour once EAE is driving it.

Leave it running. Stop it with Ctrl+C; it then writes `results/eae_run_S2_extreme_storm.csv`.

**Done when:** the window says "Waiting for EAE...". Optional check: browse the server with any OPC UA client
(for example UaExpert). You should see `Objects/Model/In|Out|Rec|Fault|Info` and the method `Step`.

## Step 1: OPC UA link (proposal phase 2)

1. Create a new solution and add a **Soft dPAC** device (the Simulation dPAC runs on this PC).
2. Reference the client library: Solution Explorer → right-click the solution → **References** → **Installed
   Libraries** → **Standard.OPCUAClient** → **Add** → **OK**.
3. Enable the client editor: right-click the project → **Options → IEC61499 → Settings** → tick **Enable OPCUA
   Client configuration** → **Save**.
4. Check the device's client is on: Logical Devices editor → Properties → **Runtime Configuration →
   Communication → OPCUA → Enable Client**.
5. Add an **OPCUA_CONNECT** block:
   - `ID` = `"MODEL"`, `URI` = `"opc.tcp://127.0.0.1:48410/ossara/model"`.
   - In the OPC UA Client editor, open its **Security Configuration**: Security Policy **None**, Security Mode
     **None**, Authentication **Anonymous**. A Soft dPAC for Windows client can only connect unsecured.
   - Add the namespace URI `urn:ossara:tsf` and note the index **EAE** gives it (call it `X`). EAE's own index
     must be used in every node ID, not the server's.
6. Fire `INIT`, then `CONNECT`. **Done when** `STATUS = Connected`.
7. Add an **OPCUA_READ** with `CONNECTION_ID` from `OPCUA_CONNECT.CONNECTION`, one node `NODE_ID1 =
   "ns=X;s=Model.Out.L1"` and `VALUE1` of type LREAL. Fire `INIT`, then `REQ`. **Done when** `VALUE1` shows about
   6.0. If it errors, check the namespace index first.
8. Add an **OPCUA_CALL** with `OBJECT_ID = "ns=X;s=Model"`, `METHOD_ID = "ns=X;s=Model.Step"` and 0
   arguments. Fire `REQ` a few times. **Done when** the model window's step count rises. That's the proposal's
   phase-2 "done when": EAE moves the plant.

## Step 2: the Basic FBs

Create one Basic FB per file in `fb/`, in this order (each builds on what you have just checked):

| # | Block | Check with `test_vectors/<FB>.csv` |
|---|---|---|
| 1 | LevelSensorCheck | set X / QUALITY_OK from a row, fire REQ, compare OK, STATUS |
| 2 | LevelSelect | stateless: any row |
| 3 | SafeModeEstimator | INIT, then the rows in order |
| 4 | LevelControl | INIT, then the rows in order |
| 5 | PiezoCheck | rows in order (the trigger states latch) |
| 6 | InflowEstimator | rows in order; outputs become VALID after 36 calls |
| 7 | Watchdog, 8 ModeSelect | stateless |
| 9 | HighLevelInterlock | rows in order |
| 10 | ApprovalGate | rows in order |
| 11 | ContingencyPondGuard, 12 DrawdownGuard, 13 PorePressureGuard, 14 RampLimiter | stateless |
| 15 | PumpInterlocks | INIT sets Q_OUT = 0.95 |
| 16 | AlarmPack | stateless |
| 17 | PumpStation | INIT; then STATUS and REQ rows in order (the event column tells you which) |
| 18 | MakeupValveControl | rows in order |
| 19 | InspectionScheduler | INIT, then rows in order |
| 20 | DataReplay | from `data/DataReplay_S2_extreme_storm.st` |

For stateless blocks a few rows are enough. For blocks with memory, the test vectors are mainly for debugging:
the end-to-end check in Step 6 is the real test.

**DataReplay.** Its INIT algorithm assigns about 12,000 array elements. If the ST editor is slow with it, paste
it in chunks, or generate a shorter list:
`python run_demo.py --port-kit` after reducing the scenario length in `tsf/portkit.py`.

## Step 3: composite TSF_WaterControl

Create a **Composite FB** `TSF_WaterControl`. Interface:

- **Event in:** REQ. **Event out:** CNF.
- **Data in:** T, L1, L1_OK, L2, L2_OK, PP1, PP1_OK, PP2, PP2_OK, QPUMP, RAIN, CAP, DEMAND, CP_FRAC, REC_T,
  REC_VALID (wire TRUE), REC_Q, REC_INFEASIBLE, APPROVE, REJECT.
- **Data out:**
  - setpoint and mode: Q_SP, DISPLAY_MODE, ALARMS (DWORD);
  - process values: H, RU, RATE, QIN, QIN_VALID;
  - approval: PENDING, PROMPT_ACTIVE, PROMPT_T, PROMPTS, APPROVALS, REJECTIONS;
  - for the inspection scheduler: LEVEL_OK, L1_FAULT, L2_FAULT, PP_LOST, AMBER, HH, FRESH.

Instances: V1, V2 (LevelSensorCheck), SEL, SAFE, LC, PIEZO, INFLOW, WD, MODE (`USE_OPT` = TRUE), HHI, GATE, CPG,
DDG, PPG, RAMP, PIL, PACK.

**Event chain (the priority order):** REQ → V1 → V2 → SEL → SAFE → LC → PIEZO → INFLOW → WD → MODE → HHI → GATE →
CPG → DDG → PPG → RAMP → PIL → PACK → CNF. Connect each block's CNF to the next block's REQ, and INIT/INITO the
same way for the blocks that have INIT.

**Data connections**

| Block | Input ← source |
|---|---|
| V1 | X ← L1, QUALITY_OK ← L1_OK |
| V2 | X ← L2, QUALITY_OK ← L2_OK |
| SEL | L1 ← L1, L2 ← L2, OK1 ← V1.OK, OK2 ← V2.OK |
| SAFE | LEVEL_OK ← SEL.LEVEL_OK, H_MEAS ← SEL.H_MEAS, RAIN ← RAIN, QPUMP ← QPUMP |
| LC | H ← SAFE.H, DEMAND ← DEMAND |
| PIEZO | PP1 ← PP1, Q1_OK ← PP1_OK, PP2 ← PP2, Q2_OK ← PP2_OK |
| INFLOW | T ← T, H ← SAFE.H, QPUMP ← QPUMP, LEVEL_OK ← SEL.LEVEL_OK, QIN_MODEL ← SAFE.QIN_MODEL |
| WD | T ← T, REC_T ← REC_T, REC_VALID ← REC_VALID |
| MODE | LEVEL_OK ← SEL.LEVEL_OK, FRESH ← WD.FRESH, REC_Q ← REC_Q, REC_INFEASIBLE ← REC_INFEASIBLE, Q_LEVEL ← LC.Q |
| HHI | H ← SAFE.H, CAP ← CAP, Q_IN ← MODE.Q_REQ |
| GATE | MODE ← MODE.MODE, HH ← HHI.HH, Q_IN ← HHI.Q_OUT, DEMAND ← DEMAND, T ← T, APPROVE ← APPROVE, REJECT ← REJECT |
| CPG | Q_IN ← GATE.Q_OUT, CP_FRAC ← CP_FRAC, HH ← HHI.HH, DEMAND ← DEMAND |
| DDG | Q_IN ← CPG.Q_OUT, RATE ← INFLOW.RATE, QIN ← INFLOW.QIN, VALID ← INFLOW.VALID, AMBER ← PIEZO.AMBER, HH ← HHI.HH, H ← SAFE.H |
| PPG | Q_IN ← DDG.Q_OUT, RED ← PIEZO.RED, QIN ← INFLOW.QIN, VALID ← INFLOW.VALID, CAP ← CAP |
| RAMP | Q_IN ← PPG.Q_OUT, **Q_LAST ← PIL.Q_OUT** (feedback), HH ← HHI.HH, CAP ← CAP |
| PIL | Q_IN ← RAMP.Q_OUT, LEVEL_OK ← SEL.LEVEL_OK, H ← SAFE.H, CAP ← CAP |
| PACK | A0 ← SEL.DISAGREE, A1 ← SEL.L1_FAULT, A2 ← SEL.L2_FAULT, A3 ← SAFE.LEVEL_LOST, A4 ← PIEZO.PP_LOST, A5 ← MODE.FORECAST_CAPACITY, A6 ← MODE.OPTIMIZER_STALE, A7 ← HHI.HH, A8 ← GATE.A_PENDING, A9 ← GATE.A_REJECTED, A10 ← CPG.CP_FULL, A11 ← DDG.LIMITING, A12 ← PIEZO.AMBER, A13 ← PIEZO.RED, A14 ← PIL.DRY_RUN, MODE ← MODE.MODE, HH ← HHI.HH |

**Outputs**

| Group | Composite output ← source |
|---|---|
| Setpoint, mode, alarms | Q_SP ← PIL.Q_OUT, DISPLAY_MODE ← PACK.DISPLAY_MODE, ALARMS ← PACK.WORD |
| Process values | H ← SAFE.H, RU ← PIEZO.RU, RATE ← INFLOW.RATE, QIN ← INFLOW.QIN, QIN_VALID ← INFLOW.VALID |
| Approval | PENDING ← GATE.PENDING, PROMPT_ACTIVE ← GATE.PROMPT_ACTIVE, PROMPT_T ← GATE.PROMPT_T, PROMPTS ← GATE.PROMPTS, APPROVALS ← GATE.APPROVALS, REJECTIONS ← GATE.REJECTIONS |
| For InspectionScheduler | LEVEL_OK ← SEL.LEVEL_OK, L1_FAULT ← SEL.L1_FAULT, L2_FAULT ← SEL.L2_FAULT, PP_LOST ← PIEZO.PP_LOST, AMBER ← PIEZO.AMBER, HH ← HHI.HH, FRESH ← WD.FRESH |

This is exactly `TSF_WaterControl.run()` in `tsf/eae_fbs.py`, if you want to read it as code.

## Step 4: the scan cycle (application network)

One scan = one 5-minute step. EAE triggers the next scan only when the previous one has finished:

```
start-up:  OPCUA_CONNECT.INIT -> CONNECT -> CONNECTO -> READ.INIT -> WRITE.INIT -> CALL.INIT -> blocks' INIT -> READ.REQ
loop:      READ.CNF -> DataReplay.REQ -> (SYMLINK source REQ) -> PumpStation.STATUS -> TSF_WaterControl.REQ
           -> PumpStation.REQ -> MakeupValveControl.REQ -> InspectionScheduler.REQ -> WRITE.REQ
           -> WRITE.CNF -> CALL.REQ -> CALL.CNF -> E_DELAY(T#250ms).START -> E_DELAY.EO -> READ.REQ
stop:      when DataReplay.DONE, gate the loop (E_SWITCH on DONE)
```

The E_DELAY time sets the demo speed:
- 250 ms per 5-minute scan = 1200x real time (1 day in 72 s);
- 150 ms is about 2000x (the 14-day scenario in about 10 min).

**OPCUA_READ (one block, 28 values).** `NODE_ID1..28` follow `opcua_nodes.csv` in order: `Model.Out.*` (22) then
`Model.Rec.*` (6). Types: Double → LREAL, Boolean → BOOL.

| Read value | Goes to |
|---|---|
| SimTime | TSF.T, PumpStation.T, InspectionScheduler.T |
| L1, L2, PP1, PP2 + their `_OK` | TSF |
| PP3, PP3_OK | InspectionScheduler |
| Qpump | TSF.QPUMP |
| P_disch | PumpStation.P_DISCH |
| PGA | InspectionScheduler.PGA |
| TankFrac | MakeupValveControl.TANK |
| CPFrac | TSF.CP_FRAC |
| Run1..3 | PumpStation.RUN_FB1..3 |
| Avail1..3 | PumpStation.AVAIL1..3 |
| Rec.T, Rec.Q, Rec.Infeasible | TSF.REC_T, REC_Q, REC_INFEASIBLE |
| Rec.FcRain72 | InspectionScheduler.FC_RAIN72 |
| Rec.Emergency, Rec.P90 | HMI |

**Other inputs**

| Block | Input ← source |
|---|---|
| TSF_WaterControl | RAIN, DEMAND ← SYMLINK `TSF.Rain`, `TSF.Demand`; CAP ← PumpStation.CAP; APPROVE / REJECT ← HMI buttons |
| PumpStation | Q_SP ← TSF.Q_SP; RESET ← HMI button |
| InspectionScheduler | RU, H, LEVEL_OK, L1_FAULT, L2_FAULT, PP_LOST, AMBER, HH ← TSF outputs; RATE ← TSF.RATE; RATE_VALID ← TSF.QIN_VALID; FC_FRESH ← TSF.FRESH; RAIN ← `TSF.Rain`; DONE ← HMI button |

**OPCUA_WRITE (one block, 22 values).** `Model.In.*` in the order of `opcua_nodes.csv`:

| Node(s) | ← source |
|---|---|
| Step, Rain, Evap, Demand, Slurry | DataReplay (via SYMLINK) |
| Run1..3, Speed1..3 | PumpStation |
| Makeup | MakeupValveControl.POS |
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
- the model window shows the step count and simulated day advancing;
- `Info.DataMismatch` stays **0**, which proves EAE's data list equals the model's.

## Step 5: HMI

Build the HMI with the Symbol Editor (Simulation HMI). Recommended screens:

1. **Overview**:
   - pond level bar with lines at the HH level (7.7 m) and the limit (8.0 m);
   - beach length (= 220 − 20 × level) and freeboard (= 10 − level);
   - pore-pressure ratio with amber/red lines;
   - mode (DISPLAY_MODE: 0 level control, 1 predictive, 2 fallback, 3 SAFE, 4 HH);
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
   `Earthquake`, `KillOptimizer` (a second OPCUA_WRITE, fired by the button).

Buttons should give a one-scan pulse: the blocks latch what they need.

## Step 6: prove EAE matches the reference

1. Restart the model server (Step 0) so it starts from step 0.
2. Deploy and start the EAE application, and let it run to the end of the data list. The model writes
   `results/eae_run_S2_extreme_storm.csv` when the list ends (or on Ctrl+C).
3. Compare:
   ```
   python run_demo.py --compare-eae results/eae_run_S2_extreme_storm.csv --live-scenario S2_extreme_storm
   ```

**Done when:** PASS, meaning a peak level within 0.02 m and the same mode sequence as the reference.

The operator's timing matters, because approvals change pumping (inspections don't):

- **Hands-off check (exact).** Temporarily wire `TSF_WaterControl.APPROVE` to TRUE, run, then compare with
  `--operator-delay-h 0`. Expect differences of 0.
- **Live operator.** The default reference approves 30 minutes (6 scans) after each prompt. Pressing Approve
  roughly 6 scans after the prompt gives a near-identical run.

## Troubleshooting

| Symptom | Check |
|---|---|
| OPCUA_CONNECT never Connected | model server running; URI uses 127.0.0.1 and port 48410; security None / Anonymous; Windows firewall allows python on private networks |
| READ errors with a bad node ID | namespace index: use the index EAE assigned to `urn:ossara:tsf` in the client editor, not the server's |
| Step count does not advance | OPCUA_CALL OBJECT_ID `ns=X;s=Model`, METHOD_ID `ns=X;s=Model.Step`, 0 arguments |
| Info.DataMismatch > 0 | DataReplay generated for a different scenario than the model server was started with |
| Run diverges from the reference | find the first different step in the recorded CSV, then check that block's inputs and outputs in `test_vectors/` |
