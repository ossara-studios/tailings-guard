FUNCTION_BLOCK PorePressureGuard
(* Above the red pore-pressure trigger the pond must not rise: Q >= Qin (within pump capacity).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_IN : LREAL;
    RED : BOOL;                 (* from PiezoCheck *)
    QIN : LREAL;                (* from InflowEstimator *)
    VALID : BOOL;               (* from InflowEstimator *)
    CAP : LREAL;
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
END_VAR

ALGORITHM REQ
Q_OUT := Q_IN;
IF RED AND VALID THEN
    Q_OUT := MAX(Q_IN, MIN(QIN, CAP));
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
