param([switch]$TestMode,[string]$InstallRoot)
$ErrorActionPreference = 'Stop'
$install = if ($InstallRoot) { if (-not $TestMode) { throw 'InstallRoot is only allowed in TestMode.' }; [System.IO.Path]::GetFullPath($InstallRoot) } else { Join-Path $env:LOCALAPPDATA 'BambuFilamentCompanion' }
$taskName = 'Bambu Filament Companion'
if (-not $TestMode) {
  $process = Get-Process -Name 'BambuFilamentCompanion' -ErrorAction SilentlyContinue
  if ($process) {
    foreach ($p in $process) { if ($p.MainWindowHandle -ne 0) { [void]$p.CloseMainWindow() } }
    Start-Sleep -Seconds 2
    $process = Get-Process -Name 'BambuFilamentCompanion' -ErrorAction SilentlyContinue
    if ($process) { throw 'Close the app from its tray menu, then run the uninstaller again.' }
  }
  try { Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue } catch {}
  try { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue } catch {}
  $desktop = [Environment]::GetFolderPath('Desktop')
  $startMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
  $startup = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup'
  Remove-Item -LiteralPath (Join-Path $desktop 'Bambu Filament Companion.lnk') -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath (Join-Path $startMenu 'Bambu Filament Companion.lnk') -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath (Join-Path $startup 'Bambu Filament Companion.lnk') -Force -ErrorAction SilentlyContinue
}
if (Test-Path -LiteralPath $install) {
    foreach ($name in @('BambuFilamentCompanion.exe','BambuNetworkBridge.exe','telemetry_listener.exe','Refresh-StudioFilament.ps1','Uninstall-Companion.ps1','_internal')) {
        $target = Join-Path $install $name
        if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
    }
}
Write-Host 'Companion program files and startup were removed.'
Write-Host "User data was preserved at: $install\data"
