FUNCTION_BLOCK PiezoCheck
(* SensorValidation for the two dam-wall piezometers, the pore-pressure ratio RU = pressure / PP_REF, and the
   amber/red trigger levels with a deadband. No valid piezometer: assume at least amber (conservative).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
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
END_VAR
VAR_OUTPUT
    RU : LREAL;                 (* pore-pressure ratio *)
    PP_LOST : BOOL;             (* alarm PP_LOST *)
    AMBER : BOOL;               (* alarm PP_AMBER (also the trigger state) *)
    RED : BOOL;                 (* alarm PP_RED (also the trigger state) *)
END_VAR
VAR
    ru_last : LREAL := 0.0;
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
IF RED THEN
    RED := RU > RU_RED - RU_HYST;
ELSE
    RED := RU > RU_RED;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
