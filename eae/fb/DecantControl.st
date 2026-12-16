FUNCTION_BLOCK DecantControl
(* Decant valve position from the requested flow and the head over the inlet (feed-forward), and blockage
   detection: valve open but the measured flow under 60 % of what the head should give for 6 scans = BLOCKED.
   DEC_FACTOR (measured / expected, smoothed) tells OutflowAllocator what the decant can really deliver.
   RESET after the crew has cleared it.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_SP : LREAL;               (* m3/s, OutflowAllocator.Q_DEC_SP *)
    DEC_FLOW : LREAL;           (* m3/s, decant flow meter *)
    H : LREAL;                  (* m *)
    RESET : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    DEC_K : LREAL := 0.707;
    DEC_INLET : LREAL := 4.0;
END_VAR
VAR_OUTPUT
    POS : LREAL;                (* 0-1 -> decant valve *)
    BLOCKED : BOOL;             (* alarm DECANT_BLOCKED *)
    DEC_FACTOR : LREAL := 1.0;
END_VAR
VAR
    pos_last : LREAL := 0.0;
    low_count : INT := 0;
END_VAR
VAR_TEMP
    full : LREAL;
    expected : LREAL;
    ratio : LREAL;
END_VAR

ALGORITHM REQ
full := DEC_K * SQRT(MAX(H - DEC_INLET, 0.0));
expected := pos_last * full;
IF expected > 0.05 THEN
    ratio := DEC_FLOW / expected;
    DEC_FACTOR := DEC_FACTOR + (MIN(ratio, 1.0) - DEC_FACTOR) * 0.2;
    IF ratio < 0.6 THEN
        low_count := low_count + 1;
    ELSE
        low_count := 0;
    END_IF;
    IF low_count >= 6 THEN
        BLOCKED := TRUE;
    END_IF;
END_IF;
IF RESET THEN
    BLOCKED := FALSE;
    low_count := 0;
    DEC_FACTOR := 1.0;
END_IF;
IF (full > 0.001) AND (DEC_FACTOR > 0.05) THEN
    POS := MIN(MAX(Q_SP / (full * DEC_FACTOR), 0.0), 1.0);
ELSE
    POS := 0.0;
END_IF;
pos_last := POS;
END_ALGORITHM

END_FUNCTION_BLOCK
