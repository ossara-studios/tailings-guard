FUNCTION_BLOCK RepairResets
(* Resets of the blocks that latch a fault: the site crew has repaired it (Model.Out.Rep..., one scan) or the
   operator presses the HMI button.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    REP_SPIGOT : BOOL;          (* Model.Out.RepSpigot *)
    REP_SUMP : BOOL;            (* Model.Out.RepSump *)
    REP_DECANT : BOOL;          (* Model.Out.RepDecant *)
    REP_PIPING : BOOL;          (* Model.Out.RepPiping *)
    REP_PRESSURE : BOOL;        (* Model.Out.RepPressure *)
    REP_SPILLWAY : BOOL;        (* Model.Out.RepSpillway *)
    HMI_SPIGOT : BOOL;
    HMI_SUMP : BOOL;
    HMI_DECANT : BOOL;
    HMI_SEEPAGE : BOOL;
    HMI_TREND : BOOL;
    HMI_SPILLWAY : BOOL;
END_VAR
VAR_OUTPUT
    SPIGOT : BOOL;              (* DepositionControl.RESET *)
    SUMP : BOOL;                (* SeepageControl.RESET *)
    DECANT : BOOL;              (* DecantControl.RESET *)
    SEEPAGE : BOOL;             (* SeepageMonitor.RESET *)
    TREND : BOOL;               (* TrendMonitor.RESET *)
    SPILLWAY : BOOL;            (* SpillwayMonitor.RESET *)
END_VAR

ALGORITHM REQ
SPIGOT := REP_SPIGOT OR HMI_SPIGOT;
SUMP := REP_SUMP OR HMI_SUMP;
DECANT := REP_DECANT OR HMI_DECANT;
SEEPAGE := REP_PIPING OR HMI_SEEPAGE;
TREND := REP_PIPING OR REP_PRESSURE OR HMI_TREND;
SPILLWAY := REP_SPILLWAY OR HMI_SPILLWAY;
END_ALGORITHM

END_FUNCTION_BLOCK
