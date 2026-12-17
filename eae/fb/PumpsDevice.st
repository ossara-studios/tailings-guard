FUNCTION_BLOCK PumpsDevice
(* The three reclaim pumps on their common discharge valve: run feedback, availability, flow and discharge pressure
   from the commands of PumpStation. A simulated device: on a real site this block is replaced by the I/O to the
   pumps, the flow meter and the pressure transmitter.
   STATUS (run before PumpStation): first scan only, in operation the lead pump is already supplying the plant.
   REQ (run after PumpStation): running pumps trip first and stay off; no flow at the suction floor or against a
   closed discharge valve.
   Events: INIT -> ALGORITHM INIT -> INITO;  STATUS -> ALGORITHM STATUS -> STATUSO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    PHASE : INT;                (* life stage, 0 = operation (first STATUS only) *)
    RUN1 : BOOL;                (* run commands (PumpStation.RUN1..3) *)
    RUN2 : BOOL;
    RUN3 : BOOL;
    SPEED1 : LREAL;             (* speed commands 0-1 (PumpStation.SPEED1..3) *)
    SPEED2 : LREAL;
    SPEED3 : LREAL;
    H : LREAL;                  (* m, true pond level at the suction *)
    TRIP : LREAL;               (* fault: number of pumps that trip this step *)
    VALVE_CLOSED : BOOL;        (* fault: discharge valve shut *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DEMAND_MEAN : LREAL := 0.95;    (* m3/s, flow before the first step *)
    PUMP_CAP : LREAL := 1.0;        (* m3/s per pump at full speed *)
    PUMP_MIN_SPEED : LREAL := 0.3;
    H_MIN : LREAL := 2.0;           (* m, pump suction floor *)
    STATIC_KPA : LREAL := 785.0;
    FRICTION_K : LREAL := 49.0;     (* kPa per (m3/s)^2 *)
    SHUTOFF_KPA : LREAL := 1250.0;  (* kPa against the closed valve *)
END_VAR
VAR_OUTPUT
    RUN_FB1 : BOOL;             (* pump running *)
    RUN_FB2 : BOOL;
    RUN_FB3 : BOOL;
    AVAIL1 : BOOL := TRUE;      (* pump not tripped *)
    AVAIL2 : BOOL := TRUE;
    AVAIL3 : BOOL := TRUE;
    Q : LREAL;                  (* m3/s, station flow *)
    P_DISCH : LREAL;            (* kPa, discharge pressure *)
END_VAR
VAR
    started : BOOL := FALSE;
    pump_on : ARRAY[0..2] OF BOOL;
    tripped : ARRAY[0..2] OF BOOL;
    run_cmd : ARRAY[0..2] OF BOOL;
    speed : ARRAY[0..2] OF LREAL;
END_VAR
VAR_TEMP
    i : INT;
    n : LREAL;
    flow : LREAL;
END_VAR

ALGORITHM INIT
started := FALSE;
FOR i := 0 TO 2 DO
    pump_on[i] := FALSE;
    tripped[i] := FALSE;
END_FOR;
RUN_FB1 := FALSE;
RUN_FB2 := FALSE;
RUN_FB3 := FALSE;
AVAIL1 := TRUE;
AVAIL2 := TRUE;
AVAIL3 := TRUE;
Q := 0.0;
P_DISCH := 0.0;
END_ALGORITHM

ALGORITHM STATUS
IF NOT started THEN
    started := TRUE;
    IF PHASE = 0 THEN
        pump_on[0] := TRUE;
        RUN_FB1 := TRUE;
        Q := DEMAND_MEAN;
        P_DISCH := STATIC_KPA + FRICTION_K * DEMAND_MEAN * DEMAND_MEAN;
    END_IF;
END_IF;
END_ALGORITHM

ALGORITHM REQ
run_cmd[0] := RUN1;
run_cmd[1] := RUN2;
run_cmd[2] := RUN3;
speed[0] := SPEED1;
speed[1] := SPEED2;
speed[2] := SPEED3;
n := TRIP;
FOR i := 0 TO 2 DO
    IF (n > 0.0) AND pump_on[i] THEN
        tripped[i] := TRUE;
        n := n - 1.0;
    END_IF;
END_FOR;
FOR i := 0 TO 2 DO
    IF (n > 0.0) AND NOT pump_on[i] THEN
        tripped[i] := TRUE;
        n := n - 1.0;
    END_IF;
END_FOR;
flow := 0.0;
FOR i := 0 TO 2 DO
    pump_on[i] := run_cmd[i] AND NOT tripped[i];
    IF pump_on[i] THEN
        flow := flow + MIN(MAX(speed[i], PUMP_MIN_SPEED), 1.0) * PUMP_CAP;
    END_IF;
END_FOR;
IF (H <= H_MIN) OR VALVE_CLOSED THEN
    flow := 0.0;
END_IF;
IF NOT (pump_on[0] OR pump_on[1] OR pump_on[2]) THEN
    P_DISCH := 0.0;
ELSIF VALVE_CLOSED THEN
    P_DISCH := SHUTOFF_KPA;
ELSE
    P_DISCH := STATIC_KPA + FRICTION_K * flow * flow;
END_IF;
Q := flow;
RUN_FB1 := pump_on[0];
RUN_FB2 := pump_on[1];
RUN_FB3 := pump_on[2];
AVAIL1 := NOT tripped[0];
AVAIL2 := NOT tripped[1];
AVAIL3 := NOT tripped[2];
END_ALGORITHM

END_FUNCTION_BLOCK
