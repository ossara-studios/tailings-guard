FUNCTION_BLOCK RampLimiter
(* Setpoint changes limited to RAMP_UP / RAMP_DOWN per scan. The HH interlock may step straight to capacity.
   Q_LAST is the previous final setpoint (feedback connection from PumpInterlocks.Q_OUT).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_IN : LREAL;
    Q_LAST : LREAL;
    HH : BOOL;
    CAP : LREAL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    RAMP_UP : LREAL := 0.05;    (* m3/s per scan *)
    RAMP_DOWN : LREAL := 0.05;
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
END_VAR
VAR_TEMP
    lo : LREAL;
    hi : LREAL;
END_VAR

ALGORITHM REQ
lo := Q_LAST - RAMP_DOWN;
IF HH THEN
    hi := CAP;
ELSE
    hi := Q_LAST + RAMP_UP;
END_IF;
Q_OUT := MIN(MAX(Q_IN, lo), hi);
END_ALGORITHM

END_FUNCTION_BLOCK
