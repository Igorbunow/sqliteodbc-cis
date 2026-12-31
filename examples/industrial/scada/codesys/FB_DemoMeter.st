(* Training example only. CODESYS runtime and I/O mapping verification pending. *)
FUNCTION_BLOCK FB_DemoMeter
VAR_INPUT
    xReadOK : BOOL;
    wExpectedChannel : WORD;
    wChannel : WORD;
    wQuality : WORD;
    wHigh : WORD;
    wLow : WORD;
END_VAR
VAR_OUTPUT
    xError : BOOL;
    xMissing : BOOL;
    xValid : BOOL;
    diMicrovolts : DINT;
    lrVolts : LREAL;
END_VAR
VAR
    diHigh : DINT;
END_VAR

xError := TRUE;
xMissing := FALSE;
xValid := FALSE;
diMicrovolts := 0;
lrVolts := 0.0;
IF xReadOK AND (wChannel = wExpectedChannel) AND
        ((wChannel = WORD#1) OR (wChannel = WORD#2)) THEN
    IF wQuality = WORD#0 THEN
        xMissing := TRUE;
        xError := FALSE;
    ELSIF wQuality = WORD#1 THEN
        diHigh := WORD_TO_DINT(wHigh);
        IF diHigh >= DINT#32768 THEN
            diHigh := diHigh - DINT#65536;
        END_IF;
        diMicrovolts := diHigh * DINT#65536 + WORD_TO_DINT(wLow);
        lrVolts := DINT_TO_LREAL(diMicrovolts) / LREAL#1000000.0;
        xValid := TRUE;
        xError := FALSE;
    END_IF;
END_IF;
END_FUNCTION_BLOCK
