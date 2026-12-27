// System.Data.Odbc client for the private test_international_clients.py catalogue.
using System;
using System.Data.Odbc;
using System.IO;
using System.Text;

internal static class InternationalOdbc
{
    static void Main(string[] args)
    {
        if (args.Length != 3 || !args[0].StartsWith("clients-", StringComparison.Ordinal))
            throw new ArgumentException("Expected a temporary catalogue DSN and library paths");
        using (var db = new OdbcConnection("DSN=" + args[0]))
        {
            db.Open();
            string modules = File.ReadAllText("/proc/self/maps");
            if (!modules.Contains(args[1]) || !modules.Contains(args[2]))
                throw new Exception("Unexpected manager or driver");
            using (var command = db.CreateCommand())
            {
                command.CommandText = "SELECT tag, value, hex(value) FROM parts";
                int count = 0;
                using (var rows = command.ExecuteReader())
                {
                    while (rows.Read())
                    {
                        string hex = BitConverter.ToString(Encoding.UTF8.GetBytes(rows.GetString(1))).Replace("-", "");
                        if (hex != rows.GetString(2)) throw new Exception("Read mismatch " + rows.GetString(0));
                        ++count;
                    }
                }
                Console.WriteLine("Read {0} rows", count);
                command.CommandText = "UPDATE parts SET value=? WHERE tag='ja'";
                command.Parameters.Add("value", OdbcType.NVarChar, 64).Value = "電子部品 Ω Ґґ 🔌";
                if (command.ExecuteNonQuery() != 1) throw new Exception("Edit failed");
            }
        }
    }
}
