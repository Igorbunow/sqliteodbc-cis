# Run only against a fresh fixture supplied by test_client_bindings.py.
# The controller captures both streams into a separate log for each process.
param(
    [Parameter(Mandatory)][ValidateSet('dotnet','ado','retry','fresh')][string]$Provider,
    [Parameter(Mandatory)][ValidateSet(0,1)][int]$NoTxn,
    [string]$ConnectionString,
    [ValidatePattern('^CIS_TEST_[0-9a-f]{16}$')][string]$Dsn
)
$ErrorActionPreference = 'Stop'
$Label = 'Резистор Ω 漢字'
$Bytes = [byte[]](0,1,255,0,2)
$When = [datetime]::new(2024,2,29,12,34,56)
$Insert = 'INSERT INTO records VALUES(?,?,?,?,?,?)'
$Count = 'SELECT count(*) FROM records'

function Test-ScaleRecovery {
    $db = [System.Data.Odbc.OdbcConnection]::new($ConnectionString)
    $cmd = $db.CreateCommand()
    $check = $db.CreateCommand()
    $sql = 'INSERT INTO records(ts) VALUES(?)'
    $stamp = $When.AddMilliseconds(123)
    try {
        $db.Open()
        Write-Host ([System.Data.Odbc.OdbcConnection].Assembly.FullName)
        $check.CommandText = 'PRAGMA application_id'
        if ($check.ExecuteScalar() -ne 730007) { throw 'Unexpected database' }
        $check.CommandText = $Count
        if ($check.ExecuteScalar() -ne 0) { throw 'Expected empty fixture' }
        $cmd.CommandText = $sql
        $param = $cmd.Parameters.Add('stamp', [System.Data.Odbc.OdbcType]::DateTime)
        $param.Value = $stamp
        $param.Scale = 0
        $cmd.Prepare()
        $tx = $db.BeginTransaction()
        try {
            $cmd.Transaction = $tx
            $check.Transaction = $tx
            try {
                [void]$cmd.ExecuteNonQuery()
                throw 'Scale zero accepted fractional input'
            } catch [System.Data.Odbc.OdbcException] {
                $state = $_.Exception.Errors[0].SQLState
                Write-Host "Initial scale 0 SQLSTATE $state"
                if ($state -ne '22008') { throw }
            }
            if ($check.ExecuteScalar() -ne 0) { throw 'Failed insert left a row' }
            if ($Provider -eq 'fresh') {
                $cmd.Dispose()
                $cmd = $db.CreateCommand()
                $cmd.Transaction = $tx
                $cmd.CommandText = $sql
                $param = $cmd.Parameters.Add('stamp', [System.Data.Odbc.OdbcType]::DateTime)
                $param.Value = $stamp
            }
            $param.Scale = 3
            if ($Provider -eq 'fresh') { $cmd.Prepare() }
            Write-Host "Retry $Provider scale $($param.Scale)"
            if ($cmd.ExecuteNonQuery() -ne 1 -or $check.ExecuteScalar() -ne 1) {
                throw 'Retry did not insert exactly one row'
            }
            $tx.Commit()
        } finally { $tx.Dispose() }
        $tx = $db.BeginTransaction()
        try {
            $cmd.Transaction = $tx
            $check.Transaction = $tx
            $param.Value = $When.AddMilliseconds(456)
            if ($cmd.ExecuteNonQuery() -ne 1 -or $check.ExecuteScalar() -ne 2) {
                throw 'Second insert missing'
            }
            $tx.Rollback()
        } finally { $tx.Dispose() }
        $check.Transaction = $null
        if ($check.ExecuteScalar() -ne 1) { throw 'Expected one committed row' }
        Write-Host 'PASS 22008, empty table, retry, commit and rollback'
    } finally {
        $check.Dispose()
        $cmd.Dispose()
        $db.Dispose()
    }
}

function Test-DefaultScale($Database) {
    $probe = $Database.CreateCommand()
    try {
        $probe.CommandText = 'SELECT CAST(? AS TEXT)'
        $parameter = $probe.Parameters.Add('stamp', [System.Data.Odbc.OdbcType]::DateTime)
        $parameter.Value = $When.AddMilliseconds(123)
        Write-Host "Default DateTime scale $($parameter.Scale)"
        try {
            $text = [string]$probe.ExecuteScalar()
            Write-Host "Default DateTime result $text"
            if ($text -notmatch '^2024-02-29 12:34:56\.1230{0,6}$') {
                throw 'Implicit DateTime scale lost precision'
            }
        } catch [System.Data.Odbc.OdbcException] {
            $state = $_.Exception.Errors[0].SQLState
            Write-Host "Default DateTime diagnostic $state"
            if ($state -ne '22008') { throw }
        }
    } finally { $probe.Dispose() }
}

function Test-DotNetBindings {
    $db = [System.Data.Odbc.OdbcConnection]::new($ConnectionString)
    $cmd = $db.CreateCommand()
    try {
        $db.Open()
        Write-Host ([System.Data.Odbc.OdbcConnection].Assembly.FullName)
        $cmd.CommandText = 'PRAGMA application_id'
        if ($cmd.ExecuteScalar() -ne 730007) { throw 'Unexpected database' }
        if ($NoTxn) {
            try {
                $tx = $db.BeginTransaction()
                $tx.Dispose()
                throw 'NoTXN accepted manual commit'
            } catch [System.Data.Odbc.OdbcException] {
                $state = $_.Exception.Errors[0].SQLState
                Write-Host "Manual commit diagnostic $state"
                if ($state -notin 'HYC00','S1C00') { throw }
            }
        } else {
            Test-DefaultScale $db
            $cmd.CommandText = $Insert
            $cmd.Parameters.Add('id', [System.Data.Odbc.OdbcType]::Int).Value = 1
            $cmd.Parameters.Add('label', [System.Data.Odbc.OdbcType]::NVarChar, 80).Value = $Label
            $cmd.Parameters.Add('payload', [System.Data.Odbc.OdbcType]::VarBinary, 5).Value = $Bytes
            $cmd.Parameters.Add('day', [System.Data.Odbc.OdbcType]::Date).Value = $When.Date
            $cmd.Parameters.Add('clock', [System.Data.Odbc.OdbcType]::Time).Value = $When.TimeOfDay
            $cmd.Parameters.Add('stamp', [System.Data.Odbc.OdbcType]::DateTime).Value = $When.AddMilliseconds(123)
            $cmd.Parameters[5].Scale = 3
            Write-Host "Explicit DateTime scale $($cmd.Parameters[5].Scale)"
            $cmd.Prepare()
            foreach ($key in 1,2) {
                $tx = $db.BeginTransaction()
                $reader = $db.CreateCommand()
                try {
                    $cmd.Transaction = $tx
                    $cmd.Parameters[0].Value = $key
                    if ($cmd.ExecuteNonQuery() -ne 1) { throw 'Insert count' }
                    $reader.Transaction = $tx
                    $reader.CommandText = $Count
                    if ($reader.ExecuteScalar() -ne $key) { throw 'Pending insert missing' }
                    if ($key -eq 1) { $tx.Commit() } else { $tx.Rollback() }
                } finally {
                    $reader.Dispose()
                    $tx.Dispose()
                }
            }
            $cmd.Transaction = $null
            $cmd.Parameters.Clear()
        }
        $cmd.CommandText = $Count
        if ($cmd.ExecuteScalar() -ne (1 - $NoTxn)) { throw 'Final count' }
    } finally {
        $cmd.Dispose()
        $db.Dispose()
    }
}

function Read-AdoNumber($Db, [string]$Sql) {
    $rows = $Db.Execute($Sql)
    try {
        if ($rows.EOF) { throw 'Empty result' }
        return [long]$rows.Fields.Item(0).Value
    } finally { $rows.Close() }
}

function Test-AdoBindings {
    if (!$Dsn) { throw 'Expected a disposable DSN' }
    $db = New-Object -ComObject ADODB.Connection
    $active = $false
    try {
        $db.Open("Provider=MSDASQL;DSN=$Dsn;")
        Write-Host "ADO $($db.Version) via $($db.Provider)"
        if ((Read-AdoNumber $db 'PRAGMA application_id') -ne 730007) { throw 'Unexpected database' }
        if ($NoTxn) {
            try {
                [void]$db.BeginTrans()
                $active = $true
            } catch {
                Write-Host "BeginTrans refused $($_.Exception.Message)"
                if (!$db.Errors.Count -and $_.Exception.GetBaseException() -isnot [Runtime.InteropServices.COMException]) {
                    throw
                }
                foreach ($item in $db.Errors) {
                    Write-Host "SQLSTATE $($item.SQLState) native $($item.NativeError) $($item.Description)"
                }
            }
            if ($active) { throw 'NoTXN accepted manual commit' }
        } else {
            $command = New-Object -ComObject ADODB.Command
            $command.ActiveConnection = $db
            $command.CommandType = 1 # adCmdText
            $command.CommandText = $Insert
            $p = $command.Parameters
            $p.Append($command.CreateParameter('id', 3, 1, 4, 1))
            $p.Append($command.CreateParameter('label', 202, 1, 80, $Label))
            $p.Append($command.CreateParameter('payload', 204, 1, 5, $Bytes))
            # adDBDate, adDBTime and adDBTimeStamp. Use whole seconds for the COM DATE.
            $p.Append($command.CreateParameter('day', 133, 1, 6, $When.Date))
            $p.Append($command.CreateParameter('clock', 134, 1, 6, $When))
            $p.Append($command.CreateParameter('stamp', 135, 1, 16, $When))
            foreach ($key in 1,2) {
                [void]$db.BeginTrans()
                $active = $true
                $p.Item(0).Value = $key
                [void]$command.Execute()
                if ((Read-AdoNumber $db $Count) -ne $key) { throw 'Pending insert missing' }
                if ($key -eq 1) { $db.CommitTrans() } else { $db.RollbackTrans() }
                $active = $false
            }
        }
        if ((Read-AdoNumber $db $Count) -ne (1 - $NoTxn)) { throw 'Final count' }
    } catch {
        foreach ($item in $db.Errors) {
            Write-Host "SQLSTATE $($item.SQLState) native $($item.NativeError) $($item.Description)"
        }
        throw
    } finally {
        try { if ($active) { $db.RollbackTrans() } }
        finally { if ($db.State -eq 1) { $db.Close() } }
    }
}

try {
    if (![Environment]::Is64BitProcess) { throw 'Use x64 PowerShell' }
    if ($Provider -eq 'ado') { Test-AdoBindings }
    elseif ($Provider -eq 'dotnet') { Test-DotNetBindings }
    else { Test-ScaleRecovery }
    Write-Host "PASS $Provider bindings"
} catch {
    Write-Host "FAIL $Provider $($_.Exception.GetBaseException().Message)"
    Write-Host $_.ScriptStackTrace
    exit 1
}
