FUNCTION_BLOCK ContingencyPondGuard
(* No transfers into a contingency pond above CP_HIGH full: the request is limited to plant demand.
   The very-high-level interlock overrides this only when the dam is about to overtop (freeboard below
   CP_SPILL_FREE): an overflow of the contingency pond is a release, accepted only to keep water off the wall.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_IN : LREAL;
    CP_FRAC : LREAL;            (* contingency pond fill, 0-1 (Model.Out.CPFrac) *)
    HH : BOOL;
    DEMAND : LREAL;
    H : LREAL;                  (* m, validated level *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    CP_HIGH : LREAL := 0.95;
    CREST : LREAL := 10.0;
    CP_SPILL_FREE : LREAL := 0.5;
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
    CP_FULL : BOOL;             (* alarm CP_HIGH *)
END_VAR

ALGORITHM REQ
CP_FULL := (CP_FRAC >= CP_HIGH) AND NOT (HH AND (H >= CREST - CP_SPILL_FREE));
IF CP_FULL THEN
    Q_OUT := MIN(Q_IN, DEMAND);
ELSE
    Q_OUT := Q_IN;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
