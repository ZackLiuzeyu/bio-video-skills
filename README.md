# bio-video-skills

两个 AI 编程助手技能（Skills），让 AI 在你的电脑上**用本地软件从零做出一支“医学可视化级”的宣传片 / 机制动画**：Blender 做 3D、DaVinci Resolve 做合成 / 调色 / 混音、Python 做 2D 数据动效、ffmpeg 装配与字幕。

| 技能 | 作用 |
|---|---|
| [`pncs-video`](pncs-video/SKILL.md) | 通用视频流水线：Blender 3D 镜头 → Resolve Fusion 转场 → PIL 2D 动效 → ffmpeg 装配 + 字幕 → Resolve 分镜头调色 → 配乐 / 真人配音切句对齐 → Fairlight 降噪混音 → 质检 → 交付。附可复用脚本。 |
| [`bio-video`](bio-video/SKILL.md) | 生物医药题材的补充规则：科学与合规底线（机制示意标注、数据口径、不改真实病理）、从项目材料抽叙事、分子 / 细胞 / 器官 3D 建模要点、实验数据 → 图表动画、商业部分、文案风格。建立在 `pncs-video` 之上。 |

- **不绑定某一个 AI 工具**：技能本身就是 Markdown 说明 + Python / Bash 脚本。Claude Code、Codex CLI、Gemini CLI、Cursor、GitHub Copilot 等能读文件、能跑命令的助手都能用（安装见 [§2](#2-安装技能按你用的-ai-助手)）。
- **不绑定 macOS**：作者在 macOS 上完整跑通；Windows / Linux 的对应做法见 [§1.7](#17-windows--linux-替代做法)。

这套流程在一支真实的大学生创新大赛参赛宣传片（外泌体生物标志物无创检测项目，1 分钟参赛版 + 3 分钟原稿）上完整走过一遍。仓库里的示例脚本已脱敏：项目名、分子名、数据都换成了占位（`示例项目` / `GeneX` / `N 例`），**拿来用时请换成你自己项目的真实材料**。

---

## 1. 需要准备的软件和环境

> 除 DaVinci Resolve Studio 外全部免费。本流程**不使用任何付费插件、付费素材或付费 AI 生成额度**。

### 1.1 作者的实测环境（整套流程在这台机器上跑通）

| 项 | 版本 / 配置 |
|---|---|
| 电脑 | MacBook，Apple M2，**8 GB 内存**，460 GB SSD，2560×1600 Retina 屏（UI 缩放后 1389×868） |
| 系统 | macOS 27.3 |
| AI 助手 | Claude Code 2.1（开启 Computer Use 屏幕控制，用于 Fairlight 混音） |
| Blender | 5.2.3 LTS（EEVEE 为主） |
| DaVinci Resolve | **Studio 18.1.0**，中文界面 |
| ffmpeg | 9.0.2（Homebrew 安装，含 libx264 / aac / ebur128） |
| Python | 系统自带 `/usr/bin/python3` 3.9.6（numpy 2.0.2、Pillow 11.2.1）——专门给 Resolve 脚本 API 用；Miniconda Python 3.12.9（numpy 2.5.4、Pillow 13.0.0）——日常脚本 |
| 字体 | 思源黑体可变字体 `SourceHanSans-VF.otf.ttc` |
| 可选 | Buzz 1.4.5、MacWhisper 16.3（转写校对，需另下 Whisper 模型） |

8 GB 内存可以完成全部流程，但必须遵守：**Blender 和 Resolve 不同时打开**；大的 Fusion 合成分段渲染；PNG 帧序列用完即转成视频。

### 1.2 硬件与系统要求

| 项 | 要求 | 备注 |
|---|---|---|
| 系统 | macOS 12+ / Windows 10、11（64 位）/ Linux（Resolve 官方支持的发行版） | 作者只在 macOS 上实测；Windows / Linux 见 §1.7 |
| 内存 | 最低 8 GB（严格错开 Blender / Resolve），推荐 16 GB 以上 | |
| GPU | Apple Silicon / NVIDIA / AMD 均可 | Blender EEVEE 与 Resolve 都吃显存 |
| 磁盘 | 预留 30–50 GB | PNG 帧序列、ProRes 中间文件 |
| 显示 | 1080p 以上 | Fairlight 屏幕操作坐标按 1389×868 逻辑分辨率记录，分辨率或界面语言不同需重新截图定位 |

### 1.3 必装软件

| 软件 | 版本 | 用途 | 获取 / 说明 |
|---|---|---|---|
| **AI 编程助手** | 任一能读文件、跑终端命令的 | 执行技能 | Claude Code / Codex CLI / Gemini CLI / Cursor 等，见 §2 |
| **Blender** | 4.x / 5.x（实测 5.2 LTS） | 3D 机制动画、器官 / 细胞 / 分子建模、渲染 | <https://www.blender.org>（免费） |
| **DaVinci Resolve Studio** | 18.x（实测 18.1） | Fusion 合成与转场、分镜头 CDL 调色、Fairlight 降噪（Voice Isolation）与混音、渲染 | <https://www.blackmagicdesign.com/products/davinciresolve>。**外部 Python 脚本控制和 Voice Isolation 都需要 Studio 版**；只有免费版时见 §1.7 末尾 |
| **ffmpeg** | 6 以上，需带 `libx264`、`aac`、`ebur128` | 装配、xfade 转场、字幕叠加、编码、响度测量 | macOS `brew install ffmpeg`；Windows `winget install Gyan.FFmpeg`；Linux 用包管理器 |
| **Python 3** | macOS：系统 `/usr/bin/python3` + 一个日常 Python 3.10+；Windows：64 位 Python 3.10 或 3.11（同时满足 Resolve 18 要求） | 2D 动效、音频分析、Resolve API | 见 §1.4 |
| **思源黑体** | 可变字体 `SourceHanSans-VF.otf.ttc` | 字幕、图表文字 | <https://github.com/adobe-fonts/source-han-sans>（免费 OFL）。双击安装即可，脚本会在各系统常见字体目录自动查找，也可设环境变量 `FONT_PATH` |

### 1.4 Python 依赖

```bash
# 日常 Python（2D 动效、音频分析）
pip install numpy pillow

# macOS：系统 Python（Resolve 脚本 API 用它）
/usr/bin/python3 -m pip install --user numpy pillow

# Windows：
py -3.11 -m pip install numpy pillow
```

Resolve 脚本模块不需要 pip 安装，脚本会按系统自动把模块目录加入路径（见 §1.7）。首次使用前在 Resolve 里打开：**偏好设置 → 系统 → 常规 → 外部脚本使用 → 本地**。

### 1.5 AI 助手需要的能力

| 能力 | 为什么需要 |
|---|---|
| 终端命令 + 文件读写（必需） | 跑 Blender 后台渲染、Resolve API、ffmpeg |
| 屏幕控制（可选） | Resolve 18 的脚本 API **不能设置音量 / EQ / 动态 / 音轨效果**。有屏幕控制的助手（如 Claude Code 的 Computer Use）可以自己在 Fairlight 里调；**没有的话助手会给你一份逐步参数清单，你手动调大约 5 分钟**，其余步骤照常自动完成 |
| 网页访问（可选） | 去免费素材站（Mixkit、Pexels、Pixabay 等）找配乐 / 空镜。**每次下载前助手都应先列出文件名、来源、大小、许可让你确认** |

### 1.6 可选软件

| 软件 | 用途 |
|---|---|
| Buzz / MacWhisper（免费版）；Windows 可用 Buzz 或 Subtitle Edit | 真人配音逐字转写校对字幕。需先下载 Whisper 模型（small 约 490 MB）；没有也能用 `split_voice.py` 按停顿对齐 |
| IINA / VLC / PotPlayer | 预览成片 |

### 1.7 Windows / Linux 替代做法

脚本里的 Resolve 模块路径、字体路径已按系统自动选择；其余差异如下。**作者没有在 Windows / Linux 上实测**，首次使用请先跑 §1.8 的自检。

| 环节 | macOS（作者环境） | Windows | Linux |
|---|---|---|---|
| Blender | `/Applications/Blender.app/Contents/MacOS/Blender` | `C:\Program Files\Blender Foundation\Blender 5.x\blender.exe` | `blender` 或解压目录 |
| Resolve 脚本模块 | `/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules` | `%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules` | `/opt/resolve/Developer/Scripting/Modules` |
| Resolve 脚本库 | 自动 | 必要时设 `RESOLVE_SCRIPT_LIB=C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll` | `/opt/resolve/libs/Fusion/fusionscript.so` |
| 调 Resolve API 的 Python | `/usr/bin/python3` | 64 位 Python 3.6–3.11（`py -3.11`） | 系统 `python3` |
| 启动 / 重启 Resolve | `resolve_ctl.sh`（osascript、`open -a`） | `resolve_ctl.ps1`（`Start-Resolve` / `Stop-Resolve` / `Test-ResolveApi`） | 仿照 sh 版改成 `/opt/resolve/bin/resolve` + `pkill` |
| 字体目录 | `~/Library/Fonts`、`/Library/Fonts` | `%LOCALAPPDATA%\Microsoft\Windows\Fonts`、`C:\Windows\Fonts` | `~/.local/share/fonts`、`/usr/share/fonts` |
| ffmpeg | `brew install ffmpeg` | `winget install Gyan.FFmpeg` | `apt install ffmpeg` 等 |
| 防止两个软件同时开 | `pgrep -x Resolve` | `Get-Process Resolve, blender` | `pgrep -x resolve` |
| Fairlight 混音 | Claude Code Computer Use 自动操作 | 看助手是否支持屏幕控制；没有就按清单手动调（参数在 `pncs-video/SKILL.md` §13） | 同左 |
| Shell 脚本 | bash / zsh | PowerShell；`.sh` 可在 Git Bash 里跑（WSL 里调不到 Windows 版 Resolve） | bash |

所有路径都可用环境变量覆盖：`PROJECT_ROOT`（项目目录）、`BLENDER`、`RESOLVE_PY`、`RESOLVE_EXE`、`RESOLVE_SCRIPT_API`、`RESOLVE_SCRIPT_LIB`、`FONT_PATH`。

Windows 提示：
- 项目路径避免特殊字符；ffmpeg 滤镜里的路径用正斜杠更稳。
- Resolve 偏好设置 → 系统 → 常规 → “外部脚本使用”选“本地”。

**只有 Resolve 免费版时**：3D、2D、装配、字幕照常；调色在免费版里手动套用 `grade_by_shot_cdl.py` 里的 CDL 数值；混音手动做，Voice Isolation 免费版没有，可用 Fairlight 自带的降噪 / 扩展器代替或跳过。

### 1.8 检查环境

macOS / Linux：

```bash
/Applications/Blender.app/Contents/MacOS/Blender --version | head -1
ffmpeg -hide_banner -encoders | grep -E "libx264|aac"
/usr/bin/python3 -c "import numpy, PIL; print('sys python ok')"
python3 -c "import numpy, PIL; print('python ok')"
# Resolve 先打开，再：
/usr/bin/python3 -c "import sys; sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules'); import DaVinciResolveScript as d; print('Resolve API', bool(d.scriptapp('Resolve')))"
```

Windows（PowerShell）：

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --version
ffmpeg -hide_banner -encoders | Select-String "libx264|aac"
py -3.11 -c "import numpy, PIL; print('python ok')"
# Resolve 先打开，再：
. .\pncs-video\scripts\resolve\resolve_ctl.ps1; Test-ResolveApi
```

---

## 2. 安装技能（按你用的 AI 助手）

```bash
git clone https://github.com/ZackLiuzeyu/bio-video-skills.git
```

| 助手 | 安装方法 |
|---|---|
| **Claude Code** | `mkdir -p ~/.claude/skills && cp -R bio-video-skills/pncs-video bio-video-skills/bio-video ~/.claude/skills/`。重开后输入 `/` 能看到两个技能；提到“做宣传片 / Blender / 达芬奇”时会自动加载 |
| **Codex CLI** | 新版支持同样的 `SKILL.md` 格式：`mkdir -p ~/.codex/skills && cp -R bio-video-skills/pncs-video bio-video-skills/bio-video ~/.codex/skills/`。旧版不认 skills 目录时，把本仓库的 `AGENTS.md` 内容追加到 `~/.codex/AGENTS.md`（或项目目录的 `AGENTS.md`），并把里面的相对路径改成仓库的绝对路径 |
| **Gemini CLI** | 把 `AGENTS.md` 的内容放进 `~/.gemini/GEMINI.md` 或项目目录的 `GEMINI.md`，路径改成仓库绝对路径 |
| **Cursor / Copilot / 其他** | 在各自的规则文件（`.cursor/rules/`、`.github/copilot-instructions.md` 等）里引用 `AGENTS.md`；或者对话开头直接说：“先读 `<仓库路径>/pncs-video/SKILL.md` 和 `bio-video/SKILL.md` 再开始” |

各助手对 skills 目录的支持变化很快，以其官方文档为准。**通用的兜底办法永远是让助手先读这两个 SKILL.md。**

Windows 上把 `cp -R` 换成 `Copy-Item -Recurse`，`~/.claude` 即 `%USERPROFILE%\.claude`。

---

## 3. 怎么用

1. 建项目目录，并设置环境变量（脚本用它找素材和输出位置）：

   ```bash
   export PROJECT_ROOT=~/VideoProject/MyFilm          # Windows: $env:PROJECT_ROOT="D:\VideoProject\MyFilm"
   mkdir -p $PROJECT_ROOT/{02_Research_Assets,05_Generated_Assets/v2,06_Shot_Renders,07_Audio,09_Final_Export}
   ```

2. 把材料放进去：项目书 / PPT（含实验图）、团队照片、参考片、文案要求、时长要求。
3. 在你的 AI 助手里说，例如：
   > 用 bio-video 给我的项目做一个 1 分钟参赛宣传片，材料在 ~/VideoProject/MyFilm/02_Research_Assets，参考片是 xxx.mp4，1 倍语速配音。
4. 助手会按技能流程推进：叙事与分镜、配音稿 → 逐个渲染镜头并给你看接触表 → 装配 + 字幕 → 调色 → 配乐 / 配音 → Fairlight 混音 → **先出 `试听_*.mp4` 给你听** → 你确认后出 `_正式版` 和 `_上传版`。

### 项目目录约定

```
$PROJECT_ROOT/
├── 02_Research_Assets/      项目书、PPT 抽出的图片（ppt_extracted/media/）、参考片、下载的素材
├── 05_Generated_Assets/v2/  脚本（blender/ resolve/ motion2d/）、render/、logs/、photos/
├── 06_Shot_Renders/         3D 镜头帧序列 / mov
├── 07_Audio/                music/（配乐 + LICENSE）、narration/（配音）、mix/
└── 09_Final_Export/         成片、无字幕版、.srt
```

---

## 4. 仓库结构

```
AGENTS.md                        给任何 AI 助手的通用入口
pncs-video/
├── SKILL.md                     通用流程（§0 约束 … §14 Resolve 交付与常见坑）
└── scripts/
    ├── README.md                每个脚本复制到哪、要改什么
    ├── assemble.py              ffmpeg 装配 + xfade 转场 + 字幕 / SRT
    ├── blender/common.py        Blender 公共工具（场景、材质、镜头、背景合成）；复制后命名为 v2common.py
    ├── blender/example_scene_centrifuge_lab.py
    ├── resolve/rv.py            连接 Resolve（跨平台模块路径）；fusion_render.py / example_fusion_comp.py（Fusion 转场）
    ├── resolve/resolve_ctl.sh   Resolve 重启与分段渲染（macOS）
    ├── resolve/resolve_ctl.ps1  Resolve 启动 / 重启 / API 检测（Windows，未实测）
    ├── resolve/grade_by_shot_cdl.py        分镜头 CDL 调色
    ├── resolve/build_audio_mix_timeline.py 搭 Fairlight 混音时间线
    ├── motion2d/mg.py           PIL 2D 动效库（打字、图表、照片揭示、光尘背景）
    ├── motion2d/example_shots2d.py
    └── audio/
        ├── split_voice.py       真人整条录音 → 按停顿切句、对齐字幕（无需语音识别）
        └── music_key_tempo.py   判断配乐大 / 小调、BPM、亮度
bio-video/
├── SKILL.md                     生物医药题材规则
├── examples/                    Blender 场景示例：粒子人体 → 肾脏、肾小球、免疫细胞与铁代谢、蛋白特写、外泌体递送 siRNA
├── scripts/measure_bars.py      从实验图原图像素测柱高（重画图表用真实数据）
└── reference/narration_template.md  1 分钟配音稿模板
```

---

## 5. 原则（技能里强制执行）

- **不造假**：实验数据只用团队真实材料，图表柱高从原图测量；机制动画标注“机制示意”；不修改真实病理。
- **不花钱**：不买软件、插件、素材、AI 额度；外部素材只用免费且允许比赛 / 商用的来源，下载前征得同意并记录许可。
- **不覆盖原始文件**：改动前备份；重要操作先确认。
- **不假装成功**：每次渲染后实际检查文件、抽帧、测响度，如实汇报。
- **先试听再定稿**：用户确认前只出试听件。

---

## 6. 已知限制

- Fairlight 混音要么靠屏幕控制，要么手动；坐标依赖屏幕分辨率和 Resolve 界面语言（按中文界面记录）。
- Resolve 18 的脚本 API 不能做音频处理；新版 Resolve 如开放了相关 API，可改成纯脚本。
- Windows / Linux 路径与 `resolve_ctl.ps1` 按官方默认安装位置编写，未经作者实测，欢迎提 issue / PR。
- 示例脚本保留了作者项目的镜头结构（S01–S16）和素材文件名，是**参考写法**而不是开箱即用的模板。

## License

[MIT](LICENSE)。示例中提到的第三方配乐（Mixkit）未随仓库发布，请按其许可自行下载。
