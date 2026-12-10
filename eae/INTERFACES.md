# EAE function block interfaces

Generated from `eae/fb/*.st` by `python run_demo.py --port-kit`. In EAE, create each block as a **Basic Function Block**: add the events and variables below in the interface editor, then one algorithm per `ALGORITHM` section in the `.st` file, and an ECC that runs that algorithm on its event and fires the output event. `VAR_INPUT (* PARAMETERS *)` are inputs with constant values (CAT parameters, values in `eae/params.csv`). `VAR` are internal variables; `VAR_TEMP` are temporaries.

## AlarmPack

Packs the TSF_WaterControl alarm flags into one DWORD for the HMI, the audit log and Model.In.AlarmWord, and works out the displayed mode (4 = HH while the interlock is on, unless in SAFE mode). Bit order (bit 0 first): LEVEL_DISAGREE, L1_FAULT, L2_FAULT, LEVEL_LOST, PP_LOST, FORECAST_CAPACITY, OPTIMIZER_STALE, LEVEL_HH, APPROVAL_PENDING, APPROVAL_REJECTED, CP_HIGH, DRAWDOWN_LIMIT, PP_AMBER, PP_RED, DRY_RUN. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | A0 | BOOL |  |
| input | A1 | BOOL |  |
| input | A2 | BOOL |  |
| input | A3 | BOOL |  |
| input | A4 | BOOL |  |
| input | A5 | BOOL |  |
| input | A6 | BOOL |  |
| input | A7 | BOOL |  |
| input | A8 | BOOL |  |
| input | A9 | BOOL |  |
| input | A10 | BOOL |  |
| input | A11 | BOOL |  |
| input | A12 | BOOL |  |
| input | A13 | BOOL |  |
| input | A14 | BOOL |  |
| input | MODE | INT |  |
| input | HH | BOOL |  |
| output | WORD | DWORD |  |
| output | DISPLAY_MODE | INT |  |
| temp | w | DWORD |  |

## ApprovalGate

Human in the loop. Optimizer setpoints more than APPROVE_BAND above plant demand are held at the band until the operator approves on the HMI. An approval lasts until requests have been back in band for APPROVE_HOLD_S. After a rejection the gate asks again after APPROVE_HOLD_S if still needed. APPROVE / REJECT are HMI buttons (one-scan pulses are enough: the answer is latched). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | MODE | INT |  |
| input | HH | BOOL |  |
| input | Q_IN | LREAL |  |
| input | DEMAND | LREAL |  |
| input | T | LREAL |  |
| input | APPROVE | BOOL |  |
| input | REJECT | BOOL |  |
| parameter | APPROVE_BAND | LREAL | 0.15 |
| parameter | APPROVE_HOLD_S | LREAL | 21600.0 |
| output | Q_OUT | LREAL |  |
| output | PENDING | BOOL |  |
| output | A_PENDING | BOOL |  |
| output | A_REJECTED | BOOL |  |
| output | PROMPT_ACTIVE | BOOL |  |
| output | PROMPT_T | LREAL |  |
| output | PROMPTS | INT |  |
| output | APPROVALS | INT |  |
| output | REJECTIONS | INT |  |
| internal | active | BOOL | FALSE |
| internal | answer | INT | 0 |
| internal | t_ans | LREAL | 0.0 |
| internal | inband | BOOL | FALSE |
| internal | t_inband | LREAL | 0.0 |
| temp | band | LREAL |  |

## ContingencyPondGuard

No transfers into a contingency pond above CP_HIGH full: the request is limited to plant demand. The very-high-level interlock overrides this (dam safety first). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_IN | LREAL |  |
| input | CP_FRAC | LREAL |  |
| input | HH | BOOL |  |
| input | DEMAND | LREAL |  |
| parameter | CP_HIGH | LREAL | 0.95 |
| output | Q_OUT | LREAL |  |
| output | CP_FULL | BOOL |  |

## DrawdownGuard

The maximum drawdown rate (m/day) as a flow ceiling: Q <= Qin + DD_MARGIN x limit x pond area. Limit = MAX_DD, or MAX_DD_AMBER with pore pressure above amber, doubled above the HH level (overtopping risk has priority). The ceiling applies once the pond falls faster than DD_ENGAGE x limit. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_IN | LREAL |  |
| input | RATE | LREAL |  |
| input | QIN | LREAL |  |
| input | VALID | BOOL |  |
| input | AMBER | BOOL |  |
| input | HH | BOOL |  |
| input | H | LREAL |  |
| parameter | A0 | LREAL | 300000.0 |
| parameter | A1 | LREAL | 50000.0 |
| parameter | MAX_DD | LREAL | 0.30 |
| parameter | MAX_DD_AMBER | LREAL | 0.10 |
| parameter | DD_MARGIN | LREAL | 0.85 |
| parameter | DD_ENGAGE | LREAL | 0.25 |
| output | Q_OUT | LREAL |  |
| output | LIMITING | BOOL |  |
| temp | dd | LREAL |  |
| temp | ceiling | LREAL |  |

## HighLevelInterlock

Very-high pond level: above H_HH the pumps run at full capacity, overriding the optimizer and the operator approval (only the dry-run interlock is stronger). Resets below H_HH_RESET (deadband). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | CAP | LREAL |  |
| input | Q_IN | LREAL |  |
| parameter | H_HH | LREAL | 7.7 |
| parameter | H_HH_RESET | LREAL | 7.6 |
| output | HH | BOOL |  |
| output | Q_OUT | LREAL |  |

## InflowEstimator

Net inflow to the pond (excluding pumping) from a mass balance over the last 12 h: least-squares slope of level against time, Qin = mean pump flow + pond area x slope, then a 4 h low-pass. RATE is the drawdown rate in m/day (positive = falling). In SAFE mode the soft-sensor model is used. The 144-sample window (12 h of 5-min scans) is fixed by the array size. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | H | LREAL |  |
| input | QPUMP | LREAL |  |
| input | LEVEL_OK | BOOL |  |
| input | QIN_MODEL | LREAL |  |
| parameter | DT | LREAL | 300.0 |
| parameter | A0 | LREAL | 300000.0 |
| parameter | A1 | LREAL | 50000.0 |
| parameter | INFLOW_TAU_S | LREAL | 14400.0 |
| parameter | N_MIN | INT | 36 |
| output | RATE | LREAL |  |
| output | QIN | LREAL |  |
| output | VALID | BOOL |  |
| internal | tb | ARRAY[0..143] OF LREAL |  |
| internal | hb | ARRAY[0..143] OF LREAL |  |
| internal | qb | ARRAY[0..143] OF LREAL |  |
| internal | head | INT | 0 |
| internal | count | INT | 0 |
| internal | qin_f | LREAL | 0.0 |
| internal | has_qin_f | BOOL | FALSE |
| temp | n | INT |  |
| temp | k | INT |  |
| temp | i | INT |  |
| temp | start | INT |  |
| temp | st | LREAL |  |
| temp | sh | LREAL |  |
| temp | sq | LREAL |  |
| temp | tm | LREAL |  |
| temp | hm | LREAL |  |
| temp | d | LREAL |  |
| temp | sxx | LREAL |  |
| temp | sxy | LREAL |  |
| temp | slope | LREAL |  |
| temp | qin_raw | LREAL |  |

## InspectionScheduler

Inspection-priority score (0-100) and the required manual dam inspection interval. A surveillance prioritisation tool, NOT a liquefaction model. It adds up the monitored warning signs: pore-pressure level and 24 h rise (wall and foundation), beach length, recent and forecast rain, loading (drawdown close to its limit, level above its limit), monitoring health. An earthquake above EQ_PGA_G forces Red until the next inspection. Bands GREEN 0 / YELLOW 1 / ORANGE 2 / RED 3: escalation is immediate, stepping down needs the score BAND_HYST below the threshold for BAND_OFF_DELAY_S (alarm-management off-delay, no flapping). The worst band since the last inspection sets when the next one is due. DONE (HMI "inspection done" button) restarts the countdown. Every weight and threshold is a placeholder for the engineer of record. Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | RU | LREAL |  |
| input | PP3 | LREAL |  |
| input | PP3_OK | BOOL |  |
| input | H | LREAL |  |
| input | LEVEL_OK | BOOL |  |
| input | L1_FAULT | BOOL |  |
| input | L2_FAULT | BOOL |  |
| input | PP_LOST | BOOL |  |
| input | AMBER | BOOL |  |
| input | HH | BOOL |  |
| input | RATE | LREAL |  |
| input | RATE_VALID | BOOL |  |
| input | RAIN | LREAL |  |
| input | PGA | LREAL |  |
| input | FC_RAIN72 | LREAL |  |
| input | FC_FRESH | BOOL |  |
| input | DONE | BOOL |  |
| parameter | DT | LREAL | 300.0 |
| parameter | H_MAX | LREAL | 8.0 |
| parameter | PP_REF_FOUND | LREAL | 31.392 |
| parameter | MAX_DD | LREAL | 0.30 |
| parameter | MAX_DD_AMBER | LREAL | 0.10 |
| parameter | RU_RED | LREAL | 0.95 |
| parameter | BEACH0 | LREAL | 220.0 |
| parameter | BEACH_K | LREAL | 20.0 |
| parameter | MIN_BEACH | LREAL | 60.0 |
| parameter | BEACH_DESIGN | LREAL | 100.0 |
| parameter | W_PP_LEVEL | LREAL | 25.0 |
| parameter | INSP_RU0 | LREAL | 0.75 |
| parameter | W_PP_TREND | LREAL | 20.0 |
| parameter | INSP_TREND_LO | LREAL | 0.005 |
| parameter | INSP_TREND_HI | LREAL | 0.05 |
| parameter | W_BEACH | LREAL | 20.0 |
| parameter | W_RAIN | LREAL | 10.0 |
| parameter | INSP_RAIN_LO | LREAL | 10.0 |
| parameter | INSP_RAIN_HI | LREAL | 100.0 |
| parameter | W_FORECAST | LREAL | 10.0 |
| parameter | INSP_FC_LO | LREAL | 20.0 |
| parameter | INSP_FC_HI | LREAL | 100.0 |
| parameter | W_LOADING | LREAL | 10.0 |
| parameter | W_HEALTH | LREAL | 15.0 |
| parameter | EQ_PGA_G | LREAL | 0.05 |
| parameter | BAND_YELLOW | LREAL | 25.0 |
| parameter | BAND_ORANGE | LREAL | 50.0 |
| parameter | BAND_RED | LREAL | 75.0 |
| parameter | BAND_HYST | LREAL | 5.0 |
| parameter | BAND_OFF_DELAY_S | LREAL | 21600.0 |
| parameter | INSP_GREEN_H | LREAL | 168.0 |
| parameter | INSP_YELLOW_H | LREAL | 24.0 |
| parameter | INSP_ORANGE_H | LREAL | 12.0 |
| parameter | INSP_RED_H | LREAL | 1.0 |
| parameter | INSP_RED_REPEAT_H | LREAL | 6.0 |
| output | SCORE | LREAL |  |
| output | BAND | INT |  |
| output | DUE_T | LREAL |  |
| output | DUE_SET_T | LREAL |  |
| output | DUE | BOOL |  |
| output | OVERDUE | BOOL |  |
| output | EQ_LATCH | BOOL |  |
| output | DONE_COUNT | INT |  |
| internal | ru_hist | ARRAY[0..24] OF LREAL |  |
| internal | ruf_hist | ARRAY[0..24] OF LREAL |  |
| internal | n_hist | INT | 0 |
| internal | rain_hist | ARRAY[0..71] OF LREAL |  |
| internal | rain_head | INT | 0 |
| internal | acc_rain | LREAL | 0.0 |
| internal | scan_in_hour | INT | 0 |
| internal | above_t | LREAL | 0.0 |
| internal | worst | INT | 0 |
| internal | t_last | LREAL | 0.0 |
| internal | eq | BOOL | FALSE |
| internal | thr | ARRAY[0..2] OF LREAL |  |
| internal | below | BOOL | FALSE |
| internal | below_t | LREAL | 0.0 |
| temp | i | INT |  |
| temp | just_done | BOOL |  |
| temp | s_lvl | LREAL |  |
| temp | s_trend | LREAL |  |
| temp | s_beach | LREAL |  |
| temp | s_rain | LREAL |  |
| temp | s_fc | LREAL |  |
| temp | s_load | LREAL |  |
| temp | s_health | LREAL |  |
| temp | rise | LREAL |  |
| temp | beach | LREAL |  |
| temp | r72 | LREAL |  |
| temp | sc | LREAL |  |
| temp | nb | INT |  |
| temp | ivl | LREAL |  |
| temp | ru_f | LREAL |  |
| temp | ru_f_ok | BOOL |  |
| temp | dd_limit | LREAL |  |
| temp | fc | LREAL |  |

## LevelControl

Filtered level (first-order, LC_TAU_S) and the conventional proportional level-control flow request: Q = demand + LC_GAIN x (filtered level - operating level). Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | DEMAND | LREAL |  |
| parameter | DT | LREAL | 300.0 |
| parameter | H_OP | LREAL | 6.0 |
| parameter | LC_TAU_S | LREAL | 1800.0 |
| parameter | LC_GAIN | LREAL | 0.5 |
| output | H_FILT | LREAL |  |
| output | Q | LREAL |  |

## LevelSelect

Combines the two validated level transmitters: their average, or the higher one if they disagree. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | L1 | LREAL |  |
| input | L2 | LREAL |  |
| input | OK1 | BOOL |  |
| input | OK2 | BOOL |  |
| parameter | LVL_DISAGREE_M | LREAL | 0.25 |
| output | H_MEAS | LREAL |  |
| output | LEVEL_OK | BOOL |  |
| output | DISAGREE | BOOL |  |
| output | L1_FAULT | BOOL |  |
| output | L2_FAULT | BOOL |  |

## LevelSensorCheck

SensorValidation for one pond level transmitter: signal quality, range, spike and frozen-value checks. Use one instance per transmitter (L1, L2). Events: INIT -> (nothing to do) -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | X | LREAL |  |
| input | QUALITY_OK | BOOL |  |
| parameter | LVL_LO | LREAL | 0.0 |
| parameter | LVL_HI | LREAL | 11.0 |
| parameter | LVL_SPIKE_M | LREAL | 0.3 |
| parameter | LVL_FROZEN_TOL | LREAL | 0.0001 |
| output | OK | BOOL |  |
| output | STATUS | INT |  |
| internal | buf | ARRAY[0..23] OF LREAL |  |
| internal | head | INT | 0 |
| internal | count | INT | 0 |
| internal | last_good | LREAL | 0.0 |
| internal | has_good | BOOL | FALSE |
| temp | i | INT |  |
| temp | mx | LREAL |  |
| temp | mn | LREAL |  |
| temp | frozen | BOOL |  |

## MakeupValveControl

PI control of the plant process-water tank level with the make-up water valve (conditional-integration anti-windup). The setpoint sits below the level where the contingency pond returns water, so banked water is used before bought water. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | TANK | LREAL |  |
| parameter | DT | LREAL | 300.0 |
| parameter | TANK_SP | LREAL | 0.5 |
| parameter | MAKEUP_KP | LREAL | 4.0 |
| parameter | MAKEUP_TI_S | LREAL | 7200.0 |
| output | POS | LREAL |  |
| internal | integ | LREAL | 0.0 |
| temp | e | LREAL |  |
| temp | u | LREAL |  |

## ModeSelect

Chooses the reclaim flow request: SAFE (3) no valid level: level control on the soft-sensor level PREDICTIVE (1) fresh optimizer recommendation FALLBACK (2) optimizer stale: conventional level control LEVEL_CONTROL (0) reactive strategy (USE_OPT = FALSE) Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | LEVEL_OK | BOOL |  |
| input | FRESH | BOOL |  |
| input | REC_Q | LREAL |  |
| input | REC_INFEASIBLE | BOOL |  |
| input | Q_LEVEL | LREAL |  |
| parameter | USE_OPT | BOOL | TRUE |
| output | MODE | INT |  |
| output | Q_REQ | LREAL |  |
| output | FORECAST_CAPACITY | BOOL |  |
| output | OPTIMIZER_STALE | BOOL |  |

## PiezoCheck

SensorValidation for the two dam-wall piezometers, the pore-pressure ratio RU = pressure / PP_REF, and the amber/red trigger levels with a deadband. No valid piezometer: assume at least amber (conservative). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | PP1 | LREAL |  |
| input | Q1_OK | BOOL |  |
| input | PP2 | LREAL |  |
| input | Q2_OK | BOOL |  |
| parameter | PP_REF | LREAL | 43.164 |
| parameter | RU_AMBER | LREAL | 0.85 |
| parameter | RU_RED | LREAL | 0.95 |
| parameter | RU_HYST | LREAL | 0.02 |
| output | RU | LREAL |  |
| output | PP_LOST | BOOL |  |
| output | AMBER | BOOL |  |
| output | RED | BOOL |  |
| internal | ru_last | LREAL | 0.0 |
| temp | hi | LREAL |  |
| temp | s | LREAL |  |
| temp | n | INT |  |

## PorePressureGuard

Above the red pore-pressure trigger the pond must not rise: Q >= Qin (within pump capacity). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_IN | LREAL |  |
| input | RED | BOOL |  |
| input | QIN | LREAL |  |
| input | VALID | BOOL |  |
| input | CAP | LREAL |  |
| output | Q_OUT | LREAL |  |

## PumpInterlocks

Dry-run stop below H_MIN + DRY_MARGIN_M (with a valid level), then clamp to [0, capacity]. Q_OUT is the final reclaim setpoint to PumpStation.Q_SP (and the feedback to RampLimiter.Q_LAST). Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_IN | LREAL |  |
| input | LEVEL_OK | BOOL |  |
| input | H | LREAL |  |
| input | CAP | LREAL |  |
| parameter | H_MIN | LREAL | 2.0 |
| parameter | DRY_MARGIN_M | LREAL | 0.3 |
| parameter | DEMAND_MEAN | LREAL | 0.95 |
| output | Q_OUT | LREAL |  |
| output | DRY_RUN | BOOL |  |
| temp | q | LREAL |  |

## PumpStation

Reclaim pump station: 3 pumps, at most N_DUTY running (the third is standby). STATUS (run before TSF_WaterControl): overpressure trip latch (reset from the HMI) and available capacity CAP. REQ (run after, with the final setpoint Q_SP): number of pumps from Q_SP with hysteresis, start the available pump with the fewest run hours, stop the one with the most, automatic standby start when a running pump trips, equal speed split (VFD minimum PUMP_MIN_SPEED), run-hour counting from the run feedback. Events: INIT -> ALGORITHM INIT -> INITO; STATUS -> ALGORITHM STATUS -> STATUSO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, STATUS -> STATUSO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | Q_SP | LREAL |  |
| input | P_DISCH | LREAL |  |
| input | RESET | BOOL |  |
| input | AVAIL1 | BOOL |  |
| input | AVAIL2 | BOOL |  |
| input | AVAIL3 | BOOL |  |
| input | RUN_FB1 | BOOL |  |
| input | RUN_FB2 | BOOL |  |
| input | RUN_FB3 | BOOL |  |
| parameter | DT | LREAL | 300.0 |
| parameter | N_PUMPS | INT | 3 |
| parameter | N_DUTY | INT | 2 |
| parameter | PUMP_CAP | LREAL | 1.0 |
| parameter | PUMP_MIN_SPEED | LREAL | 0.3 |
| parameter | Q_START | LREAL | 0.15 |
| parameter | Q_STOP | LREAL | 0.10 |
| parameter | LAG_START | LREAL | 0.98 |
| parameter | LAG_STOP | LREAL | 0.85 |
| parameter | P_TRIP_KPA | LREAL | 1100.0 |
| output | CAP | LREAL |  |
| output | OVERPRESSURE | BOOL |  |
| output | OVP_T | LREAL |  |
| output | PUMP_FAULT | BOOL |  |
| output | RUN1 | BOOL |  |
| output | RUN2 | BOOL |  |
| output | RUN3 | BOOL |  |
| output | SPEED1 | LREAL |  |
| output | SPEED2 | LREAL |  |
| output | SPEED3 | LREAL |  |
| output | N_RUN | INT |  |
| output | STARTS | INT |  |
| output | TRIPS | INT |  |
| internal | run_cmd | ARRAY[0..2] OF BOOL |  |
| internal | hours | ARRAY[0..2] OF LREAL |  |
| internal | avail | ARRAY[0..2] OF BOOL |  |
| internal | runfb | ARRAY[0..2] OF BOOL |  |
| internal | speed | ARRAY[0..2] OF LREAL |  |
| internal | n_on | INT | 1 |
| internal | ovp | BOOL | FALSE |
| temp | i | INT |  |
| temp | n_avail | INT |  |
| temp | target | INT |  |
| temp | running | INT |  |
| temp | best | INT |  |
| temp | worst | INT |  |
| temp | q | LREAL |  |

## RampLimiter

Setpoint changes limited to RAMP_UP / RAMP_DOWN per scan. The HH interlock may step straight to capacity. Q_LAST is the previous final setpoint (feedback connection from PumpInterlocks.Q_OUT). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_IN | LREAL |  |
| input | Q_LAST | LREAL |  |
| input | HH | BOOL |  |
| input | CAP | LREAL |  |
| parameter | RAMP_UP | LREAL | 0.05 |
| parameter | RAMP_DOWN | LREAL | 0.05 |
| output | Q_OUT | LREAL |  |
| temp | lo | LREAL |  |
| temp | hi | LREAL |  |

## SafeModeEstimator

Level soft sensor. With a valid level it follows the measurement. With no valid level (SAFE mode) it dead-reckons the level from a water-balance model: design tailings water, seepage and evaporation, plus runoff from the rain gauge, minus the measured pump flow. Pond shape: volume V(h) = A0*h + 0.5*A1*h*h, area A(h) = A0 + A1*h, level from volume by the quadratic formula. Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | LEVEL_OK | BOOL |  |
| input | H_MEAS | LREAL |  |
| input | RAIN | LREAL |  |
| input | QPUMP | LREAL |  |
| parameter | DT | LREAL | 300.0 |
| parameter | A0 | LREAL | 300000.0 |
| parameter | A1 | LREAL | 50000.0 |
| parameter | H_OP | LREAL | 6.0 |
| parameter | SLURRY_Q | LREAL | 0.95 |
| parameter | SEEP_LOSS | LREAL | 0.02 |
| parameter | EVAP_MM_D | LREAL | 6.0 |
| parameter | PAN_K | LREAL | 0.7 |
| parameter | CATCH | LREAL | 12000000.0 |
| parameter | RUNOFF | LREAL | 0.6 |
| output | H | LREAL |  |
| output | QIN_MODEL | LREAL |  |
| output | LEVEL_LOST | BOOL |  |
| internal | v_est | LREAL |  |
| temp | a_ | LREAL |  |
| temp | lv | LREAL |  |
| temp | a_est | LREAL |  |

## Watchdog

The optimizer's recommendation is fresh if it exists (Model.Rec.T is -1E18 until the first one) and is no older than WATCHDOG_S (simulated time). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | REC_T | LREAL |  |
| input | REC_VALID | BOOL |  |
| parameter | WATCHDOG_S | LREAL | 7200.0 |
| output | FRESH | BOOL |  |
