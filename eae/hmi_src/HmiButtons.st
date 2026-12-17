FUNCTION_BLOCK HmiButtons
(* Operator buttons of the HMI. A press is held until the next scan and is then TRUE for exactly one scan.
   Approve and Reject pass only while a flow change waits for the operator, Confirm stage only while a stage change does:
   a press on a prompt that has just gone away does nothing. Of Approve and Reject, the last press counts.
   APPROVED is TRUE only while the open prompt has an approval that the gate itself has counted: a prompt can also stop
   waiting without an answer, when the very-high-level trip takes over.
   Events: CMD (a button was pressed) -> CMDO, REQ (once per scan) -> CNF *)
VAR_INPUT
    B_APPROVE : BOOL;           (* from the HMI: which button this press is *)
    B_REJECT : BOOL;
    B_STAGE : BOOL;
    B_INSPECTED : BOOL;
    B_RESET : BOOL;
    PENDING : BOOL;             (* ApprovalGate.PENDING *)
    STAGE_PENDING : BOOL;       (* LifecycleManager.PHASE_PENDING *)
    PROMPT_ACTIVE : BOOL;       (* ApprovalGate.PROMPT_ACTIVE *)
    APPROVALS : INT;            (* ApprovalGate.APPROVALS, the counter *)
END_VAR
VAR_OUTPUT
    APPROVE : BOOL;
    REJECT : BOOL;
    CONFIRM_STAGE : BOOL;
    INSPECTION_DONE : BOOL;
    RESET_PUMPS : BOOL;
    APPROVED : BOOL;            (* the open prompt was approved *)
END_VAR
VAR
    l_approve : BOOL;
    l_reject : BOOL;
    l_stage : BOOL;
    l_inspected : BOOL;
    l_reset : BOOL;
    n_approved : INT;
END_VAR

ALGORITHM CMD
IF B_APPROVE THEN
    l_approve := TRUE;
    l_reject := FALSE;
END_IF;
IF B_REJECT THEN
    l_reject := TRUE;
    l_approve := FALSE;
END_IF;
IF B_STAGE THEN
    l_stage := TRUE;
END_IF;
IF B_INSPECTED THEN
    l_inspected := TRUE;
END_IF;
IF B_RESET THEN
    l_reset := TRUE;
END_IF;
END_ALGORITHM

ALGORITHM REQ
IF NOT PROMPT_ACTIVE THEN
    APPROVED := FALSE;
ELSIF APPROVALS <> n_approved THEN
    APPROVED := TRUE;
END_IF;
n_approved := APPROVALS;
APPROVE := l_approve AND PENDING;
REJECT := l_reject AND PENDING;
CONFIRM_STAGE := l_stage AND STAGE_PENDING;
INSPECTION_DONE := l_inspected;
RESET_PUMPS := l_reset;
l_approve := FALSE;
l_reject := FALSE;
l_stage := FALSE;
l_inspected := FALSE;
l_reset := FALSE;
END_ALGORITHM
END_FUNCTION_BLOCK
