' Verification pending on Windows with WSH/ADO and in WinCC RT Professional.
' For the WinCC editor copy the function only. Never write tags from this demo.
Option Explicit

Function ReadMeter()
    Dim db, rows, sql, output, voltage, quality, atEnd, count
    On Error Resume Next
    Set db = CreateObject("ADODB.Connection")
    If Err.Number <> 0 Then
        ReadMeter = "ERROR creating ADO connection " & CStr(Err.Number)
        Exit Function
    End If
    db.Open "Provider=MSDASQL;Data Source=DemoMeter;"
    If Err.Number <> 0 Then
        ReadMeter = "ERROR opening DemoMeter " & CStr(Err.Number) & ". Check DSN, provider and bitness."
        Exit Function
    End If
    sql = "SELECT r.Channel, r.Seq, r.RecordedUTC, r.Microvolts, r.Quality " & _
          "FROM Reading r WHERE r.Seq = (SELECT MAX(s.Seq) FROM Reading s " & _
          "WHERE s.Channel = r.Channel) ORDER BY r.Channel"
    Set rows = db.Execute(sql)
    If Err.Number <> 0 Then
        ReadMeter = "ERROR reading the Reading table " & CStr(Err.Number)
        db.Close
        Exit Function
    End If
    output = ""
    count = 0
    Do
        atEnd = rows.EOF
        If Err.Number <> 0 Then Exit Do
        If atEnd Then Exit Do
        If count >= 2 Then
            output = "ERROR unexpected channel count"
            Exit Do
        End If
        count = count + 1
        voltage = "INVALID"
        quality = CStr(rows.Fields(4).Value)
        If IsNull(rows.Fields(3).Value) Then
            If quality = "MISSING" Then voltage = "No reading"
        ElseIf quality = "OK" Then
            voltage = CStr(rows.Fields(3).Value) & " uV"
        End If
        output = output & rows.Fields(0).Value & " #" & rows.Fields(1).Value & _
                 " " & rows.Fields(2).Value & " " & voltage & " " & quality & vbCrLf
        If Err.Number <> 0 Then Exit Do
        If voltage = "INVALID" Then
            output = "ERROR inconsistent value and quality"
            Exit Do
        End If
        rows.MoveNext
        If Err.Number <> 0 Then Exit Do
    Loop
    If Err.Number <> 0 Then
        output = "ERROR fetching ADO rows " & CStr(Err.Number) & ". Compare the C89 reader."
    End If
    rows.Close
    db.Close
    If Len(output) = 0 Then output = "ERROR no samples"
    ReadMeter = output
End Function

Dim result
result = ReadMeter()
WScript.Echo result
If Left(result, 5) = "ERROR" Then WScript.Quit 1
