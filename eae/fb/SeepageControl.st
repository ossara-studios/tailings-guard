FUNCTION_BLOCK SeepageControl
(* Toe sump pumps: lead pump starts at SUMP_ON, both at SUMP_HH, stop at SUMP_OFF; the lead alternates. A pump
   commanded on that does not run for 2 scans, or reports unavailable, is a fault: the other takes over at once.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    SUMP : LREAL;               (* fraction full, sump level *)
    RFB1 : BOOL;                (* run feedback *)
    RFB2 : BOOL;
    AV1 : BOOL := TRUE;         (* available (no trip) *)
    AV2 : BOOL := TRUE;
    RESET : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    SUMP_ON : LREAL := 0.6;
    SUMP_HH : LREAL := 0.8;
    SUMP_OFF : LREAL := 0.2;
    SUMP_HYST : LREAL := 0.1;
END_VAR
VAR_OUTPUT
    P1 : BOOL;                  (* sump pump run commands *)
    P2 : BOOL;
    PUMP_FAULT : BOOL;          (* alarm SUMP_PUMP_FAULT *)
    SUMP_HIGH : BOOL;           (* alarm SUMP_HIGH *)
    OVERFLOW : BOOL;            (* alarm SUMP_OVERFLOW *)
END_VAR
VAR
    lead : INT := 0;
    n_on : INT := 0;
    fault : ARRAY[0..1] OF BOOL;
    miss : ARRAY[0..1] OF INT;
    cmd : ARRAY[0..1] OF BOOL;
END_VAR
VAR_TEMP
    i : INT;
    j : INT;
    k : INT;
    fbk : ARRAY[0..1] OF BOOL;
    av : ARRAY[0..1] OF BOOL;
END_VAR

ALGORITHM REQ
fbk[0] := RFB1;
fbk[1] := RFB2;
av[0] := AV1;
av[1] := AV2;
IF RESET THEN
    fault[0] := FALSE;
    fault[1] := FALSE;
    miss[0] := 0;
    miss[1] := 0;
END_IF;
FOR i := 0 TO 1 DO
    IF cmd[i] AND NOT fbk[i] THEN
        miss[i] := miss[i] + 1;
    ELSE
        miss[i] := 0;
    END_IF;
    IF (miss[i] >= 2) OR NOT av[i] THEN
        fault[i] := TRUE;
    END_IF;
END_FOR;
IF SUMP >= SUMP_HH THEN
    n_on := 2;
ELSIF (SUMP >= SUMP_ON) AND (n_on = 0) THEN
    n_on := 1;
ELSIF (SUMP <= SUMP_OFF) AND (n_on > 0) THEN
    n_on := 0;
    lead := 1 - lead;
END_IF;
cmd[0] := FALSE;
cmd[1] := FALSE;
k := 0;
FOR j := 0 TO 1 DO
    IF j = 0 THEN
        i := lead;
    ELSE
        i := 1 - lead;
    END_IF;
    IF (k < n_on) AND NOT fault[i] THEN
        cmd[i] := TRUE;
        k := k + 1;
    END_IF;
END_FOR;
P1 := cmd[0];
P2 := cmd[1];
PUMP_FAULT := fault[0] OR fault[1];
SUMP_HIGH := (SUMP >= SUMP_HH) OR (SUMP_HIGH AND (SUMP >= SUMP_HH - SUMP_HYST));
OVERFLOW := SUMP >= 0.999;
END_ALGORITHM

END_FUNCTION_BLOCK
