FUNCTION_BLOCK PumpStation
(* Reclaim pump station: 3 pumps, at most N_DUTY running (the third is standby).
   STATUS (run before TSF_WaterControl): overpressure trip latch (reset from the HMI) and available capacity CAP.
   REQ (run after, with the final setpoint Q_SP): number of pumps from Q_SP with hysteresis, start the available
   pump with the fewest run hours, stop the one with the most, automatic standby start when a running pump trips,
   equal speed split (VFD minimum PUMP_MIN_SPEED), run-hour counting from the run feedback.
   Events: INIT -> ALGORITHM INIT -> INITO;  STATUS -> ALGORITHM STATUS -> STATUSO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s *)
    Q_SP : LREAL;               (* m3/s, from PumpInterlocks.Q_OUT *)
    P_DISCH : LREAL;            (* kPa, discharge pressure (Model.Out.P_disch) *)
    RESET : BOOL;               (* HMI button: reset the overpressure trip *)
    AVAIL1 : BOOL;              (* pump not tripped (Model.Out.Avail1..3) *)
    AVAIL2 : BOOL;
    AVAIL3 : BOOL;
    RUN_FB1 : BOOL;             (* pump running feedback (Model.Out.Run1..3) *)
    RUN_FB2 : BOOL;
    RUN_FB3 : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    N_PUMPS : INT := 3;
    N_DUTY : INT := 2;
    PUMP_CAP : LREAL := 1.0;    (* m3/s per pump at full speed *)
    PUMP_MIN_SPEED : LREAL := 0.3;
    Q_START : LREAL := 0.15;
    Q_STOP : LREAL := 0.10;
    LAG_START : LREAL := 0.98;  (* x PUMP_CAP *)
    LAG_STOP : LREAL := 0.85;
    P_TRIP_KPA : LREAL := 1100.0;
END_VAR
VAR_OUTPUT
    CAP : LREAL;                (* m3/s available (0 while tripped) -> TSF_WaterControl *)
    OVERPRESSURE : BOOL;        (* alarm OVERPRESSURE_TRIP *)
    OVP_T : LREAL;              (* s, time of the last trip *)
    PUMP_FAULT : BOOL;          (* alarm PUMP_FAULT: a pump is unavailable *)
    RUN1 : BOOL;                (* run commands (Model.In.Run1..3) *)
    RUN2 : BOOL;
    RUN3 : BOOL;
    SPEED1 : LREAL;             (* speed commands 0-1 (Model.In.Speed1..3) *)
    SPEED2 : LREAL;
    SPEED3 : LREAL;
    N_RUN : INT;
    STARTS : INT;               (* pump starts (counter) *)
    TRIPS : INT;                (* overpressure trips (counter) *)
END_VAR
VAR
    run_cmd : ARRAY[0..2] OF BOOL;
    hours : ARRAY[0..2] OF LREAL;
    avail : ARRAY[0..2] OF BOOL;
    runfb : ARRAY[0..2] OF BOOL;
    speed : ARRAY[0..2] OF LREAL;
    n_on : INT := 1;
    ovp : BOOL := FALSE;
END_VAR
VAR_TEMP
    i : INT;
    n_avail : INT;
    target : INT;
    n_running : INT;
    best : INT;
    worst : INT;
    q : LREAL;
END_VAR

ALGORITHM INIT
run_cmd[0] := TRUE;
n_on := 1;
END_ALGORITHM

ALGORITHM STATUS
IF (P_DISCH > P_TRIP_KPA) AND NOT ovp THEN
    ovp := TRUE;
    OVP_T := T;
    TRIPS := TRIPS + 1;
ELSIF ovp AND RESET AND (P_DISCH <= P_TRIP_KPA) THEN
    ovp := FALSE;
END_IF;
avail[0] := AVAIL1;
avail[1] := AVAIL2;
avail[2] := AVAIL3;
n_avail := 0;
FOR i := 0 TO 2 DO
    IF avail[i] THEN
        n_avail := n_avail + 1;
    END_IF;
END_FOR;
IF ovp THEN
    CAP := 0.0;
ELSE
    CAP := INT_TO_LREAL(MIN(n_avail, N_DUTY)) * PUMP_CAP;
END_IF;
OVERPRESSURE := ovp;
PUMP_FAULT := n_avail < N_PUMPS;
END_ALGORITHM

ALGORITHM REQ
avail[0] := AVAIL1;
avail[1] := AVAIL2;
avail[2] := AVAIL3;
runfb[0] := RUN_FB1;
runfb[1] := RUN_FB2;
runfb[2] := RUN_FB3;
q := MIN(Q_SP, CAP);
IF n_on = 0 THEN
    IF q >= Q_START THEN
        n_on := 1;
    END_IF;
ELSIF q < Q_STOP THEN
    n_on := 0;
ELSIF n_on = 1 THEN
    IF q > LAG_START * PUMP_CAP THEN
        n_on := 2;
    END_IF;
ELSIF q < LAG_STOP * PUMP_CAP THEN
    n_on := 1;
END_IF;
n_avail := 0;
FOR i := 0 TO 2 DO
    IF NOT avail[i] THEN
        run_cmd[i] := FALSE;
    ELSE
        n_avail := n_avail + 1;
    END_IF;
END_FOR;
IF ovp THEN
    target := 0;
ELSE
    target := MIN(MIN(n_on, n_avail), N_DUTY);
END_IF;
n_running := 0;
FOR i := 0 TO 2 DO
    IF run_cmd[i] THEN
        n_running := n_running + 1;
    END_IF;
END_FOR;
WHILE n_running < target DO
    best := -1;
    FOR i := 0 TO 2 DO
        IF avail[i] AND NOT run_cmd[i] THEN
            IF best < 0 THEN
                best := i;
            ELSIF hours[i] < hours[best] THEN
                best := i;
            END_IF;
        END_IF;
    END_FOR;
    run_cmd[best] := TRUE;
    STARTS := STARTS + 1;
    n_running := n_running + 1;
END_WHILE;
WHILE n_running > target DO
    worst := -1;
    FOR i := 0 TO 2 DO
        IF run_cmd[i] THEN
            IF worst < 0 THEN
                worst := i;
            ELSIF hours[i] >= hours[worst] THEN
                worst := i;
            END_IF;
        END_IF;
    END_FOR;
    run_cmd[worst] := FALSE;
    n_running := n_running - 1;
END_WHILE;
FOR i := 0 TO 2 DO
    IF run_cmd[i] AND (target > 0) THEN
        speed[i] := MIN(MAX(q / INT_TO_LREAL(target) / PUMP_CAP, PUMP_MIN_SPEED), 1.0);
    ELSE
        speed[i] := 0.0;
    END_IF;
    IF runfb[i] THEN
        hours[i] := hours[i] + DT_S / 3600.0;
    END_IF;
END_FOR;
RUN1 := run_cmd[0];
RUN2 := run_cmd[1];
RUN3 := run_cmd[2];
SPEED1 := speed[0];
SPEED2 := speed[1];
SPEED3 := speed[2];
N_RUN := n_running;
END_ALGORITHM

END_FUNCTION_BLOCK
