param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ManifestHash,
    [switch]$Install,
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Candidate,
    [switch]$PortableOnly,
    [ValidateRange(-1,7)][int]$ExpectedComponents = -1,
    [ValidatePattern('^[0-9a-fA-F]{64}$')][string]$DocumentsHash,
    [ValidatePattern('^cis-[0-9a-f]{7,40}:[0-9a-f]{64}$')][string]$Previous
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
    if ($PortableOnly -and ($Install -or $DocumentsHash -or $ExpectedComponents -ge 0)) {
        throw 'PortableOnly cannot check or change the installation.'
    }
    Write-Host "Package $Candidate. Install=$($Install.IsPresent) PortableOnly=$($PortableOnly.IsPresent)"
    Import-Module (Join-Path $PSScriptRoot 'CisPackage.psm1') -Force
    $Target = Read-CisPackage -Directory $Pack -ManifestHash $ManifestHash
    $PreviousPackage = $null
    if ($Previous) {
        if (!$Install) { throw 'Previous requires Install.' }
        $Name, $Pin = $Previous -split ':'
        $PreviousPackage = Read-CisPackage -Directory (Join-Path $Root "packs\$Name") -ManifestHash $Pin
    }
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
        $State = Install-CisPackage -Package $Target -VerifyOnly:(-not $Install) -PreviousPackage $PreviousPackage
        $Docs = if ($DocumentsHash) {
            $Suite = Split-Path $PSScriptRoot -Leaf
            Join-Path $Root "acceptance\$Suite\DOCS.sha256"
        }
        $Audit = @{
            ExpectedComponents = $ExpectedComponents
            DocumentsManifest = $Docs
            DocumentsHash = $DocumentsHash
        }
        Test-CisComponents -State $State -Package $Target @Audit
        if ($State.Product.DbcCLI -eq 1) {
            $Cli = Join-Path $State.Product.InstallLocation 'cis-dbc.exe'
        }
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
