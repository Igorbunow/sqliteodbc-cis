# Run the local driver regression and the ODBC 3.8 tests without changing pooling.
$ErrorActionPreference = 'Stop'
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Path $Logs -Force | Out-Null
$Log = Join-Path $Logs ('attributes-run-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
try {
    if (![Environment]::Is64BitProcess) { throw 'Use x64 PowerShell.' }
    $Regression = Join-Path $PSScriptRoot 'test_legacy_handles.py'
    $Compatibility = Join-Path $PSScriptRoot 'test_odbc38_compat.py'
    Write-Host 'Running ATTRIBUTES. Wait for the ODBC 3.8 tests to finish.'
    py -3-64 -X utf8 $Regression |
        Where-Object { $_ -match '^(Log |PASS (SQLCancelHandle|EXPORTS|FUNCTIONS|INVENTORY|ATTRIBUTES)|FAIL)' } |
        ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) { throw 'ATTRIBUTES failed. See attributes log.' }
    py -3-64 -X utf8 $Compatibility
    if ($LASTEXITCODE -ne 0) { throw 'ODBC 3.8 failed. See compat38 log.' }
    Write-Host 'PASS ATTRIBUTES AND ODBC 3.8'
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    Stop-Transcript | Out-Null
    Write-Host "Log $Log"
}
