# bio-video-skills

两个 [Claude Code](https://claude.com/claude-code) 技能（Skills），让 Claude 在你的 Mac 上**用本地软件从零做出一支“医学可视化级”的宣传片 / 机制动画**：Blender 做 3D、DaVinci Resolve 做合成 / 调色 / 混音、Python 做 2D 数据动效、ffmpeg 装配与字幕。

| 技能 | 作用 |
|---|---|
| [`pncs-video`](pncs-video/SKILL.md) | 通用视频流水线：Blender 3D 镜头 → Resolve Fusion 转场 → PIL 2D 动效 → ffmpeg 装配 + 字幕 → Resolve 分镜头调色 → 配乐 / 真人配音切句对齐 → Fairlight 降噪混音 → 质检 → 交付。附可复用脚本。 |
| [`bio-video`](bio-video/SKILL.md) | 生物医药题材的补充规则：科学与合规底线（机制示意标注、数据口径、不改真实病理）、从项目材料抽叙事、分子 / 细胞 / 器官 3D 建模要点、实验数据 → 图表动画、商业部分、文案风格。建立在 `pncs-video` 之上。 |

这套流程在一支真实的大学生创新大赛参赛宣传片（外泌体生物标志物无创检测项目，1 分钟参赛版 + 3 分钟原稿）上完整走过一遍。仓库里的示例脚本已脱敏：项目名、分子名、数据都换成了占位（`示例项目` / `GeneX` / `N 例`），**拿来用时请换成你自己项目的真实材料**。

---

## 1. 需要准备的软件和环境

> 全部是免费软件（DaVinci Resolve 除外，见下）。本流程**不使用任何付费插件、付费素材或付费 AI 额度**。

### 1.1 硬件与系统

| 项 | 要求 | 实测环境 |
|---|---|---|
| 系统 | macOS（脚本里的路径、字体、`osascript`、`/usr/bin/python3` 都按 macOS 写） | macOS 27，Apple M2 |
| 内存 | 8 GB 可用，16 GB 以上更从容 | 8 GB —— **Blender 和 Resolve 不要同时开**，否则容易内存不足崩溃 |
| 磁盘 | 预留 30–50 GB（PNG 帧序列、ProRes 中间文件） | |
| 显示 | 1080p 以上；Fairlight 屏幕操作的坐标按 1389×868 逻辑分辨率记录，分辨率不同需重新截图定位 | |

### 1.2 必装软件

| 软件 | 版本 | 用途 | 获取 / 说明 |
|---|---|---|---|
| **Claude Code** | 最新版 | 运行这两个技能 | <https://claude.com/claude-code>（CLI 或桌面 App） |
| **Blender** | 4.x / 5.x（实测 5.2 LTS） | 3D 机制动画、器官 / 细胞 / 分子建模、Cycles/EEVEE 渲染 | <https://www.blender.org>（免费） |
| **DaVinci Resolve Studio** | 18.x（实测 18.1） | Fusion 合成与转场、分镜头 CDL 调色、Fairlight 降噪（Voice Isolation）与混音、Deliver 渲染 | <https://www.blackmagicdesign.com/products/davinciresolve>。**外部 Python 脚本控制需要 Studio 版**（免费版只能在 Resolve 内置控制台跑脚本）；Voice Isolation 也是 Studio 功能。没有 Studio 时：3D / 2D / 装配照常，调色与混音需手动在免费版里做或跳过 |
| **ffmpeg** | 6 以上，需带 `libx264`、`aac`、`ebur128` | 装配、转场 xfade、字幕叠加、编码、响度测量 | `brew install ffmpeg` |
| **Python 3** | 系统自带 `/usr/bin/python3`（3.9） + 一个日常用的 Python 3.10+ | 2D 动效、音频分析、Resolve API | 见 1.3 |
| **中文字体：思源黑体** | 可变字体 `SourceHanSans-VF.otf.ttc` | 字幕、图表文字 | <https://github.com/adobe-fonts/source-han-sans>（免费 OFL），装到 `~/Library/Fonts/` 或 `/Library/Fonts/` |

### 1.3 Python 依赖

```bash
# 日常 Python（2D 动效、音频分析）
pip install numpy pillow

# 系统 Python（Resolve 的脚本 API 只认它）
/usr/bin/python3 -m pip install --user numpy pillow
```

Resolve 脚本 API 不需要 pip 安装，脚本里已把模块路径加进来：

```
/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules
```

首次使用前在 Resolve 里打开：**偏好设置 → 系统 → 常规 → 外部脚本使用 → 本地**。

### 1.4 Claude Code 的权限与工具

| 能力 | 为什么需要 |
|---|---|
| Bash / 文件读写 | 跑 Blender 后台渲染、Resolve API、ffmpeg |
| **Computer Use（屏幕控制）** | Resolve 18 的脚本 API **不能设置音量 / EQ / 动态 / 音轨效果**，Fairlight 混音只能由 Claude 操作界面完成。开启后 Claude 会请求控制 DaVinci Resolve；操作期间请别动鼠标 |
| 浏览器工具（可选） | 去免费素材站（Mixkit、Pexels、Pixabay 等）找配乐 / 空镜；**每次下载前 Claude 都会先列出文件名、来源、大小、许可让你确认** |

### 1.5 可选软件

| 软件 | 用途 |
|---|---|
| Buzz / MacWhisper（免费版） | 真人配音逐字转写校对字幕。需要先下载 Whisper 模型（small 约 490 MB）；没有也能用 `split_voice.py` 按停顿对齐 |
| QuickTime / IINA | 预览成片 |

### 1.6 检查环境

```bash
/Applications/Blender.app/Contents/MacOS/Blender --version | head -1
ffmpeg -hide_banner -encoders | grep -E "libx264|aac"
/usr/bin/python3 -c "import numpy, PIL; print('sys python ok')"
python3 -c "import numpy, PIL; print('python ok')"
ls ~/Library/Fonts/SourceHanSans-VF.otf.ttc /Library/Fonts/SourceHanSans-VF.otf.ttc 2>/dev/null
# Resolve 先打开，再：
/usr/bin/python3 -c "import sys; sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules'); import DaVinciResolveScript as d; print('Resolve API', bool(d.scriptapp('Resolve')))"
```

---

## 2. 安装技能

```bash
git clone https://github.com/ZackLiuzeyu/bio-video-skills.git
mkdir -p ~/.claude/skills
cp -R bio-video-skills/pncs-video bio-video-skills/bio-video ~/.claude/skills/
```

重开 Claude Code，输入 `/` 应能看到 `pncs-video` 和 `bio-video`。

---

## 3. 怎么用

1. 建一个项目目录，并设置环境变量（脚本用它找素材和输出位置）：

   ```bash
   export PROJECT_ROOT=~/VideoProject/MyFilm
   mkdir -p $PROJECT_ROOT/{02_Research_Assets,05_Generated_Assets/v2,06_Shot_Renders,07_Audio,09_Final_Export}
   ```

2. 把材料放进去：项目书 / PPT（含实验图）、团队照片、示例参考片、文案要求、时长要求。
3. 在 Claude Code 里说，例如：
   > 用 bio-video 给我的项目做一个 1 分钟参赛宣传片，材料在 ~/VideoProject/MyFilm/02_Research_Assets，参考片是 xxx.mp4，1 倍语速配音。
4. Claude 会按技能流程推进：先出叙事和分镜、配音稿 → 逐个渲染镜头、给你看接触表 → 装配 + 字幕 → 调色 → 配乐 / 配音 → Fairlight 混音 → **先出 `试听_*.mp4` 给你听** → 你确认后出 `_正式版` 和 `_上传版`。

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
pncs-video/
├── SKILL.md                     通用流程（§0 约束 … §14 Resolve 交付与常见坑）
└── scripts/
    ├── README.md                每个脚本复制到哪、要改什么
    ├── assemble.py              ffmpeg 装配 + xfade 转场 + 字幕 / SRT
    ├── blender/common.py        Blender 公共工具（场景、材质、镜头、背景合成）；复制后命名为 v2common.py
    ├── blender/example_scene_centrifuge_lab.py
    ├── resolve/rv.py            连接 Resolve；fusion_render.py / example_fusion_comp.py（Fusion 转场）
    ├── resolve/resolve_ctl.sh   Resolve 重启与分段渲染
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

- Fairlight 混音靠屏幕操作，坐标依赖屏幕分辨率和 Resolve 界面语言（按中文界面记录）；换环境需要 Claude 重新截图定位。
- Resolve 18 的脚本 API 不能做音频处理；新版 Resolve 如开放了相关 API，可改成纯脚本。
- 示例脚本里有作者项目的镜头结构（S01–S16）和素材文件名，是**参考写法**而不是开箱即用的模板。

## License

[MIT](LICENSE)。示例中引用的第三方配乐（Mixkit）未随仓库发布，请按其许可自行下载。
