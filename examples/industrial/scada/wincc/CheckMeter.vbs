' One-shot VB function for WinCC Runtime Professional. Runtime verification pending.
' Requires ReadMeter from ../ReadMeter.vbs. Only the original eight-row fixture passes.
Function CheckMeter()
    Dim actual, expected
    expected = "CH1 #6 2025-01-01T00:00:05Z 0 uV OK" & vbCrLf & _
               "CH2 #8 2025-01-01T00:00:07Z No reading MISSING" & vbCrLf
    actual = ReadMeter()
    If Left(actual, 5) = "ERROR" Then
        CheckMeter = actual
    ElseIf actual = expected Then
        CheckMeter = "PASS DemoMeter" & vbCrLf & actual
    Else
        CheckMeter = "ERROR unexpected DemoMeter result" & vbCrLf & actual
    End If
End Function
