FUNCTION_BLOCK OutflowAllocator
(* Splits the pond outflow requested by TSF_WaterControl between the reclaim pumps and the gravity decant.
   STATUS (before TSF_WaterControl): outlet capacity CAP = pumps (if this stage uses them) + decant (head over the
   inlet x what DecantControl says the decant really delivers). REQ: while the plant runs the pumps feed it first;
   otherwise the decant goes first (no power) and the pumps take the rest.
   Events: STATUS -> ALGORITHM STATUS -> STATUSO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    PUMP_CAP : LREAL;           (* m3/s, PumpStation.CAP *)
    H : LREAL;                  (* m, validated level *)
    PUMPS_ON : BOOL;            (* LifecycleManager *)
    DECANT_ON : BOOL;
    PLANT_ON : BOOL;
    DEC_FACTOR : LREAL := 1.0;  (* DecantControl.DEC_FACTOR *)
    Q_REQ : LREAL;              (* m3/s, TSF_WaterControl.Q_SP *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DEC_K : LREAL := 0.707;
    DEC_INLET : LREAL := 4.0;
END_VAR
VAR_OUTPUT
    CAP : LREAL;                (* m3/s -> TSF_WaterControl.CAP *)
    DEC_CAP : LREAL;
    Q_PUMP_SP : LREAL;          (* -> PumpStation.Q_SP *)
    Q_DEC_SP : LREAL;           (* -> DecantControl.Q_SP *)
END_VAR
VAR_TEMP
    pc : LREAL;
    q : LREAL;
END_VAR

ALGORITHM STATUS
IF DECANT_ON THEN
    DEC_CAP := DEC_K * SQRT(MAX(H - DEC_INLET, 0.0)) * DEC_FACTOR;
ELSE
    DEC_CAP := 0.0;
END_IF;
IF PUMPS_ON THEN
    pc := PUMP_CAP;
ELSE
    pc := 0.0;
END_IF;
CAP := pc + DEC_CAP;
END_ALGORITHM

ALGORITHM REQ
IF PUMPS_ON THEN
    pc := PUMP_CAP;
ELSE
    pc := 0.0;
END_IF;
q := MAX(Q_REQ, 0.0);
IF PLANT_ON THEN
    Q_PUMP_SP := MIN(q, pc);
    Q_DEC_SP := MIN(q - Q_PUMP_SP, DEC_CAP);
ELSE
    Q_DEC_SP := MIN(q, DEC_CAP);
    Q_PUMP_SP := MIN(q - Q_DEC_SP, pc);
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
