# Shared by the Windows x64 acceptance runners. Never modify registrations here.
$ErrorActionPreference = 'Stop'
$DriverName = 'SQLite3 ODBC Driver (CIS fork)'
$OdbcRoot = 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI'
$UninstallKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS-x64'

function Assert-CisHash([string]$Path, [string]$Digest) {
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Digest) {
        throw "SHA-256 mismatch for $Path"
    }
}

# Pin the manifest before trusting file names. Validate the complete package
# before asking Windows to remove any installed driver.
function Read-CisPackage {
    param(
        [Parameter(Mandatory=$true)][string]$Directory,
        [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ManifestHash
    )
    $Manifest = Join-Path $Directory 'SHA256SUMS'
    Assert-CisHash $Manifest $ManifestHash
    $Files = @{}
    foreach ($Line in Get-Content -LiteralPath $Manifest) {
        if ($Line -notmatch '^([a-f0-9]{64})  ((?:win32/)?[a-z0-9_][a-z0-9_.-]*)$') {
            throw 'Invalid manifest entry.'
        }
        $Name = $Matches[2]
        $Files.Add($Name, $Matches[1])
        Assert-CisHash (Join-Path $Directory $Name) $Files[$Name]
    }
    $Setups = @($Files.Keys | Where-Object { $_ -like 'sqliteodbc-cis-win64-*.exe' })
    if ($Setups.Count -ne 1 -or !$Files.ContainsKey('sqlite3odbc-cis.dll')) {
        throw 'Expected one driver installer and the CIS DLL.'
    }
    $Setup = $Setups[0]
    if ($Setup -notmatch '^sqliteodbc-cis-win64-(.+)\.exe$') { throw 'Missing installer version.' }
    $Version = $Matches[1]
    Write-Host "PASS package hashes. Target $Version"
    [pscustomobject]@{
        Version = $Version
        Files = $Files
        Installer = Join-Path $Directory $Setup
        InstallerHash = $Files[$Setup]
    }
}

function Get-CisState {
    if (!(Get-PSDrive -Name HKLM -PSProvider Registry -ErrorAction SilentlyContinue)) {
        throw 'The Windows registry is unavailable. Registration cannot be checked.'
    }
    $DriverKey = "$OdbcRoot\$DriverName"
    $ListKey = "$OdbcRoot\ODBC Drivers"
    $Driver = if (Test-Path -LiteralPath $DriverKey) { Get-ItemProperty -LiteralPath $DriverKey }
    $Product = if (Test-Path -LiteralPath $UninstallKey) { Get-ItemProperty -LiteralPath $UninstallKey }
    $Listed = if (Test-Path -LiteralPath $ListKey) { (Get-ItemProperty -LiteralPath $ListKey).$DriverName }
    if ($null -ne $Driver -or $null -ne $Product -or $null -ne $Listed) {
        [pscustomobject]@{ Driver = $Driver; Product = $Product; Listed = $Listed }
    }
}

function Get-CisRegistration {
    $State = Get-CisState
    if ($null -eq $State) { return }
    $Product = $State.Product
    $Dir = $Product.InstallLocation
    if ($State.Listed -ne 'Installed' -or $Product.DisplayName -ne 'SQLite3 ODBC CIS fork (x64)' -or
        !$Product.DisplayVersion -or !$Dir -or $Dir -match '^[\\/]{2}' -or
        ![IO.Path]::IsPathRooted($Dir) -or [IO.Path]::GetFullPath($Dir) -ne $Dir) {
        throw 'Incomplete or unexpected CIS x64 registration. Check Installed apps and 64-bit ODBC Drivers.'
    }
    $Dll = Join-Path $Dir 'sqlite3odbc-cis.dll'
    if ($State.Driver.Driver -ne $Dll -or $State.Driver.Setup -ne $Dll -or
        !(Test-Path -LiteralPath $Dll -PathType Leaf)) {
        throw 'The CIS driver registration and its installation directory do not match.'
    }
    Write-Host "Registered CIS x64 $($Product.DisplayVersion) in $Dir"
    return $State
}

function Get-CisVersionOrder([string]$Version) {
    # A bare release follows every preview of exactly the same base version.
    if ($Version -match '\A(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}\z') {
        return [pscustomobject]@{ Base = [version]$Version; Order = [version]'2.0.0' }
    }
    # A build label identifies an artifact but never establishes upgrade order.
    if ($Version -notmatch '\A([0-9]+\.[0-9]+\.[0-9]+)-(alpha|rc)\.([0-9]+)(?:\.([0-9]+))?(?:\.test(?:\.[a-z0-9-]+)+)?\z') {
        throw "Cannot order CIS version $Version. Automatic removal refused."
    }
    $Stage = if ($Matches[2] -eq 'rc') { 1 } else { 0 }
    [pscustomobject]@{
        Base = [version]$Matches[1]
        Order = [version]::new($Stage, [int]$Matches[3], [int]$Matches[4])
    }
}

function Start-CisWizard([string]$Path, [string]$Action, [int]$Components = -1) {
    Write-Host "Starting $Action $Path"
    if ($Components -ge 0) {
        Write-Host "Initial component selection $Components (SQLiteCLI=1, DbcGUI=2, DbcCLI=4)"
        $Process = Start-Process -FilePath $Path -ArgumentList "/CISCOMPONENTS=$Components" -Wait -PassThru
    } else {
        $Process = Start-Process -FilePath $Path -Wait -PassThru
    }
    Write-Host "$Action exit code $($Process.ExitCode)"
    if ($Process.ExitCode -ne 0) { throw "$Action cancelled or failed." }
}

function Get-CisComponentMask($Product) {
    $Mask = 0
    $Bits = @{ SQLiteCLI = 1; DbcGUI = 2; DbcCLI = 4 }
    foreach ($Flag in $Bits.Keys) {
        if ($null -eq $Product.$Flag) { continue }
        if ($Product.$Flag -isnot [int] -or $Product.$Flag -ne 1) { throw "Invalid component flag $Flag" }
        $Mask += $Bits[$Flag]
    }
    return $Mask
}

function Get-CisUpgradePlan($State, [string]$Target, $PreviousPackage) {
    $Product = $State.Product
    $Old = Get-CisVersionOrder $Product.DisplayVersion
    $New = Get-CisVersionOrder $Target
    # Crossing a release boundary requires the exact stable recovery kit.
    # A supplied pin is binding even for an upgrade within the same series.
    if ($Old.Base -gt $New.Base -or
        ($Old.Base -eq $New.Base -and $Old.Order -ge $New.Order) -or
        ($Old.Base -lt $New.Base -and (!$PreviousPackage -or $Old.Order -ne [version]'2.0.0'))) {
        throw 'Not a newer version in the same release series. Automatic removal refused.'
    }
    if ($PreviousPackage) {
        if ($PreviousPackage.Version -ne $Product.DisplayVersion) {
            throw 'Installed version differs from the pinned recovery package.'
        }
        Assert-CisHash $State.Driver.Driver $PreviousPackage.Files['sqlite3odbc-cis.dll']
        Assert-CisHash $PreviousPackage.Installer $PreviousPackage.InstallerHash
        Write-Host "PASS recovery installer and installed DLL for $($Product.DisplayVersion)"
    }
    # Only launch the exact installed program. Never evaluate a registry command.
    $Exe = Join-Path $Product.InstallLocation 'uninstall.exe'
    if ($Product.UninstallString -ne ('"' + $Exe + '"') -or
        !(Test-Path -LiteralPath $Exe -PathType Leaf)) {
        throw 'Missing or unexpected CIS uninstaller. No changes made.'
    }
    # Older installers always included sqlite3.exe and recorded no choices.
    # Since alpha.355 an absent flag means that component was deselected.
    $Components = -1
    # The sort key is stage (alpha 0, RC 1, release 2), sequence and patch.
    $Series = [version]'0.2.0'
    if (($Old.Base -gt $Series -or ($Old.Base -eq $Series -and $Old.Order -ge [version]'0.355.0')) -and
        ($New.Base -gt $Series -or ($New.Base -eq $Series -and $New.Order -ge [version]'0.356.0'))) {
        $Components = Get-CisComponentMask $Product
    }
    [pscustomobject]@{ Uninstaller = $Exe; Components = $Components }
}

function Remove-PreviousCis($State, [string]$Target, $PreviousPackage) {
    $Plan = Get-CisUpgradePlan $State $Target $PreviousPackage
    $Exe = $Plan.Uninstaller
    $Components = $Plan.Components
    if ($Components -ge 0) {
        Write-Host "Previous component selection $Components. You can change it in setup."
    }
    Write-Host 'Close all ODBC clients and installed CIS tools. Complete the CIS uninstall wizard to continue.'
    Write-Host 'After removal, finish the new installation to restore access through this driver.'
    Start-CisWizard $Exe 'Uninstaller'
    # NSIS can finish removal in a child process. Registry keys may disappear
    # at different times, so poll the raw state until all entries are gone.
    for ($Attempt = 0; $Attempt -lt 60; ++$Attempt) {
        if ($null -eq (Get-CisState) -and !(Test-Path -LiteralPath $State.Driver.Driver) -and
            !(Test-Path -LiteralPath $Exe)) {
            Write-Host 'PASS previous CIS version removed'
            return $Components
        }
        Start-Sleep -Milliseconds 500
    }
    throw 'Previous CIS removal was cancelled or incomplete. New installer not started.'
}

# Return the verified driver and component registration. Verification never
# launches a wizard. A matching build preserves the selected components.
function Install-CisPackage {
    param([Parameter(Mandatory=$true)]$Package, [switch]$VerifyOnly, $PreviousPackage)
    if (![Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
    $State = Get-CisRegistration
    if ($null -eq $State -or $State.Product.DisplayVersion -ne $Package.Version) {
        if ($VerifyOnly) {
            throw 'Requested CIS version is not installed. Run Install-CIS.ps1 or use Test-DBC.ps1 -Install.'
        }
        Assert-CisHash $Package.Installer $Package.InstallerHash
        $Components = -1
        if ($null -ne $State) {
            $Components = Remove-PreviousCis $State $Package.Version $PreviousPackage
            Assert-CisHash $Package.Installer $Package.InstallerHash
        } elseif ($PreviousPackage) {
            throw 'Expected the pinned previous installation. No changes made.'
        } else {
            Write-Host 'No CIS x64 installation found.'
        }
        Start-CisWizard $Package.Installer 'Installer' $Components
        $State = Get-CisRegistration
        if ($null -eq $State -or $State.Product.DisplayVersion -ne $Package.Version) {
            throw 'Installer finished without registering the requested CIS version.'
        }
    } else {
        Write-Host 'Requested version already registered. Checking installed files.'
    }
    Assert-CisHash $State.Driver.Driver $Package.Files['sqlite3odbc-cis.dll']
    Write-Host "PASS installed DLL SHA256 $($Package.Files['sqlite3odbc-cis.dll'])"
    return $State
}

# Audit the state returned by Install-CisPackage without executing any
# installed program. Earlier acceptance packages kept the four mandatory
# documents only inside NSIS. Use hashes from the matching build directory.
function Test-CisComponents {
    param(
        [Parameter(Mandatory=$true)]$State,
        [Parameter(Mandatory=$true)]$Package,
        [ValidateRange(-1,7)][int]$ExpectedComponents = -1,
        [string]$DocumentsManifest,
        [string]$DocumentsHash
    )
    $Product = $State.Product
    $Dir = $Product.InstallLocation
    if ($State.Driver.DriverODBCVer -ne '03.80' -or $State.Driver.UsageCount -ne 1) {
        throw 'Expected DriverODBCVer 03.80 and UsageCount 1.'
    }
    $Exe = Join-Path $Dir 'uninstall.exe'
    if ($Product.UninstallString -ne ('"' + $Exe + '"') -or
        !(Test-Path -LiteralPath $Exe -PathType Leaf) -or (Get-Item -LiteralPath $Exe).Length -eq 0) {
        throw 'Missing or unexpected CIS uninstaller.'
    }
    Write-Host 'PASS registration ODBC 03.80, UsageCount 1 and uninstaller path'

    $Required = 'README.md','README-upstream.txt','license.terms','UNICODE-LICENSE.txt'
    $Hashes = $Package.Files.Clone()
    if ($DocumentsHash -or $DocumentsManifest) {
        if (!$DocumentsManifest -or $DocumentsHash -notmatch '^[a-f0-9]{64}$') {
            throw 'Provide both the documents manifest and its SHA-256.'
        }
        Assert-CisHash $DocumentsManifest $DocumentsHash
        $Docs = @{}
        foreach ($Line in Get-Content -LiteralPath $DocumentsManifest) {
            if ($Line -notmatch '^([a-f0-9]{64})  (.+)$' -or $Matches[2] -notin $Required) {
                throw 'Unexpected documents manifest entry.'
            }
            $Docs.Add($Matches[2], $Matches[1])
        }
        foreach ($Name in $Required) {
            if (!$Docs.ContainsKey($Name) -or ($Hashes.ContainsKey($Name) -and $Hashes[$Name] -ne $Docs[$Name])) {
                throw "Missing or conflicting document hash for $Name"
            }
            $Hashes[$Name] = $Docs[$Name]
        }
    }
    foreach ($Name in $Required) {
        $Path = Join-Path $Dir $Name
        if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing document $Name" }
        if ($Hashes.ContainsKey($Name)) {
            Assert-CisHash $Path $Hashes[$Name]
            Write-Host "PASS document $Name SHA256 $($Hashes[$Name])"
        } else {
            Write-Host "Present $Name (no reference hash)"
        }
    }

    $Mask = Get-CisComponentMask $Product
    if ($ExpectedComponents -ge 0 -and $Mask -ne $ExpectedComponents) {
        throw "Expected component selection $ExpectedComponents, found $Mask"
    }
    $Optional = @{
        'sqlite3.exe' = 1
        'cis-dbc-gui.exe' = 2
        'cis-dbc.exe' = 4
        'EXPAT-LICENSE.txt' = 6
        'DBC.md' = 6
    }
    foreach ($Name in $Optional.Keys) {
        $Path = Join-Path $Dir $Name
        $Selected = ($Mask -band $Optional[$Name]) -ne 0
        if ((Test-Path -LiteralPath $Path) -ne $Selected) { throw "Component mismatch for $Name" }
        if ($Selected) { Assert-CisHash $Path $Hashes[$Name] }
        Write-Host "Component $Name installed=$Selected"
    }
    Write-Host "PASS installed component selection $Mask"
}

Export-ModuleMember -Function Read-CisPackage,Install-CisPackage,Assert-CisHash,Test-CisComponents
