FUNCTION_BLOCK ScanInputs
(* First block of the TSF_Site scan: the two small sums and ORs that sit between other blocks.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    Q_PUMPS : LREAL;            (* m3/s, reclaim pumps (Model.Out.Qpump) *)
    DEC_FLOW : LREAL;           (* m3/s, decant (Model.Out.DecFlow) *)
    SEEP_WARN : BOOL;           (* SeepageMonitor.WARN, previous scan *)
    TREND_WARN : BOOL;          (* TrendMonitor.WARN, previous scan *)
END_VAR
VAR_OUTPUT
    Q_POND_OUT : LREAL;         (* measured pond outflow, TSF_WaterControl.QPUMP *)
    MOL_REDUCE : BOOL;          (* LifecycleManager.MOL_REDUCE *)
END_VAR

ALGORITHM REQ
Q_POND_OUT := Q_PUMPS + DEC_FLOW;
MOL_REDUCE := SEEP_WARN OR TREND_WARN;
END_ALGORITHM

END_FUNCTION_BLOCK
