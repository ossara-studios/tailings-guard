FUNCTION_BLOCK DesignBasisGuard
(* Alarm while the pond is above its maximum operating level MOL, i.e. while the design storm allowance is not
   all there (resets 0.05 m below MOL). Recovery is done by level control and the optimizer.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    H : LREAL;                  (* m, validated level *)
    MOL : LREAL;                (* m, LifecycleManager.MOL *)
    LEVEL_OK : BOOL;
END_VAR
VAR_OUTPUT
    ABOVE_MOL : BOOL;           (* alarm ABOVE_MOL *)
    MARGIN : LREAL;             (* m, MOL - level (HMI) *)
END_VAR

ALGORITHM REQ
IF ABOVE_MOL THEN
    ABOVE_MOL := H > MOL - 0.05;
ELSE
    ABOVE_MOL := H > MOL;
END_IF;
MARGIN := MOL - H;
END_ALGORITHM

END_FUNCTION_BLOCK
