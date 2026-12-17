FUNCTION_BLOCK ValveDevice
(* A control valve with a linear flow: one instance for the make-up water, one for the treatment feed. Q is what the
   valve passes; the pond model limits it to the water available. A simulated device: on a real site this block is
   replaced by the I/O to the valve.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    POS : LREAL;                (* valve command 0-1 *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    Q_MAX : LREAL := 1.0;       (* m3/s fully open: MAKEUP_MAX or TREAT_CAP, set per instance *)
END_VAR
VAR_OUTPUT
    POS_FB : LREAL;             (* valve position 0-1 *)
    Q : LREAL;                  (* m3/s *)
END_VAR

ALGORITHM REQ
POS_FB := MIN(MAX(POS, 0.0), 1.0);
Q := POS_FB * Q_MAX;
END_ALGORITHM

END_FUNCTION_BLOCK
