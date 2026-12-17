FUNCTION_BLOCK EventLog
(* Audit trail for the HMI and the generated report: every new alarm (rising edge of a bit in WORD1 = AlarmPack,
   WORD2 = AlarmPack2) becomes an event (time, code); code = bit number, + 32 for WORD2. A 32-event ring buffer;
   the last 5 events (newest first) and the running count go to the HMI event list.
   Events: REQ -> ALGORITHM REQ -> CNF *)
VAR_INPUT
    T : LREAL;
    WORD1 : DWORD;
    WORD2 : DWORD;
END_VAR
VAR_OUTPUT
    COUNT : DINT;
    LAST_T : LREAL;
    LAST_CODE : INT := -1;
    E_T : ARRAY[0..4] OF LREAL;      (* newest first *)
    E_CODE : ARRAY[0..4] OF INT;
END_VAR
VAR
    prev1 : DWORD := 0;
    prev2 : DWORD := 0;
    bt : ARRAY[0..31] OF LREAL;
    bc : ARRAY[0..31] OF INT;
    head : INT := 0;
END_VAR
VAR_TEMP
    w : INT;
    i : INT;
    k : INT;
    j : INT;
    a : UDINT;
    b : UDINT;
    ba : UDINT;
    bb : UDINT;
    code : INT;
END_VAR

ALGORITHM REQ
FOR w := 0 TO 1 DO
    IF w = 0 THEN
        a := DWORD_TO_UDINT(WORD1);
        b := DWORD_TO_UDINT(prev1);
    ELSE
        a := DWORD_TO_UDINT(WORD2);
        b := DWORD_TO_UDINT(prev2);
    END_IF;
    FOR i := 0 TO 31 DO
        ba := a MOD 2;
        bb := b MOD 2;
        a := (a - ba) / 2;
        b := (b - bb) / 2;
        IF (ba = 1) AND (bb = 0) THEN
            code := 32 * w + i;
            bt[head] := T;
            bc[head] := code;
            head := (head + 1) MOD 32;
            COUNT := COUNT + 1;
            LAST_T := T;
            LAST_CODE := code;
        END_IF;
    END_FOR;
END_FOR;
prev1 := WORD1;
prev2 := WORD2;
FOR k := 0 TO 4 DO
    IF k < COUNT THEN
        j := (head - 1 - k + 32) MOD 32;
        E_T[k] := bt[j];
        E_CODE[k] := bc[j];
    END_IF;
END_FOR;
END_ALGORITHM

END_FUNCTION_BLOCK
