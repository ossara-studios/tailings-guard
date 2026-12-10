FUNCTION_BLOCK ModeSelect
(* Chooses the reclaim flow request:
     SAFE (3)          no valid level: level control on the soft-sensor level
     PREDICTIVE (1)    fresh optimizer recommendation
     FALLBACK (2)      optimizer stale: conventional level control
     LEVEL_CONTROL (0) reactive strategy (USE_OPT = FALSE)
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    LEVEL_OK : BOOL;
    FRESH : BOOL;               (* from Watchdog *)
    REC_Q : LREAL;              (* m3/s, Model.Rec.Q *)
    REC_INFEASIBLE : BOOL;      (* Model.Rec.Infeasible *)
    Q_LEVEL : LREAL;            (* m3/s, from LevelControl.Q *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    USE_OPT : BOOL := TRUE;     (* FALSE = reactive strategy *)
END_VAR
VAR_OUTPUT
    MODE : INT;                 (* 0 LEVEL_CONTROL, 1 PREDICTIVE, 2 FALLBACK, 3 SAFE *)
    Q_REQ : LREAL;              (* m3/s *)
    FORECAST_CAPACITY : BOOL;   (* alarm: forecast storm larger than pumping can absorb *)
    OPTIMIZER_STALE : BOOL;     (* alarm *)
END_VAR

ALGORITHM REQ
FORECAST_CAPACITY := FALSE;
OPTIMIZER_STALE := FALSE;
IF NOT LEVEL_OK THEN
    MODE := 3;
    Q_REQ := Q_LEVEL;
ELSIF USE_OPT AND FRESH THEN
    MODE := 1;
    Q_REQ := REC_Q;
    FORECAST_CAPACITY := REC_INFEASIBLE;
ELSE
    IF USE_OPT THEN
        MODE := 2;
    ELSE
        MODE := 0;
    END_IF;
    Q_REQ := Q_LEVEL;
    OPTIMIZER_STALE := USE_OPT;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
