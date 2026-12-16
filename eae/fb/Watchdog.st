FUNCTION_BLOCK Watchdog
(* The optimizer's recommendation is used only if it exists (Model.Rec.T is -1E18 until the first one), is no
   older than WATCHDOG_S (simulated time) and its value makes sense: a number (not NaN), not negative and not
   above the installed outflow capacity REC_QMAX (pumps
   plus decant; in closure the recommendation is total outflow) (+inf fails this too). An invalid value is treated like a stale
   one: FRESH goes FALSE, so ModeSelect falls back to level control, and REC_BAD raises the REC_INVALID alarm.
   NaN test: REC_Q <> REC_Q is TRUE only for NaN (IEEE 754). Verify on the target runtime (BUILD_GUIDE).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s, simulated time *)
    REC_T : LREAL;              (* s, time of the latest recommendation (Model.Rec.T) *)
    REC_VALID : BOOL;           (* wire TRUE (optimizer link configured) *)
    REC_Q : LREAL;              (* m3/s, Model.Rec.Q *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    WATCHDOG_S : LREAL := 7200.0;
    REC_QMAX : LREAL := 4.8;    (* m3/s, installed outflow: 3 pumps + decant at the crest (4.73) *)
END_VAR
VAR_OUTPUT
    FRESH : BOOL;
    REC_BAD : BOOL;             (* alarm REC_INVALID *)
    BAD_COUNT : DINT;           (* invalid recommendations so far (HMI, audit) *)
END_VAR
VAR
    bad_last : BOOL;
    have : BOOL;
END_VAR

ALGORITHM REQ
have := REC_VALID AND (REC_T > -1.0E17);
REC_BAD := have AND ((REC_Q <> REC_Q) OR (REC_Q < 0.0) OR (REC_Q > REC_QMAX));
IF REC_BAD AND NOT bad_last THEN
    BAD_COUNT := BAD_COUNT + 1;
END_IF;
bad_last := REC_BAD;
FRESH := have AND (T - REC_T <= WATCHDOG_S) AND NOT REC_BAD;
END_ALGORITHM

END_FUNCTION_BLOCK
