FUNCTION_BLOCK LevelControl
(* Filtered level (first-order, LC_TAU_S) and the conventional proportional level-control flow request:
   Q = demand + planned flow + LC_GAIN x (filtered level - level target). The target H_SP and the planned flow
   Q_FF (closure dewatering) come from LifecycleManager; in operation H_SP = H_OP and Q_FF = 0.
   Events: INIT -> ALGORITHM INIT -> INITO;  REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    H : LREAL;                  (* m, from SafeModeEstimator *)
    DEMAND : LREAL;             (* m3/s, plant demand (data list) *)
    H_SP : LREAL := 6.0;        (* m, level target, LifecycleManager.H_SP *)
    Q_FF : LREAL;               (* m3/s, planned dewatering flow, LifecycleManager.Q_FF *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    DT_S : LREAL := 300.0;
    H_OP : LREAL := 6.0;        (* m, operating level = setpoint *)
    LC_TAU_S : LREAL := 1800.0;
    LC_GAIN : LREAL := 0.5;     (* m3/s per m *)
END_VAR
VAR_OUTPUT
    H_FILT : LREAL;             (* m, filtered level (also the filter state) *)
    Q : LREAL;                  (* m3/s, level-control flow request *)
END_VAR

ALGORITHM INIT
H_FILT := H_OP;
END_ALGORITHM

ALGORITHM REQ
H_FILT := H_FILT + (H - H_FILT) * DT_S / (LC_TAU_S + DT_S);
Q := DEMAND + Q_FF + LC_GAIN * (H_FILT - H_SP);
END_ALGORITHM

END_FUNCTION_BLOCK
