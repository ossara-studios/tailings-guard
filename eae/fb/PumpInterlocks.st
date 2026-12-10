FUNCTION_BLOCK PumpInterlocks
(* Dry-run stop below H_MIN + DRY_MARGIN_M (with a valid level), then clamp to [0, capacity].
   Q_OUT is the final reclaim setpoint to PumpStation.Q_SP (and the feedback to RampLimiter.Q_LAST).
   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_IN : LREAL;
    LEVEL_OK : BOOL;
    H : LREAL;
    CAP : LREAL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    H_MIN : LREAL := 2.0;
    DRY_MARGIN_M : LREAL := 0.3;
    DEMAND_MEAN : LREAL := 0.95; (* start-up value of Q_OUT (steady state) *)
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
    DRY_RUN : BOOL;             (* alarm DRY_RUN *)
END_VAR
VAR_TEMP
    q : LREAL;
END_VAR

ALGORITHM INIT
Q_OUT := DEMAND_MEAN;
END_ALGORITHM

ALGORITHM REQ
q := Q_IN;
DRY_RUN := LEVEL_OK AND (H < H_MIN + DRY_MARGIN_M);
IF DRY_RUN THEN
    q := 0.0;
END_IF;
Q_OUT := MAX(0.0, MIN(q, CAP));
END_ALGORITHM

END_FUNCTION_BLOCK
