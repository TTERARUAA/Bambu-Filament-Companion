param([switch]$TestMode,[string]$InstallRoot)
$ErrorActionPreference = 'Stop'
$source = Split-Path -Parent $MyInvocation.MyCommand.Path
$bundle = Join-Path $source 'dist\BambuFilamentCompanion'
$install = if ($InstallRoot) { if (-not $TestMode) { throw 'InstallRoot is only allowed in TestMode.' }; [System.IO.Path]::GetFullPath($InstallRoot) } else { Join-Path $env:LOCALAPPDATA 'BambuFilamentCompanion' }
$taskName = 'Bambu Filament Companion'
$exe = Join-Path $install 'BambuFilamentCompanion.exe'

if (-not (Test-Path (Join-Path $bundle 'BambuFilamentCompanion.exe'))) {
    throw 'The packaged app was not found. Run Build-Application.cmd first or use the prepared release ZIP.'
}
if (-not (Test-Path (Join-Path $bundle 'BambuNetworkBridge.exe'))) {
    throw 'The Bambu Studio bridge is missing from the package.'
}
if (-not (Test-Path (Join-Path $bundle 'telemetry_listener.exe'))) {
    throw 'The telemetry helper is missing from the package.'
}

$running = Get-Process -Name 'BambuFilamentCompanion' -ErrorAction SilentlyContinue
if ($running) { throw 'Close Bambu Filament Companion before updating it.' }

New-Item -ItemType Directory -Force -Path $install,(Join-Path $install 'data') | Out-Null
if (-not $TestMode) {
    try { Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue } catch {}
    try { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue } catch {}
}

Copy-Item -Path (Join-Path $bundle '*') -Destination $install -Recurse -Force
Copy-Item -LiteralPath (Join-Path $source 'Refresh-StudioFilament.ps1') -Destination $install -Force
Copy-Item -LiteralPath (Join-Path $source 'Uninstall-Companion.ps1') -Destination $install -Force

if (-not $TestMode) {
    $shell = New-Object -ComObject WScript.Shell
    $desktop = [Environment]::GetFolderPath('Desktop')
    $startMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
    New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
    try {
        $action = New-ScheduledTaskAction -Execute $exe -Argument '--background'
        $trigger = New-ScheduledTaskTrigger -AtLogOn
        $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
        $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Starts Bambu Filament Companion in the current Windows session.' -ErrorAction Stop | Out-Null
        $startupShortcut = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\Bambu Filament Companion.lnk'
        Remove-Item -LiteralPath $startupShortcut -Force -ErrorAction SilentlyContinue
    } catch {
        $startup = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup'
        New-Item -ItemType Directory -Force -Path $startup | Out-Null
        $startupLink = $shell.CreateShortcut((Join-Path $startup 'Bambu Filament Companion.lnk'))
        $startupLink.TargetPath = $exe
        $startupLink.Arguments = '--background'
        $startupLink.WorkingDirectory = $install
        $startupLink.Description = 'Starts Bambu Filament Companion in the background at sign-in.'
        $startupLink.Save()
        Write-Warning 'Scheduled task registration was denied; a per-user Startup shortcut was configured instead.'
    }
    foreach ($shortcut in @((Join-Path $desktop 'Bambu Filament Companion.lnk'),(Join-Path $startMenu 'Bambu Filament Companion.lnk'))) {
        $link = $shell.CreateShortcut($shortcut)
        $link.TargetPath = $exe
        $link.WorkingDirectory = $install
        $link.Description = 'Unofficial Bambu Filament Companion'
        $link.Save()
    }
    Start-Process -FilePath $exe -ArgumentList '--background' -WindowStyle Hidden
}
Write-Host "Installed for the current Windows user at: $install"
Write-Host 'The existing data folder was preserved.'
