// Verification pending on Windows, macOS and the Microsoft .NET Framework.
open System
open System.Data.Odbc

[<EntryPoint>]
let main _ =
    use db = new OdbcConnection("DSN=CISDemo;")
    db.Open()
    use cmd = db.CreateCommand()
    cmd.CommandText <- "SELECT label FROM sample WHERE id = ?"
    cmd.Parameters.Add("id", OdbcType.Int).Value <- 1
    match cmd.ExecuteScalar() with
    | :? string as label when label = "Caf\u00e9 \u6771\u4eac" ->
        printfn "PASS Unicode label"
        0
    | _ ->
        eprintfn "Unexpected Unicode label"
        1
