# Windows 版 Resolve 控制（对应 macOS 的 resolve_ctl.sh）。用法：. .\resolve_ctl.ps1 ；Restart-Resolve
# 注意：作者只在 macOS 上实测过整套流程；本文件按 Resolve / Blender 的 Windows 默认安装路径编写，首次使用请先单独跑 Test-ResolveApi。
$Resolve  = if ($env:RESOLVE_EXE) { $env:RESOLVE_EXE } else { "C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe" }
$Blender  = if ($env:BLENDER) { $env:BLENDER } else { (Get-ChildItem "C:\Program Files\Blender Foundation\*\blender.exe" -ErrorAction SilentlyContinue | Select-Object -Last 1).FullName }
$Py       = if ($env:RESOLVE_PY) { $env:RESOLVE_PY } else { "py -3" }   # Resolve 18 需要 64 位 Python 3.6–3.11
if (-not $env:RESOLVE_SCRIPT_API) { $env:RESOLVE_SCRIPT_API = "$env:PROGRAMDATA\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting" }
if (-not $env:RESOLVE_SCRIPT_LIB) { $env:RESOLVE_SCRIPT_LIB = "C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll" }
$env:PYTHONPATH = "$env:PYTHONPATH;$env:RESOLVE_SCRIPT_API\Modules"

function Test-ResolveApi {
    $code = "import DaVinciResolveScript as d, sys; r=d.scriptapp('Resolve'); sys.exit(0 if r and r.GetProjectManager() else 1)"
    cmd /c "$Py -c `"$code`"" 2>$null; return ($LASTEXITCODE -eq 0)
}
function Stop-Resolve {
    $p = Get-Process Resolve -ErrorAction SilentlyContinue; if (-not $p) { return }
    $p | ForEach-Object { $_.CloseMainWindow() | Out-Null }
    for ($i = 0; $i -lt 15; $i++) { Start-Sleep 3; if (-not (Get-Process Resolve -ErrorAction SilentlyContinue)) { return } }
    Stop-Process -Name Resolve -Force; Start-Sleep 5
}
function Start-Resolve {
    Start-Process $Resolve
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 5; if (Test-ResolveApi) { break } }
    Start-Sleep 15; Write-Host "resolve up (api $(if (Test-ResolveApi) {'ok'} else {'NO'}))"
}
function Restart-Resolve { Stop-Resolve; Start-Resolve }
# 内存小时 Blender 与 Resolve 不要同时运行：
function Test-BothRunning { (Get-Process Resolve -ErrorAction SilentlyContinue) -and (Get-Process blender -ErrorAction SilentlyContinue) }
