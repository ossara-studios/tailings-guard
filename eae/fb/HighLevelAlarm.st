FUNCTION_BLOCK HighLevelAlarm
(* Very-high pond level alarm LEVEL_HH: on above H_HH, off below H_HH_RESET (deadband stops chattering on sensor
   noise). It only warns: it does not change the pump setpoint. The planner, the level controller and the guards
   decide the flow; the operator decides what to do about the alarm.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    H : LREAL;                  (* m *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    H_HH : LREAL := 7.7;
    H_HH_RESET : LREAL := 7.6;
END_VAR
VAR_OUTPUT
    HH : BOOL;                  (* alarm LEVEL_HH (also the latch state) *)
END_VAR

ALGORITHM REQ
IF HH THEN
    HH := H > H_HH_RESET;
ELSE
    HH := H > H_HH;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
