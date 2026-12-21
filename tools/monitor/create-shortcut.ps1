$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'Start-D3-Monitor.cmd'
$shortcutPath = Join-Path ([Environment]::GetFolderPath('Desktop')) 'D3 PCM Monitor.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $launcher
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Start the Discovery 3 PCM monitor'
$shortcut.Save()
Write-Output $shortcutPath
