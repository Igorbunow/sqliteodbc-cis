' LibreOffice Basic, not VBA. Verification pending on Windows and macOS.
Option Explicit

Sub ReadPlates()
    Dim manager As Object, db As Object, query As Object, rows As Object
    Dim book As Object, sheet As Object, names As Variant
    Dim props(0) As New com.sun.star.beans.PropertyValue
    Dim values(1, 6) As Variant
    Dim r As Integer, c As Integer, message As String

    On Error GoTo Failed
    names = Array("PartNumber", "LengthMM", "WidthMM", "ThicknessMM", _
                  "HoleDiameterMM", "HolePitchMM", "StockQty")
    props(0).Name = "CharSet"
    props(0).Value = "UTF-8"
    manager = CreateUnoService("com.sun.star.sdbc.DriverManager")
    db = manager.getConnectionWithInfo("sdbc:odbc:DemoMechanical", props())
    query = db.createStatement()
    rows = query.executeQuery("SELECT " & Join(names, ", ") & _
                              " FROM MountingPlates ORDER BY PartNumber")
    For r = 0 To 1
        If Not rows.next() Then Error 5
        values(r, 0) = rows.getString(1)
        For c = 1 To 6
            values(r, c) = rows.getInt(c + 1)
            If rows.wasNull() Then Error 5
        Next c
    Next r
    If rows.next() Then Error 5
    If values(0, 0) <> "MP-060" Or values(1, 0) <> "MP-090" Then Error 5
    rows.close()
    query.close()
    db.close()

    book = StarDesktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, Array())
    sheet = book.Sheets.getByIndex(0)
    For c = 0 To 6
        sheet.getCellByPosition(c, 0).String = names(c)
        For r = 0 To 1
            If c = 0 Then
                sheet.getCellByPosition(c, r + 1).String = values(r, c)
            Else
                sheet.getCellByPosition(c, r + 1).Value = values(r, c)
            End If
        Next r
    Next c
    sheet.getCellRangeByName("A1:G3").Columns.OptimalWidth = True
    Exit Sub
Failed:
    message = Error$
    On Error Resume Next
    rows.close()
    query.close()
    db.close()
    MsgBox "Check DemoMechanical and the two sample rows. " & message, 16, "Plate import"
End Sub
