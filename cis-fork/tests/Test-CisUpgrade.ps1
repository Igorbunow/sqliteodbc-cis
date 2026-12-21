# Exercise the real package checks with temporary files and simulated Windows
# registration and wizard results. Optionally preview an upgrade from a
# verified installed build. No installer, registry writes or UAC.
[CmdletBinding(DefaultParameterSetName='Simulation')]
param(
    [Parameter(Mandatory=$true,ParameterSetName='Preview')]
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Candidate,
    [Parameter(Mandatory=$true,ParameterSetName='Preview')]
    [ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ManifestHash,
    [Parameter(Mandatory=$true,ParameterSetName='Preview')]
    [ValidatePattern('^[a-fA-F0-9]{64}$')][string]$DocumentsHash,
    [Parameter(Mandatory=$true,ParameterSetName='Preview')]
    [ValidateRange(0,7)][int]$ExpectedComponents,
    [Parameter(Mandatory=$true,ParameterSetName='Preview')]
    [string]$TargetVersion
)
$ErrorActionPreference = 'Stop'
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $Logs -ItemType Directory -Force | Out-Null
$Log = Join-Path $Logs ('upgrade-check-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
$Temp = Join-Path ([IO.Path]::GetTempPath()) ('CIS upgrade ' + [guid]::NewGuid())
try {
    $Module = Import-Module (Join-Path $PSScriptRoot 'CisPackage.psm1') -Force -PassThru
    if ($PSCmdlet.ParameterSetName -eq 'Preview') {
        Write-Host 'Checking the installed package. No wizard will run.'
        $Station = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
        $Suite = Split-Path $PSScriptRoot -Leaf
        $Current = Read-CisPackage (Join-Path $Station "packs\$Candidate") $ManifestHash
        $State = Install-CisPackage -Package $Current -VerifyOnly
        $Docs = Join-Path $Station "acceptance\$Suite\DOCS.sha256"
        Test-CisComponents $State $Current $ExpectedComponents $Docs $DocumentsHash
        $Plan = & $Module {
            param($Installed, $Target)
            Get-CisUpgradePlan $Installed $Target
        } $State $TargetVersion
        if ($Plan.Components -ne $ExpectedComponents) { throw 'Unexpected planned component selection.' }
        Write-Host "PASS upgrade preview $($Current.Version) to $TargetVersion components $($Plan.Components)"
    }
    Write-Host 'Simulating wizards using temporary files only.'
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
                'bad-flag' { $script:Registration.Product.DbcCLI = '1' }
                'missing' { [IO.File]::Delete($Exe) }
                'wrong-dll' { [IO.File]::WriteAllText($Dll, 'wrong driver') }
            }
            $Failure = ''
            try {
                $Package = Read-CisPackage -Directory $Root -ManifestHash $Hash
                $Recovery = $null
                if ($Case -like 'pinned-*') {
                    $Recovery = [pscustomobject]@{
                        Version = $Build
                        Files = @{ 'sqlite3odbc-cis.dll' = $DllHash }
                        Installer = $Installer
                        InstallerHash = $SetupHash
                    }
                    switch ($Case) {
                        'pinned-version' { $Recovery.Version = '0.2.1' }
                        'pinned-dll' { $Recovery.Files['sqlite3odbc-cis.dll'] = '0' * 64 }
                        'pinned-setup' { $Recovery.InstallerHash = '0' * 64 }
                    }
                }
                $Result = Install-CisPackage -Package $Package -VerifyOnly:$VerifyOnly -PreviousPackage $Recovery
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
        Test-Case pinned-absent '' '' 'pinned previous'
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

        # Exercise the real manifest reader and installation decision at the
        # alpha, RC and final release boundaries. All installer files here still contain dummy text.
        function Test-Transition($Name, $From, $Version, $Order, $Pattern = '', [int]$Mask = 7) {
            $Setup = "sqliteodbc-cis-win64-$Version.exe"
            $Installer = Join-Path $Root $Setup
            Set-Content -LiteralPath $Manifest -Encoding ASCII -Value @(
                "$SetupHash  $Setup", "$DllHash  sqlite3odbc-cis.dll"
            )
            $Pin = (Get-FileHash -LiteralPath $Manifest).Hash
            Test-Case $Name $From $Order $Pattern -Mask $Mask
        }
        $Alpha = '0.2.0-alpha.375.test.cis.88c22a8'
        $Rc = '0.2.0-rc.1.test.cis.fixture'
        foreach ($Selection in 0..7) {
            Test-Transition "alpha-rc-$Selection" $Alpha $Rc 'Uninstaller,Installer' -Mask $Selection
        }
        Test-Transition alpha-rc $Alpha '0.2.0-rc.1' 'Uninstaller,Installer'
        Test-Transition rc-same $Rc $Rc ''
        Test-Transition rc-rebuild $Rc '0.2.0-rc.1.test.other' '' 'Not a newer'
        Test-Transition rc-to-alpha $Rc '0.2.0-alpha.999' '' 'Not a newer'
        Test-Transition rc-next $Rc '0.2.0-rc.2' 'Uninstaller,Installer' -Mask 0
        Test-Transition rc-patch $Rc '0.2.0-rc.1.1' 'Uninstaller,Installer' -Mask 3
        Test-Transition bad-flag $Alpha $Rc '' 'Invalid component flag'
        Test-Transition rc-numeric '0.2.0-rc.9' '0.2.0-rc.10' 'Uninstaller,Installer' -Mask 5
        Test-Transition rc-downgrade '0.2.0-rc.10' '0.2.0-rc.9' '' 'Not a newer'
        Test-Transition rc-series $Rc '0.3.0-rc.2' '' 'Not a newer'
        $Final = '0.2.0'
        foreach ($Selection in 0..7) {
            Test-Transition "rc-final-$Selection" $Rc $Final 'Uninstaller,Installer' -Mask $Selection
        }
        Test-Transition alpha-final $Alpha $Final 'Uninstaller,Installer' -Mask 3
        Test-Transition rc-final-patch '0.2.0-rc.10.2' $Final 'Uninstaller,Installer'
        Test-Transition final-same $Final $Final ''
        Test-Transition wrong-dll $Final $Final '' 'SHA-256 mismatch'
        Test-Transition final-rc $Final $Rc '' 'Not a newer'
        Test-Transition final-alpha $Final $Alpha '' 'Not a newer'
        Test-Transition final-series $Rc '0.2.1' '' 'Not a newer'
        Test-Transition final-next $Final '0.2.1' '' 'Not a newer'
        $Next = '0.3.0-alpha.1'
        Test-Transition unpinned $Final $Next '' 'Not a newer'
        Test-Transition pinned-preview $Rc $Next '' 'Not a newer'
        Test-Transition pinned-back '0.3.0' $Final '' 'Not a newer'
        Test-Transition pinned-version $Final $Next '' 'pinned recovery'
        Test-Transition pinned-dll $Final $Next '' 'SHA-256 mismatch'
        Test-Transition pinned-setup $Final $Next '' 'SHA-256 mismatch'
        Test-Transition pinned-release $Final $Next 'Uninstaller,Installer' -Mask 5
        Test-Transition next-alpha $Next '0.3.0-alpha.2' 'Uninstaller,Installer' -Mask 2
        Test-Transition next-same $Next $Next ''
        Test-Transition final-label $Rc '0.2.0.test.cis.fixture' '' 'Cannot order'
        Test-Transition final-patch $Rc '0.2.0.1' '' 'Cannot order'
        Test-Transition final-invalid $Rc '0.2.00' '' 'Cannot order'
        Test-Transition unknown-stage $Alpha '0.2.0-beta.1' '' 'Cannot order'
        Test-Transition malformed-rc $Alpha '0.2.0-rc.1.test..bad' '' 'Cannot order'
        Test-Transition rc-old $Older $Rc 'Uninstaller,Installer' -Mask -1
        Test-Transition cancel $Alpha $Rc 'Uninstaller' 'Uninstaller cancelled'
        Test-Transition setup-cancel $Alpha $Rc 'Uninstaller,Installer' 'Installer cancelled'
        # Simulate the operator explicitly choosing the previous pinned package
        # after a cancelled setup. No component flags survive removal.
        if ($null -ne (Get-CisState) -or (Test-Path -LiteralPath $Dll) -or (Test-Path -LiteralPath $Exe)) {
            throw 'Expected no installation after completed removal and cancelled setup.'
        }
        $Version = $Alpha
        $Installer = Join-Path $Root "sqliteodbc-cis-win64-$Alpha.exe"
        [IO.File]::WriteAllText($Installer, 'installer')
        Set-Content -LiteralPath $Manifest -Encoding ASCII -Value @(
            "$SetupHash  sqliteodbc-cis-win64-$Alpha.exe", "$DllHash  sqlite3odbc-cis.dll"
        )
        $Restore = Read-CisPackage $Root (Get-FileHash -LiteralPath $Manifest).Hash
        $Mask = -1
        $script:Calls = @()
        $Restored = Install-CisPackage -Package $Restore
        if (($script:Calls -join ',') -ne 'Installer' -or $Restored.Product.DisplayVersion -ne $Alpha) {
            throw 'Expected a fresh installation of the previous package.'
        }
        Write-Host 'PASS manual recovery simulation after cancelled RC setup'
        Test-Transition changed $Alpha $Rc 'Uninstaller' 'SHA-256 mismatch'
        Test-Transition damaged $Alpha $Rc '' 'SHA-256 mismatch'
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
