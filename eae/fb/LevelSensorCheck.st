FUNCTION_BLOCK LevelSensorCheck
(* SensorValidation for one pond level transmitter: signal quality, range, spike and frozen-value checks.
   Use one instance per transmitter (L1, L2).
   Events: INIT -> (nothing to do) -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    X : LREAL;                  (* level reading, m (OPC UA Model.Out.L1 / L2, value part of the VTQ) *)
    QUALITY_OK : BOOL;          (* TRUE when the OPC UA status of the reading is Good *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    LVL_LO : LREAL := 0.0;      (* m, lowest valid reading *)
    LVL_HI : LREAL := 11.0;     (* m, highest valid reading *)
    LVL_SPIKE_M : LREAL := 0.3; (* m, largest believable change in one scan *)
    LVL_FROZEN_TOL : LREAL := 0.0001;  (* m, a 24-scan window varying less than this = frozen *)
END_VAR
VAR_OUTPUT
    OK : BOOL;                  (* reading can be used *)
    STATUS : INT;               (* 0 OK, 1 BAD_QUALITY, 2 OUT_OF_RANGE, 3 FROZEN, 4 SPIKE *)
END_VAR
VAR
    buf : ARRAY[0..23] OF LREAL;  (* last 24 readings (2 h) *)
    head : INT := 0;
    count : INT := 0;
    last_good : LREAL := 0.0;
    has_good : BOOL := FALSE;
END_VAR
VAR_TEMP
    i : INT;
    mx : LREAL;
    mn : LREAL;
    frozen : BOOL;
END_VAR

ALGORITHM REQ
IF NOT QUALITY_OK THEN
    STATUS := 1;
    OK := FALSE;
    count := 0;
    head := 0;
ELSIF NOT ((LVL_LO <= X) AND (X <= LVL_HI)) THEN
    STATUS := 2;
    OK := FALSE;
ELSE
    buf[head] := X;
    head := (head + 1) MOD 24;
    IF count < 24 THEN
        count := count + 1;
    END_IF;
    frozen := FALSE;
    IF count = 24 THEN
        mx := buf[0];
        mn := buf[0];
        FOR i := 1 TO 23 DO
            IF buf[i] > mx THEN
                mx := buf[i];
            END_IF;
            IF buf[i] < mn THEN
                mn := buf[i];
            END_IF;
        END_FOR;
        IF mx - mn < LVL_FROZEN_TOL THEN
            frozen := TRUE;
        END_IF;
    END_IF;
    IF frozen THEN
        STATUS := 3;
        OK := FALSE;
    ELSIF has_good AND (ABS(X - last_good) > LVL_SPIKE_M) THEN
        STATUS := 4;
        OK := FALSE;
    ELSE
        last_good := X;
        has_good := TRUE;
        STATUS := 0;
        OK := TRUE;
    END_IF;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
