FUNCTION_BLOCK AlarmPack
(* Packs the TSF_WaterControl alarm flags into one DWORD for the HMI, the audit log and Model.In.AlarmWord,
   and works out the displayed mode (4 = HH while the interlock is on, unless in SAFE mode).
   Bit order (bit 0 first): LEVEL_DISAGREE, L1_FAULT, L2_FAULT, LEVEL_LOST, PP_LOST, FORECAST_CAPACITY,
   OPTIMIZER_STALE, LEVEL_HH, APPROVAL_PENDING, APPROVAL_REJECTED, CP_HIGH, DRAWDOWN_LIMIT, PP_AMBER, PP_RED, DRY_RUN, REC_INVALID, REC_LOW.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    A0 : BOOL;
    A1 : BOOL;
    A2 : BOOL;
    A3 : BOOL;
    A4 : BOOL;
    A5 : BOOL;
    A6 : BOOL;
    A7 : BOOL;
    A8 : BOOL;
    A9 : BOOL;
    A10 : BOOL;
    A11 : BOOL;
    A12 : BOOL;
    A13 : BOOL;
    A14 : BOOL;
    A15 : BOOL;
    A16 : BOOL;
    MODE : INT;                 (* ModeSelect.MODE *)
    HH : BOOL;                  (* HighLevelInterlock.HH *)
END_VAR
VAR_OUTPUT
    ALARM_WORD : DWORD;
    DISPLAY_MODE : INT;         (* 0 LEVEL_CONTROL, 1 PREDICTIVE, 2 FALLBACK, 3 SAFE, 4 HH -> HMI, Model.In.Mode *)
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
ALARM_WORD := UDINT_TO_DWORD(w);
IF HH AND (MODE <> 3) THEN
    DISPLAY_MODE := 4;
ELSE
    DISPLAY_MODE := MODE;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
