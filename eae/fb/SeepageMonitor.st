FUNCTION_BLOCK SeepageMonitor
(* Expected seepage from the pond level vs the measured seepage, and turbidity. Measured / expected above
   SEEP_RATIO_WARN for SEEP_WARN_H = ANOMALY; turbidity above TURB_WARN = TURB_HIGH. Either asks for an inspection
   and takes head off the dam (LifecycleManager.MOL_REDUCE); both together = PIPING warning. RESET (engineer,
   after a repair) accepts the current seepage as the new normal.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    H : LREAL;                  (* m *)
    LEVEL_OK : BOOL;
    SEEP : LREAL;               (* m3/s, seepage flow meter *)
    TURB : LREAL;               (* NTU *)
    RESET : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    SEEP_K : LREAL := 0.015;
    SEEP_H0 : LREAL := 4.0;
    SEEP_RATIO_WARN : LREAL := 1.3;
    SEEP_WARN_H : LREAL := 6.0;
    TURB_WARN : LREAL := 25.0;
    TURB_HYST : LREAL := 3.0;
END_VAR
VAR_OUTPUT
    RATIO : LREAL := 1.0;       (* measured / expected (HMI, TrendMonitor) *)
    ANOMALY : BOOL;             (* alarm SEEPAGE_ANOMALY *)
    TURB_HIGH : BOOL;           (* alarm TURBIDITY_HIGH *)
    PIPING : BOOL;              (* alarm PIPING_WARNING *)
    WARN : BOOL;
    RATIO_OK : BOOL := TRUE;    (* the ratio is live (pond above the seepage threshold), TrendMonitor.SEEP_OK *)
END_VAR
VAR
    ratio_f : LREAL := 1.0;
    base : LREAL := 1.0;
    over : INT := 0;
END_VAR
VAR_TEMP
    expected : LREAL;
    r : LREAL;
    ok : BOOL;
END_VAR

ALGORITHM REQ
expected := SEEP_K * MAX(H - SEEP_H0, 0.0);
ok := LEVEL_OK AND (expected > 0.002);
IF ok THEN
    r := SEEP / expected;
    IF RATIO_OK THEN
        ratio_f := ratio_f + (r - ratio_f) * DT_S / (3600.0 + DT_S);
    ELSE
        ratio_f := r;
    END_IF;
END_IF;
RATIO_OK := ok;
IF RESET THEN
    base := ratio_f;
    over := 0;
END_IF;
RATIO := ratio_f / base;
IF RATIO > SEEP_RATIO_WARN THEN
    over := over + 1;
ELSE
    over := 0;
END_IF;
ANOMALY := INT_TO_LREAL(over) * DT_S >= SEEP_WARN_H * 3600.0;
TURB_HIGH := (TURB > TURB_WARN) OR (TURB_HIGH AND (TURB > TURB_WARN - TURB_HYST));
PIPING := ANOMALY AND TURB_HIGH;
WARN := ANOMALY OR TURB_HIGH;
END_ALGORITHM

END_FUNCTION_BLOCK
