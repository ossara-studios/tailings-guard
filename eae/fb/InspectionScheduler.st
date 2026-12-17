FUNCTION_BLOCK InspectionScheduler
(* Inspection-priority score (0-100) and the required manual dam inspection interval.
   A surveillance prioritisation tool, NOT a liquefaction model. It adds up the monitored warning signs:
   pore-pressure level and 24 h rise (wall and foundation), beach length, recent and forecast rain, seepage and
   slow-trend warnings, loading
   (drawdown close to its limit, level above its limit), monitoring health. A new earthquake brings the inspection
   forward to INSP_RED_H whatever the band. An earthquake above EQ_PGA_G forces Red until the
   next inspection. Bands GREEN 0 / YELLOW 1 / ORANGE 2 / RED 3: escalation is immediate, stepping down needs
   the score BAND_HYST below the threshold for BAND_OFF_DELAY_S (alarm-management off-delay, no flapping). The worst band since the last
   inspection sets when the next one is due. DONE (HMI "inspection done" button) restarts the countdown.
   Every weight and threshold is a placeholder for the engineer of record.
   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;                  (* s *)
    RU : LREAL;                 (* wall pore-pressure ratio, from PiezoCheck *)
    PP3 : LREAL;                (* kPa, foundation piezometer (Model.Out.PP3) *)
    PP3_OK : BOOL;              (* Model.Out.PP3_OK *)
    H : LREAL;                  (* m *)
    LEVEL_OK : BOOL;            (* LevelSelect.LEVEL_OK *)
    L1_FAULT : BOOL;            (* LevelSelect.L1_FAULT *)
    L2_FAULT : BOOL;            (* LevelSelect.L2_FAULT *)
    PP_LOST : BOOL;             (* PiezoCheck.PP_LOST *)
    AMBER : BOOL;               (* PiezoCheck.AMBER *)
    HH : BOOL;                  (* HighLevelInterlock.HH *)
    RATE : LREAL;               (* m/day, from InflowEstimator *)
    RATE_VALID : BOOL;          (* InflowEstimator.VALID *)
    RAIN : LREAL;               (* mm/h, rain gauge (data list) *)
    PGA : LREAL;                (* g, accelerometer (Model.Out.PGA) *)
    FC_RAIN72 : LREAL;          (* mm, forecast rain next 72 h (Model.Rec.FcRain72) *)
    FC_FRESH : BOOL;            (* Watchdog.FRESH *)
    DONE : BOOL;                (* HMI button: inspection done *)
    BEACH : LREAL := 100.0;     (* m, DepositionControl.BEACH_EST *)
    DD_MAX : LREAL := 0.30;     (* m/day, LifecycleManager.DD_MAX *)
    SEEP_WARN : BOOL;           (* SeepageMonitor.WARN *)
    TREND_WARN : BOOL;          (* TrendMonitor.WARN *)
    ABOVE_MOL : BOOL;           (* DesignBasisGuard.ABOVE_MOL *)
    GREEN_S : LREAL := 604800.0;  (* s, routine interval for this stage, LifecycleManager.INSP_GREEN_S *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    H_MAX : LREAL := 8.0;       (* m, level limit *)
    PP_REF_FOUND : LREAL := 31.392;  (* kPa, foundation reference pressure *)
    MAX_DD : LREAL := 0.30;
    MAX_DD_AMBER : LREAL := 0.10;
    RU_RED : LREAL := 0.95;
    BEACH0 : LREAL := 220.0;
    BEACH_K : LREAL := 20.0;
    MIN_BEACH : LREAL := 60.0;
    BEACH_DESIGN : LREAL := 100.0;
    W_PP_LEVEL : LREAL := 25.0;
    INSP_RU0 : LREAL := 0.75;
    W_PP_TREND : LREAL := 20.0;
    INSP_TREND_LO : LREAL := 0.005;
    INSP_TREND_HI : LREAL := 0.05;
    W_BEACH : LREAL := 20.0;
    W_RAIN : LREAL := 10.0;
    INSP_RAIN_LO : LREAL := 10.0;
    INSP_RAIN_HI : LREAL := 100.0;
    W_FORECAST : LREAL := 10.0;
    INSP_FC_LO : LREAL := 20.0;
    INSP_FC_HI : LREAL := 100.0;
    W_LOADING : LREAL := 10.0;
    W_HEALTH : LREAL := 15.0;
    EQ_PGA_G : LREAL := 0.05;
    BAND_YELLOW : LREAL := 25.0;
    BAND_ORANGE : LREAL := 50.0;
    BAND_RED : LREAL := 75.0;
    BAND_HYST : LREAL := 5.0;
    BAND_OFF_DELAY_S : LREAL := 21600.0;  (* a band steps down only after the score stays low this long *)
    INSP_GREEN_H : LREAL := 168.0;
    INSP_YELLOW_H : LREAL := 24.0;
    INSP_ORANGE_H : LREAL := 12.0;
    INSP_RED_H : LREAL := 1.0;
    INSP_RED_REPEAT_H : LREAL := 6.0;
    W_SEEPAGE : LREAL := 15.0;
    W_TREND : LREAL := 15.0;
    W_BASIS : LREAL := 0.0;
END_VAR
VAR_OUTPUT
    SCORE : LREAL;
    BAND : INT;                 (* 0 GREEN, 1 YELLOW, 2 ORANGE, 3 RED (also the band state) *)
    DUE_T : LREAL;              (* s, next inspection due (also the state) *)
    DUE_SET_T : LREAL;          (* s, when that due time was set (the request time) *)
    DUE : BOOL;
    OVERDUE : BOOL;             (* alarm INSPECTION_OVERDUE *)
    EQ_LATCH : BOOL;            (* alarm EARTHQUAKE *)
    DONE_COUNT : INT;
END_VAR
VAR
    ru_hist : ARRAY[0..24] OF LREAL;   (* hourly samples: index 0 = 24 h ago, 24 = now *)
    ruf_hist : ARRAY[0..24] OF LREAL;
    n_hist : INT := 0;
    rain_hist : ARRAY[0..71] OF LREAL; (* hourly rain totals, mm *)
    rain_head : INT := 0;
    acc_rain : LREAL := 0.0;
    scan_in_hour : INT := 0;
    above_t : LREAL := 0.0;
    worst : INT := 0;
    t_last : LREAL := 0.0;
    eq_on : BOOL := FALSE;
    thr : ARRAY[0..2] OF LREAL;
    below : BOOL := FALSE;
    below_t : LREAL := 0.0;
END_VAR
VAR_TEMP
    i : INT;
    just_done : BOOL;
    s_lvl : LREAL;
    s_trend : LREAL;
    s_beach : LREAL;
    s_rain : LREAL;
    s_fc : LREAL;
    s_load : LREAL;
    s_health : LREAL;
    rise : LREAL;
    beach : LREAL;
    r72 : LREAL;
    sc : LREAL;
    nb : INT;
    ivl : LREAL;
    ru_f : LREAL;
    ru_f_ok : BOOL;
    dd_limit : LREAL;
    fc : LREAL;
    s_new : LREAL;
    eq_new : BOOL;
END_VAR

ALGORITHM INIT
above_t := -1.0E18;
DUE_T := INSP_GREEN_H * 3600.0;
END_ALGORITHM

ALGORITHM REQ
ru_f_ok := PP3_OK AND (0.0 <= PP3) AND (PP3 <= 3.0 * PP_REF_FOUND);
IF ru_f_ok THEN
    ru_f := PP3 / PP_REF_FOUND;
ELSE
    ru_f := 0.0;
END_IF;
IF AMBER THEN
    dd_limit := MIN(MAX_DD_AMBER, DD_MAX);
ELSE
    dd_limit := DD_MAX;
END_IF;
IF HH THEN
    dd_limit := dd_limit * 2.0;
ELSE
    dd_limit := dd_limit * 1.0;
END_IF;
acc_rain := acc_rain + RAIN * DT_S / 3600.0;
scan_in_hour := scan_in_hour + 1;
IF INT_TO_LREAL(scan_in_hour) * DT_S >= 3600.0 THEN
    rain_hist[rain_head] := acc_rain;
    rain_head := (rain_head + 1) MOD 72;
    acc_rain := 0.0;
    scan_in_hour := 0;
    FOR i := 0 TO 23 DO
        ru_hist[i] := ru_hist[i + 1];
        ruf_hist[i] := ruf_hist[i + 1];
    END_FOR;
    ru_hist[24] := RU;
    ruf_hist[24] := ru_f;
    IF n_hist < 25 THEN
        n_hist := n_hist + 1;
    END_IF;
END_IF;
IF LEVEL_OK AND (H > H_MAX) THEN
    above_t := T;
END_IF;
eq_new := (PGA >= EQ_PGA_G) AND NOT eq_on;
IF PGA >= EQ_PGA_G THEN
    eq_on := TRUE;
END_IF;
just_done := DONE;
IF just_done THEN
    eq_on := FALSE;
END_IF;
s_lvl := W_PP_LEVEL * MIN(MAX((RU - INSP_RU0) / (RU_RED - INSP_RU0), 0.0), 1.0);
rise := 0.0;
IF n_hist = 25 THEN
    rise := RU - ru_hist[0];
    IF ru_f_ok AND (ru_f - ruf_hist[0] > rise) THEN
        rise := ru_f - ruf_hist[0];
    END_IF;
END_IF;
s_trend := W_PP_TREND * MIN(MAX((rise - INSP_TREND_LO) / (INSP_TREND_HI - INSP_TREND_LO), 0.0), 1.0);
s_beach := W_BEACH * MIN(MAX(((BEACH_DESIGN - BEACH) - 0.0) / ((BEACH_DESIGN - MIN_BEACH) - 0.0), 0.0), 1.0);
r72 := acc_rain;
FOR i := 0 TO 71 DO
    r72 := r72 + rain_hist[i];
END_FOR;
s_rain := W_RAIN * MIN(MAX((r72 - INSP_RAIN_LO) / (INSP_RAIN_HI - INSP_RAIN_LO), 0.0), 1.0);
IF FC_FRESH THEN
    fc := FC_RAIN72;
ELSE
    fc := 0.0;
END_IF;
s_fc := W_FORECAST * MIN(MAX((fc - INSP_FC_LO) / (INSP_FC_HI - INSP_FC_LO), 0.0), 1.0);
s_load := 0.0;
IF RATE_VALID THEN
    s_load := s_load + 0.5 * W_LOADING * MIN(MAX((RATE - 0.5 * dd_limit) / (dd_limit - 0.5 * dd_limit), 0.0), 1.0);
END_IF;
IF T - above_t <= 86400.0 THEN
    s_load := s_load + 0.5 * W_LOADING;
END_IF;
IF NOT LEVEL_OK THEN
    s_health := 15.0;
ELSIF L1_FAULT OR L2_FAULT THEN
    s_health := 5.0;
ELSE
    s_health := 0.0;
END_IF;
IF PP_LOST THEN
    s_health := s_health + 8.0;
ELSE
    s_health := s_health + 0.0;
END_IF;
s_health := MIN(s_health, W_HEALTH);
s_new := 0.0;
IF SEEP_WARN THEN
    s_new := s_new + W_SEEPAGE;
END_IF;
IF TREND_WARN THEN
    s_new := s_new + W_TREND;
END_IF;
IF ABOVE_MOL THEN
    s_new := s_new + W_BASIS;
END_IF;
sc := MIN(s_lvl + s_trend + s_beach + s_rain + s_fc + s_load + s_health + s_new, 100.0);
IF eq_on THEN
    sc := 100.0;
END_IF;
thr[0] := BAND_YELLOW;
thr[1] := BAND_ORANGE;
thr[2] := BAND_RED;
nb := BAND;
WHILE (nb < 3) AND (sc >= thr[LIMIT(0, nb, 2)]) DO
    nb := nb + 1;
END_WHILE;
IF (nb = BAND) AND (nb > 0) AND (sc < thr[LIMIT(0, nb - 1, 2)] - BAND_HYST) THEN
    IF NOT below THEN
        below := TRUE;
        below_t := T;
    END_IF;
    IF T - below_t >= BAND_OFF_DELAY_S THEN
        nb := nb - 1;
        below := FALSE;
    END_IF;
ELSE
    below := FALSE;
END_IF;
IF just_done THEN
    t_last := T;
    worst := nb;
    IF nb = 0 THEN
        ivl := GREEN_S;
    ELSIF nb = 1 THEN
        ivl := INSP_YELLOW_H * 3600.0;
    ELSIF nb = 2 THEN
        ivl := INSP_ORANGE_H * 3600.0;
    ELSE
        ivl := INSP_RED_REPEAT_H * 3600.0;
    END_IF;
    DUE_T := T + ivl;
    DUE_SET_T := T;
    DONE_COUNT := DONE_COUNT + 1;
ELSIF (nb > BAND) AND (nb > worst) THEN
    worst := nb;
    IF nb = 0 THEN
        ivl := GREEN_S;
    ELSIF nb = 1 THEN
        ivl := INSP_YELLOW_H * 3600.0;
    ELSIF nb = 2 THEN
        ivl := INSP_ORANGE_H * 3600.0;
    ELSE
        ivl := INSP_RED_H * 3600.0;
    END_IF;
    IF T + ivl < DUE_T THEN
        DUE_T := T + ivl;
        DUE_SET_T := T;
    END_IF;
END_IF;
IF eq_new AND NOT just_done AND (T + INSP_RED_H * 3600.0 < DUE_T) THEN
    worst := 3;
    DUE_T := T + INSP_RED_H * 3600.0;
    DUE_SET_T := T;
END_IF;
BAND := nb;
SCORE := sc;
EQ_LATCH := eq_on;
DUE := T >= DUE_T;
OVERDUE := T > DUE_T;
END_ALGORITHM

END_FUNCTION_BLOCK
