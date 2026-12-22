# One interactive transition at a time. Never elevate the test runner itself.
param(
    [Parameter(Mandatory=$true)][ValidateSet('Check','RemoveRC','Cancel','Restore','RemoveAlpha','Reinstall')][string]$Step,
    [switch]$Alpha7
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$Logs = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force -Path $Logs | Out-Null
$Log = Join-Path $Logs ("recovery-$Step-" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Start-Transcript -LiteralPath $Log -NoClobber | Out-Null
try {
    if (![Environment]::Is64BitProcess) { throw 'Use Windows x64 PowerShell.' }
    Import-Module (Join-Path $PSScriptRoot 'CisPackage.psm1') -Force
    $Dir = Join-Path $env:ProgramFiles 'SQLiteODBC-CIS'
    if ($Alpha7) {
        $RC = Read-CisPackage (Join-Path $Root 'packs\cis-58f05b1') '16942acab8b802530e922678482655fdc346f9ba22c5a1b6fb7d8cc7d79d6e04'
        $Old = Read-CisPackage (Join-Path $Root 'packs\cis-5834242') '5031af0d29015754af7d68d162c8cde20ae6c1a2a6cf5794ba8df1270654681b'
    } else {
        $RC = Read-CisPackage (Join-Path $Root 'packs\cis-81abfa4') 'b1e305e7c23eec05562a242633838295ad390b550823ee11d7ca26a2b2579948'
        $Old = Read-CisPackage (Join-Path $Root 'packs\cis-5a2dca9') '0c89f9e18d59089520645be27f294cb0787e1dcb2184325d8fdee6babd9cde94'
    }

    function Confirm-Installed($Package, $Mask) {
        $State = Install-CisPackage -Package $Package -VerifyOnly
        if ($State.Product.InstallLocation -ne $Dir) { throw 'Unexpected installation directory' }
        Test-CisComponents -State $State -Package $Package -ExpectedComponents $Mask
    }

    function Confirm-Empty {
        $Registration = 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI'
        $Driver = 'SQLite3 ODBC Driver (CIS fork)'
        for ($i = 0; $i -lt 60; $i++) {
            $List = Get-ItemProperty -LiteralPath "$Registration\ODBC Drivers"
            if (!$List.PSObject.Properties[$Driver] -and
                !(Test-Path -LiteralPath "$Registration\$Driver") -and
                !(Test-Path -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS-x64') -and
                (!(Test-Path -LiteralPath $Dir) -or !(Get-ChildItem -LiteralPath $Dir -Force))) {
                Write-Host 'PASS no CIS registration or installed files'
                return
            }
            Start-Sleep -Milliseconds 500
        }
        throw 'CIS registration or installation files remain'
    }

    if ($Step -eq 'Check') {
        Confirm-Installed $RC 7
    } elseif ($Step -in 'RemoveRC','RemoveAlpha') {
        if ($Step -eq 'RemoveRC') { Confirm-Installed $RC 7 } else { Confirm-Installed $Old 0 }
        $Exe = Join-Path $Dir 'uninstall.exe'
        Write-Host "Starting $Exe"
        $Process = Start-Process -FilePath $Exe -Wait -PassThru
        if ($Process.ExitCode -ne 0) { throw "Removal exit $($Process.ExitCode)" }
        Confirm-Empty
    } else {
        Confirm-Empty
        $Package = if ($Step -eq 'Restore') { $Old } else { $RC }
        Assert-CisHash $Package.Installer $Package.InstallerHash
        Write-Host "Starting $Step $($Package.Installer)"
        $Process = Start-Process -FilePath $Package.Installer -Wait -PassThru
        Write-Host "Setup exit $($Process.ExitCode)"
        if ($Step -eq 'Cancel') {
            if ($Process.ExitCode -ne 1) { throw 'Expected NSIS user cancellation (1)' }
            Confirm-Empty
        } else {
            if ($Process.ExitCode -ne 0) { throw 'Setup failed or cancelled' }
            if ($Step -eq 'Restore') { Confirm-Installed $Old 0 } else { Confirm-Installed $RC 7 }
        }
    }
    Write-Host "PASS wizard check $Step"
} catch {
    Write-Host "FAIL $Step $_"
    exit 1
} finally {
    Stop-Transcript | Out-Null
}
