// Native Windows, macOS and Microsoft .NET Framework verification pending. Also builds with Mono.
using System;
using System.Data.Odbc;

class ReadDemo
{
    static void Main()
    {
        using (OdbcConnection db = new OdbcConnection("DSN=CISDemo;"))
        using (OdbcCommand query = db.CreateCommand())
        {
            db.Open();
            query.CommandText = "SELECT label FROM sample WHERE id = ?";
            query.Parameters.Add("id", OdbcType.Int).Value = 1;
            using (OdbcDataReader rows = query.ExecuteReader())
            {
                if (!rows.Read() || rows.IsDBNull(0) ||
                    rows.GetString(0) != "Caf\u00e9 \u6771\u4eac" || rows.Read())
                    throw new InvalidOperationException("Expected one Unicode demo label");
            }
        }
        Console.WriteLine("PASS Unicode label");
    }
}
