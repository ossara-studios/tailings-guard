# HMI specification: the lifecycle screens

The HMI is where a person sees what the agent is doing and steps in when it asks. It is built in the EAE Symbol
Editor (Simulation HMI). Every element below names the block output or OPC UA node it shows, so the HMI holds no
logic of its own.

The mock-ups in `hmi/` are drawn from real reference runs (`python run_demo.py --hmi-mockups`). Every number on
them is what that block output was at that moment of that run.

**Style (ISA-101 high-performance HMI)**
- Grey process graphics. Colour appears only when something is abnormal.
- Status colours are reserved, and each always comes with a word and a shape, so nothing relies on colour alone:

  | Colour | Word | Shape | Meaning |
  |---|---|---|---|
  | green | NORMAL | ● | normal |
  | yellow | WATCH | ▲ | watch |
  | orange | ACT | ◆ | act |
  | red | URGENT | ■ | urgent |

- Limits are dashed lines with their name written beside them.
- Buttons send a one-scan pulse; the blocks latch whatever they need.

**Navigation.** A tab bar runs across the top. The header always shows the life stage (`LifecycleManager.PHASE`)
and the simulated time (`Out.SimTime`).

| # | Screen | Who uses it | Mock-up |
|---|---|---|---|
| 1 | Lifecycle overview | everyone: "is anything wrong?" | `hmi/1_overview.png` |
| 2 | Pond and design basis | operator, engineer | `hmi/2_pond.png` |
| 3 | Deposition | operator (operation only) | `hmi/3_deposition.png` |
| 4 | Decant and treatment | operator (care & maintenance, closure) | `hmi/4_decant_treatment.png` |
| 5 | Seepage and toe sump | operator, engineer | `hmi/5_seepage.png` |
| 6 | Reclaim pumps and water supply | operator (operation) | `hmi/6_pumps.png` |
| 7 | Approvals and inspections | operator, inspector | `hmi/7_approvals_inspections.png` |
| 8 | Event log | engineer, auditor | `hmi/8_event_log.png` |
| 9 | Presenter panel | demo only | `hmi/9_presenter.png` |

---

## 1. Lifecycle overview: "who is watching the pond"

![overview](hmi/1_overview.png)

This screen replaces the walk-round. Six subsystem tiles show what the agent checks every 5 minutes. One glance
answers "do I need to do anything?".

| Element | Source |
|---|---|
| Stage strip: the current stage highlighted | `LifecycleManager.PHASE` (0–3) |
| "Stage change waiting" marker on the strip | `LifecycleManager.PHASE_PENDING` |
| Tile **Design basis** | `SurveillanceStatus.ST_BASIS` (WATCH above MOL, ACT above HH, URGENT above the level limit) |
| Tile **Dam wall pressure** | `ST_WALL` (WATCH slow trend, ACT pore pressure amber, URGENT red) |
| Tile **Seepage** | `ST_SEEP` (WATCH sump high, ACT seepage anomaly or cloudy water, URGENT both together or sump overflowing) |
| Tile **Beach** | `ST_BEACH` (WATCH below target band, ACT within 10 m of the minimum, URGENT below the minimum) |
| Tile **Equipment** | `ST_EQUIP` (count of: pump fault, blocked spigot, blocked decant, sump pump fault, blocked spillway; overpressure trip = ACT) |
| Tile **Instruments** | `ST_INSTR` (WATCH one level transmitter or the piezometers lost, ACT both level signals lost) |
| Overall | `ST_OVERALL` (worst tile, including the inspection band) |
| Inspection band and score | `InspectionScheduler.BAND`, `.SCORE` |
| Pond level / MOL / margin | `TSF_WaterControl.H`, `LifecycleManager.MOL`, `DesignBasisGuard.MARGIN` |
| Level target / outflow set-point / mode | `LifecycleManager.H_SP`, `TSF_WaterControl.Q_SP`, `.DISPLAY_MODE` |
| Seepage ratio / turbidity / beach | `SeepageMonitor.RATIO`, `Out.Turb`, `DepositionControl.BEACH_EST` |
| "Head reduced" banner | `LifecycleManager.REDUCED` (the engineer clears it with `CLEAR`) |
| Latest events | `EventLog.E_T[0..3]`, `E_CODE[0..3]`, `COUNT` (names: `AlarmPack.st` bits 0–14, `AlarmPack2.st` bits 32+) |

The whole tile row is also sent to the model as `Model.In.StatusWord` (2 bits per tile), so a remote site or a
report can read it without EAE.

## 2. Pond and design basis

![pond](hmi/2_pond.png)

| Element | Source |
|---|---|
| Level trend (14 days) with MOL, target and HH lines | `TSF_WaterControl.H`; `LifecycleManager.MOL`, `.H_SP`; HH parameter |
| Drawdown-rate trend with the stage's slope limit | `TSF_WaterControl.RATE`; `LifecycleManager.DD_MAX` |
| ABOVE MOL / WITHIN MOL | `DesignBasisGuard.ABOVE_MOL` |
| Slope limit, planned dewatering flow, outflow set-point | `LifecycleManager.DD_MAX`, `.Q_FF`; `TSF_WaterControl.Q_SP` |

In closure, H_SP follows the dewatering curve: it falls 0.05 m/day to the final level. After a storm the planned
flow becomes the recovery flow, 90% of the slope limit, until the pond is back under MOL.

## 3. Deposition

![deposition](hmi/3_deposition.png)

| Element | Source |
|---|---|
| Spigots S1–S4: open / closed | `DepositionControl.S1..S4` (commands), `Out.SpigFB1..4` (flow feedback) |
| BLOCKED chip on a spigot | spigot commanded open with no flow for 3 scans (`DepositionControl.SPIGOT_BLOCKED`; the per-spigot flag is internal, so expose it as an output if your HMI needs it per spigot) |
| Beach length and its trend | `DepositionControl.BEACH_EST` (daily survey `Out.BeachSurvey` plus the level) |
| SPIGOT BLOCKED / BEACH LOW | `DepositionControl.SPIGOT_BLOCKED`, `.BEACH_LOW` |
| Crew: spigot cleared | → `DepositionControl.RESET` |

The screen is greyed out when `LifecycleManager.DEPOSITION_ON` is FALSE (no tailings outside operation).

## 4. Decant and treatment

![decant and treatment](hmi/4_decant_treatment.png)

| Element | Source |
|---|---|
| Decant valve position, flow, set-point | `DecantControl.POS`, `Out.DecFlow`, `OutflowAllocator.Q_DEC_SP` |
| Decant capacity at this level | `OutflowAllocator.DEC_CAP` |
| FLOWING / BLOCKED | `DecantControl.BLOCKED` |
| Crew: decant cleared | → `DecantControl.RESET` |
| Permit used today (bar, 30,000 m³/day line) | `Out.TreatedToday` against the `PERMIT_M3_DAY` parameter |
| Contingency pond | `Out.CPFrac` |
| Treatment feed and treated flow | `TreatmentControl.POS`, `Out.TreatFlow` |
| PERMIT REACHED | `TreatmentControl.PERMIT_REACHED` (resets at midnight) |
| Outflow trend | `Out.DecFlow`, `Out.TreatFlow` |

## 5. Seepage and toe sump

![seepage](hmi/5_seepage.png)

| Element | Source |
|---|---|
| Sump level with start / stop / high-high lines | `Out.SumpFrac`; parameters SUMP_ON, SUMP_OFF, SUMP_HH |
| Sump pumps: run / stop / tripped | `SeepageControl.P1/P2`, `Out.SumpRun1/2`, `Out.SumpAvail1/2` |
| SUMP PUMP FAULT | `SeepageControl.PUMP_FAULT` (crew → `SeepageControl.RESET`) |
| Seepage flow, measured / expected, turbidity | `Out.SeepFlow`, `SeepageMonitor.RATIO`, `Out.Turb` |
| 7-day trends | `TrendMonitor.SEEP_SLOPE`, `.RU_SLOPE` |
| SEEPAGE HIGH / CLOUDY / PIPING WARNING / TREND | `SeepageMonitor.ANOMALY`, `.TURB_HIGH`, `.PIPING`, `TrendMonitor.WARN` |
| Engineer: accept repaired seepage | → `SeepageMonitor.RESET` and `TrendMonitor.RESET` |

## 6. Reclaim pumps and water supply

![pumps](hmi/6_pumps.png)

This is the storm-demo screen, unchanged:
- per pump: run / stop / tripped, and speed (`PumpStation`, `Out.Run*`, `Out.Avail*`);
- flow (`Out.Qpump`), set-point (`OutflowAllocator.Q_PUMP_SP`) and discharge pressure (`Out.P_disch`);
- **Reset trip** (`PumpStation.RESET`);
- tank level (`Out.TankFrac`), plant demand (`TSF.Demand`) and make-up valve (`MakeupValveControl.POS`).

## 7. Approvals and inspections

![approvals and inspections](hmi/7_approvals_inspections.png)

| Element | Source |
|---|---|
| Stage change requested: from → to | `LifecycleManager.PHASE_PENDING`, `.PHASE`, `TSF.Phase` |
| **Confirm stage** / **Not yet** | → `LifecycleManager.CONFIRM` / nothing (the request stays) |
| Flow approval (storm), when shown | `TSF_WaterControl.PROMPT_ACTIVE`, `PENDING`; `Rec.Q`, `Rec.P90`, `Rec.FcRain72`; **Approve** / **Reject** → `TSF.APPROVE` / `TSF.REJECT` |
| Score gauge 0–100 with band thresholds | `InspectionScheduler.SCORE`; BAND_YELLOW / ORANGE / RED |
| Band chip | `InspectionScheduler.BAND` |
| Next inspection due in | `InspectionScheduler.DUE_T` − `Out.SimTime` |
| OVERDUE | `InspectionScheduler.OVERDUE` |
| **Inspection done** | → `InspectionScheduler.DONE` |

The routine interval changes with the stage: weekly in operation, quarterly in post-closure
(`LifecycleManager.INSP_GREEN_S`). A YELLOW band in post-closure is a remote data review; ORANGE or worse is a
site visit.

## 8. Event log (audit trail)

![event log](hmi/8_event_log.png)

| Element | Source |
|---|---|
| Rows: time, event | `EventLog.E_T[k]`, `E_CODE[k]` (newest first; 5 on the controller, keep a longer list in the HMI's own alarm history) |
| Event count | `EventLog.COUNT` |

Codes 0–14 are bits of `TSF_WaterControl.ALARMS` (bit order in `AlarmPack.st`). Codes 32 and up are bits of
`AlarmPack2.WORD`, at code − 32 (bit order in `AlarmPack2.st`). Each event is a rising edge, and every alarm with
a threshold has a reset band, so a noisy reading does not flood the log.

## 9. Presenter panel (demo only)

![presenter](hmi/9_presenter.png)

**Fault buttons.** A separate OPCUA_WRITE writes TRUE to `Model.Fault.<name>`. The model starts the fault now and
clears the button.
- Storm faults: PumpTrip, L1Freeze, LevelsLost, ValveClosed, Earthquake, KillOptimizer.
- Lifecycle faults: SpigotBlock, SumpPumpFail, DecantBlock, Piping, PressureCreep, SpillwayDebris.

**Crew and engineer actions:**
- **CrewRepair** writes `Model.Fault.CrewRepair`: the model repairs everything found.
- Then press the matching RESET:
  - spigot cleared → `DepositionControl.RESET`;
  - sump pump repaired → `SeepageControl.RESET`;
  - decant cleared → `DecantControl.RESET`;
  - spillway cleared → `SpillwayMonitor.RESET`;
  - accept repaired seepage → `SeepageMonitor.RESET` + `TrendMonitor.RESET` (engineer);
  - clear head reduction → `LifecycleManager.CLEAR` (engineer).

A good live sequence is T_PHASE:
1. Confirm closure on day 5.
2. Press Piping on day 8.
3. Watch Seepage go to ACT, then URGENT. The level target drops 0.5 m.
4. Press CrewRepair, then the engineer resets.
