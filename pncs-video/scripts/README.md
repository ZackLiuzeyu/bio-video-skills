# 脚本复用说明

这些脚本来自示例项目（已验证可用），用于新项目时**复制到新项目目录再改**，不要直接在技能目录里运行。

| 文件 | 复制到 | 需要改的地方 |
|---|---|---|
| `blender/common.py` | `<项目>/v2/blender/` | `V2` / `PHOTOS` 路径（按脚本相对位置自动推算，一般不用改）、配色常量 |
| `blender/example_scene_*.py` | 参考写法 | 场景内容 |
| `resolve/rv.py`、`fusion_render.py` | `<项目>/v2/resolve/` | 无（`fusion_render.py` 输出到 `../render/<名字>_frames`，会先清空该目录） |
| `resolve/example_fusion_comp.py` | 参考写法 | 工程名、时间线名、素材路径、节点 |
| `resolve/resolve_ctl.sh` | 流水线脚本开头 `source` | 第 3 行 `V2=` 项目路径、`L=` 日志目录 |
| `motion2d/mg.py` | `<项目>/v2/motion2d/` | `ROOT` / `MEDIA` / `PHOTOS` 路径、字体路径 `FONT`、配色 |
| `motion2d/example_shots2d.py` | 参考写法 | 各镜头 |
| `resolve/grade_by_shot_cdl.py` | `<项目>/v2/resolve/` | 无字幕母版路径、镜头时间线 json、每类镜头的 CDL（LOOK / KIND） |
| `resolve/build_audio_mix_timeline.py` | `<项目>/v2/resolve/` | 工程名、时间线名、画面 / 音乐路径、配音定位 json（只建时间线；Fairlight 处理靠屏幕操作） |
| `audio/split_voice.py` | 直接用 | 输入：录音 + 字幕行 json；逐句核对 ⚠ 行 |
| `audio/music_key_tempo.py` | 直接用 | `python3 -I music_key_tempo.py a.mp3 "b.mp3@0-40"` 判调式 / BPM / 亮度 |
| `assemble.py` | `<项目>/v2/` | `ROOT`、`SEG`、`LINES`（或 `build_rough_cut_lines.py`）、`KEY` 高亮词、输出文件名 |

字体：思源黑体可变字体 `~/Library/Fonts/SourceHanSans-VF.otf.ttc`（index=2 为简体中文），`set_variation_by_name("Bold"/"Medium"/"Regular")`。
