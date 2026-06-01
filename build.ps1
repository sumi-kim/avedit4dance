$ErrorActionPreference = 'Stop'

Write-Host "[1/6] ensuring dependencies"
python -m pip install --quiet -r requirements.txt
python -m pip install --quiet pyinstaller

$cliCommon = @('--noconfirm', '--clean', '--onefile',
               '--collect-all', 'imageio_ffmpeg')
$guiCommon = @('--noconfirm', '--clean',
               '--collect-all', 'imageio_ffmpeg')

Write-Host "[2/6] building avsync.exe (CLI, onefile)"
pyinstaller @cliCommon --name avsync avsync.py | Out-Null

Write-Host "[3/6] building avseq.exe (CLI, onefile)"
pyinstaller @cliCommon --name avseq avseq.py | Out-Null

Write-Host "[4/6] building avstretch.exe (CLI, onefile)"
pyinstaller @cliCommon --name avstretch avstretch.py | Out-Null

Write-Host "[5/6] building avslow.exe (CLI, onefile)"
pyinstaller @cliCommon --name avslow avslow.py | Out-Null

Write-Host "[6/6] building avsync_gui (GUI, onedir for faster startup)"
pyinstaller @guiCommon --windowed --name avsync_gui avsync_gui.py | Out-Null

Get-ChildItem dist\avsync.exe, dist\avseq.exe, dist\avstretch.exe, dist\avslow.exe |
    Select-Object Name, @{n='SizeMB';e={[math]::Round($_.Length/1MB,1)}}, LastWriteTime |
    Format-Table -AutoSize

$guiDir = "dist\avsync_gui"
$guiSize = (Get-ChildItem $guiDir -Recurse | Measure-Object Length -Sum).Sum
Write-Host ("GUI folder: {0}  total size: {1} MB" -f $guiDir, [math]::Round($guiSize/1MB,1))

Write-Host ""
Write-Host "Distribute:"
Write-Host "  CLI -> dist\avsync.exe, dist\avseq.exe, dist\avstretch.exe, dist\avslow.exe (single files)"
Write-Host "  GUI -> entire dist\avsync_gui\ folder (zip it)"
