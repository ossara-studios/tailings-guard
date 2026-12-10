FUNCTION_BLOCK ApprovalGate
(* Human in the loop. Optimizer setpoints more than APPROVE_BAND above plant demand are held at the band until
   the operator approves on the HMI. An approval lasts until requests have been back in band for
   APPROVE_HOLD_S. After a rejection the gate asks again after APPROVE_HOLD_S if still needed.
   APPROVE / REJECT are HMI buttons (one-scan pulses are enough: the answer is latched).
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    MODE : INT;                 (* from ModeSelect *)
    HH : BOOL;                  (* from HighLevelInterlock *)
    Q_IN : LREAL;               (* m3/s *)
    DEMAND : LREAL;             (* m3/s *)
    T : LREAL;                  (* s *)
    APPROVE : BOOL;             (* HMI button *)
    REJECT : BOOL;              (* HMI button *)
END_VAR
VAR_INPUT (* PARAMETERS *)
    APPROVE_BAND : LREAL := 0.15;    (* m3/s above demand applied without approval *)
    APPROVE_HOLD_S : LREAL := 21600.0;
END_VAR
VAR_OUTPUT
    Q_OUT : LREAL;
    PENDING : BOOL;             (* request held at the band *)
    A_PENDING : BOOL;           (* alarm APPROVAL_PENDING: HMI prompt open *)
    A_REJECTED : BOOL;          (* alarm APPROVAL_REJECTED *)
    PROMPT_ACTIVE : BOOL;
    PROMPT_T : LREAL;           (* s, when the prompt opened (also the state) *)
    PROMPTS : INT;              (* counters for the HMI and the audit log *)
    APPROVALS : INT;
    REJECTIONS : INT;
END_VAR
VAR
    active : BOOL := FALSE;
    answer : INT := 0;          (* 0 none, 1 approved, 2 rejected *)
    t_ans : LREAL := 0.0;
    inband : BOOL := FALSE;
    t_inband : LREAL := 0.0;
END_VAR
VAR_TEMP
    band : LREAL;
END_VAR

ALGORITHM REQ
band := DEMAND + APPROVE_BAND;
Q_OUT := Q_IN;
PENDING := FALSE;
A_PENDING := FALSE;
A_REJECTED := FALSE;
IF (MODE = 1) AND NOT HH THEN
    IF Q_IN > band THEN
        IF NOT active THEN
            active := TRUE;
            PROMPT_T := T;
            answer := 0;
            inband := FALSE;
            PROMPTS := PROMPTS + 1;
        END_IF;
        inband := FALSE;
        IF answer = 0 THEN
            IF APPROVE THEN
                answer := 1;
                t_ans := T;
                APPROVALS := APPROVALS + 1;
            ELSIF REJECT THEN
                answer := 2;
                t_ans := T;
                REJECTIONS := REJECTIONS + 1;
            END_IF;
        END_IF;
        IF (answer = 2) AND (T - t_ans > APPROVE_HOLD_S) THEN
            active := FALSE;
        END_IF;
        IF NOT (active AND (answer = 1)) THEN
            Q_OUT := band;
            PENDING := TRUE;
            IF (NOT active) OR (answer = 0) THEN
                A_PENDING := TRUE;
            ELSE
                A_REJECTED := TRUE;
            END_IF;
        END_IF;
    ELSIF active THEN
        IF NOT inband THEN
            inband := TRUE;
            t_inband := T;
        END_IF;
        IF T - t_inband > APPROVE_HOLD_S THEN
            active := FALSE;
        END_IF;
    END_IF;
ELSIF MODE <> 1 THEN
    active := FALSE;
END_IF;
PROMPT_ACTIVE := active;
END_ALGORITHM

END_FUNCTION_BLOCK
