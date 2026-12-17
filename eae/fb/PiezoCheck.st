FUNCTION_BLOCK PiezoCheck
(* SensorValidation for the two dam-wall piezometers, the pore-pressure ratio RU = pressure / PP_REF, and the
   amber/red trigger levels with a deadband. No valid piezometer: assume at least amber (conservative).
   RED raises at once, and clears only after RU_RED_OFF_DELAY_S of valid readings below its deadband
   (alarm-management off-delay, no flapping on sensor noise).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s *)
    PP1 : LREAL;                (* kPa *)
    Q1_OK : BOOL;               (* OPC UA status Good *)
    PP2 : LREAL;                (* kPa *)
    Q2_OK : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    PP_REF : LREAL := 43.164;   (* kPa, reference pressure (ratio 1.0) *)
    RU_AMBER : LREAL := 0.85;
    RU_RED : LREAL := 0.95;
    RU_HYST : LREAL := 0.02;
    RU_RED_OFF_DELAY_S : LREAL := 3600.0;  (* s *)
END_VAR
VAR_OUTPUT
    RU : LREAL;                 (* pore-pressure ratio *)
    PP_LOST : BOOL;             (* alarm PP_LOST *)
    AMBER : BOOL;               (* alarm PP_AMBER (also the trigger state) *)
    RED : BOOL;                 (* alarm PP_RED (also the trigger state) *)
END_VAR
VAR
    ru_last : LREAL := 0.0;
    below : BOOL := FALSE;      (* timing a possible all-clear *)
    below_t : LREAL := 0.0;
END_VAR
VAR_TEMP
    hi : LREAL;
    s : LREAL;
    n : INT;
END_VAR

ALGORITHM REQ
hi := 3.0 * PP_REF;
s := 0.0;
n := 0;
IF Q1_OK AND (0.0 <= PP1) AND (PP1 <= hi) THEN
    s := s + PP1;
    n := n + 1;
END_IF;
IF Q2_OK AND (0.0 <= PP2) AND (PP2 <= hi) THEN
    s := s + PP2;
    n := n + 1;
END_IF;
IF n > 0 THEN
    RU := s / INT_TO_LREAL(n) / PP_REF;
    PP_LOST := FALSE;
ELSE
    RU := MAX(ru_last, RU_AMBER + RU_HYST);
    PP_LOST := TRUE;
END_IF;
ru_last := RU;
IF AMBER THEN
    AMBER := RU > RU_AMBER - RU_HYST;
ELSE
    AMBER := RU > RU_AMBER;
END_IF;
IF RU > RU_RED THEN
    RED := TRUE;
END_IF;
IF RED AND (NOT PP_LOST) AND (RU <= RU_RED - RU_HYST) THEN
    IF NOT below THEN
        below := TRUE;
        below_t := T;
    END_IF;
    IF T - below_t >= RU_RED_OFF_DELAY_S THEN
        RED := FALSE;
        below := FALSE;
    END_IF;
ELSE
    below := FALSE;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
