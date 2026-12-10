FUNCTION_BLOCK HighLevelInterlock
(* Very-high pond level: above H_HH the pumps run at full capacity, overriding the optimizer and the operator
   approval (only the dry-run interlock is stronger). Resets below H_HH_RESET (deadband).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    H : LREAL;                  (* m *)
    CAP : LREAL;                (* m3/s, available pump capacity (PumpStation.CAP) *)
    Q_IN : LREAL;               (* m3/s, from ModeSelect.Q_REQ *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    H_HH : LREAL := 7.7;
    H_HH_RESET : LREAL := 7.6;
END_VAR
VAR_OUTPUT
    HH : BOOL;                  (* alarm LEVEL_HH (also the latch state) *)
    Q_OUT : LREAL;
END_VAR

ALGORITHM REQ
IF HH THEN
    HH := H > H_HH_RESET;
ELSE
    HH := H > H_HH;
END_IF;
IF HH THEN
    Q_OUT := CAP;
ELSE
    Q_OUT := Q_IN;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
