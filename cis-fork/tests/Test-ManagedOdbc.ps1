# The Python controller creates a private fixture and checks it after this process exits.
param(
    [Parameter(Mandatory)][string]$Driver,
    [Parameter(Mandatory)][string]$Database,
    [Parameter(Mandatory)][ValidateSet(0,1)][int]$Step,
    [Parameter(Mandatory)][string]$Log
)
$ErrorActionPreference = 'Stop'
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null

function Assert-ManagedResult([bool]$Condition, [string]$Label) {
    if (!$Condition) { throw "Unexpected $Label" }
}

# Observe the provider's inference only. Never submit a command for a partial key.
function Write-PartialKeyObservation($Connection, [string]$Field) {
    $query = "SELECT $Field, label FROM revisions"
    $adapter = [System.Data.Odbc.OdbcDataAdapter]::new($query, $Connection)
    $builder = [System.Data.Odbc.OdbcCommandBuilder]::new($adapter)
    try {
        $reader = $adapter.SelectCommand.ExecuteReader([System.Data.CommandBehavior]::KeyInfo)
        try {
            $column = $reader.GetSchemaTable().Rows[0]
            $count = 0
            while ($reader.Read()) { ++$count }
            Assert-ManagedResult ($count -eq 3) 'partial key row count'
        } finally { $reader.Dispose() }
        try {
            $null = $builder.GetUpdateCommand()
            $generated = $true
        } catch [System.InvalidOperationException] {
            $generated = $false
        }
        Write-Host "OBSERVE partial $Field IsKey=$($column.IsKey) IsUnique=$($column.IsUnique) generated=$generated executed=False"
    } finally {
        $builder.Dispose()
        $adapter.Dispose()
    }
}

function Test-GeneratedCommands($Connection) {
    Write-PartialKeyObservation $Connection 'part_id'
    Write-PartialKeyObservation $Connection 'rev'

    $query = 'SELECT rev, label AS display_name, part_id, note FROM revisions ORDER BY part_id, rev'
    $adapter = [System.Data.Odbc.OdbcDataAdapter]::new($query, $Connection)
    $builder = [System.Data.Odbc.OdbcCommandBuilder]::new($adapter)
    $table = [System.Data.DataTable]::new()
    try {
        $builder.QuotePrefix = '"'
        $builder.QuoteSuffix = '"'
        $adapter.MissingSchemaAction = [System.Data.MissingSchemaAction]::AddWithKey
        Assert-ManagedResult ($adapter.Fill($table) -eq 3) 'composite key row count'
        $keys = $table.PrimaryKey | ForEach-Object { $_.ColumnName }
        Assert-ManagedResult (($keys | Sort-Object) -join ',' -eq 'part_id,rev') 'composite primary key'
        $adapter.InsertCommand = $builder.GetInsertCommand()
        $adapter.UpdateCommand = $builder.GetUpdateCommand()
        $adapter.DeleteCommand = $builder.GetDeleteCommand()
        Write-Host "Generated $($adapter.UpdateCommand.CommandText)"
        $table.Rows[0]['display_name'] = 'Резистор Ω'
        $table.Rows[2].Delete()
        $null = $table.Rows.Add(2, 'Конденсатор 漢字', 43, 'added')
        Assert-ManagedResult ($adapter.Update($table) -eq 3) 'generated changes'
        Write-Host 'PASS generated insert, update and delete with a complete composite key'

        $other = [System.Data.Odbc.OdbcConnection]::new($Connection.ConnectionString)
        $change = $other.CreateCommand()
        try {
            $other.Open()
            $change.CommandText = "UPDATE revisions SET note='external' WHERE part_id=42 AND rev=2"
            Assert-ManagedResult ($change.ExecuteNonQuery() -eq 1) 'second writer'
        } finally {
            $change.Dispose()
            $other.Dispose()
        }
        $table.Rows[1]['note'] = 'stale'
        try {
            $null = $adapter.Update($table)
            throw 'Stale update completed without a concurrency error'
        } catch [System.Data.DBConcurrencyException] {
            Write-Host 'PASS generated update detected concurrent change'
        }
    } finally {
        $table.Dispose()
        $builder.Dispose()
        $adapter.Dispose()
    }
}

function Test-IntegerExpressions($Connection) {
    $cmd = $Connection.CreateCommand()
    try {
        foreach ($expression in 'COUNT(*)', 'code', 'code + 0', 'CAST(code AS BIGINT)',
                 'CASE WHEN id=42 THEN 1 ELSE code END') {
            $cmd.CommandText = "SELECT $expression AS result FROM parts ORDER BY id"
            $reader = $cmd.ExecuteReader()
            try {
                $type = $reader.GetFieldType(0).Name
                $wanted = if ($Step -and ($expression -eq 'code + 0' -or $expression -like 'CASE *')) { 'String' }
                          elseif (!$Step -and $expression -eq 'COUNT(*)') { 'Int32' }
                          else { 'Int64' }
                Assert-ManagedResult ($type -ceq $wanted) "expression $expression type $type expected $wanted"
                $values = @()
                while ($reader.Read()) { $values += $reader.GetValue(0) }
                $expected = switch ($expression) {
                    'COUNT(*)' { '2' }
                    'CASE WHEN id=42 THEN 1 ELSE code END' { '1,-5000000000' }
                    default { '5000000000,-5000000000' }
                }
                Assert-ManagedResult (($values -join ',') -ceq $expected) "expression $expression"
                Write-Host "PASS expression $expression $type $expected"
            } finally { $reader.Dispose() }
        }
    } finally { $cmd.Dispose() }
}

function Test-ManagedTypes([int]$DecimalTypes) {
    $settings = [System.Data.Odbc.OdbcConnectionStringBuilder]::new()
    $settings.Driver = $Driver
    $settings['Database'] = $Database
    $settings['NoCreat'] = 1
    $settings['StepAPI'] = $Step
    $settings['DecimalTypes'] = $DecimalTypes
    $db = [System.Data.Odbc.OdbcConnection]::new($settings.ConnectionString)
    $cmd = $db.CreateCommand()
    try {
        $db.Open()
        $cmd.CommandText = 'SELECT rate, qty, stamp FROM readings WHERE bucket=?'
        $key = $cmd.Parameters.Add('key', [System.Data.Odbc.OdbcType]::Int)
        $key.Value = 1
        $cmd.Prepare()
        $type = if ($DecimalTypes) { [decimal] } else { [double] }
        $stamp = [DateTime]::new(2024, 2, 29, 5, 6, 7).AddTicks(1234560)
        foreach ($id in 1, 2, 1) {
            $key.Value = $id
            $reader = $cmd.ExecuteReader()
            try {
                Assert-ManagedResult ($reader.Read()) 'reading'
                Assert-ManagedResult ($reader.GetFieldType(0) -eq [double]) 'DOUBLE type'
                Assert-ManagedResult ($reader.GetFieldType(1) -eq $type) 'NUMERIC type'
                if ($id -eq 1) {
                    Assert-ManagedResult ($reader.GetDouble(0) -eq 1.125) 'DOUBLE value'
                    $qty = $reader.GetValue(1)
                    Assert-ManagedResult ($qty.GetType() -eq $type -and $qty -eq 1234.125) 'NUMERIC value'
                    Assert-ManagedResult ($reader.GetDateTime(2) -eq $stamp) 'TIMESTAMP(6) value'
                } else {
                    foreach ($i in 0, 1, 2) {
                        Assert-ManagedResult ($reader.IsDBNull($i)) 'NULL reading'
                    }
                }
                Assert-ManagedResult (!$reader.Read()) 'reading count'
            } finally { $reader.Dispose() }
        }
        Write-Host "PASS prepared DOUBLE, NUMERIC, TIMESTAMP(6) and NULL DecimalTypes=$DecimalTypes"
    } finally {
        $cmd.Dispose()
        $db.Dispose()
    }
}

function Test-ManagedConnection([bool]$ReadOnly) {
    $settings = [System.Data.Odbc.OdbcConnectionStringBuilder]::new()
    $settings.Driver = $Driver
    $settings['Database'] = $Database
    $settings['ReadOnly'] = [int]$ReadOnly
    $settings['StepAPI'] = $Step
    $settings['NoCreat'] = 1
    $settings['MultiStatements'] = 1
    $db = [System.Data.Odbc.OdbcConnection]::new($settings.ConnectionString)
    $cmd = $db.CreateCommand()
    try {
        $db.Open()
        $cmd.CommandText = 'PRAGMA application_id'
        Assert-ManagedResult ($cmd.ExecuteScalar() -eq 350042) 'fixture'
        if ($ReadOnly) {
            $cmd.CommandText = 'UPDATE parts SET name = NULL'
            try {
                $null = $cmd.ExecuteNonQuery()
                throw 'ReadOnly allowed a write'
            } catch [System.Data.Odbc.OdbcException] {
                $record = $_.Exception.Errors[0]
                Write-Host "ReadOnly $($record.SQLState) native $($record.NativeError)"
                if ($record.SQLState -ne '25006' -and $record.NativeError -ne 8) { throw }
            }
            $cmd.CommandText = 'SELECT count(*) FROM parts'
            Assert-ManagedResult ($cmd.ExecuteScalar() -eq 2) 'read-only row count'
            Test-IntegerExpressions $db
            return
        }

        $cmd.CommandText = 'SELECT sqlite_version()'
        $version = $cmd.ExecuteScalar()
        $parts = [version]$version
        $expected = '{0:D2}.{1:D2}.{2:D4}' -f $parts.Major, $parts.Minor, $parts.Build
        Write-Host "Driver $($db.Driver) ServerVersion $($db.ServerVersion) SQLite $version"
        Assert-ManagedResult ($db.ServerVersion -ceq $expected) 'SQL_DBMS_VER'
        $tables = $db.GetSchema('Tables').Select("TABLE_NAME = 'parts'")
        $cols = $db.GetSchema('Columns').Select("TABLE_NAME = 'parts'")
        Assert-ManagedResult ($tables.Length -eq 1 -and $cols.Length -eq 5) 'schema'
        Write-Host 'PASS GetSchema'

        $name = 'Резистор Ω 漢字'
        $notes = 'Ж漢Ω' * 3000 + 'END'
        $tx = $db.BeginTransaction()
        try {
            $cmd.Transaction = $tx
            $cmd.CommandText = 'INSERT INTO parts VALUES(?, ?, ?, ?, ?)'
            $cmd.Parameters.Add('id', [System.Data.Odbc.OdbcType]::Int).Value = 42
            $cmd.Parameters.Add('name', [System.Data.Odbc.OdbcType]::NVarChar, 150).Value = $name
            $cmd.Parameters.Add('code', [System.Data.Odbc.OdbcType]::BigInt).Value = [long]5000000000
            $cmd.Parameters.Add('data', [System.Data.Odbc.OdbcType]::VarBinary, 6).Value = [byte[]](1,0,2,13,255,0)
            $cmd.Parameters.Add('notes', [System.Data.Odbc.OdbcType]::NText, $notes.Length).Value = $notes
            $cmd.Prepare()
            Assert-ManagedResult ($cmd.ExecuteNonQuery() -eq 1) 'insert'
            $cmd.Parameters[0].Value = 43
            $cmd.Parameters[1].Value = ''
            $cmd.Parameters[2].Value = [long]-5000000000
            $cmd.Parameters[3].Value = [DBNull]::Value
            $cmd.Parameters[4].Value = [DBNull]::Value
            Assert-ManagedResult ($cmd.ExecuteNonQuery() -eq 1) 'second insert'
            $tx.Commit()
        } finally { $tx.Dispose() }
        $cmd.Parameters.Clear()
        $tx = $db.BeginTransaction()
        try {
            $cmd.Transaction = $tx
            $cmd.CommandText = 'DELETE FROM parts WHERE id = 42'
            Assert-ManagedResult ($cmd.ExecuteNonQuery() -eq 1) 'delete'
            $tx.Rollback()
        } finally { $tx.Dispose() }
        $cmd.Transaction = $null
        Write-Host 'PASS prepared parameters, commit and rollback'

        $cmd.CommandText = 'SELECT * FROM parts ORDER BY id; SELECT count(*) FROM parts'
        $reader = $cmd.ExecuteReader()
        try {
            Assert-ManagedResult ($reader.Read() -and $reader.GetInt32(0) -eq 42) 'first row'
            Assert-ManagedResult ($reader.GetString(1) -ceq $name) 'Unicode name'
            Assert-ManagedResult ($reader.GetInt64(2) -eq 5000000000) 'BIGINT'
            Assert-ManagedResult ([BitConverter]::ToString($reader.GetValue(3)) -eq '01-00-02-0D-FF-00') 'BLOB'
            Assert-ManagedResult ($reader.GetString(4) -ceq $notes) 'long text'
            Assert-ManagedResult ($reader.Read() -and $reader.GetInt32(0) -eq 43) 'second row'
            Assert-ManagedResult ($reader.GetString(1).Length -eq 0) 'empty string'
            Assert-ManagedResult ($reader.GetInt64(2) -eq -5000000000) 'negative BIGINT'
            Assert-ManagedResult ($reader.IsDBNull(3) -and $reader.IsDBNull(4)) 'NULL'
            Assert-ManagedResult (!$reader.Read() -and $reader.NextResult()) 'NextResult'
            Assert-ManagedResult ($reader.Read() -and $reader.GetValue(0) -eq 2) 'count'
            Assert-ManagedResult (!$reader.Read() -and !$reader.NextResult()) 'end of results'
        } finally { $reader.Dispose() }
        Write-Host 'PASS typed reader, long Unicode, binary, NULL and NextResult'

        $cmd.CommandText = 'SELECT * FROM parts ORDER BY id'
        $adapter = [System.Data.Odbc.OdbcDataAdapter]::new($cmd)
        $table = [System.Data.DataTable]::new()
        try {
            Assert-ManagedResult ($adapter.Fill($table) -eq 2) 'adapter count'
            Assert-ManagedResult ($table.Rows[0]['notes'] -ceq $notes -and $table.Rows[1].IsNull('notes')) 'adapter text'
        } finally {
            $table.Dispose()
            $adapter.Dispose()
        }
        Write-Host 'PASS DataAdapter'
        Test-GeneratedCommands $db
    } finally {
        $cmd.Dispose()
        $db.Dispose()
    }
}

try {
    if (![Environment]::Is64BitProcess) { throw 'Use x64 PowerShell' }
    Write-Host "PowerShell $($PSVersionTable.PSVersion) StepAPI $Step"
    Write-Host ([System.Data.Odbc.OdbcConnection].Assembly.FullName)
    Test-ManagedConnection $false
    Test-ManagedConnection $true
    Test-ManagedTypes 0
    Test-ManagedTypes 1
    Write-Host 'PASS System.Data.Odbc'
} catch {
    Write-Host "FAIL $($_.Exception.GetBaseException().Message)"
    Write-Host $_.ScriptStackTrace
    exit 1
} finally { Stop-Transcript | Out-Null }
