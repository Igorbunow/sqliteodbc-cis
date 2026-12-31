Attribute VB_Name = "CISImport"
' Verification pending in desktop Excel for Windows. Creates a new unsaved workbook.
Option Explicit

Public Sub ImportDemo()
    Dim book As Workbook, sheet As Worksheet, query As QueryTable
    Dim expected As String
    On Error GoTo Failed
    Set book = Application.Workbooks.Add(xlWBATWorksheet)
    Set sheet = book.Worksheets(1)
    Set query = sheet.QueryTables.Add("ODBC;DSN=CISDemo;", sheet.Range("A1"), _
                                     "SELECT id, label FROM sample WHERE id = 1")
    query.FieldNames = True
    query.SavePassword = False
    If Not query.Refresh(BackgroundQuery:=False) Then
        Err.Raise vbObjectError + 1, , "Refresh cancelled"
    End If
    expected = "Caf" & ChrW(&HE9) & " " & ChrW(&H6771) & ChrW(&H4EAC)
    If sheet.Range("A2").Value2 <> 1 Or _
       StrComp(CStr(sheet.Range("B2").Value2), expected, vbBinaryCompare) <> 0 Then
        Err.Raise vbObjectError + 2, , "Check cells A2 and B2"
    End If
    MsgBox "PASS. Inspect the new workbook, then close it without saving."
    Exit Sub
Failed:
    MsgBox "Import failed: " & Err.Description
End Sub
