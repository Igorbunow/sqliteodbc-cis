# Verification pending on Windows PowerShell, Windows and macOS.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Data
$db = New-Object System.Data.Odbc.OdbcConnection 'DSN=CISDemo;'
try {
    $db.Open()
    $command = $db.CreateCommand()
    try {
        $command.CommandText = 'SELECT label FROM sample WHERE id = ?'
        $command.Parameters.Add('id', [System.Data.Odbc.OdbcType]::Int).Value = 1
        $label = $command.ExecuteScalar()
        $expected = 'Caf' + [char]0xE9 + ' ' + [char]0x6771 + [char]0x4EAC
        if (![string]::Equals($expected, $label, [StringComparison]::Ordinal)) {
            throw 'Unexpected label. Check the sample database and driver architecture.'
        }
    } finally {
        $command.Dispose()
    }
} finally {
    $db.Dispose()
}
Write-Output 'PASS Unicode label'
