FUNCTION_BLOCK ContingencyPondGuard
(* No transfers into a contingency pond above CP_HIGH full: the request is limited to plant demand.
   An overflow of the contingency pond is a release, so a full contingency pond is never pumped into.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_IN : LREAL;
    CP_FRAC : LREAL;            (* contingency pond fill, 0-1 (Model.Out.CPFrac) *)
    DEMAND : LREAL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    CP_HIGH : LREAL := 0.95;
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
    CP_FULL : BOOL;             (* alarm CP_HIGH *)
END_VAR

ALGORITHM REQ
CP_FULL := CP_FRAC >= CP_HIGH;
IF CP_FULL THEN
    Q_OUT := MIN(Q_IN, DEMAND);
ELSE
    Q_OUT := Q_IN;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
