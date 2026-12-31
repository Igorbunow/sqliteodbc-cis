# The controller owns the log directory and, only for QueryTables, temporary User DSNs.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Blank', 'QueryTables')][string]$Scenario,
    [Parameter(Mandatory)][string]$ExcelPath,
    [ValidatePattern('^CIS_TEST_[a-f0-9]{16}$')][string]$Plain,
    [ValidatePattern('^CIS_TEST_[a-f0-9]{16}$')][string]$Fold,
    [ValidatePattern('^CIS_TEST_[a-f0-9]{16}$')][string]$Nfc
)

$ErrorActionPreference = 'Stop'
$log = Join-Path (Get-Location) 'import.log'
$clock = [Diagnostics.Stopwatch]::StartNew()
function Write-ImportLog([string]$Message) {
    $stamp = [datetime]::UtcNow.ToString('o')
    try {
        Add-Content -LiteralPath $log -Value "$stamp $($clock.ElapsedMilliseconds)ms $Message" -Encoding UTF8
    } catch {
        # A logging error must not skip workbook or COM cleanup.
        $script:failed = $true
        [Console]::Error.WriteLine("Cannot write $log. $Message. $($_.Exception.Message)")
    }
}

$script:failed = $false
function Release-ExcelObject($Object) {
    if ($null -ne $Object -and [Runtime.InteropServices.Marshal]::IsComObject($Object)) {
        try {
            [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($Object)
        } catch {
            $script:failed = $true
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
        Write-ImportLog "Refresh $Mode"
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

# Never adopt an existing process. Verify the PID belongs to our COM
# window, then let the parent open a read-only handle before any work.
function Confirm-ExcelProcess($Application, $Started) {
    [uint32]$excelId = 0
    $thread = [ExcelWindow]::GetWindowThreadProcessId([IntPtr]$Application.Hwnd, [ref]$excelId)
    $clients = [Diagnostics.Process]::GetProcessesByName('EXCEL')
    try {
        if (-not $thread -or $clients.Length -ne 1 -or $clients[0].Id -ne $excelId -or
            $clients[0].Path -ne $ExcelPath -or $clients[0].StartTime.ToUniversalTime() -lt $Started) {
            throw 'Cannot identify a new Excel process. No workbook will be opened or closed.'
        }
        $creation = $clients[0].StartTime.ToFileTimeUtc()
        Write-ImportLog "Excel $($Application.Version) build $($Application.Build) PID $excelId"
        $folder = (Get-Location).Path
        [IO.File]::WriteAllText((Join-Path $folder 'process.tmp'), "$excelId $creation", [Text.Encoding]::ASCII)
        [IO.File]::Move((Join-Path $folder 'process.tmp'), (Join-Path $folder 'process.txt'))
    } finally {
        foreach ($client in $clients) { $client.Dispose() }
    }
}

if ($Scenario -eq 'QueryTables' -and (-not $Plain -or -not $Fold -or -not $Nfc)) {
    throw 'Missing temporary DSNs.'
}
Write-ImportLog "PowerShell PID $PID starting $Scenario"
if ($script:failed) { throw 'Cannot start the Excel log.' }
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ExcelWindow {
    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
}
'@

$excel = $books = $book = $null
$owned = $false
try {
    if ([Diagnostics.Process]::GetProcessesByName('EXCEL').Length) {
        throw 'Save your work and close Excel, then retry. Existing Excel was left untouched.'
    }
    $started = [datetime]::UtcNow
    $excel = New-Object -ComObject Excel.Application
    Confirm-ExcelProcess $excel $started
    $books = $excel.Workbooks
    if ($books.Count -ne 0) { throw 'An unexpected workbook is open. Excel was left running.' }
    $owned = $true
    $folder = (Get-Location).Path
    $wait = [Diagnostics.Stopwatch]::StartNew()
    while (-not [IO.File]::Exists((Join-Path $folder 'observing'))) {
        if ($wait.ElapsedMilliseconds -ge 10000) { throw 'Controller did not start observing Excel.' }
        Start-Sleep -Milliseconds 50
    }
    $excel.EnableEvents = $false
    $book = $books.Add(-4167) # xlWBATWorksheet
    Write-ImportLog 'Test workbook opened'
    if ($Scenario -eq 'QueryTables') {
        foreach ($mode in 'Plain', 'Fold', 'Nfc') {
            try {
                Import-Catalog $book $mode (Get-Variable -Name $mode -ValueOnly)
            } catch {
                $script:failed = $true
                Write-ImportLog "FAIL $mode $($_.Exception.Message)"
            }
        }
    }
} catch {
    Write-ImportLog "FAIL $($_.Exception.Message)"
    throw
} finally {
    try {
        if ($null -ne $book) {
            Write-ImportLog 'Calling Workbook.Close without saving'
            $book.Close($false)
            Write-ImportLog 'Workbook.Close returned'
        }
    } finally {
        Write-ImportLog 'Releasing workbook object'
        Release-ExcelObject $book
        try {
            if ($owned) {
                if ($books.Count -ne 0) {
                    $excel.EnableEvents = $true
                    $excel.Visible = $true
                    throw 'Another workbook is open. Excel was left running.'
                }
                Write-ImportLog 'Calling Excel.Quit'
                $excel.Quit()
                Write-ImportLog 'Excel.Quit returned'
            }
        } finally {
            Write-ImportLog 'Releasing Excel automation objects'
            Release-ExcelObject $books
            Release-ExcelObject $excel
            $book = $books = $excel = $null
            Write-ImportLog 'Released Excel automation objects'
        }
    }
}
if ($script:failed) { throw 'See import.log for import or COM cleanup failures.' }
# Do not wait for Excel inside the host that held its COM objects.
Write-ImportLog "Helper completed $Scenario"
