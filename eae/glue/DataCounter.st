FUNCTION_BLOCK DataCounter
(* Row counter of the generated DataReplay_x composites. DONE goes TRUE with the last row, which is still valid.
   Events: INIT (also restarts the list) -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    N_ROWS : DINT;
END_VAR
VAR_OUTPUT
    K : DINT := -1;
    DONE : BOOL;
END_VAR

ALGORITHM INIT
K := -1;
DONE := FALSE;
END_ALGORITHM

ALGORITHM REQ
IF K < N_ROWS - 1 THEN
    K := K + 1;
END_IF;
DONE := K >= N_ROWS - 1;
END_ALGORITHM

END_FUNCTION_BLOCK
