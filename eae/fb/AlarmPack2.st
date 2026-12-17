FUNCTION_BLOCK AlarmPack2
(* Packs the life-stage, equipment and surveillance alarms into the second alarm DWORD for the HMI, the
   event log and Model.In.AlarmWord2. Bit order (bit 0 first): PHASE_PENDING, ABOVE_MOL, SPIGOT_BLOCKED, BEACH_LOW, DECANT_BLOCKED, SUMP_PUMP_FAULT, SUMP_HIGH, SUMP_OVERFLOW,
   SEEPAGE_ANOMALY, TURBIDITY_HIGH, PIPING_WARNING, TREND_WARNING, PERMIT_REACHED, SPILLWAY_BLOCKED, OVERPRESSURE_TRIP,
   PUMP_FAULT, INSPECTION_OVERDUE, EARTHQUAKE, INSPECT_ORANGE, INSPECT_RED.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    A0 : BOOL;           (* PHASE_PENDING *)
    A1 : BOOL;           (* ABOVE_MOL *)
    A2 : BOOL;           (* SPIGOT_BLOCKED *)
    A3 : BOOL;           (* BEACH_LOW *)
    A4 : BOOL;           (* DECANT_BLOCKED *)
    A5 : BOOL;           (* SUMP_PUMP_FAULT *)
    A6 : BOOL;           (* SUMP_HIGH *)
    A7 : BOOL;           (* SUMP_OVERFLOW *)
    A8 : BOOL;           (* SEEPAGE_ANOMALY *)
    A9 : BOOL;           (* TURBIDITY_HIGH *)
    A10 : BOOL;          (* PIPING_WARNING *)
    A11 : BOOL;          (* TREND_WARNING *)
    A12 : BOOL;          (* PERMIT_REACHED *)
    A13 : BOOL;          (* SPILLWAY_BLOCKED *)
    A14 : BOOL;          (* OVERPRESSURE_TRIP *)
    A15 : BOOL;          (* PUMP_FAULT *)
    A16 : BOOL;          (* INSPECTION_OVERDUE *)
    A17 : BOOL;          (* EARTHQUAKE *)
    A18 : BOOL;          (* INSPECT_ORANGE *)
    A19 : BOOL;          (* INSPECT_RED *)
END_VAR
VAR_OUTPUT
    ALARM_WORD : DWORD;
END_VAR
VAR_TEMP
    w : UDINT;
END_VAR

ALGORITHM REQ
w := 0;
IF A0 THEN
    w := w + 1;
END_IF;
IF A1 THEN
    w := w + 2;
END_IF;
IF A2 THEN
    w := w + 4;
END_IF;
IF A3 THEN
    w := w + 8;
END_IF;
IF A4 THEN
    w := w + 16;
END_IF;
IF A5 THEN
    w := w + 32;
END_IF;
IF A6 THEN
    w := w + 64;
END_IF;
IF A7 THEN
    w := w + 128;
END_IF;
IF A8 THEN
    w := w + 256;
END_IF;
IF A9 THEN
    w := w + 512;
END_IF;
IF A10 THEN
    w := w + 1024;
END_IF;
IF A11 THEN
    w := w + 2048;
END_IF;
IF A12 THEN
    w := w + 4096;
END_IF;
IF A13 THEN
    w := w + 8192;
END_IF;
IF A14 THEN
    w := w + 16384;
END_IF;
IF A15 THEN
    w := w + 32768;
END_IF;
IF A16 THEN
    w := w + 65536;
END_IF;
IF A17 THEN
    w := w + 131072;
END_IF;
IF A18 THEN
    w := w + 262144;
END_IF;
IF A19 THEN
    w := w + 524288;
END_IF;
ALARM_WORD := UDINT_TO_DWORD(w);
END_ALGORITHM

END_FUNCTION_BLOCK
