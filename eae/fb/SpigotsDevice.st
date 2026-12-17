FUNCTION_BLOCK SpigotsDevice
(* The four tailings discharge spigots: 1-2 at the dam wall, 3-4 at the back. A simulated device: on a real site
   this block is replaced by the I/O to the spigot valves and their flow switches.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    S1 : BOOL;                  (* open commands (DepositionControl.S1..4) *)
    S2 : BOOL;
    S3 : BOOL;
    S4 : BOOL;
    BLOCKED1 : BOOL;            (* fault: spigot blocked *)
    BLOCKED2 : BOOL;
    BLOCKED3 : BOOL;
    BLOCKED4 : BOOL;
    SLURRY : LREAL;             (* m3/s, tailings water to the pond; 0 = plant not discharging *)
END_VAR
VAR_OUTPUT
    OPEN1 : BOOL;               (* open and not blocked *)
    OPEN2 : BOOL;
    OPEN3 : BOOL;
    OPEN4 : BOOL;
    FB1 : BOOL;                 (* flow switch: tailings discharging *)
    FB2 : BOOL;
    FB3 : BOOL;
    FB4 : BOOL;
END_VAR

ALGORITHM REQ
OPEN1 := S1 AND NOT BLOCKED1;
OPEN2 := S2 AND NOT BLOCKED2;
OPEN3 := S3 AND NOT BLOCKED3;
OPEN4 := S4 AND NOT BLOCKED4;
FB1 := OPEN1 AND (SLURRY > 0.0);
FB2 := OPEN2 AND (SLURRY > 0.0);
FB3 := OPEN3 AND (SLURRY > 0.0);
FB4 := OPEN4 AND (SLURRY > 0.0);
END_ALGORITHM

END_FUNCTION_BLOCK
