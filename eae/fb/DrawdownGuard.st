FUNCTION_BLOCK DrawdownGuard
(* The maximum drawdown rate (m/day) as a flow ceiling: Q <= Qin + DD_MARGIN x limit x pond area.
   Limit = DD_MAX (life stage, LifecycleManager), or the lower of it and MAX_DD_AMBER with pore pressure above
   amber, doubled above the HH level (overtopping risk
   has priority). The ceiling applies once the pond falls faster than DD_ENGAGE x limit.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_IN : LREAL;
    RATE : LREAL;               (* m/day, from InflowEstimator *)
    QIN : LREAL;                (* m3/s, from InflowEstimator *)
    VALID : BOOL;               (* from InflowEstimator *)
    AMBER : BOOL;               (* from PiezoCheck *)
    HH : BOOL;                  (* HighLevelAlarm.HH: very high level *)
    H : LREAL;                  (* m *)
    DD_MAX : LREAL := 0.30;     (* m/day, LifecycleManager.DD_MAX *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    A0 : LREAL := 300000.0;
    A1 : LREAL := 50000.0;
    MAX_DD : LREAL := 0.30;
    MAX_DD_AMBER : LREAL := 0.10;
    DD_MARGIN : LREAL := 0.85;
    DD_ENGAGE : LREAL := 0.25;
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
    LIMITING : BOOL;            (* alarm DRAWDOWN_LIMIT *)
END_VAR
VAR_TEMP
    dd : LREAL;
    ceiling : LREAL;
END_VAR

ALGORITHM REQ
IF AMBER THEN
    dd := MIN(MAX_DD_AMBER, DD_MAX);
ELSE
    dd := DD_MAX;
END_IF;
IF HH THEN
    dd := dd * 2.0;
ELSE
    dd := dd * 1.0;
END_IF;
Q_OUT := Q_IN;
LIMITING := FALSE;
IF VALID AND (RATE > DD_ENGAGE * dd) THEN
    ceiling := QIN + DD_MARGIN * dd * (A0 + A1 * H) / 86400.0;
    IF Q_IN > ceiling THEN
        Q_OUT := ceiling;
        LIMITING := TRUE;
    END_IF;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
