FUNCTION_BLOCK SpillwayMonitor
(* Post-closure: the pond is over the spillway crest but the spillway carries less than half of what the head
   should give, for 6 scans = BLOCKED (debris). RESET after the crew has cleared it.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    H : LREAL;                  (* m *)
    SPILL_FLOW : LREAL;         (* m3/s, spillway flow (level-over-weir gauge) *)
    ENABLE : BOOL;              (* LifecycleManager.PHASE = 3 *)
    RESET : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    SPILL_CREST : LREAL := 5.5;
    SPILL_K : LREAL := 17.0;
END_VAR
VAR_OUTPUT
    BLOCKED : BOOL;             (* alarm SPILLWAY_BLOCKED *)
END_VAR
VAR
    count : INT := 0;
END_VAR
VAR_TEMP
    head : LREAL;
    expected : LREAL;
END_VAR

ALGORITHM REQ
head := H - SPILL_CREST;
IF ENABLE AND (head > 0.1) THEN
    expected := SPILL_K * head * SQRT(head);
    IF SPILL_FLOW < 0.5 * expected THEN
        count := count + 1;
    ELSE
        count := 0;
    END_IF;
ELSE
    count := 0;
END_IF;
IF count >= 6 THEN
    BLOCKED := TRUE;
END_IF;
IF RESET THEN
    BLOCKED := FALSE;
    count := 0;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
