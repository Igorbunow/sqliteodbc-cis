Attribute VB_Name = "PlateLookup"
' Windows VBA. Verification pending in Inventor and SOLIDWORKS.
' No model or drawing changes. Use a private, read-only DemoMechanical DSN.
Option Explicit

Public Sub Main()
    Const adCmdText As Long = 1, adVarChar As Long = 200, adParamInput As Long = 1
    Dim db As Object, cmd As Object, rows As Object
    Dim part As String, message As String
    On Error GoTo Failed
    part = Trim$(InputBox("Plate number (MP-060 or MP-090)", "ODBC lookup", "MP-060"))
    If Len(part) = 0 Then Exit Sub
    If Len(part) > 24 Then
        MsgBox "Enter at most 24 characters."
        Exit Sub
    End If

    Set db = CreateObject("ADODB.Connection")
    db.Open "Provider=MSDASQL;DSN=DemoMechanical;"
    Set cmd = CreateObject("ADODB.Command")
    Set cmd.ActiveConnection = db
    cmd.CommandType = adCmdText
    cmd.CommandText = "SELECT PartNumber, LengthMM, WidthMM, ThicknessMM, " & _
                      "HoleDiameterMM, HolePitchMM, StockQty FROM MountingPlates WHERE PartNumber = ?"
    cmd.Parameters.Append cmd.CreateParameter("part", adVarChar, adParamInput, 24, part)
    Set rows = cmd.Execute
    If rows.EOF Then
        message = "No matching plate."
    Else
        message = rows.Fields(0).Value & vbCrLf & _
                  "Size (mm): " & rows.Fields(1).Value & " x " & rows.Fields(2).Value & _
                  " x " & rows.Fields(3).Value & vbCrLf & _
                  "Two holes (mm), diameter " & rows.Fields(4).Value & _
                  ", pitch " & rows.Fields(5).Value & vbCrLf & _
                  "Stock: " & rows.Fields(6).Value
    End If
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
    message = "Lookup failed: " & Err.Description
    Resume Cleanup
End Sub
