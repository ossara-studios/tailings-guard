FUNCTION_BLOCK MakeupValveControl
(* PI control of the plant process-water tank level with the make-up water valve (conditional-integration
   anti-windup). The setpoint sits below the level where the contingency pond returns water, so banked water
   is used before bought water.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    TANK : LREAL;               (* tank level, fraction full (Model.Out.TankFrac) *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    TANK_SP : LREAL := 0.5;
    MAKEUP_KP : LREAL := 4.0;
    MAKEUP_TI_S : LREAL := 7200.0;
END_VAR
VAR_OUTPUT
    POS : LREAL;                (* valve position 0-1 (Model.In.Makeup) *)
END_VAR
VAR
    integ : LREAL := 0.0;
END_VAR
VAR_TEMP
    e : LREAL;
    u : LREAL;
END_VAR

ALGORITHM REQ
e := TANK_SP - TANK;
u := MAKEUP_KP * e + integ;
IF ((0.0 < u) AND (u < 1.0)) OR ((u >= 1.0) AND (e < 0.0)) OR ((u <= 0.0) AND (e > 0.0)) THEN
    integ := integ + MAKEUP_KP * e * DT_S / MAKEUP_TI_S;
END_IF;
POS := MIN(MAX(MAKEUP_KP * e + integ, 0.0), 1.0);
END_ALGORITHM

END_FUNCTION_BLOCK
