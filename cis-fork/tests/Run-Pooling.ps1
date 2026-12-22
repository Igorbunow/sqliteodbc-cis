# Run from a normal x64 Windows PowerShell. Only the temporary alias needs UAC.
param(
    [switch]$Refusals,
    [ValidatePattern('^(?:attr|cis)-[a-f0-9]{7,40}$')][string]$Package,
    [switch]$Attributes
)
$ErrorActionPreference = 'Stop'
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Path $Logs -Force | Out-Null
$Log = Join-Path $Logs ('pool-run-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
$Probe = Join-Path $PSScriptRoot 'test_manager_pool.py'
$Regression = Join-Path $PSScriptRoot 'test_legacy_handles.py'
$Compatibility = Join-Path $PSScriptRoot 'test_odbc38_compat.py'
$Helper = Join-Path $PSScriptRoot 'Pool-Registration.ps1'

function Invoke-TemporaryPoolProbe {
    $Token = [guid]::NewGuid().ToString('N')
    $Name = 'CIS_Pool_' + $Token
    $Stop = Join-Path $Logs ("stop-" + $Token)
    $Registry = [Microsoft.Win32.Registry]::LocalMachine
    $RootKey = 'SOFTWARE\ODBC\ODBCINST.INI'
    $AliasKey = "Registry::HKEY_LOCAL_MACHINE\$RootKey\$Name"
    $Drivers = $Registry.OpenSubKey("$RootKey\ODBC Drivers")
    $Admin = $null
    try {
        if ((Test-Path -LiteralPath $AliasKey) -or $Drivers.GetValueNames() -contains $Name) {
            throw 'Unexpected alias collision.'
        }
        Write-Host "No reuse with installed driver. Requesting UAC for $Name only."
        $Options = '-NoProfile -ExecutionPolicy Bypass -File "' + $Helper + '" -Token ' + $Token + ' -WatchPid ' + $PID
        if ($Package) { $Options += ' -Package ' + $Package }
        $Admin = Start-Process -FilePath "$PSHOME\powershell.exe" -Verb RunAs -ArgumentList $Options -PassThru
        [void]$Admin.Handle
        $Timer = [Diagnostics.Stopwatch]::StartNew()
        while ($Drivers.GetValue($Name) -ne 'Installed') {
            if ($Admin.HasExited -or $Timer.Elapsed.TotalSeconds -gt 30) { throw 'Alias unavailable.' }
            Start-Sleep -Milliseconds 200
        }
        py -3-64 -X utf8 $Probe @ProbeArgs --alias $Token | ForEach-Object { Write-Host $_ }
        $Code = $LASTEXITCODE
    } finally {
        try {
            if ($Admin) {
                New-Item -ItemType File -Path $Stop | Out-Null
                if (!$Admin.WaitForExit(15000)) { throw "Check registration log for $Token" }
                Remove-Item -LiteralPath $Stop
                if ($Admin.ExitCode -ne 0 -or (Test-Path -LiteralPath $AliasKey) -or
                    $Drivers.GetValueNames() -contains $Name) { throw "Check registration log for $Token" }
                Write-Host "PASS temporary registration removed $Name"
            }
        } finally { $Drivers.Close() }
    }
    return $Code
}

Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
try {
    if (![Environment]::Is64BitProcess) { throw 'Use x64 PowerShell.' }
    # A standalone pool probe can target an already accepted DLL. Its test
    # revision is not the package revision used by the full regression.
    $Pin = Join-Path $PSScriptRoot 'pool-package.txt'
    if (Test-Path -LiteralPath $Pin -PathType Leaf) {
        $Target = ([IO.File]::ReadAllText($Pin)).Trim()
        if ($Target -cnotmatch '\A(?:attr|cis)-[a-f0-9]{7,40}\z') { throw 'Invalid pool-package.txt.' }
        if ($Package -and $Package -cne $Target) { throw 'Package differs from pool-package.txt.' }
        $Package = $Target
    }
    if ($Package) {
        $Base = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
        $Manifest = Join-Path $Base "packs\$Package\SHA256SUMS"
        if (!(Test-Path -LiteralPath $Manifest -PathType Leaf)) { throw "Missing manifest $Manifest" }
        $Refusals = $true
        Write-Host "Pool test package $Package"
    } elseif ((Split-Path $PSScriptRoot -Leaf) -like 'pool-*') {
        throw 'Missing pool-package.txt. Restore the test package or specify -Package.'
    }
    $ProbeArgs = @('--refusals')
    if ($Attributes) { $ProbeArgs += '--attributes' }
    if ($Package) { $ProbeArgs += @('--package', $Package) }
    if (!$Refusals) {
        Write-Host 'Running ATTRIBUTES. Wait for completion.'
        py -3-64 -X utf8 $Regression | Where-Object { $_ -match '^(Log |PASS (pool |ATTRIBUTES|INVENTORY)|FAIL)' } |
            ForEach-Object { Write-Host $_ }
        if ($LASTEXITCODE -ne 0) { throw 'ATTRIBUTES failed. See attributes log.' }
        Write-Host 'Checking ODBC 3.8 and older application modes.'
        py -3-64 -X utf8 $Compatibility
        if ($LASTEXITCODE -ne 0) { throw 'ODBC 3.8 failed. See compat38 log.' }
    }
    Write-Host 'Checking 36 pool cases with files, memory and AttachAs.'
    $Result = @(py -3-64 -X utf8 $Probe @ProbeArgs)
    $Code = $LASTEXITCODE
    $Result | ForEach-Object { Write-Host $_ }
    if ($Code -eq 2) {
        # Python command-line errors also exit with 2.
        if ($Result -cnotcontains 'NO REUSE') { throw 'No completed pool measurement.' }
        $Code = Invoke-TemporaryPoolProbe
    }
    switch ($Code) {
        0 { Write-Host 'PASS pool isolation and reset refusals' }
        2 { Write-Host 'NO REUSE even with CPTimeout 60' }
        3 { Write-Host 'INHERITED SESSION STATE' }
        4 { Write-Host 'PARTIAL REUSE' }
        5 { Write-Host 'BLOCKED REUSE. The driver refused the old session but the manager did not reopen it.' }
        default { throw "Pool probe failed, code $Code" }
    }
    exit $Code
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    Stop-Transcript | Out-Null
    Write-Host "Log $Log"
}
