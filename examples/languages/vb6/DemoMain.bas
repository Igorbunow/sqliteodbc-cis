Attribute VB_Name = "DemoMain"
' Verification pending on Windows with VB6, ADO and MSDASQL, including legacy guests.
Option Explicit

Public Sub Main()
    Dim db As Object, rows As Object, message As String
    On Error GoTo Failed
    Set db = CreateObject("ADODB.Connection")
    db.Open "Provider=MSDASQL;DSN=CISDemo;"
    Set rows = db.Execute("SELECT hex(label) FROM sample WHERE id = 1")
    If rows.EOF Then Err.Raise vbObjectError + 1, , "No demo row"
    If CStr(rows.Fields(0).Value) <> "436166C3A920E69DB1E4BAAC" Then
        Err.Raise vbObjectError + 2, , "Unexpected demo value"
    End If
    rows.MoveNext
    If Not rows.EOF Then Err.Raise vbObjectError + 3, , "Extra row"
    message = "PASS UTF-8 bytes"
Cleanup:
    On Error Resume Next
    If Not rows Is Nothing Then
        If rows.State <> 0 Then rows.Close
    End If
    Set rows = Nothing
    If Not db Is Nothing Then
        If db.State <> 0 Then db.Close
    End If
    Set db = Nothing
    MsgBox message
    Exit Sub
Failed:
    message = "Read failed: " & Err.Description
    Resume Cleanup
End Sub
