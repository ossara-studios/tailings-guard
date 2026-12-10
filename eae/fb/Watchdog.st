FUNCTION_BLOCK Watchdog
(* The optimizer's recommendation is fresh if it exists (Model.Rec.T is -1E18 until the first one) and is no
   older than WATCHDOG_S (simulated time).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s, simulated time *)
    REC_T : LREAL;              (* s, time of the latest recommendation (Model.Rec.T) *)
    REC_VALID : BOOL;           (* wire TRUE (optimizer link configured) *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    WATCHDOG_S : LREAL := 7200.0;
END_VAR
VAR_OUTPUT
    FRESH : BOOL;
END_VAR

ALGORITHM REQ
FRESH := REC_VALID AND (REC_T > -1.0E17) AND (T - REC_T <= WATCHDOG_S);
END_ALGORITHM

END_FUNCTION_BLOCK
