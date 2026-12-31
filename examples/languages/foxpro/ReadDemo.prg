* Visual FoxPro SQL pass-through. Verification pending on Windows, including legacy guests.
LOCAL lnHandle, lnCount, lcMessage
LOCAL ARRAY laError[1]
IF USED("cisresult")
    MESSAGEBOX("Close the cisresult cursor or use a fresh test session.")
    RETURN
ENDIF
lnHandle = SQLSTRINGCONNECT("DSN=CISDemo;")
IF lnHandle <= 0
    =AERROR(laError)
    MESSAGEBOX(laError[1,2])
    RETURN
ENDIF
lnCount = SQLEXEC(lnHandle, "SELECT hex(label) AS Encoded FROM sample WHERE id = 1", "cisresult")
lcMessage = "Missing or unexpected label"
IF lnCount < 1
    =AERROR(laError)
    lcMessage = laError[1,2]
ELSE
    IF RECCOUNT("cisresult") = 1 AND ALLTRIM(cisresult.Encoded) == "436166C3A920E69DB1E4BAAC"
        lcMessage = "PASS UTF-8 bytes"
    ENDIF
ENDIF
IF USED("cisresult")
    USE IN cisresult
ENDIF
=SQLDISCONNECT(lnHandle)
MESSAGEBOX(lcMessage)
