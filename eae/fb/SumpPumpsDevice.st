FUNCTION_BLOCK SumpPumpsDevice
(* The two toe-sump pumps that return seepage to the pond. Q is what the running pumps can move; the pond model
   limits it to the water in the sump. A simulated device: on a real site this block is replaced by the I/O to the
   pumps.
   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    P1 : BOOL;                  (* run commands (SeepageControl.P1, P2) *)
    P2 : BOOL;
    FAIL1 : BOOL;               (* fault: pump failed *)
    FAIL2 : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    SUMP_PUMP_CAP : LREAL := 0.05;  (* m3/s each *)
END_VAR
VAR_OUTPUT
    RUN_FB1 : BOOL;             (* pump running *)
    RUN_FB2 : BOOL;
    AVAIL1 : BOOL := TRUE;      (* pump not failed *)
    AVAIL2 : BOOL := TRUE;
    Q : LREAL;                  (* m3/s *)
END_VAR

ALGORITHM INIT
RUN_FB1 := FALSE;
RUN_FB2 := FALSE;
AVAIL1 := TRUE;
AVAIL2 := TRUE;
Q := 0.0;
END_ALGORITHM

ALGORITHM REQ
AVAIL1 := NOT FAIL1;
AVAIL2 := NOT FAIL2;
RUN_FB1 := P1 AND AVAIL1;
RUN_FB2 := P2 AND AVAIL2;
Q := 0.0;
IF RUN_FB1 THEN
    Q := Q + SUMP_PUMP_CAP;
END_IF;
IF RUN_FB2 THEN
    Q := Q + SUMP_PUMP_CAP;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
