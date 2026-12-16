FUNCTION_BLOCK ModeSelect
(* Chooses the reclaim flow request:
     SAFE (3)          no valid level: level control on the soft-sensor level
     PREDICTIVE (1)    fresh, valid optimizer recommendation, never below a floor
     FALLBACK (2)      optimizer stale, invalid (Watchdog) or below the floor for REC_LOW_S: level control
     LEVEL_CONTROL (0) reactive strategy (USE_OPT = FALSE)
   Floor: the smaller of level control's flow and plant demand, less REC_FLOOR_TOL, and never above the pumps'
   capacity CAP. The working optimizer never goes below it. A recommendation under the floor is raised to it and
   REC_LOW (alarm) is set. Under the floor for REC_LOW_S, the optimizer is treated as broken: FALLBACK until a
   recommendation clears the floor. So a broken optimizer that outputs 0 cannot fill the storm room.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    LEVEL_OK : BOOL;
    FRESH : BOOL;               (* from Watchdog *)
    REC_Q : LREAL;              (* m3/s, Model.Rec.Q *)
    REC_INFEASIBLE : BOOL;      (* Model.Rec.Infeasible *)
    Q_LEVEL : LREAL;            (* m3/s, from LevelControl.Q *)
    DEMAND : LREAL;             (* m3/s, plant water demand *)
    CAP : LREAL;                (* m3/s, available pumping capacity (PumpStation.CAP) *)
    T : LREAL;                  (* s, simulated time *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    USE_OPT : BOOL := TRUE;     (* FALSE = reactive strategy *)
    REC_FLOOR_TOL : LREAL := 0.05;
    REC_LOW_S : LREAL := 3600.0;
END_VAR
VAR_OUTPUT
    MODE : INT;                 (* 0 LEVEL_CONTROL, 1 PREDICTIVE, 2 FALLBACK, 3 SAFE *)
    Q_REQ : LREAL;              (* m3/s *)
    FORECAST_CAPACITY : BOOL;   (* alarm: forecast storm larger than pumping can absorb *)
    OPTIMIZER_STALE : BOOL;     (* alarm *)
    REC_LOW : BOOL;             (* alarm: recommendation below the floor *)
END_VAR
VAR
    low_last : BOOL;
    low_t : LREAL;
END_VAR
VAR_TEMP
    floor : LREAL;
    low : BOOL;
END_VAR

ALGORITHM REQ
FORECAST_CAPACITY := FALSE;
OPTIMIZER_STALE := FALSE;
REC_LOW := FALSE;
IF NOT LEVEL_OK THEN
    MODE := 3;
    Q_REQ := Q_LEVEL;
    low_last := FALSE;
ELSIF USE_OPT AND FRESH THEN
    floor := MIN(MIN(Q_LEVEL, DEMAND) - REC_FLOOR_TOL, CAP);
    low := REC_Q < floor;
    IF low AND NOT low_last THEN
        low_t := T;
    END_IF;
    low_last := low;
    REC_LOW := low;
    IF low AND (T - low_t >= REC_LOW_S) THEN
        MODE := 2;
        Q_REQ := Q_LEVEL;
    ELSE
        MODE := 1;
        IF low THEN
            Q_REQ := MAX(REC_Q, floor);
        ELSE
            Q_REQ := REC_Q;
        END_IF;
        FORECAST_CAPACITY := REC_INFEASIBLE;
    END_IF;
ELSE
    IF USE_OPT THEN
        MODE := 2;
    ELSE
        MODE := 0;
    END_IF;
    Q_REQ := Q_LEVEL;
    OPTIMIZER_STALE := USE_OPT;
    low_last := FALSE;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
