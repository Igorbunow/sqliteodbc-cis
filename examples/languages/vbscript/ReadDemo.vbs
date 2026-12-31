' Verification pending on Windows with Windows Script Host, ADO and MSDASQL.
Option Explicit
Dim db, rows, matched
Set db = CreateObject("ADODB.Connection")
db.Open "Provider=MSDASQL;DSN=CISDemo;"
Set rows = db.Execute("SELECT hex(label) FROM sample WHERE id = 1")
matched = False
If Not rows.EOF Then
    matched = (CStr(rows.Fields(0).Value) = "436166C3A920E69DB1E4BAAC")
End If
rows.Close
db.Close
If Not matched Then
    WScript.Echo "Missing or unexpected demo label"
    WScript.Quit 1
End If
WScript.Echo "PASS UTF-8 bytes"
