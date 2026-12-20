param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ManifestHash,
    [switch]$Install,
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Candidate,
    [switch]$PortableOnly
)
$ErrorActionPreference = 'Stop'
if (!$Candidate) { $Candidate = Split-Path $PSScriptRoot -Leaf }
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$Pack = Join-Path $Root "packs\$Candidate"
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $Logs -ItemType Directory -Force | Out-Null
$Log = Join-Path $Logs ('native-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null

function Test-Converter([string]$Cli) {
    Write-Host "Testing $Cli"
    & py -3-64 -X utf8 (Join-Path $PSScriptRoot 'test_dbc_bigint.py') $Cli
    if ($LASTEXITCODE -ne 0) { throw "CLI failed with code $LASTEXITCODE" }
}

try {
    if (-not [Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
    if ($Install -and $PortableOnly) { throw 'Choose one mode.' }
    Write-Host "Package $Candidate. Install=$($Install.IsPresent) PortableOnly=$($PortableOnly.IsPresent)"
    Import-Module (Join-Path $PSScriptRoot 'CisPackage.psm1') -Force
    $Target = Read-CisPackage -Directory $Pack -ManifestHash $ManifestHash
    $Expected = $Target.Files
    foreach ($Required in 'win32/cis-dbc.exe','cis-dbc.exe','cis-dbc-gui.exe','DBC.md','EXPAT-LICENSE.txt','sqlite3.exe') {
        if (!$Expected.ContainsKey($Required)) { throw "Missing manifest entry for $Required" }
    }
    $Cli = Join-Path $Pack 'cis-dbc.exe'
    Test-Converter (Join-Path $Pack 'win32\cis-dbc.exe')
    Test-Converter $Cli
    if ($PortableOnly) {
        Write-Host 'PASS portable DBC x86 and x64'
    } else {
        $State = Install-CisPackage -Package $Target -VerifyOnly:(-not $Install)
        if ($State.Driver.DriverODBCVer -ne '03.80') { throw 'Expected DriverODBCVer 03.80.' }
        $Dir = $State.Product.InstallLocation
        $Selection = $State.Product
        $Optional = @{
            'sqlite3.exe' = ($Selection.SQLiteCLI -eq 1)
            'cis-dbc.exe' = ($Selection.DbcCLI -eq 1)
            'cis-dbc-gui.exe' = ($Selection.DbcGUI -eq 1)
            'EXPAT-LICENSE.txt' = ($Selection.DbcCLI -eq 1 -or $Selection.DbcGUI -eq 1)
            'DBC.md' = ($Selection.DbcCLI -eq 1 -or $Selection.DbcGUI -eq 1)
        }
        foreach ($Name in $Optional.Keys) {
            $Path = Join-Path $Dir $Name
            if ((Test-Path -LiteralPath $Path) -ne $Optional[$Name]) { throw "Component mismatch for $Name" }
            if ($Optional[$Name]) { Assert-CisHash $Path $Expected[$Name] }
            Write-Host "Component $Name installed=$($Optional[$Name])"
        }
        if ($Optional['cis-dbc.exe']) { $Cli = Join-Path $Dir 'cis-dbc.exe' }
        & py -3-64 -X utf8 (Join-Path $PSScriptRoot 'test_cis_bigint.py') --verify-only $Candidate --converter $Cli
        if ($LASTEXITCODE -ne 0) { throw "ODBC test exited with code $LASTEXITCODE" }
        Write-Host 'PASS native DBC and installed components'
    }
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    Stop-Transcript | Out-Null
    Write-Host "Log $Log"
}
