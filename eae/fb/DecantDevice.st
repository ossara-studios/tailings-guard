FUNCTION_BLOCK DecantDevice
(* The decant tower and its valve: gravity flow from the pond to the contingency pond. A simulated device: on a real
   site this block is replaced by the I/O to the valve.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    POS : LREAL;                (* valve command 0-1 (DecantControl.POS) *)
    H : LREAL;                  (* m, true pond level *)
    BLOCKED : LREAL;            (* fault: fraction of the inlet blocked, 0-1 *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DEC_K : LREAL := 0.707;     (* m3/s per sqrt(m) of head, valve fully open *)
    DEC_INLET : LREAL := 4.0;   (* m, inlet level *)
END_VAR
VAR_OUTPUT
    POS_FB : LREAL;             (* valve position 0-1 *)
    Q : LREAL;                  (* m3/s *)
END_VAR

ALGORITHM REQ
POS_FB := MIN(MAX(POS, 0.0), 1.0);
Q := POS_FB * DEC_K * SQRT(MAX(H - DEC_INLET, 0.0)) * (1.0 - BLOCKED);
END_ALGORITHM

END_FUNCTION_BLOCK
