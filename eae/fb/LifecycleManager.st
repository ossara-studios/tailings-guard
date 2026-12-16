FUNCTION_BLOCK LifecycleManager
(* Life stage -> the settings in force. PHASE_REQ comes from the data list (0 operation, 1 care & maintenance,
   2 closure, 3 post-closure); a change is adopted only when the operator confirms it on the HMI (CONFIRM).
   Sets the maximum operating level MOL (keeps the design storm allowance), the level target H_SP (closure:
   dewatering curve from the level at the start of closure), the drawdown limit, the planned dewatering flow
   Q_FF (after a storm in care & maintenance or closure: back under MOL at MOL_RECOVER_FRAC of the slope limit)
   and which equipment runs. MOL_REDUCE (piping / pressure-trend warning) lowers MOL and the target by
   MOL_REDUCE_M until the engineer clears it (CLEAR).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s *)
    PHASE_REQ : INT;            (* data list *)
    CONFIRM : BOOL;             (* HMI button: confirm the change of life stage *)
    MOL_REDUCE : BOOL;          (* SeepageMonitor.WARN OR TrendMonitor.WARN *)
    CLEAR : BOOL;               (* HMI button (engineer): restore the normal MOL *)
    H : LREAL;                  (* m, validated level *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    H_OP : LREAL := 6.0;
    MAX_DD : LREAL := 0.30;
    MOL_OP : LREAL := 6.5;
    MOL_CM : LREAL := 6.5;
    CM_H_SP : LREAL := 5.0;
    CLOSURE_H_FINAL : LREAL := 3.5;
    CLOSURE_RATE : LREAL := 0.05;
    CLOSURE_DD : LREAL := 0.15;
    MOL_MARGIN : LREAL := 0.3;
    MOL_PC : LREAL := 6.0;
    MOL_REDUCE_M : LREAL := 0.5;
    INSP_GREEN_H : LREAL := 168.0;
    MANUAL_VISIT_DAYS : LREAL := 90.0;
    MOL_RECOVER_FRAC : LREAL := 0.9;
    LC_GAIN : LREAL := 0.5;
    A0 : LREAL := 300000.0;
    A1 : LREAL := 50000.0;
    DECANT_IN_OPERATION : BOOL := FALSE;
END_VAR
VAR_OUTPUT
    PHASE : INT := -1;          (* stage in force (-1 until the first scan) *)
    PHASE_PENDING : BOOL;       (* alarm PHASE_PENDING: HMI prompt open *)
    PROMPT_T : LREAL;           (* s, when the prompt opened *)
    MOL : LREAL := 6.5;         (* m, maximum operating level *)
    H_SP : LREAL := 6.0;        (* m, level target -> TSF_WaterControl.H_SP *)
    DD_MAX : LREAL := 0.30;     (* m/day drawdown limit -> TSF_WaterControl.DD_MAX *)
    Q_FF : LREAL;               (* m3/s planned dewatering flow -> TSF_WaterControl.Q_FF *)
    INSP_GREEN_S : LREAL := 604800.0;  (* s, routine inspection interval -> InspectionScheduler.GREEN_S *)
    PLANT_ON : BOOL := TRUE;
    PUMPS_ON : BOOL := TRUE;
    DECANT_ON : BOOL := TRUE;
    DEPOSITION_ON : BOOL := TRUE;
    TREAT_ON : BOOL;
    OPT_ON : BOOL := TRUE;
    TREND_ON : BOOL;
    REDUCED : BOOL;             (* MOL lowered after a warning *)
END_VAR
VAR
    closure_t0 : LREAL := 0.0;
    closure_h0 : LREAL := 6.0;
    pending : BOOL := FALSE;
    reduced : BOOL := FALSE;
END_VAR
VAR_TEMP
    ph : INT;
    tgt : LREAL;
END_VAR

ALGORITHM REQ
IF PHASE < 0 THEN
    PHASE := PHASE_REQ;
    closure_t0 := T;
    closure_h0 := H;
END_IF;
PHASE_PENDING := PHASE_REQ <> PHASE;
IF PHASE_PENDING AND NOT pending THEN
    PROMPT_T := T;
END_IF;
pending := PHASE_PENDING;
IF MOL_REDUCE THEN
    reduced := TRUE;
END_IF;
IF CLEAR THEN
    reduced := FALSE;
END_IF;
REDUCED := reduced;
IF PHASE_PENDING AND CONFIRM THEN
    PHASE := PHASE_REQ;
    PHASE_PENDING := FALSE;
    IF PHASE = 2 THEN
        closure_t0 := T;
        closure_h0 := H;
    END_IF;
END_IF;
ph := PHASE;
IF ph = 0 THEN
    MOL := MOL_OP;
    H_SP := H_OP;
    DD_MAX := MAX_DD;
ELSIF ph = 1 THEN
    MOL := MOL_CM;
    H_SP := CM_H_SP;            (* lowest level the decant serves: continuous control *)
    DD_MAX := MAX_DD;
ELSIF ph = 2 THEN
    tgt := MAX(CLOSURE_H_FINAL, closure_h0 - CLOSURE_RATE * (T - closure_t0) / 86400.0);
    MOL := tgt + MOL_MARGIN;
    H_SP := MAX(CLOSURE_H_FINAL, tgt - CLOSURE_RATE);   (* tomorrow's point on the curve *)
    DD_MAX := CLOSURE_DD;
ELSE
    MOL := MOL_PC;
    H_SP := MOL_PC - 0.5;
    DD_MAX := CLOSURE_DD;
END_IF;
IF reduced AND (ph <> 3) THEN
    MOL := MOL - MOL_REDUCE_M;
    H_SP := H_SP - MOL_REDUCE_M;
END_IF;
IF ph = 3 THEN
    INSP_GREEN_S := MANUAL_VISIT_DAYS * 86400.0;
ELSE
    INSP_GREEN_S := INSP_GREEN_H * 3600.0;
END_IF;
Q_FF := 0.0;
IF (ph = 2) AND (H_SP > CLOSURE_H_FINAL) THEN
    Q_FF := CLOSURE_RATE * (A0 + A1 * H_SP) / 86400.0;
END_IF;
IF ((ph = 1) OR (ph = 2)) AND (H > MOL) THEN
    Q_FF := MAX(Q_FF, MOL_RECOVER_FRAC * DD_MAX * (A0 + A1 * H) / 86400.0 - LC_GAIN * (H - H_SP));
END_IF;
PLANT_ON := ph = 0;
DEPOSITION_ON := ph = 0;
PUMPS_ON := ph <> 3;
DECANT_ON := (ph = 1) OR (ph = 2) OR ((ph = 0) AND DECANT_IN_OPERATION);
TREAT_ON := (ph = 1) OR (ph = 2);
OPT_ON := ph <> 3;
TREND_ON := TRUE;
END_ALGORITHM

END_FUNCTION_BLOCK
