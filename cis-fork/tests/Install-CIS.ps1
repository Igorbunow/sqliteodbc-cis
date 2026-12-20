# Install or upgrade the x64 CIS driver. A matching build is only verified.
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ManifestHash,
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Package,
    [switch]$VerifyOnly
)

$ErrorActionPreference = 'Stop'
if (!$Package) { $Package = Split-Path $PSScriptRoot -Leaf }
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $Logs -ItemType Directory -Force | Out-Null
$Log = Join-Path $Logs ('install-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
try {
    Write-Host "Package $Package. VerifyOnly=$($VerifyOnly.IsPresent)"
    if (![Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
    Import-Module (Join-Path $PSScriptRoot 'CisPackage.psm1') -Force
    $Target = Read-CisPackage -Directory (Join-Path $Root "packs\$Package") -ManifestHash $ManifestHash
    $State = Install-CisPackage -Package $Target -VerifyOnly:$VerifyOnly
    Write-Host "PASS CIS x64 $($State.Product.DisplayVersion) ODBC $($State.Driver.DriverODBCVer)"
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    Stop-Transcript | Out-Null
    Write-Host "Log $Log"
}
