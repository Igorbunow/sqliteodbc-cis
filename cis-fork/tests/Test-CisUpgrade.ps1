# Exercise the real package checks with temporary files and simulated Windows
# registration and wizard results. No installer, registry writes or UAC.
$ErrorActionPreference = 'Stop'
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $Logs -ItemType Directory -Force | Out-Null
$Log = Join-Path $Logs ('upgrade-check-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
$Temp = Join-Path ([IO.Path]::GetTempPath()) ('CIS upgrade ' + [guid]::NewGuid())
try {
    $Module = Import-Module (Join-Path $PSScriptRoot 'CisPackage.psm1') -Force -PassThru
    & $Module {
        param($Root)
        $Dir = Join-Path $Root 'Program Files'
        New-Item -ItemType Directory -Path $Dir -Force | Out-Null
        $Dll = Join-Path $Dir 'sqlite3odbc-cis.dll'
        $Exe = Join-Path $Dir 'uninstall.exe'
        $Version = '0.2.0-alpha.356.test.cis.fixture'
        $Older = '0.2.0-alpha.354.test.cis.33ff17d'
        $Setup = "sqliteodbc-cis-win64-$Version.exe"
        $Installer = Join-Path $Root $Setup
        $Manifest = Join-Path $Root 'SHA256SUMS'
        $Source = Join-Path $Root 'sqlite3odbc-cis.dll'
        [IO.File]::WriteAllText($Source, 'new driver')
        [IO.File]::WriteAllText($Installer, 'installer')
        $SetupHash = (Get-FileHash -LiteralPath $Installer).Hash
        $DllHash = (Get-FileHash -LiteralPath $Source).Hash
        Set-Content -LiteralPath $Manifest -Encoding ASCII -Value @(
            "$SetupHash  $Setup", "$DllHash  sqlite3odbc-cis.dll"
        )
        $Pin = (Get-FileHash -LiteralPath $Manifest).Hash

        function Set-Registration([string]$Build) {
            [IO.File]::WriteAllText($Exe, 'uninstaller')
            [IO.File]::WriteAllText($Dll, 'new driver')
            $script:Registration = [pscustomobject]@{
                Listed = 'Installed'
                Driver = [pscustomobject]@{ Driver = $Dll; Setup = $Dll }
                Product = [pscustomobject]@{
                    DisplayName = 'SQLite3 ODBC CIS fork (x64)'
                    DisplayVersion = $Build
                    InstallLocation = $Dir
                    UninstallString = '"' + $Exe + '"'
                }
            }
        }
        function Get-CisState { $script:Registration }
        function Start-Sleep([int]$Milliseconds) {
            if ($Case -eq 'delayed') { $script:Registration = $null }
        }
        function Start-Process([string]$FilePath, [switch]$Wait, [switch]$PassThru, [string]$ArgumentList) {
            if (!$Wait -or !$PassThru) { throw 'Must wait for the wizard result' }
            if ($FilePath -eq $Exe) {
                if ($ArgumentList) { throw 'Unexpected uninstaller arguments' }
                $script:Calls += 'Uninstaller'
                if ($Case -eq 'cancel') { return @{ ExitCode = 1 } }
                if ($Case -notin 'delayed','stale') { $script:Registration = $null }
                if ($Case -ne 'locked') { [IO.File]::Delete($Dll) }
                [IO.File]::Delete($Exe)
                if ($Case -eq 'changed') { [IO.File]::WriteAllText($Installer, 'changed') }
            } else {
                $script:Calls += 'Installer'
                if ($FilePath -ne $Installer) { throw 'Wrong installer' }
                $Expected = if ($Mask -ge 0) { "/CISCOMPONENTS=$Mask" } else { '' }
                if ($ArgumentList -cne $Expected) { throw "Unexpected setup arguments [$ArgumentList]" }
                if ($Case -eq 'setup-cancel') { return @{ ExitCode = 1 } }
                if ($Case -ne 'no-result') { Set-Registration $Version }
            }
            return @{ ExitCode = 0 }
        }

        function Test-Case($Case, $Build, $Order, $ErrorPattern = '', [switch]$VerifyOnly, [int]$Mask = -1) {
            $script:Calls = @()
            $script:Registration = $null
            if ($Build) { Set-Registration $Build }
            if ($Mask -ge 0) {
                $Product = $script:Registration.Product
                if ($Mask -band 1) { $Product | Add-Member SQLiteCLI 1 }
                if ($Mask -band 2) { $Product | Add-Member DbcGUI 1 }
                if ($Mask -band 4) { $Product | Add-Member DbcCLI 1 }
            }
            $Hash = $Pin
            [IO.File]::WriteAllText($Installer, 'installer')
            switch ($Case) {
                'pin' { $Hash = '0' * 64 }
                'damaged' { [IO.File]::WriteAllText($Installer, 'damaged') }
                'partial' { $script:Registration.Product = $null }
                'wrong-path' { $script:Registration.Driver.Setup = $Exe }
                'arguments' { $script:Registration.Product.UninstallString += ' /S' }
                'missing' { [IO.File]::Delete($Exe) }
                'wrong-dll' { [IO.File]::WriteAllText($Dll, 'wrong driver') }
            }
            $Failure = ''
            try {
                $Package = Read-CisPackage -Directory $Root -ManifestHash $Hash
                $Result = Install-CisPackage -Package $Package -VerifyOnly:$VerifyOnly
                if ($Result.Product.DisplayVersion -ne $Version) { throw 'Wrong result version' }
            } catch {
                $Failure = $_.Exception.Message
            }
            if (($script:Calls -join ',') -ne $Order -or ($ErrorPattern -and $Failure -notmatch $ErrorPattern) -or
                (!$ErrorPattern -and $Failure)) {
                throw "Case $Case failed. Wizards [$script:Calls] error [$Failure]"
            }
            Write-Host "PASS case $Case [$Order]"
        }
        Test-Case fresh '' 'Installer'
        Test-Case upgrade $Older 'Uninstaller,Installer'
        foreach ($Selection in 0..7) {
            Test-Case "components-$Selection" '0.2.0-alpha.355.test.cis.40507e9' 'Uninstaller,Installer' -Mask $Selection
        }
        Test-Case delayed $Older 'Uninstaller,Installer'
        Test-Case same $Version ''
        Test-Case verify $Version '' -VerifyOnly
        Test-Case absent '' '' 'Install-CIS.ps1' -VerifyOnly
        Test-Case verify-old $Older '' 'Install-CIS.ps1' -VerifyOnly
        Test-Case cancel $Older 'Uninstaller' 'Uninstaller cancelled'
        Test-Case setup-cancel $Older 'Uninstaller,Installer' 'Installer cancelled'
        Test-Case locked $Older 'Uninstaller' 'incomplete'
        Test-Case stale $Older 'Uninstaller' 'incomplete'
        Test-Case no-result '' 'Installer' 'without registering'
        Test-Case partial $Older '' 'Incomplete'
        Test-Case wrong-path $Older '' 'do not match'
        Test-Case arguments $Older '' 'unexpected CIS uninstaller'
        Test-Case missing $Older '' 'Missing'
        Test-Case newer '0.2.0-alpha.1000' '' 'Not a newer'
        Test-Case older '0.2.0-alpha.99' 'Uninstaller,Installer'
        Test-Case series '0.1.0-alpha.1' '' 'Not a newer'
        Test-Case patch '0.2.0-alpha.356.1' '' 'Not a newer'
        Test-Case rebuild '0.2.0-alpha.356.test.other' '' 'Not a newer'
        Test-Case unknown 'unknown' '' 'Cannot order'
        Test-Case pin $Older '' 'SHA-256 mismatch'
        Test-Case damaged $Older '' 'SHA-256 mismatch'
        Test-Case changed $Older 'Uninstaller' 'SHA-256 mismatch'
        Test-Case wrong-dll $Version '' 'SHA-256 mismatch'

        # Model the files actually installed by NSIS, separately from its
        # initial selection. Omitted options have no registry value.
        $Docs = Join-Path $Root 'DOCS.sha256'
        $Mandatory = 'README.md','README-upstream.txt','license.terms','UNICODE-LICENSE.txt'
        $DocLines = foreach ($Name in $Mandatory) {
            $Path = Join-Path $Dir $Name
            [IO.File]::WriteAllText($Path, $Name)
            $Digest = (Get-FileHash -LiteralPath $Path).Hash
            "$Digest  $Name"
        }
        Set-Content -LiteralPath $Docs -Encoding ASCII -Value $DocLines
        $DocsHash = (Get-FileHash -LiteralPath $Docs).Hash
        $Package = Read-CisPackage -Directory $Root -ManifestHash $Pin
        $script:Calls = @()
        foreach ($Selection in 0..7) {
            Set-Registration $Version
            $script:Registration.Driver | Add-Member DriverODBCVer '03.80'
            $script:Registration.Driver | Add-Member UsageCount 1
            $State = Install-CisPackage -Package $Package -VerifyOnly
            $Files = @()
            if ($Selection -band 1) {
                $State.Product | Add-Member SQLiteCLI 1
                $Files += 'sqlite3.exe'
            }
            if ($Selection -band 2) {
                $State.Product | Add-Member DbcGUI 1
                $Files += 'cis-dbc-gui.exe'
            }
            if ($Selection -band 4) {
                $State.Product | Add-Member DbcCLI 1
                $Files += 'cis-dbc.exe'
            }
            if ($Selection -band 6) { $Files += 'DBC.md','EXPAT-LICENSE.txt' }
            foreach ($Name in $Files) {
                $Path = Join-Path $Dir $Name
                [IO.File]::WriteAllText($Path, $Name)
                $Package.Files[$Name] = (Get-FileHash -LiteralPath $Path).Hash
            }
            Test-CisComponents $State $Package $Selection $Docs $DocsHash
            foreach ($Name in $Files) { [IO.File]::Delete((Join-Path $Dir $Name)) }
        }
        function Test-Refusal($Case, $Pattern) {
            $Failure = ''
            try {
                Test-CisComponents $State $Package $Selection $Docs $DocsHash
            } catch {
                $Failure = $_.Exception.Message
            }
            if ($Failure -notmatch $Pattern) { throw "Case $Case failed [$Failure]" }
            Write-Host "PASS audit refusal $Case"
        }
        Test-Refusal missing-option 'Component mismatch'
        $Selection = 0
        Test-Refusal changed-selection 'Expected component selection'
        $State.Product.PSObject.Properties.Remove('SQLiteCLI')
        $State.Product.PSObject.Properties.Remove('DbcGUI')
        $State.Product.PSObject.Properties.Remove('DbcCLI')
        $Shell = Join-Path $Dir 'sqlite3.exe'
        [IO.File]::WriteAllText($Shell, 'stale')
        Test-Refusal stray-file 'Component mismatch'
        $State.Product | Add-Member SQLiteCLI '1'
        Test-Refusal flag-type 'Invalid component flag'
        $State.Product.SQLiteCLI = 1
        $Selection = 1
        Test-Refusal damaged-option 'SHA-256 mismatch'
        [IO.File]::WriteAllText((Join-Path $Dir 'README.md'), 'stale')
        Test-Refusal damaged-doc 'SHA-256 mismatch.*README.md'
        Set-Content -LiteralPath $Docs -Encoding ASCII -Value $DocLines[0]
        Test-Refusal unpinned-docs 'SHA-256 mismatch.*DOCS.sha256'
        $DocsHash = (Get-FileHash -LiteralPath $Docs).Hash
        Test-Refusal incomplete-docs 'Missing or conflicting'
        $State.Product.UninstallString += ' /S'
        Test-Refusal uninstaller 'unexpected CIS uninstaller'
        $State.Driver.UsageCount = 2
        Test-Refusal registration 'UsageCount'
        if ($script:Calls.Count) { throw 'Audit launched a wizard' }
    } $Temp
    Write-Host 'PASS CIS upgrade simulation'
} catch {
    Write-Host "FAIL $($_.Exception.Message)"
    exit 1
} finally {
    if (Test-Path -LiteralPath $Temp) { [IO.Directory]::Delete($Temp, $true) }
    Stop-Transcript | Out-Null
    Write-Host "Log $Log"
}
