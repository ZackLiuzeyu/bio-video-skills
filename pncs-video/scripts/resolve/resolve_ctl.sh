#!/bin/bash
# 仅 macOS（用 osascript / open -a）。Windows 用同目录的 resolve_ctl.ps1。
# 屏幕锁定时 "Render completed!" 提示框无法用按键关闭、会阻塞 API：每个渲染任务前后重启 Resolve（仅本流程启动的 Resolve）。
V2=${PROJECT_ROOT:-$HOME/VideoProject}/05_Generated_Assets/v2; L=$V2/logs; RS=$V2/resolve; B=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}; PY=${RESOLVE_PY:-/usr/bin/python3}
log(){ echo "$(date +%H:%M) $*"; }
api_ok(){ $PY -c "
import sys; sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules')
import DaVinciResolveScript as d; r=d.scriptapp('Resolve'); sys.exit(0 if r and r.GetProjectManager() and r.GetCurrentPage() else 1)" 2>/dev/null; }
quit_resolve(){ osascript -e 'tell application "DaVinci Resolve" to quit' >/dev/null 2>&1 &
  for i in $(seq 1 15); do sleep 3; pgrep -x Resolve >/dev/null || return; done
  pkill -TERM -x Resolve; for i in $(seq 1 15); do sleep 2; pgrep -x Resolve >/dev/null || return; done; pkill -KILL -x Resolve; sleep 5; }
start_resolve(){ open -a "DaVinci Resolve"; for i in $(seq 1 60); do sleep 5; api_ok && break; done; sleep 15; log "resolve up (api $(api_ok && echo ok || echo NO))"; }
render(){  # 名称 起 止
  N=$(( $3 - $2 + 1 )); cd $RS; $PY fusion_render.py $1 $2 $3 > $L/fr_$1.log 2>&1 & PID=$!
  while kill -0 $PID 2>/dev/null; do sleep 5; [ $(ls $V2/render/$1_frames 2>/dev/null | wc -l) -ge $N ] && { sleep 20; break; }; done
  kill $PID 2>/dev/null; log "$1 frames $(ls $V2/render/$1_frames 2>/dev/null | wc -l)/$N  $(head -2 $L/fr_$1.log | tail -1)"; }
build(){  # 脚本 日志
  cd $RS; for a in 1 2 3; do $PY $1 ${3:-} > $L/$2 2>&1 && grep -q "export comp True\|reimport comp True" $L/$2 && return 0; log "build $1 attempt $a failed: $(tail -1 $L/$2)"; quit_resolve; start_resolve; done; return 1; }

chunk(){  # 起 止：在新启动的 Resolve 中渲染一段，逐帧移入主序列（移动失败的帧保留在分段目录，不删除）
  quit_resolve; start_resolve; build build_s02_04_fusion.py n_s0204_build.log && render S02_S04_V2_c$1 $1 $2
  quit_resolve; sleep 20
  for f in $(seq $1 $2); do p=$(printf f_%04d.png $f); [ -f $V2/render/S02_S04_V2_c$1_frames/$p ] && mv $V2/render/S02_S04_V2_c$1_frames/$p $V2/render/S02_S04_V2_frames/$p; done
  rmdir $V2/render/S02_S04_V2_c$1_frames 2>/dev/null; log "chunk $1-$2 merged; total $(ls $V2/render/S02_S04_V2_frames | wc -l); free $(df -h /Users | tail -1 | awk '{print $4}')"; }
