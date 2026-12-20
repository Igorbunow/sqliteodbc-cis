# Run driver, ODBC 3.8 and managed client tests without changing pooling.
param([switch]$SharedWriters)

$ErrorActionPreference = 'Stop'
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Path $Logs -Force | Out-Null
$Log = Join-Path $Logs ('attributes-run-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
try {
    if (![Environment]::Is64BitProcess) { throw 'Use x64 PowerShell.' }
    if ($SharedWriters) {
        $Isolation = Join-Path $PSScriptRoot 'test_async_isolation.py'
        $Package = Split-Path -Path $PSScriptRoot -Leaf
        py -3-64 -X utf8 $Isolation --package $Package --shared-writers
        if ($LASTEXITCODE -ne 0) { throw 'Shared writer checks failed or incomplete. See isolation log.' }
    }
    $Regression = Join-Path $PSScriptRoot 'test_legacy_handles.py'
    $Compatibility = Join-Path $PSScriptRoot 'test_odbc38_compat.py'
    $Managed = Join-Path $PSScriptRoot 'test_managed_odbc.py'
    Write-Host 'Running ATTRIBUTES. Wait for the ODBC 3.8 and managed client tests to finish.'
    py -3-64 -X utf8 $Regression |
        Where-Object { $_ -match '^(Log |PASS (SQLCancelHandle|EXPORTS|FUNCTIONS|INVENTORY|ATTRIBUTES)|FAIL)' } |
        ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) { throw 'ATTRIBUTES failed. See attributes log.' }
    py -3-64 -X utf8 $Compatibility
    if ($LASTEXITCODE -ne 0) { throw 'ODBC 3.8 failed. See compat38 log.' }
    py -3-64 -X utf8 $Managed
    if ($LASTEXITCODE -ne 0) { throw 'System.Data.Odbc failed. See managed and provider logs.' }
    Write-Host 'PASS ATTRIBUTES, ODBC 3.8 AND MANAGED ODBC'
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    Stop-Transcript | Out-Null
    Write-Host "Log $Log"
}
