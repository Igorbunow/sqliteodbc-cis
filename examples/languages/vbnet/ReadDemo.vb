' Verification pending on Windows, macOS and the Microsoft .NET Framework.
Option Strict On
Imports System
Imports System.Data.Odbc

Module ReadDemo
    Sub Main()
        Using db As New OdbcConnection("DSN=CISDemo;")
            db.Open()
            Using query As OdbcCommand = db.CreateCommand()
                query.CommandText = "SELECT label FROM sample WHERE id = ?"
                query.Parameters.Add("id", OdbcType.Int).Value = 1
                Dim label As Object = query.ExecuteScalar()
                Dim expected As String = "Caf" & Convert.ToChar(&HE9) & " " & Convert.ToChar(&H6771) & Convert.ToChar(&H4EAC)
                If Not expected.Equals(label) Then
                    Throw New InvalidOperationException("Unexpected Unicode label")
                End If
            End Using
        End Using
        Console.WriteLine("PASS Unicode label")
    End Sub
End Module
