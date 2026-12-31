Attribute VB_Name = "CISReader"
' Verification pending in Windows Office, including legacy versions.
Option Explicit

Public Sub ReadDemo()
    Const adCmdText As Long = 1, adInteger As Long = 3, adParamInput As Long = 1
    Dim db As Object, cmd As Object, rows As Object, message As String
    Dim expected As String
    On Error GoTo Failed
    Set db = CreateObject("ADODB.Connection")
    db.Open "Provider=MSDASQL;DSN=CISDemo;"
    Set cmd = CreateObject("ADODB.Command")
    Set cmd.ActiveConnection = db
    cmd.CommandType = adCmdText
    cmd.CommandText = "SELECT label FROM sample WHERE id = ?"
    cmd.Parameters.Append cmd.CreateParameter("id", adInteger, adParamInput, , 1)
    Set rows = cmd.Execute
    If rows.EOF Then Err.Raise vbObjectError + 1, , "No demo row"
    expected = "Caf" & ChrW(&HE9) & " " & ChrW(&H6771) & ChrW(&H4EAC)
    If StrComp(CStr(rows.Fields(0).Value), expected, vbBinaryCompare) <> 0 Then
        Err.Raise vbObjectError + 2, , "Unexpected Unicode label"
    End If
    message = "PASS Unicode label"
Cleanup:
    On Error Resume Next
    If Not rows Is Nothing Then
        If rows.State <> 0 Then rows.Close
    End If
    Set rows = Nothing
    Set cmd = Nothing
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
