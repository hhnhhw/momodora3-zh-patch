$ErrorActionPreference = 'Stop'
$PatchDir = (Resolve-Path $PSScriptRoot).Path
$BuildRoot = Join-Path $PatchDir 'build-oneclick'
$DistDir = Join-Path $BuildRoot 'dist'
$SetupPath = Join-Path $PatchDir 'Momodora3ZH_Setup.exe'
if ((Test-Path $SetupPath) -or (Test-Path $BuildRoot)) { throw 'Refusing existing build/output; preserve it and choose a fresh source folder.' }
& py -3 -c "import sys,platform,zlib,tkinter,PyInstaller; assert sys.maxsize>2**32; assert platform.python_version()=='3.12.6'; assert zlib.ZLIB_VERSION=='1.3.1'; assert PyInstaller.__version__=='6.22.3'"
if ($LASTEXITCODE -ne 0) { throw 'Required build toolchain missing; no automatic install/download.' }
New-Item -ItemType Directory -Path $BuildRoot,$DistDir | Out-Null
$env:PYINSTALLER_CONFIG_DIR = Join-Path $BuildRoot 'cache'
$Args = @('-3','-m','PyInstaller','--noconfirm','--onefile','--windowed','--noupx',
 '--name','Momodora3ZH_Setup','--distpath',$DistDir,'--workpath',(Join-Path $BuildRoot 'work'),'--specpath',$BuildRoot,
 '--paths',$PatchDir,'--hidden-import','patch_manager','--hidden-import','gm80_safe',
 '--add-data',((Join-Path $PatchDir 'patch_plan.json')+';.'),
 '--add-data',((Join-Path $PatchDir 'atlas')+';atlas'),
 '--add-data',((Join-Path $PatchDir 'README_zh.md')+';.'),
 '--add-data',((Join-Path $PatchDir 'Steam启动说明.md')+';.'),
 '--add-data',((Join-Path $PatchDir 'Licenses')+';Licenses'),
 (Join-Path $PatchDir 'launcher.py'))
& py @Args
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed; keep log and do not ship partial output.' }
$Built = Join-Path $DistDir 'Momodora3ZH_Setup.exe'
if (-not (Test-Path $Built)) { throw 'No installer EXE produced.' }
Copy-Item -LiteralPath $Built -Destination $SetupPath
$Sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $SetupPath).Hash.ToLowerInvariant()
$Report = [ordered]@{ product='Momodora III Chinese preview one-click installer'; installer_version='0.3.1'; payload_version='0.3'; file='Momodora3ZH_Setup.exe'; size_bytes=(Get-Item $SetupPath).Length; sha256=$Sha; architecture='x64'; one_file=$true; python_required_on_target=$false; offline=$true; auto_game_launch=$false; code_signed=$false; python='3.12.6'; pyinstaller='6.22.3'; game_runtime_new_tests=$false }
$Report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $PatchDir 'oneclick_build_report.json') -Encoding utf8
Set-Content -LiteralPath (Join-Path $PatchDir 'Momodora3ZH_Setup.exe.sha256') -Value "$Sha  Momodora3ZH_Setup.exe" -Encoding ascii
Write-Host "Built $SetupPath"
Write-Host "SHA256 $Sha"
