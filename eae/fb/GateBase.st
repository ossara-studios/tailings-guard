FUNCTION_BLOCK GateBase
(* The flow the operator expects without being asked, around which ApprovalGate's normal band sits: plant demand
   in operation, the planned level-control outflow (LevelControl.Q) when no plant is running.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    DEMAND : LREAL;             (* m3/s, plant demand (data list) *)
    LQ : LREAL;                 (* m3/s, LevelControl.Q *)
    PLANT_ON : BOOL := TRUE;    (* LifecycleManager.PLANT_ON *)
END_VAR
VAR_OUTPUT
    Q : LREAL;                  (* -> ApprovalGate.DEMAND *)
END_VAR

ALGORITHM REQ
Q := DEMAND;
IF NOT PLANT_ON THEN
    Q := MAX(LQ, 0.0);
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
