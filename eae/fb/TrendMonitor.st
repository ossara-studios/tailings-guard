FUNCTION_BLOCK TrendMonitor
(* Slow trends: 7-day least-squares slope (per day) of (a) the wall pore-pressure ratio left after the part the
   pond level and recent rain explain (expected pressure: KP per m of pond plus K_INF per mm of infiltrating rain,
   rain memory TAU_INF_H, piezometer lag TAU_PP_H; the engineer of record's calibration) and (b) the seepage ratio. A sustained rise
   (a clogged drain, internal erosion) is a warning a weekly review or a quarterly visit would catch late.
   Needs 3 days of hourly samples. RESET restarts the window (after a repair).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    ENABLE : BOOL;              (* LifecycleManager.TREND_ON *)
    RU : LREAL;                 (* PiezoCheck.RU *)
    H : LREAL;                  (* m *)
    SEEP_RATIO : LREAL;         (* SeepageMonitor.RATIO *)
    RAIN : LREAL;               (* mm/h, data list *)
    SEEP_OK : BOOL := TRUE;     (* SeepageMonitor.RATIO_OK *)
    RESET : BOOL;
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    KP : LREAL := 0.55;
    PP_REF : LREAL := 43.164;
    TAU_PP_H : LREAL := 36.0;
    K_INF : LREAL := 0.011;
    TAU_INF_H : LREAL := 48.0;
    TREND_RU_PER_DAY : LREAL := 0.003;
    TREND_SEEP_PER_DAY : LREAL := 0.02;
END_VAR
VAR_OUTPUT
    RU_SLOPE : LREAL;           (* per day *)
    SEEP_SLOPE : LREAL;         (* per day *)
    WARN : BOOL;                (* alarm TREND_WARNING *)
END_VAR
VAR
    rb : ARRAY[0..167] OF LREAL;
    sb : ARRAY[0..167] OF LREAL;
    pp_exp : LREAL := 32.373;
    r_mem : LREAL := 0.0;
    lag_init : BOOL := FALSE;
    head : INT := 0;
    count : INT := 0;
    scan_in_hour : INT := 0;
    seep_n : INT := 0;
END_VAR
VAR_TEMP
    k : INT;
    i : INT;
    n : INT;
    start : INT;
    xm : LREAL;
    sr : LREAL;
    ss : LREAL;
    rm : LREAL;
    sm : LREAL;
    sxx : LREAL;
    sxr : LREAL;
    sxs : LREAL;
    dx : LREAL;
    resid : LREAL;
END_VAR

ALGORITHM REQ
IF NOT lag_init THEN
    pp_exp := 9.81 * KP * H;
    lag_init := TRUE;
END_IF;
r_mem := r_mem + ((0.0 - r_mem) * DT_S / (TAU_INF_H * 3600.0) + RAIN * DT_S / 3600.0);
pp_exp := pp_exp + (9.81 * KP * H + K_INF * r_mem - pp_exp) * DT_S / (TAU_PP_H * 3600.0);
IF NOT ENABLE OR RESET THEN
    count := 0;
    head := 0;
    scan_in_hour := 0;
    WARN := FALSE;
    seep_n := 0;
    RU_SLOPE := 0.0;
    SEEP_SLOPE := 0.0;
ELSE
    scan_in_hour := scan_in_hour + 1;
    IF INT_TO_LREAL(scan_in_hour) * DT_S >= 3600.0 THEN
        scan_in_hour := 0;
        resid := RU - pp_exp / PP_REF;
        rb[head] := resid;
        sb[head] := SEEP_RATIO;
        head := (head + 1) MOD 168;
        IF count < 168 THEN
            count := count + 1;
        END_IF;
        IF SEEP_OK THEN
            seep_n := MIN(seep_n + 1, 168);
        ELSE
            seep_n := 0;
        END_IF;
        n := count;
        IF n >= 72 THEN
            start := (head - n + 168) MOD 168;
            xm := INT_TO_LREAL(n - 1) / 2.0;
            sr := 0.0;
            ss := 0.0;
            FOR k := 0 TO n - 1 DO
                i := (start + k) MOD 168;
                sr := sr + rb[i];
                ss := ss + sb[i];
            END_FOR;
            rm := sr / INT_TO_LREAL(n);
            sm := ss / INT_TO_LREAL(n);
            sxx := 0.0;
            sxr := 0.0;
            sxs := 0.0;
            FOR k := 0 TO n - 1 DO
                i := (start + k) MOD 168;
                dx := INT_TO_LREAL(k) - xm;
                sxx := sxx + dx * dx;
                sxr := sxr + dx * (rb[i] - rm);
                sxs := sxs + dx * (sb[i] - sm);
            END_FOR;
            RU_SLOPE := sxr / sxx * 24.0;
            IF seep_n >= n THEN
                SEEP_SLOPE := sxs / sxx * 24.0;
            ELSE
                SEEP_SLOPE := 0.0;
            END_IF;
            WARN := (RU_SLOPE > TREND_RU_PER_DAY) OR (SEEP_SLOPE > TREND_SEEP_PER_DAY);
        END_IF;
    END_IF;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
