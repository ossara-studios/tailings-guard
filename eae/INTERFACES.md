# EAE function block interfaces

Generated from `eae/fb/*.st` by `python run_demo.py --port-kit`. In EAE, create each block as a **Basic Function Block**: add the events and variables below in the interface editor, then one algorithm per `ALGORITHM` section in the `.st` file, and an ECC that runs that algorithm on its event and fires the output event. `VAR_INPUT (* PARAMETERS *)` are inputs with constant values (CAT parameters, values in `eae/params.csv`). `VAR` are internal variables; `VAR_TEMP` are temporaries.

## AlarmPack

Packs the TSF_WaterControl alarm flags into one DWORD for the HMI, the audit log and Model.In.AlarmWord, and works out the displayed mode (4 = HH while the interlock is on, unless in SAFE mode). Bit order (bit 0 first): LEVEL_DISAGREE, L1_FAULT, L2_FAULT, LEVEL_LOST, PP_LOST, FORECAST_CAPACITY, OPTIMIZER_STALE, LEVEL_HH, APPROVAL_PENDING, APPROVAL_REJECTED, CP_HIGH, DRAWDOWN_LIMIT, PP_AMBER, PP_RED, DRY_RUN, REC_INVALID, REC_LOW. Events: REQ -> ALGORITHM REQ -> CNF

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
| input | A15 | BOOL |  |
| input | A16 | BOOL |  |
| input | MODE | INT |  |
| input | HH | BOOL |  |
| output | ALARM_WORD | DWORD |  |
| output | DISPLAY_MODE | INT |  |
| temp | w | UDINT |  |

## AlarmPack2

Packs the life-stage, equipment and surveillance alarms into the second alarm DWORD for the HMI, the event log and Model.In.AlarmWord2. Bit order (bit 0 first): PHASE_PENDING, ABOVE_MOL, SPIGOT_BLOCKED, BEACH_LOW, DECANT_BLOCKED, SUMP_PUMP_FAULT, SUMP_HIGH, SUMP_OVERFLOW, SEEPAGE_ANOMALY, TURBIDITY_HIGH, PIPING_WARNING, TREND_WARNING, PERMIT_REACHED, SPILLWAY_BLOCKED, OVERPRESSURE_TRIP, PUMP_FAULT, INSPECTION_OVERDUE, EARTHQUAKE, INSPECT_ORANGE, INSPECT_RED. Events: REQ -> ALGORITHM REQ -> CNF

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
| input | A15 | BOOL |  |
| input | A16 | BOOL |  |
| input | A17 | BOOL |  |
| input | A18 | BOOL |  |
| input | A19 | BOOL |  |
| output | ALARM_WORD | DWORD |  |
| temp | w | UDINT |  |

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

No transfers into a contingency pond above CP_HIGH full: the request is limited to plant demand. The very-high-level interlock overrides this only when the dam is about to overtop (freeboard below CP_SPILL_FREE): an overflow of the contingency pond is a release, accepted only to keep water off the wall. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_IN | LREAL |  |
| input | CP_FRAC | LREAL |  |
| input | HH | BOOL |  |
| input | DEMAND | LREAL |  |
| input | H | LREAL |  |
| parameter | CP_HIGH | LREAL | 0.95 |
| parameter | CREST | LREAL | 10.0 |
| parameter | CP_SPILL_FREE | LREAL | 0.5 |
| output | Q_OUT | LREAL |  |
| output | CP_FULL | BOOL |  |

## DecantControl

Decant valve position from the requested flow and the head over the inlet (feed-forward), and blockage detection: valve open but the measured flow under 60 % of what the head should give for 6 scans = BLOCKED. DEC_FACTOR (measured / expected, smoothed) tells OutflowAllocator what the decant can really deliver. RESET after the crew has cleared it. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | Q_SP | LREAL |  |
| input | DEC_FLOW | LREAL |  |
| input | H | LREAL |  |
| input | RESET | BOOL |  |
| parameter | DEC_K | LREAL | 0.707 |
| parameter | DEC_INLET | LREAL | 4.0 |
| output | POS | LREAL |  |
| output | BLOCKED | BOOL |  |
| output | DEC_FACTOR | LREAL | 1.0 |
| internal | pos_last | LREAL | 0.0 |
| internal | low_count | INT | 0 |
| temp | full | LREAL |  |
| temp | expected | LREAL |  |
| temp | ratio | LREAL |  |

## DecantDevice

The decant tower and its valve: gravity flow from the pond to the contingency pond. A simulated device: on a real site this block is replaced by the I/O to the valve. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | POS | LREAL |  |
| input | H | LREAL |  |
| input | BLOCKED | LREAL |  |
| parameter | DEC_K | LREAL | 0.707 |
| parameter | DEC_INLET | LREAL | 4.0 |
| output | POS_FB | LREAL |  |
| output | Q | LREAL |  |

## DepositionControl

Discharge spigots 1-2 (dam wall) and 3-4 (back of the facility). Holds the beach at BEACH_TARGET: both wall spigots when the beach is short, both back spigots when it is long, otherwise a wall + back pair alternating every SPIG_ROT_H. A spigot commanded open with no flow for 3 scans is blocked (alarm) and replaced by the other one on its side. BEACH_EST: the daily survey corrected for level changes since. Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | ENABLE | BOOL |  |
| input | BEACH_SURVEY | LREAL |  |
| input | H | LREAL |  |
| input | RESET | BOOL |  |
| input | SFB1 | BOOL |  |
| input | SFB2 | BOOL |  |
| input | SFB3 | BOOL |  |
| input | SFB4 | BOOL |  |
| parameter | H_OP | LREAL | 6.0 |
| parameter | BEACH0 | LREAL | 220.0 |
| parameter | BEACH_K | LREAL | 20.0 |
| parameter | BEACH_TARGET | LREAL | 100.0 |
| parameter | BEACH_BAND | LREAL | 5.0 |
| parameter | BEACH_HYST | LREAL | 2.0 |
| parameter | SPIG_ROT_H | LREAL | 12.0 |
| output | S1 | BOOL |  |
| output | S2 | BOOL |  |
| output | S3 | BOOL |  |
| output | S4 | BOOL |  |
| output | SPIGOT_BLOCKED | BOOL |  |
| output | BEACH_LOW | BOOL |  |
| output | BEACH_EST | LREAL |  |
| internal | blocked | ARRAY[0..3] OF BOOL |  |
| internal | miss | ARRAY[0..3] OF INT |  |
| internal | cmd | ARRAY[0..3] OF BOOL |  |
| internal | alt | INT | 0 |
| internal | next_rot | LREAL | 0.0 |
| internal | survey_last | LREAL | -1.0 |
| internal | dep_est | LREAL | 0.0 |
| temp | i | INT |  |
| temp | side | INT |  |
| temp | a | INT |  |
| temp | b | INT |  |
| temp | n_open | INT |  |
| temp | fbk | ARRAY[0..3] OF BOOL |  |
| temp | want | ARRAY[0..3] OF BOOL |  |

## DesignBasisGuard

Alarm while the pond is above its maximum operating level MOL, i.e. while the design storm allowance is not all there (resets 0.05 m below MOL). Recovery is done by level control and the optimizer. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | MOL | LREAL |  |
| input | LEVEL_OK | BOOL |  |
| output | ABOVE_MOL | BOOL |  |
| output | MARGIN | LREAL |  |

## DrawdownGuard

The maximum drawdown rate (m/day) as a flow ceiling: Q <= Qin + DD_MARGIN x limit x pond area. Limit = DD_MAX (life stage, LifecycleManager), or the lower of it and MAX_DD_AMBER with pore pressure above amber, doubled above the HH level (overtopping risk has priority). The ceiling applies once the pond falls faster than DD_ENGAGE x limit. Events: REQ -> ALGORITHM REQ -> CNF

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
| input | DD_MAX | LREAL | 0.30 |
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

## EventLog

Audit trail for the HMI and the generated report: every new alarm (rising edge of a bit in WORD1 = AlarmPack, WORD2 = AlarmPack2) becomes an event (time, code); code = bit number, + 32 for WORD2. A 32-event ring buffer; the last 5 events (newest first) and the running count go to the HMI event list. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | WORD1 | DWORD |  |
| input | WORD2 | DWORD |  |
| output | COUNT | DINT |  |
| output | LAST_T | LREAL |  |
| output | LAST_CODE | INT | -1 |
| output | E_T | ARRAY[0..4] OF LREAL |  |
| output | E_CODE | ARRAY[0..4] OF INT |  |
| internal | prev1 | DWORD | 0 |
| internal | prev2 | DWORD | 0 |
| internal | bt | ARRAY[0..31] OF LREAL |  |
| internal | bc | ARRAY[0..31] OF INT |  |
| internal | head | INT | 0 |
| temp | w | INT |  |
| temp | i | INT |  |
| temp | k | INT |  |
| temp | j | INT |  |
| temp | a | UDINT |  |
| temp | b | UDINT |  |
| temp | ba | UDINT |  |
| temp | bb | UDINT |  |
| temp | code | INT |  |

## GateBase

The flow the operator expects without being asked, around which ApprovalGate's normal band sits: plant demand in operation, the planned level-control outflow (LevelControl.Q) when no plant is running. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | DEMAND | LREAL |  |
| input | LQ | LREAL |  |
| input | PLANT_ON | BOOL | TRUE |
| output | Q | LREAL |  |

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
| parameter | DT_S | LREAL | 300.0 |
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
| temp | s_t | LREAL |  |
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

Inspection-priority score (0-100) and the required manual dam inspection interval. A surveillance prioritisation tool, NOT a liquefaction model. It adds up the monitored warning signs: pore-pressure level and 24 h rise (wall and foundation), beach length, recent and forecast rain, seepage and slow-trend warnings, loading (drawdown close to its limit, level above its limit), monitoring health. A new earthquake brings the inspection forward to INSP_RED_H whatever the band. An earthquake above EQ_PGA_G forces Red until the next inspection. Bands GREEN 0 / YELLOW 1 / ORANGE 2 / RED 3: escalation is immediate, stepping down needs the score BAND_HYST below the threshold for BAND_OFF_DELAY_S (alarm-management off-delay, no flapping). The worst band since the last inspection sets when the next one is due. DONE (HMI "inspection done" button) restarts the countdown. Every weight and threshold is a placeholder for the engineer of record. Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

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
| input | BEACH | LREAL | 100.0 |
| input | DD_MAX | LREAL | 0.30 |
| input | SEEP_WARN | BOOL |  |
| input | TREND_WARN | BOOL |  |
| input | ABOVE_MOL | BOOL |  |
| input | GREEN_S | LREAL | 604800.0 |
| parameter | DT_S | LREAL | 300.0 |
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
| parameter | W_SEEPAGE | LREAL | 15.0 |
| parameter | W_TREND | LREAL | 15.0 |
| parameter | W_BASIS | LREAL | 0.0 |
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
| internal | eq_on | BOOL | FALSE |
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
| temp | s_new | LREAL |  |
| temp | eq_new | BOOL |  |

## LevelControl

Filtered level (first-order, LC_TAU_S) and the conventional proportional level-control flow request: Q = demand + planned flow + LC_GAIN x (filtered level - level target). The target H_SP and the planned flow Q_FF (closure dewatering) come from LifecycleManager; in operation H_SP = H_OP and Q_FF = 0. Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | DEMAND | LREAL |  |
| input | H_SP | LREAL | 6.0 |
| input | Q_FF | LREAL |  |
| parameter | DT_S | LREAL | 300.0 |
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

## LifecycleManager

Life stage -> the settings in force. PHASE_REQ comes from the data list (0 operation, 1 care & maintenance, 2 closure, 3 post-closure); a change is adopted only when the operator confirms it on the HMI (CONFIRM). Sets the maximum operating level MOL (keeps the design storm allowance), the level target H_SP (closure: dewatering curve from the level at the start of closure), the drawdown limit, the planned dewatering flow Q_FF (after a storm in care & maintenance or closure: back under MOL at MOL_RECOVER_FRAC of the slope limit) and which equipment runs. MOL_REDUCE (piping / pressure-trend warning) lowers MOL and the target by MOL_REDUCE_M until the engineer clears it (CLEAR). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | PHASE_REQ | INT |  |
| input | CONFIRM | BOOL |  |
| input | MOL_REDUCE | BOOL |  |
| input | CLEAR | BOOL |  |
| input | H | LREAL |  |
| parameter | H_OP | LREAL | 6.0 |
| parameter | MAX_DD | LREAL | 0.30 |
| parameter | MOL_OP | LREAL | 6.5 |
| parameter | MOL_CM | LREAL | 6.5 |
| parameter | CM_H_SP | LREAL | 5.0 |
| parameter | CLOSURE_H_FINAL | LREAL | 3.5 |
| parameter | CLOSURE_RATE | LREAL | 0.05 |
| parameter | CLOSURE_DD | LREAL | 0.15 |
| parameter | MOL_MARGIN | LREAL | 0.3 |
| parameter | MOL_PC | LREAL | 6.0 |
| parameter | MOL_REDUCE_M | LREAL | 0.5 |
| parameter | INSP_GREEN_H | LREAL | 168.0 |
| parameter | MANUAL_VISIT_DAYS | LREAL | 90.0 |
| parameter | MOL_RECOVER_FRAC | LREAL | 0.9 |
| parameter | LC_GAIN | LREAL | 0.5 |
| parameter | A0 | LREAL | 300000.0 |
| parameter | A1 | LREAL | 50000.0 |
| parameter | DECANT_IN_OPERATION | BOOL | FALSE |
| output | PHASE | INT | -1 |
| output | PHASE_PENDING | BOOL |  |
| output | PROMPT_T | LREAL |  |
| output | MOL | LREAL | 6.5 |
| output | H_SP | LREAL | 6.0 |
| output | DD_MAX | LREAL | 0.30 |
| output | Q_FF | LREAL |  |
| output | INSP_GREEN_S | LREAL | 604800.0 |
| output | PLANT_ON | BOOL | TRUE |
| output | PUMPS_ON | BOOL | TRUE |
| output | DECANT_ON | BOOL | TRUE |
| output | DEPOSITION_ON | BOOL | TRUE |
| output | TREAT_ON | BOOL |  |
| output | OPT_ON | BOOL | TRUE |
| output | TREND_ON | BOOL |  |
| output | REDUCED | BOOL |  |
| internal | closure_t0 | LREAL | 0.0 |
| internal | closure_h0 | LREAL | 6.0 |
| internal | pending | BOOL | FALSE |
| internal | reduced | BOOL | FALSE |
| temp | ph | INT |  |
| temp | tgt | LREAL |  |

## MakeupValveControl

PI control of the plant process-water tank level with the make-up water valve (conditional-integration anti-windup). The setpoint sits below the level where the contingency pond returns water, so banked water is used before bought water. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | TANK | LREAL |  |
| parameter | DT_S | LREAL | 300.0 |
| parameter | TANK_SP | LREAL | 0.5 |
| parameter | MAKEUP_KP | LREAL | 4.0 |
| parameter | MAKEUP_TI_S | LREAL | 7200.0 |
| output | POS | LREAL |  |
| internal | integ | LREAL | 0.0 |
| temp | e | LREAL |  |
| temp | u | LREAL |  |

## ModeSelect

Chooses the reclaim flow request: SAFE (3) no valid level: level control on the soft-sensor level PREDICTIVE (1) fresh, valid optimizer recommendation, never below a floor FALLBACK (2) optimizer stale, invalid (Watchdog) or below the floor for REC_LOW_S: level control LEVEL_CONTROL (0) reactive strategy (USE_OPT = FALSE) Floor: the smaller of level control's flow and plant demand, less REC_FLOOR_TOL, and never above the pumps' capacity CAP. The working optimizer never goes below it. A recommendation under the floor is raised to it and REC_LOW (alarm) is set. Under the floor for REC_LOW_S, the optimizer is treated as broken: FALLBACK until a recommendation clears the floor. So a broken optimizer that outputs 0 cannot fill the storm room. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | LEVEL_OK | BOOL |  |
| input | FRESH | BOOL |  |
| input | REC_Q | LREAL |  |
| input | REC_INFEASIBLE | BOOL |  |
| input | Q_LEVEL | LREAL |  |
| input | DEMAND | LREAL |  |
| input | CAP | LREAL |  |
| input | T | LREAL |  |
| parameter | USE_OPT | BOOL | TRUE |
| parameter | REC_FLOOR_TOL | LREAL | 0.05 |
| parameter | REC_LOW_S | LREAL | 3600.0 |
| output | MODE | INT |  |
| output | Q_REQ | LREAL |  |
| output | FORECAST_CAPACITY | BOOL |  |
| output | OPTIMIZER_STALE | BOOL |  |
| output | REC_LOW | BOOL |  |
| internal | low_last | BOOL |  |
| internal | low_t | LREAL |  |
| temp | floor | LREAL |  |
| temp | low | BOOL |  |

## OutflowAllocator

Splits the pond outflow requested by TSF_WaterControl between the reclaim pumps and the gravity decant. STATUS (before TSF_WaterControl): outlet capacity CAP = pumps (if this stage uses them) + decant (head over the inlet x what DecantControl says the decant really delivers). REQ: while the plant runs the pumps feed it first; otherwise the decant goes first (no power) and the pumps take the rest. Events: STATUS -> ALGORITHM STATUS -> STATUSO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), STATUS -> STATUSO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | PUMP_CAP | LREAL |  |
| input | H | LREAL |  |
| input | PUMPS_ON | BOOL |  |
| input | DECANT_ON | BOOL |  |
| input | PLANT_ON | BOOL |  |
| input | DEC_FACTOR | LREAL | 1.0 |
| input | Q_REQ | LREAL |  |
| parameter | DEC_K | LREAL | 0.707 |
| parameter | DEC_INLET | LREAL | 4.0 |
| output | CAP | LREAL |  |
| output | DEC_CAP | LREAL |  |
| output | Q_PUMP_SP | LREAL |  |
| output | Q_DEC_SP | LREAL |  |
| temp | pc | LREAL |  |
| temp | q | LREAL |  |

## PiezoCheck

SensorValidation for the two dam-wall piezometers, the pore-pressure ratio RU = pressure / PP_REF, and the amber/red trigger levels with a deadband. No valid piezometer: assume at least amber (conservative). RED raises at once, and clears only after RU_RED_OFF_DELAY_S of valid readings below its deadband (alarm-management off-delay, no flapping on sensor noise). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | PP1 | LREAL |  |
| input | Q1_OK | BOOL |  |
| input | PP2 | LREAL |  |
| input | Q2_OK | BOOL |  |
| parameter | PP_REF | LREAL | 43.164 |
| parameter | RU_AMBER | LREAL | 0.85 |
| parameter | RU_RED | LREAL | 0.95 |
| parameter | RU_HYST | LREAL | 0.02 |
| parameter | RU_RED_OFF_DELAY_S | LREAL | 3600.0 |
| output | RU | LREAL |  |
| output | PP_LOST | BOOL |  |
| output | AMBER | BOOL |  |
| output | RED | BOOL |  |
| internal | ru_last | LREAL | 0.0 |
| internal | below | BOOL | FALSE |
| internal | below_t | LREAL | 0.0 |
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

## PumpsDevice

The three reclaim pumps on their common discharge valve: run feedback, availability, flow and discharge pressure from the commands of PumpStation. A simulated device: on a real site this block is replaced by the I/O to the pumps, the flow meter and the pressure transmitter. STATUS (run before PumpStation): first scan only, in operation the lead pump is already supplying the plant. REQ (run after PumpStation): running pumps trip first and stay off; no flow at the suction floor or against a closed discharge valve. Events: INIT -> ALGORITHM INIT -> INITO; STATUS -> ALGORITHM STATUS -> STATUSO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, STATUS -> STATUSO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | PHASE | INT |  |
| input | RUN1 | BOOL |  |
| input | RUN2 | BOOL |  |
| input | RUN3 | BOOL |  |
| input | SPEED1 | LREAL |  |
| input | SPEED2 | LREAL |  |
| input | SPEED3 | LREAL |  |
| input | H | LREAL |  |
| input | TRIP | LREAL |  |
| input | VALVE_CLOSED | BOOL |  |
| parameter | DEMAND_MEAN | LREAL | 0.95 |
| parameter | PUMP_CAP | LREAL | 1.0 |
| parameter | PUMP_MIN_SPEED | LREAL | 0.3 |
| parameter | H_MIN | LREAL | 2.0 |
| parameter | STATIC_KPA | LREAL | 785.0 |
| parameter | FRICTION_K | LREAL | 49.0 |
| parameter | SHUTOFF_KPA | LREAL | 1250.0 |
| output | RUN_FB1 | BOOL |  |
| output | RUN_FB2 | BOOL |  |
| output | RUN_FB3 | BOOL |  |
| output | AVAIL1 | BOOL | TRUE |
| output | AVAIL2 | BOOL | TRUE |
| output | AVAIL3 | BOOL | TRUE |
| output | Q | LREAL |  |
| output | P_DISCH | LREAL |  |
| internal | started | BOOL | FALSE |
| internal | pump_on | ARRAY[0..2] OF BOOL |  |
| internal | tripped | ARRAY[0..2] OF BOOL |  |
| internal | run_cmd | ARRAY[0..2] OF BOOL |  |
| internal | speed | ARRAY[0..2] OF LREAL |  |
| temp | i | INT |  |
| temp | n | LREAL |  |
| temp | flow | LREAL |  |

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
| parameter | DT_S | LREAL | 300.0 |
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
| temp | n_running | INT |  |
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
| parameter | DT_S | LREAL | 300.0 |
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
| temp | a_half | LREAL |  |
| temp | lv | LREAL |  |
| temp | a_est | LREAL |  |

## SeepageControl

Toe sump pumps: lead pump starts at SUMP_ON, both at SUMP_HH, stop at SUMP_OFF; the lead alternates. A pump commanded on that does not run for 2 scans, or reports unavailable, is a fault: the other takes over at once. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | SUMP | LREAL |  |
| input | RFB1 | BOOL |  |
| input | RFB2 | BOOL |  |
| input | AV1 | BOOL | TRUE |
| input | AV2 | BOOL | TRUE |
| input | RESET | BOOL |  |
| parameter | SUMP_ON | LREAL | 0.6 |
| parameter | SUMP_HH | LREAL | 0.8 |
| parameter | SUMP_OFF | LREAL | 0.2 |
| parameter | SUMP_HYST | LREAL | 0.1 |
| output | P1 | BOOL |  |
| output | P2 | BOOL |  |
| output | PUMP_FAULT | BOOL |  |
| output | SUMP_HIGH | BOOL |  |
| output | OVERFLOW | BOOL |  |
| internal | lead | INT | 0 |
| internal | n_on | INT | 0 |
| internal | fault | ARRAY[0..1] OF BOOL |  |
| internal | miss | ARRAY[0..1] OF INT |  |
| internal | cmd | ARRAY[0..1] OF BOOL |  |
| temp | i | INT |  |
| temp | j | INT |  |
| temp | k | INT |  |
| temp | fbk | ARRAY[0..1] OF BOOL |  |
| temp | av | ARRAY[0..1] OF BOOL |  |

## SeepageMonitor

Expected seepage from the pond level vs the measured seepage, and turbidity. Measured / expected above SEEP_RATIO_WARN for SEEP_WARN_H = ANOMALY; turbidity above TURB_WARN = TURB_HIGH. Either asks for an inspection and takes head off the dam (LifecycleManager.MOL_REDUCE); both together = PIPING warning. RESET (engineer, after a repair) accepts the current seepage as the new normal. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | LEVEL_OK | BOOL |  |
| input | SEEP | LREAL |  |
| input | TURB | LREAL |  |
| input | RESET | BOOL |  |
| parameter | DT_S | LREAL | 300.0 |
| parameter | SEEP_K | LREAL | 0.015 |
| parameter | SEEP_H0 | LREAL | 4.0 |
| parameter | SEEP_RATIO_WARN | LREAL | 1.3 |
| parameter | SEEP_WARN_H | LREAL | 6.0 |
| parameter | TURB_WARN | LREAL | 25.0 |
| parameter | TURB_HYST | LREAL | 3.0 |
| output | RATIO | LREAL | 1.0 |
| output | ANOMALY | BOOL |  |
| output | TURB_HIGH | BOOL |  |
| output | PIPING | BOOL |  |
| output | WARN | BOOL |  |
| output | RATIO_OK | BOOL | TRUE |
| internal | ratio_f | LREAL | 1.0 |
| internal | base | LREAL | 1.0 |
| internal | over | INT | 0 |
| temp | expected | LREAL |  |
| temp | r | LREAL |  |
| temp | ok | BOOL |  |

## SpigotsDevice

The four tailings discharge spigots: 1-2 at the dam wall, 3-4 at the back. A simulated device: on a real site this block is replaced by the I/O to the spigot valves and their flow switches. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | S1 | BOOL |  |
| input | S2 | BOOL |  |
| input | S3 | BOOL |  |
| input | S4 | BOOL |  |
| input | BLOCKED1 | BOOL |  |
| input | BLOCKED2 | BOOL |  |
| input | BLOCKED3 | BOOL |  |
| input | BLOCKED4 | BOOL |  |
| input | SLURRY | LREAL |  |
| output | OPEN1 | BOOL |  |
| output | OPEN2 | BOOL |  |
| output | OPEN3 | BOOL |  |
| output | OPEN4 | BOOL |  |
| output | FB1 | BOOL |  |
| output | FB2 | BOOL |  |
| output | FB3 | BOOL |  |
| output | FB4 | BOOL |  |

## SpillwayMonitor

Post-closure: the pond is over the spillway crest but the spillway carries less than half of what the head should give, for 6 scans = BLOCKED (debris). RESET after the crew has cleared it. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | SPILL_FLOW | LREAL |  |
| input | ENABLE | BOOL |  |
| input | RESET | BOOL |  |
| parameter | SPILL_CREST | LREAL | 5.5 |
| parameter | SPILL_K | LREAL | 17.0 |
| output | BLOCKED | BOOL |  |
| internal | count | INT | 0 |
| temp | head | LREAL |  |
| temp | expected | LREAL |  |

## SumpPumpsDevice

The two toe-sump pumps that return seepage to the pond. Q is what the running pumps can move; the pond model limits it to the water in the sump. A simulated device: on a real site this block is replaced by the I/O to the pumps. Events: INIT -> ALGORITHM INIT -> INITO; REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO, REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | P1 | BOOL |  |
| input | P2 | BOOL |  |
| input | FAIL1 | BOOL |  |
| input | FAIL2 | BOOL |  |
| parameter | SUMP_PUMP_CAP | LREAL | 0.05 |
| output | RUN_FB1 | BOOL |  |
| output | RUN_FB2 | BOOL |  |
| output | AVAIL1 | BOOL | TRUE |
| output | AVAIL2 | BOOL | TRUE |
| output | Q | LREAL |  |

## SurveillanceStatus

The agent's view of the facility for the HMI overview: GREEN 0 / YELLOW 1 / ORANGE 2 / RED 3 per subsystem (design basis, dam wall pressure, seepage, beach, equipment, instruments), the overall status (including the inspection band) and a packed STATUS_WORD (2 bits each, overall in bits 12-13). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | H | LREAL |  |
| input | MOL | LREAL |  |
| input | ABOVE_MOL | BOOL |  |
| input | AMBER | BOOL |  |
| input | RED | BOOL |  |
| input | TREND_WARN | BOOL |  |
| input | SUMP_HIGH | BOOL |  |
| input | TURB_HIGH | BOOL |  |
| input | SEEP_ANOMALY | BOOL |  |
| input | SUMP_OVERFLOW | BOOL |  |
| input | BEACH | LREAL |  |
| input | PUMP_FAULT | BOOL |  |
| input | OVERPRESSURE | BOOL |  |
| input | SPIGOT_BLOCKED | BOOL |  |
| input | DECANT_BLOCKED | BOOL |  |
| input | SUMP_PUMP_FAULT | BOOL |  |
| input | SPILL_BLOCKED | BOOL |  |
| input | L1_FAULT | BOOL |  |
| input | L2_FAULT | BOOL |  |
| input | LEVEL_LOST | BOOL |  |
| input | PP_LOST | BOOL |  |
| input | INSP_BAND | INT |  |
| parameter | H_HH | LREAL | 7.7 |
| parameter | H_MAX | LREAL | 8.0 |
| parameter | BEACH_TARGET | LREAL | 100.0 |
| parameter | BEACH_BAND | LREAL | 5.0 |
| parameter | MIN_BEACH | LREAL | 60.0 |
| output | ST_BASIS | INT |  |
| output | ST_WALL | INT |  |
| output | ST_SEEP | INT |  |
| output | ST_BEACH | INT |  |
| output | ST_EQUIP | INT |  |
| output | ST_INSTR | INT |  |
| output | ST_OVERALL | INT |  |
| output | STATUS_WORD | DWORD |  |
| temp | n | INT |  |

## TreatmentControl

Treatment feed valve (care & maintenance, closure): treat the water in the contingency / closure pond at up to TREAT_CAP but never past the daily discharge permit. Near empty it drains the pond with a 1 h time constant, so the flow settles to the inflow instead of the valve cycling. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | ENABLE | BOOL |  |
| input | CP_FRAC | LREAL |  |
| input | TREATED_TODAY | LREAL |  |
| parameter | DT_S | LREAL | 300.0 |
| parameter | TREAT_CAP | LREAL | 0.4 |
| parameter | PERMIT_M3_DAY | LREAL | 30000.0 |
| parameter | CP_CAP | LREAL | 1000000.0 |
| output | POS | LREAL |  |
| output | PERMIT_REACHED | BOOL |  |
| temp | remaining | LREAL |  |
| temp | rate | LREAL |  |

## TrendMonitor

Slow trends: 7-day least-squares slope (per day) of (a) the wall pore-pressure ratio left after the part the pond level and recent rain explain (expected pressure: KP per m of pond plus K_INF per mm of infiltrating rain, rain memory TAU_INF_H, piezometer lag TAU_PP_H; the engineer of record's calibration) and (b) the seepage ratio. A sustained rise (a clogged drain, internal erosion) is a warning a weekly review or a quarterly visit would catch late. Needs 3 days of hourly samples. RESET restarts the window (after a repair). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | ENABLE | BOOL |  |
| input | RU | LREAL |  |
| input | H | LREAL |  |
| input | SEEP_RATIO | LREAL |  |
| input | RAIN | LREAL |  |
| input | SEEP_OK | BOOL | TRUE |
| input | RESET | BOOL |  |
| parameter | DT_S | LREAL | 300.0 |
| parameter | KP | LREAL | 0.55 |
| parameter | PP_REF | LREAL | 43.164 |
| parameter | TAU_PP_H | LREAL | 36.0 |
| parameter | K_INF | LREAL | 0.011 |
| parameter | TAU_INF_H | LREAL | 48.0 |
| parameter | TREND_RU_PER_DAY | LREAL | 0.003 |
| parameter | TREND_SEEP_PER_DAY | LREAL | 0.02 |
| output | RU_SLOPE | LREAL |  |
| output | SEEP_SLOPE | LREAL |  |
| output | WARN | BOOL |  |
| internal | rb | ARRAY[0..167] OF LREAL |  |
| internal | sb | ARRAY[0..167] OF LREAL |  |
| internal | pp_exp | LREAL | 32.373 |
| internal | r_mem | LREAL | 0.0 |
| internal | lag_init | BOOL | FALSE |
| internal | head | INT | 0 |
| internal | count | INT | 0 |
| internal | scan_in_hour | INT | 0 |
| internal | seep_n | INT | 0 |
| temp | k | INT |  |
| temp | i | INT |  |
| temp | n | INT |  |
| temp | start | INT |  |
| temp | xm | LREAL |  |
| temp | sr | LREAL |  |
| temp | ss | LREAL |  |
| temp | rm | LREAL |  |
| temp | sm | LREAL |  |
| temp | sxx | LREAL |  |
| temp | sxr | LREAL |  |
| temp | sxs | LREAL |  |
| temp | dx | LREAL |  |
| temp | resid | LREAL |  |

## ValveDevice

A control valve with a linear flow: one instance for the make-up water, one for the treatment feed. Q is what the valve passes; the pond model limits it to the water available. A simulated device: on a real site this block is replaced by the I/O to the valve. Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | POS | LREAL |  |
| parameter | Q_MAX | LREAL | 1.0 |
| output | POS_FB | LREAL |  |
| output | Q | LREAL |  |

## Watchdog

The optimizer's recommendation is used only if it exists (Model.Rec.T is -1E18 until the first one), is no older than WATCHDOG_S (simulated time) and its value makes sense: a number (not NaN), not negative and not above the installed outflow capacity REC_QMAX (pumps plus decant; in closure the recommendation is total outflow) (+inf fails this too). An invalid value is treated like a stale one: FRESH goes FALSE, so ModeSelect falls back to level control, and REC_BAD raises the REC_INVALID alarm. NaN test: REC_Q <> REC_Q is TRUE only for NaN (IEEE 754). Verify on the target runtime (BUILD_GUIDE). Events: REQ -> ALGORITHM REQ -> CNF

Events: INIT -> INITO (no algorithm), REQ -> CNF

| kind | name | type | initial / parameter value |
|---|---|---|---|
| input | T | LREAL |  |
| input | REC_T | LREAL |  |
| input | REC_VALID | BOOL |  |
| input | REC_Q | LREAL |  |
| parameter | WATCHDOG_S | LREAL | 7200.0 |
| parameter | REC_QMAX | LREAL | 4.8 |
| output | FRESH | BOOL |  |
| output | REC_BAD | BOOL |  |
| output | BAD_COUNT | DINT |  |
| internal | bad_last | BOOL |  |
| internal | have | BOOL |  |
