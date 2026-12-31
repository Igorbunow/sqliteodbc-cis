// Verification pending on Windows with MSVC /clr and .NET Framework.
#using <System.dll>
#using <System.Data.dll>
using namespace System;
using namespace System::Data::Odbc;

int main()
{
    OdbcConnection db("DSN=CISDemo;");
    db.Open();
    OdbcCommand command("SELECT label FROM sample WHERE id = ?", %db);
    command.Parameters->Add("id", OdbcType::Int)->Value = 1;
    String^ expected = L"Caf\u00e9 \u6771\u4eac";
    if (!expected->Equals(command.ExecuteScalar())) {
        Console::Error->WriteLine("Unexpected Unicode label");
        return 1;
    }
    Console::WriteLine("PASS Unicode label");
    return 0;
}
