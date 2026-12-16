FUNCTION_BLOCK DepositionControl
(* Discharge spigots 1-2 (dam wall) and 3-4 (back of the facility). Holds the beach at BEACH_TARGET: both wall
   spigots when the beach is short, both back spigots when it is long, otherwise a wall + back pair alternating
   every SPIG_ROT_H. A spigot commanded open with no flow for 3 scans is blocked (alarm) and replaced by the
   other one on its side. BEACH_EST: the daily survey corrected for level changes since.
   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;
    ENABLE : BOOL;              (* LifecycleManager.DEPOSITION_ON *)
    BEACH_SURVEY : LREAL;       (* m, last daily survey *)
    H : LREAL;                  (* m *)
    RESET : BOOL;
    SFB1 : BOOL;                (* spigot flow switches *)
    SFB2 : BOOL;
    SFB3 : BOOL;
    SFB4 : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    H_OP : LREAL := 6.0;
    BEACH0 : LREAL := 220.0;
    BEACH_K : LREAL := 20.0;
    BEACH_TARGET : LREAL := 100.0;
    BEACH_BAND : LREAL := 5.0;
    BEACH_HYST : LREAL := 2.0;
    SPIG_ROT_H : LREAL := 12.0;
END_VAR
VAR_OUTPUT
    S1 : BOOL;                  (* spigot valves *)
    S2 : BOOL;
    S3 : BOOL;
    S4 : BOOL;
    SPIGOT_BLOCKED : BOOL;      (* alarm SPIGOT_BLOCKED *)
    BEACH_LOW : BOOL;           (* alarm BEACH_LOW *)
    BEACH_EST : LREAL;          (* m -> InspectionScheduler.BEACH, SurveillanceStatus.BEACH *)
END_VAR
VAR
    blocked : ARRAY[0..3] OF BOOL;
    miss : ARRAY[0..3] OF INT;
    cmd : ARRAY[0..3] OF BOOL;
    alt : INT := 0;
    next_rot : LREAL := 0.0;
    survey_last : LREAL := -1.0;
    dep_est : LREAL := 0.0;
END_VAR
VAR_TEMP
    i : INT;
    side : INT;
    a : INT;
    b : INT;
    n_open : INT;
    fbk : ARRAY[0..3] OF BOOL;
    want : ARRAY[0..3] OF BOOL;
END_VAR

ALGORITHM INIT
cmd[0] := TRUE;
cmd[2] := TRUE;
S1 := TRUE;
S3 := TRUE;
BEACH_EST := BEACH0 - BEACH_K * H_OP;
END_ALGORITHM

ALGORITHM REQ
IF BEACH_SURVEY <> survey_last THEN
    survey_last := BEACH_SURVEY;
    dep_est := BEACH_SURVEY - (BEACH0 - BEACH_K * H);
END_IF;
BEACH_EST := BEACH0 - BEACH_K * H + dep_est;
BEACH_LOW := (BEACH_EST < BEACH_TARGET - BEACH_BAND) OR (BEACH_LOW AND (BEACH_EST < BEACH_TARGET - BEACH_BAND + BEACH_HYST));
fbk[0] := SFB1;
fbk[1] := SFB2;
fbk[2] := SFB3;
fbk[3] := SFB4;
IF RESET THEN
    FOR i := 0 TO 3 DO
        blocked[i] := FALSE;
        miss[i] := 0;
    END_FOR;
END_IF;
IF NOT ENABLE THEN
    FOR i := 0 TO 3 DO
        cmd[i] := FALSE;
        miss[i] := 0;
    END_FOR;
ELSE
    FOR i := 0 TO 3 DO
        IF cmd[i] AND NOT fbk[i] THEN
            miss[i] := miss[i] + 1;
        ELSE
            miss[i] := 0;
        END_IF;
        IF miss[i] >= 3 THEN
            blocked[i] := TRUE;
        END_IF;
    END_FOR;
    IF T >= next_rot THEN
        alt := 1 - alt;
        next_rot := T + SPIG_ROT_H * 3600.0;
    END_IF;
    FOR i := 0 TO 3 DO
        want[i] := FALSE;
    END_FOR;
    IF BEACH_EST < BEACH_TARGET - BEACH_BAND THEN
        want[0] := TRUE;
        want[1] := TRUE;
    ELSIF BEACH_EST > BEACH_TARGET + BEACH_BAND THEN
        want[2] := TRUE;
        want[3] := TRUE;
    ELSE
        want[alt] := TRUE;
        want[2 + alt] := TRUE;
    END_IF;
    FOR side := 0 TO 1 DO
        a := 2 * side;
        b := 2 * side + 1;
        IF want[a] AND blocked[a] AND NOT blocked[b] THEN
            want[a] := FALSE;
            want[b] := TRUE;
        ELSIF want[b] AND blocked[b] AND NOT blocked[a] THEN
            want[b] := FALSE;
            want[a] := TRUE;
        END_IF;
    END_FOR;
    n_open := 0;
    FOR i := 0 TO 3 DO
        IF want[i] AND NOT blocked[i] THEN
            cmd[i] := TRUE;
            n_open := n_open + 1;
        ELSE
            cmd[i] := FALSE;
        END_IF;
    END_FOR;
    IF n_open = 0 THEN
        FOR i := 0 TO 3 DO
            IF (n_open = 0) AND NOT blocked[i] THEN
                cmd[i] := TRUE;
                n_open := n_open + 1;
            END_IF;
        END_FOR;
    END_IF;
END_IF;
SPIGOT_BLOCKED := blocked[0] OR blocked[1] OR blocked[2] OR blocked[3];
S1 := cmd[0];
S2 := cmd[1];
S3 := cmd[2];
S4 := cmd[3];
END_ALGORITHM

END_FUNCTION_BLOCK
