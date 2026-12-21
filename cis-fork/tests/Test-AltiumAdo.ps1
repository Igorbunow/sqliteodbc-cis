# Read the disposable catalog through MSDASQL and optionally test rollback.
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^CIS_TEST_[0-9a-f]{16}$')][string]$Dsn,
    [Parameter(Mandatory=$true)][ValidatePattern('^\d{8}T\d{6}\.\d{6}Z$')][string]$Session,
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9A-F]{6}$')][string]$Token,
    [Parameter(Mandatory=$true)][string]$Description,
    [string]$CapacitorDescription,
    [switch]$Edit
)
$ErrorActionPreference = 'Stop'
$Log = Join-Path $PSScriptRoot "logs\$Session\ado.log"
$Writer = [IO.StreamWriter]::new($Log, $false, [Text.Encoding]::UTF8)
$Writer.AutoFlush = $true
$Connection = $null
$Rows = $null
$Status = 1
$Active = $false
try {
    if (![Environment]::Is64BitProcess) { throw 'Expected 64-bit PowerShell.' }
    $Connection = New-Object -ComObject ADODB.Connection
    $Connection.ConnectionTimeout = 10
    $Connection.CommandTimeout = 15
    $Connection.Open("Provider=MSDASQL;DSN=$Dsn;")
    $Writer.WriteLine("Connected via $($Connection.Provider) to $Dsn")
    $Tables = @()
    $Rows = $Connection.OpenSchema(20) # adSchemaTables
    while (!$Rows.EOF) {
        $Tables += [string]$Rows.Fields.Item('TABLE_NAME').Value
        $Rows.MoveNext()
    }
    $Rows.Close()
    $Writer.WriteLine("Tables $($Tables -join ', ')")
    if ($Tables -notcontains 'Resistors' -or $Tables -notcontains 'Capacitors') {
        throw 'Incomplete table catalog.'
    }
    $Issues = @()
    foreach ($Table in 'Resistors','Capacitors') {
        $Rows = $Connection.Execute("SELECT * FROM [$Table] ORDER BY [PartNumber]")
        $Count = 0
        $Found = $false
        while (!$Rows.EOF) {
            ++$Count
            $Key = [string]$Rows.Fields.Item('PartNumber').Value
            $Value = [string]$Rows.Fields.Item('PartValue').Value
            $Text = [string]$Rows.Fields.Item('Description').Value
            $Writer.WriteLine("$Table $Key $Value $Text")
            if ($Table -eq 'Resistors' -and $Key -ceq "R-$Token") {
                $Found = $true
                if ($Value -cne '47k' -or $Text -cne $Description) { $Issues += 'Resistor fields' }
            }
            if ($Table -eq 'Capacitors' -and $Key -ceq "C-$Token") {
                $Found = $true
                $Number = $Rows.Fields.Item('Integer64')
                $Code = [string]$Rows.Fields.Item('CodeText').Value
                $Digits = [string]$Number.Value
                $Writer.WriteLine("Integer64 type $($Number.Type) digits $Digits CodeText $Code")
                if ($Value -cne '100n' -or $Code -cne '9007199254740993' -or $Digits -cne $Code) {
                    $Issues += 'Capacitor fields'
                }
                if ($CapacitorDescription -and ($Text -cne $CapacitorDescription -or $Number.Type -ne 20)) {
                    $Issues += 'Committed capacitor description or native BIGINT type'
                }
            }
            $Rows.MoveNext()
        }
        $Rows.Close()
        if (!$Found -or $Count -ne 2) { $Issues += "$Table rows" }
    }
    if ($Issues.Count) { throw ($Issues -join ', ') }
    if ($Edit) {
        $Where = "WHERE [PartNumber]='R-$Token' AND [PartValue]='47k'"
        $Query = "SELECT [Description] FROM [Resistors] $Where"
        [void]$Connection.BeginTrans()
        $Active = $true
        [void]$Connection.Execute("UPDATE [Resistors] SET [Description]='ADO-$Token' $Where")
        $Rows = $Connection.Execute($Query)
        if ($Rows.EOF -or [string]$Rows.Fields.Item('Description').Value -cne "ADO-$Token") {
            throw 'ADO update did not change the test row.'
        }
        $Rows.Close()
        $Connection.RollbackTrans()
        $Active = $false
        $Rows = $Connection.Execute($Query)
        if ($Rows.EOF -or [string]$Rows.Fields.Item('Description').Value -cne $Description) {
            throw 'ADO rollback did not restore the test row.'
        }
        $Rows.Close()
        $Writer.WriteLine('PASS ADO update, readback and rollback')
    }
    $Writer.WriteLine('PASS MSDASQL')
    $Status = 0
} catch {
    $Writer.WriteLine("FAIL ADO $($_.Exception.Message) at line $($_.InvocationInfo.ScriptLineNumber)")
    if ($null -ne $Connection) {
        foreach ($Item in $Connection.Errors) {
            $Writer.WriteLine("SQLSTATE $($Item.SQLState) native $($Item.NativeError) $($Item.Description)")
        }
    }
} finally {
    try {
        if ($null -ne $Rows -and $Rows.State -eq 1) { $Rows.Close() }
        if ($Active) { $Connection.RollbackTrans() }
        if ($null -ne $Connection -and $Connection.State -eq 1) { $Connection.Close() }
    } finally {
        $Writer.Dispose()
    }
}
exit $Status
