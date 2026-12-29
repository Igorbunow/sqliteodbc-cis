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
    Add-Content -LiteralPath $log -Value $Message -Encoding UTF8
}

function Import-Catalog($Book, [string]$Mode, [string]$Dsn) {
    $sheet = $Book.Worksheets.Add()
    $sheet.Name = $Mode
    # Keep SQL ASCII, including the decomposed and precomposed Vietnamese e.
    $sql = "SELECT PartNumber,Description," +
           "CASE WHEN char(223) LIKE 'SS' THEN 'yes' ELSE 'no' END AS CaseHit," +
           "CASE WHEN char(234,803) LIKE char(7879) THEN 'yes' ELSE 'no' END AS ToneHit " +
           "FROM Component ORDER BY PartNumber"
    Write-ImportLog "$Mode $Dsn $sql"
    $query = $sheet.QueryTables.Add("ODBC;DSN=$Dsn;ReadOnly=1;", $sheet.Range('A1'), $sql)
    $query.BackgroundQuery = $false
    $query.RefreshOnFileOpen = $false
    $query.SavePassword = $false
    $query.FieldNames = $true
    if (-not $query.Refresh($false) -or $query.Refreshing -or $query.FetchedRowOverflow) {
        throw "Incomplete refresh for $Mode"
    }
    # Preserve the full range, including any field names, for the controller.
    $values = $query.ResultRange.Value2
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

$excel = $null
$book = $null
try {
    if (Get-Process -Name EXCEL -ErrorAction SilentlyContinue) {
        throw 'Close Excel first. No existing Excel instance will be used.'
    }
    $excel = New-Object -ComObject Excel.Application
    $clients = @(Get-Process -Name EXCEL -ErrorAction Stop)
    if ($clients.Count -ne 1 -or $clients[0].Path -ne $ExcelPath) {
        throw 'Cannot confirm the expected Excel process.'
    }
    Write-ImportLog "Excel $($excel.Version) build $($excel.Build) $($excel.OperatingSystem)"
    if ($excel.Workbooks.Count -ne 0) { throw 'Unexpected workbook at startup.' }
    $excel.DisplayAlerts = $false
    $excel.EnableEvents = $false
    $book = $excel.Workbooks.Add(-4167) # xlWBATWorksheet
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
        if ($null -ne $book) { $book.Close($false) }
    } finally {
        if ($null -ne $excel) {
            if ($excel.Workbooks.Count -eq 0) {
                $excel.Quit()
                Write-ImportLog 'Closed the test instance without saving.'
            } else {
                $excel.DisplayAlerts = $true
                $excel.EnableEvents = $true
                $excel.Visible = $true
                throw 'Another workbook is open. Excel was left running.'
            }
        }
    }
}
if (Select-String -LiteralPath $log -Pattern '^FAIL ' -Quiet) { throw 'See import.log' }
Write-ImportLog 'PASS QueryTable refreshes. The controller checks every cell.'
