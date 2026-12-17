FUNCTION_BLOCK InflowEstimator
(* Net inflow to the pond (excluding pumping) from a mass balance over the last 12 h:
   least-squares slope of level against time, Qin = mean pump flow + pond area x slope, then a 4 h low-pass.
   RATE is the drawdown rate in m/day (positive = falling). In SAFE mode the soft-sensor model is used.
   The 144-sample window (12 h of 5-min scans) is fixed by the array size.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s, simulated time (Model.Out.SimTime) *)
    H : LREAL;                  (* m, from SafeModeEstimator *)
    QPUMP : LREAL;              (* m3/s *)
    LEVEL_OK : BOOL;
    QIN_MODEL : LREAL;          (* m3/s, from SafeModeEstimator *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    A0 : LREAL := 300000.0;
    A1 : LREAL := 50000.0;
    INFLOW_TAU_S : LREAL := 14400.0;
    N_MIN : INT := 36;          (* samples before the estimate is valid (3 h) *)
END_VAR
VAR_OUTPUT
    RATE : LREAL;               (* m/day *)
    QIN : LREAL;                (* m3/s *)
    VALID : BOOL;
END_VAR
VAR
    tb : ARRAY[0..143] OF LREAL;
    hb : ARRAY[0..143] OF LREAL;
    qb : ARRAY[0..143] OF LREAL;
    head : INT := 0;
    count : INT := 0;
    qin_f : LREAL := 0.0;
    has_qin_f : BOOL := FALSE;
END_VAR
VAR_TEMP
    n : INT;
    k : INT;
    i : INT;
    start : INT;
    s_t : LREAL;
    sh : LREAL;
    sq : LREAL;
    tm : LREAL;
    hm : LREAL;
    d : LREAL;
    sxx : LREAL;
    sxy : LREAL;
    slope : LREAL;
    qin_raw : LREAL;
END_VAR

ALGORITHM REQ
IF NOT LEVEL_OK THEN
    QIN := QIN_MODEL;
    RATE := (QPUMP - QIN) / (A0 + A1 * H) * 86400.0;
    VALID := TRUE;
ELSE
    tb[head] := T;
    hb[head] := H;
    qb[head] := QPUMP;
    head := (head + 1) MOD 144;
    IF count < 144 THEN
        count := count + 1;
    END_IF;
    n := count;
    IF n < N_MIN THEN
        VALID := FALSE;
    ELSE
        start := (head - n + 144) MOD 144;
        s_t := 0.0;
        sh := 0.0;
        FOR k := 0 TO n - 1 DO
            i := (start + k) MOD 144;
            s_t := s_t + tb[i];
            sh := sh + hb[i];
        END_FOR;
        tm := s_t / INT_TO_LREAL(n);
        hm := sh / INT_TO_LREAL(n);
        sxx := 0.0;
        FOR k := 0 TO n - 1 DO
            i := (start + k) MOD 144;
            d := tb[i] - tm;
            sxx := sxx + d * d;
        END_FOR;
        sxy := 0.0;
        FOR k := 0 TO n - 1 DO
            i := (start + k) MOD 144;
            sxy := sxy + (tb[i] - tm) * (hb[i] - hm);
        END_FOR;
        sq := 0.0;
        FOR k := 0 TO n - 1 DO
            sq := sq + qb[(start + k) MOD 144];
        END_FOR;
        slope := sxy / sxx;
        qin_raw := sq / INT_TO_LREAL(n) + (A0 + A1 * hm) * slope;
        IF has_qin_f THEN
            qin_f := qin_f + (qin_raw - qin_f) * DT_S / (INFLOW_TAU_S + DT_S);
        ELSE
            qin_f := qin_raw;
            has_qin_f := TRUE;
        END_IF;
        RATE := -slope * 86400.0;
        QIN := qin_f;
        VALID := TRUE;
    END_IF;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
