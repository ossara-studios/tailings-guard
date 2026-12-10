FUNCTION_BLOCK LevelSelect
(* Combines the two validated level transmitters: their average, or the higher one if they disagree.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    L1 : LREAL;
    L2 : LREAL;
    OK1 : BOOL;                 (* from LevelSensorCheck L1.OK *)
    OK2 : BOOL;                 (* from LevelSensorCheck L2.OK *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    LVL_DISAGREE_M : LREAL := 0.25;  (* m *)
END_VAR
VAR_OUTPUT
    H_MEAS : LREAL;             (* measured level, m (valid when LEVEL_OK) *)
    LEVEL_OK : BOOL;            (* at least one transmitter usable *)
    DISAGREE : BOOL;            (* alarm LEVEL_DISAGREE *)
    L1_FAULT : BOOL;            (* L1 unusable while L2 is fine *)
    L2_FAULT : BOOL;            (* L2 unusable while L1 is fine *)
END_VAR

ALGORITHM REQ
DISAGREE := FALSE;
L1_FAULT := FALSE;
L2_FAULT := FALSE;
LEVEL_OK := OK1 OR OK2;
IF OK1 AND OK2 THEN
    IF ABS(L1 - L2) > LVL_DISAGREE_M THEN
        H_MEAS := MAX(L1, L2);
        DISAGREE := TRUE;
    ELSE
        H_MEAS := 0.5 * (L1 + L2);
    END_IF;
ELSIF OK1 THEN
    H_MEAS := L1;
    L2_FAULT := TRUE;
ELSIF OK2 THEN
    H_MEAS := L2;
    L1_FAULT := TRUE;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
