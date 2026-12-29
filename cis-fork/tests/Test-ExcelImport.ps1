# The Python controller creates three private User DSNs and a fresh log directory.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^CIS_TEST_[a-f0-9]{16}$')][string]$Plain,
    [Parameter(Mandatory)][ValidatePattern('^CIS_TEST_[a-f0-9]{16}$')][string]$Fold,
    [Parameter(Mandatory)][ValidatePattern('^CIS_TEST_[a-f0-9]{16}$')][string]$Nfc,
    [Parameter(Mandatory)][string]$ExcelPath
)

$ErrorActionPreference = 'Stop'
$log = Join-Path (Get-Location) 'import.log'
function Write-ImportLog([string]$Message) {
    $stamp = [datetime]::UtcNow.ToString('o')
    Add-Content -LiteralPath $log -Value "$stamp $Message" -Encoding UTF8
}

# The helper runs in a private PowerShell process with its own Excel instance.
# Release each wrapper only after the last operation that needs it.
function Release-ExcelObject($Object) {
    if ($null -ne $Object -and [Runtime.InteropServices.Marshal]::IsComObject($Object)) {
        try {
            [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($Object)
        } catch {
            Write-ImportLog "FAIL releasing Excel object: $($_.Exception.Message)"
        }
    }
}

function Import-Catalog($Book, [string]$Mode, [string]$Dsn) {
    $sheets = $sheet = $tables = $anchor = $query = $result = $null
    try {
        $sheets = $Book.Worksheets
        $sheet = $sheets.Add()
        $sheet.Name = $Mode
        # Keep SQL ASCII, including the decomposed and precomposed Vietnamese e.
        $sql = "SELECT PartNumber,Description," +
               "CASE WHEN char(223) LIKE 'SS' THEN 'yes' ELSE 'no' END AS CaseHit," +
               "CASE WHEN char(234,803) LIKE char(7879) THEN 'yes' ELSE 'no' END AS ToneHit " +
               "FROM Component ORDER BY PartNumber"
        Write-ImportLog "$Mode $Dsn $sql"
        $tables = $sheet.QueryTables
        $anchor = $sheet.Range('A1')
        $query = $tables.Add("ODBC;DSN=$Dsn;ReadOnly=1;", $anchor, $sql)
        $query.BackgroundQuery = $false
        $query.RefreshOnFileOpen = $false
        $query.SavePassword = $false
        $query.FieldNames = $true
        if (-not $query.Refresh($false) -or $query.Refreshing -or $query.FetchedRowOverflow) {
            throw "Incomplete refresh for $Mode"
        }
        # Preserve the full range, including any field names, for the controller.
        $result = $query.ResultRange
        $values = $result.Value2
    } finally {
        Release-ExcelObject $result
        Release-ExcelObject $query
        Release-ExcelObject $anchor
        Release-ExcelObject $tables
        Release-ExcelObject $sheet
        Release-ExcelObject $sheets
    }
    if ($values.Rank -ne 2 -or $values.GetLength(1) -ne 4) {
        throw "Unexpected result dimensions for $Mode"
    }
    $rows = for ($i = $values.GetLowerBound(0); $i -le $values.GetUpperBound(0); $i++) {
        $j = $values.GetLowerBound(1)
        [PSCustomObject]@{
            PartNumber = $values[$i,$j]
            Description = $values[$i,($j+1)]
            CaseHit = $values[$i,($j+2)]
            ToneHit = $values[$i,($j+3)]
        }
    }
    $json = ConvertTo-Json -InputObject @($rows) -Depth 4
    [IO.File]::WriteAllText((Join-Path (Get-Location) "$Mode.json"), $json, [Text.Encoding]::UTF8)
    Write-ImportLog "READ $Mode $($values.GetLength(0)) raw rows in ResultRange"
}

$excel = $books = $book = $client = $null
Write-ImportLog "PowerShell PID $PID starting Excel"
try {
    if (Get-Process -Name EXCEL -ErrorAction SilentlyContinue) {
        throw 'Close Excel first. No existing Excel instance will be used.'
    }
    $excel = New-Object -ComObject Excel.Application
    $clients = @(Get-Process -Name EXCEL -ErrorAction Stop)
    if ($clients.Count -ne 1 -or $clients[0].Path -ne $ExcelPath) {
        throw 'Cannot confirm the expected Excel process.'
    }
    $client = $clients[0]
    Write-ImportLog "Excel $($excel.Version) build $($excel.Build) $($excel.OperatingSystem) PID $($client.Id)"
    $books = $excel.Workbooks
    if ($books.Count -ne 0) { throw 'Unexpected workbook at startup.' }
    $excel.DisplayAlerts = $false
    $excel.EnableEvents = $false
    $book = $books.Add(-4167) # xlWBATWorksheet
    foreach ($mode in 'Plain', 'Fold', 'Nfc') {
        try {
            Import-Catalog $book $mode (Get-Variable -Name $mode -ValueOnly)
        } catch {
            Write-ImportLog "FAIL $mode $($_.Exception.Message)"
        }
    }
} catch {
    Write-ImportLog "FAIL $($_.Exception.Message)"
    throw
} finally {
    try {
        if ($null -ne $book) {
            Write-ImportLog 'Closing test workbook without saving'
            $book.Close($false)
        }
    } finally {
        Release-ExcelObject $book
        try {
            if ($null -ne $excel) {
                if ($null -eq $books) { $books = $excel.Workbooks }
                if ($books.Count -ne 0) {
                    $excel.DisplayAlerts = $true
                    $excel.EnableEvents = $true
                    $excel.Visible = $true
                    throw 'Another workbook is open. Excel was left running.'
                }
                Write-ImportLog 'Calling Excel.Quit'
                $excel.Quit()
                Write-ImportLog 'Excel.Quit returned'
            }
        } finally {
            Release-ExcelObject $books
            Release-ExcelObject $excel
        }
    }
}
Write-ImportLog 'Released Excel automation objects'
if (-not $client.WaitForExit(15000)) {
    Write-ImportLog "FAIL Excel PID $($client.Id) still running after 15 seconds"
    throw 'Excel did not exit. No process was force-closed.'
}
Write-ImportLog "Excel PID $($client.Id) exited"
$client.Dispose()
if (Select-String -LiteralPath $log -Pattern '^\S+ FAIL ' -Quiet) { throw 'See import.log' }
Write-ImportLog 'PASS QueryTable refreshes and Excel shutdown'
