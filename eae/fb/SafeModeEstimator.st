FUNCTION_BLOCK SafeModeEstimator
(* Level soft sensor. With a valid level it follows the measurement. With no valid level (SAFE mode) it
   dead-reckons the level from a water-balance model: design tailings water, seepage and evaporation, plus
   runoff from the rain gauge, minus the measured pump flow.
   Pond shape: volume V(h) = A0*h + 0.5*A1*h*h, area A(h) = A0 + A1*h, level from volume by the quadratic formula.
   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    LEVEL_OK : BOOL;            (* from LevelSelect *)
    H_MEAS : LREAL;             (* m, from LevelSelect *)
    RAIN : LREAL;               (* mm/h, rain gauge (data list) *)
    QPUMP : LREAL;              (* m3/s, measured reclaim flow *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;        (* s, scan period *)
    A0 : LREAL := 300000.0;     (* m2 *)
    A1 : LREAL := 50000.0;      (* m2 per m *)
    H_OP : LREAL := 6.0;        (* m *)
    SLURRY_Q : LREAL := 0.95;   (* m3/s *)
    SEEP_LOSS : LREAL := 0.02;  (* m3/s *)
    EVAP_MM_D : LREAL := 6.0;   (* mm/day *)
    PAN_K : LREAL := 0.7;
    CATCH : LREAL := 12000000.0;  (* m2 *)
    RUNOFF : LREAL := 0.6;
END_VAR
VAR_OUTPUT
    H : LREAL;                  (* level used by the application, m *)
    QIN_MODEL : LREAL;          (* m3/s, modelled net inflow (valid in SAFE mode) *)
    LEVEL_LOST : BOOL;          (* alarm LEVEL_LOST: SAFE mode *)
END_VAR
VAR
    v_est : LREAL;              (* m3, estimated pond volume *)
END_VAR
VAR_TEMP
    a_half : LREAL;
    lv : LREAL;
    a_est : LREAL;
END_VAR

ALGORITHM INIT
H := H_OP;
v_est := A0 * H_OP + 0.5 * A1 * H_OP * H_OP;
END_ALGORITHM

ALGORITHM REQ
a_half := 0.5 * A1;
IF LEVEL_OK THEN
    H := H_MEAS;
    LEVEL_LOST := FALSE;
    v_est := A0 * H + 0.5 * A1 * H * H;
ELSE
    lv := (-A0 + SQRT(A0 * A0 + 4.0 * a_half * v_est)) / (2.0 * a_half);
    a_est := A0 + A1 * lv;
    QIN_MODEL := SLURRY_Q - SEEP_LOSS - EVAP_MM_D / 86400.0 / 1000.0 * PAN_K * a_est + RAIN / 3600000.0 * (CATCH * RUNOFF + a_est);
    v_est := MAX(v_est + (QIN_MODEL - QPUMP) * DT_S, 0.0);
    H := (-A0 + SQRT(A0 * A0 + 4.0 * a_half * v_est)) / (2.0 * a_half);
    LEVEL_LOST := TRUE;
END_IF;
END_ALGORITHM

END_FUNCTION_BLOCK
