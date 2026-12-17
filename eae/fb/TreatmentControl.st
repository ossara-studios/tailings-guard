FUNCTION_BLOCK TreatmentControl
(* Treatment feed valve (care & maintenance, closure): treat the water in the contingency / closure pond at up to
   TREAT_CAP but never past the daily discharge permit. Near empty it drains the pond with a 1 h time constant, so
   the flow settles to the inflow instead of the valve cycling.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    ENABLE : BOOL;              (* LifecycleManager.TREAT_ON *)
    CP_FRAC : LREAL;            (* contingency pond, fraction full *)
    TREATED_TODAY : LREAL;      (* m3 discharged since midnight (treatment plant totaliser) *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    TREAT_CAP : LREAL := 0.4;
    PERMIT_M3_DAY : LREAL := 30000.0;
    CP_CAP : LREAL := 1000000.0;
END_VAR
VAR_OUTPUT
    POS : LREAL;                (* 0-1 -> treatment feed valve *)
    PERMIT_REACHED : BOOL;      (* alarm PERMIT_REACHED *)
END_VAR
VAR_TEMP
    remaining : LREAL;
    rate : LREAL;
END_VAR

ALGORITHM REQ
remaining := PERMIT_M3_DAY - TREATED_TODAY;
PERMIT_REACHED := ENABLE AND (remaining <= 0.0);
IF NOT ENABLE OR (remaining <= 0.0) OR (CP_FRAC < 0.00001) THEN
    POS := 0.0;
ELSE
    rate := MIN(TREAT_CAP, remaining / DT_S, CP_FRAC * CP_CAP / 3600.0);
    POS := rate / TREAT_CAP;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
