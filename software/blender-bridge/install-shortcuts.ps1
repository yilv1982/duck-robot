# Recreate the Start Menu and Desktop shortcuts that launch Blender with the
# local control bridge. Run after moving the repository or reinstalling Blender.
param([int]$Port = 9876)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$blender = Join-Path $env:LOCALAPPDATA 'Programs\Blender\5.3.0\blender.exe'
if (-not (Test-Path -LiteralPath $blender)) {
    throw "Blender not found: $blender"
}

$ws = New-Object -ComObject WScript.Shell
$targets = @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Blender\Blender 5.3.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Blender 5.3.lnk')
)

foreach ($path in $targets) {
    $dir = Split-Path -Parent $path
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    $lnk = $ws.CreateShortcut($path)
    $lnk.TargetPath = $blender
    $lnk.Arguments = '--python "' + (Join-Path $here 'boot.py') + '" -- --port ' + $Port + ' --cycles-gpu'
    $lnk.WorkingDirectory = Split-Path -Parent $blender
    $lnk.IconLocation = "$blender,0"
    $lnk.Description = 'Blender 5.3 with local control bridge'
    $lnk.Save()
    Write-Host "wrote $path"
}
