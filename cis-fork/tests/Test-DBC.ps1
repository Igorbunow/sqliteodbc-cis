param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ManifestHash,
    [switch]$Install,
    [switch]$PortableOnly
)
$ErrorActionPreference = 'Stop'
$Candidate = Split-Path $PSScriptRoot -Leaf
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$Pack = Join-Path $Root "packs\$Candidate"
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $Logs -ItemType Directory -Force | Out-Null
$Log = Join-Path $Logs ('native-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null

function Assert-FileHash([string]$Path, [string]$Digest) {
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Digest) {
        throw "SHA-256 mismatch for $Path"
    }
}

function Test-Converter([string]$Cli) {
    Write-Host "Testing $Cli"
    & py -3-64 -X utf8 (Join-Path $PSScriptRoot 'test_dbc_bigint.py') $Cli
    if ($LASTEXITCODE -ne 0) { throw "CLI failed with code $LASTEXITCODE" }
}

try {
    if (-not [Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
    if ($Install -and $PortableOnly) { throw 'Choose one mode.' }
    $Manifest = Join-Path $Pack 'SHA256SUMS'
    Assert-FileHash $Manifest $ManifestHash
    $Expected = @{}
    foreach ($Line in Get-Content -LiteralPath $Manifest) {
        if ($Line -notmatch '^([a-f0-9]{64})  ((?:win32/)?[a-z0-9_.-]+)$') { throw 'Invalid manifest.' }
        $Name = $Matches[2]
        $Expected.Add($Name, $Matches[1])
        Assert-FileHash (Join-Path $Pack $Name) $Expected[$Name]
    }
    Write-Host 'PASS package hashes'
    $Cli = Join-Path $Pack 'cis-dbc.exe'
    Test-Converter (Join-Path $Pack 'win32\cis-dbc.exe')
    Test-Converter $Cli
    if ($PortableOnly) {
        Write-Host 'PASS portable DBC x86 and x64'
    } else {
        if ($Install) {
            $Setup = @($Expected.Keys | Where-Object { $_ -like 'sqliteodbc-cis-win64-*.exe' })
            if ($Setup.Count -ne 1) { throw 'Expected one driver installer.' }
            $Process = Start-Process -FilePath (Join-Path $Pack $Setup[0]) -Wait -PassThru
            if ($Process.ExitCode -ne 0) { throw "Installer exited with code $($Process.ExitCode)" }
        }
        $Reg = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)'
        if ($Reg.DriverODBCVer -ne '03.80') { throw 'Expected DriverODBCVer 03.80.' }
        $Dir = Split-Path $Reg.Driver -Parent
        Assert-FileHash $Reg.Driver $Expected['sqlite3odbc-cis.dll']
        Write-Host "PASS installed DLL SHA256 $($Expected['sqlite3odbc-cis.dll'])"
        $Selection = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS-x64'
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
            if ($Optional[$Name]) { Assert-FileHash $Path $Expected[$Name] }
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
