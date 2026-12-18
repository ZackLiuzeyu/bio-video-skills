import sys, os
import os, platform  # 跨平台：macOS / Windows / Linux 的 Resolve 脚本模块路径；可用环境变量 RESOLVE_SCRIPT_API 覆盖
sys.path.append(os.path.join(os.environ.get("RESOLVE_SCRIPT_API") or {"Windows": os.path.expandvars(r"%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"),
    "Linux": "/opt/resolve/Developer/Scripting"}.get(platform.system(), "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"), "Modules"))
import DaVinciResolveScript as dvr
resolve = dvr.scriptapp("Resolve"); pm = resolve.GetProjectManager()
