FUNCTION_BLOCK ScanFlags
(* Comparisons other blocks need as BOOL. STATUS runs after LifecycleManager, REQ after InspectionScheduler.
   Events: STATUS -> ALGORITHM STATUS -> STATUSO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    PHASE : INT;                (* LifecycleManager.PHASE *)
    BAND : INT;                 (* InspectionScheduler.BAND *)
END_VAR
VAR_OUTPUT
    POST_CLOSURE : BOOL;        (* SpillwayMonitor.ENABLE *)
    BAND_ORANGE : BOOL;         (* AlarmPack2.A18 *)
    BAND_RED : BOOL;            (* AlarmPack2.A19 *)
END_VAR

ALGORITHM STATUS
POST_CLOSURE := PHASE = 3;
END_ALGORITHM

ALGORITHM REQ
BAND_ORANGE := BAND = 2;
BAND_RED := BAND = 3;
END_ALGORITHM

END_FUNCTION_BLOCK
