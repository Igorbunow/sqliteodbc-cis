# Elevated helper. Own only the random alias and its one list entry.
[CmdletBinding(DefaultParameterSetName='Register')]
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-f0-9]{32}$')][string]$Token,
    [Parameter(Mandatory=$true,ParameterSetName='Register')]
    [ValidateRange(1,2147483647)][int]$WatchPid,
    [Parameter(ParameterSetName='Register')]
    [ValidatePattern('^(?:attr|cis)-[a-f0-9]{7,40}$')][string]$Package,
    [Parameter(Mandatory=$true,ParameterSetName='Cleanup')][switch]$Cleanup
)
$ErrorActionPreference = 'Stop'
$Name = 'CIS_Pool_' + $Token
$Logs = Join-Path $PSScriptRoot 'logs'
$Log = Join-Path $Logs ('registration-' + $Token + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
$RootKey = 'SOFTWARE\ODBC\ODBCINST.INI'
$Installed = 'SQLite3 ODBC Driver (CIS fork)'
$Machine = [Microsoft.Win32.Registry]::LocalMachine

function Remove-ProbeRegistration {
    $ParentKey = $Machine.OpenSubKey($RootKey, $true)
    $Drivers = $Machine.OpenSubKey("$RootKey\ODBC Drivers", $true)
    try {
        $Key = $ParentKey.OpenSubKey($Name)
        if (!$Key) {
            if ($Drivers.GetValue($Name)) { throw 'Orphan list entry, inspect manually.' }
            return
        }
        try {
            if ($Key.GetValue('CISPoolOwner') -cne $Token) { throw 'Alias ownership changed.' }
        } finally { $Key.Close() }
        if ($null -ne $Drivers.GetValue($Name)) {
            if ($Drivers.GetValue($Name) -cne 'Installed') { throw 'List entry changed.' }
            $Drivers.DeleteValue($Name)
        }
        $ParentKey.DeleteSubKey($Name)
        if ($ParentKey.GetSubKeyNames() -contains $Name -or $Drivers.GetValueNames() -contains $Name) {
            throw 'Alias still present.'
        }
        Write-Host "PASS removed $Name"
    } finally {
        $Drivers.Close()
        $ParentKey.Close()
    }
}

Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
try {
    if (![Environment]::Is64BitProcess) { throw 'Use x64 PowerShell.' }
    if ($Cleanup) {
        Remove-ProbeRegistration
    } else {
        $ParentProcess = Get-Process -Id $WatchPid
        $DriverKey = $Machine.OpenSubKey("$RootKey\$Installed")
        try {
            $Dll = $DriverKey.GetValue('Driver')
            if ($DriverKey.GetValue('DriverODBCVer') -ne '03.80') { throw 'Wrong driver version.' }
        } finally { $DriverKey.Close() }
        $Base = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
        $Candidate = Split-Path $PSScriptRoot -Leaf
        if ($Package) { $Candidate = $Package }
        $Manifest = Join-Path $Base "packs\$Candidate\SHA256SUMS"
        $Hash = (Get-FileHash -LiteralPath $Dll -Algorithm SHA256).Hash
        if ((Split-Path $Dll -Leaf) -ne 'sqlite3odbc-cis.dll' -or
            (Get-Content -LiteralPath $Manifest) -notcontains "$Hash  sqlite3odbc-cis.dll") {
            throw 'Installed DLL does not match package.'
        }
        $Drivers = $Machine.OpenSubKey("$RootKey\ODBC Drivers", $true)
        $Owned = $false
        try {
            $AliasKey = "Registry::HKEY_LOCAL_MACHINE\$RootKey\$Name"
            if ((Test-Path -LiteralPath $AliasKey) -or $Drivers.GetValueNames() -contains $Name) {
                throw 'Name already taken.'
            }
            New-Item -Path $AliasKey -ErrorAction Stop | Out-Null
            $Key = $Machine.OpenSubKey("$RootKey\$Name", $true)
            try {
                $Key.SetValue('CISPoolOwner', $Token)
                $Owned = $true
                $Key.SetValue('Driver', $Dll)
                $Key.SetValue('Setup', $Dll)
                $Key.SetValue('DriverODBCVer', '03.80')
                $Key.SetValue('CPTimeout', '60')
                $Key.SetValue('UsageCount', 1, [Microsoft.Win32.RegistryValueKind]::DWord)
            } finally { $Key.Close() }
            $Drivers.SetValue($Name, 'Installed')
            Write-Host "READY $Name CPTimeout 60"
            $Stop = Join-Path $Logs ("stop-" + $Token)
            $Timer = [Diagnostics.Stopwatch]::StartNew()
            while (!$ParentProcess.HasExited -and $Timer.Elapsed.TotalSeconds -lt 420 -and
                   !(Test-Path -LiteralPath $Stop)) {
                Start-Sleep -Milliseconds 250
            }
        } finally {
            $Drivers.Close()
            if ($Owned) { Remove-ProbeRegistration }
        }
    }
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    Stop-Transcript | Out-Null
}
