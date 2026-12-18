---
name: pncs-video
description: 用 Blender（3D 动画）+ DaVinci Resolve Studio（Fusion 合成 / 分镜头调色 / Fairlight 降噪混音）+ PIL 2D 动效 + ffmpeg 装配，按“医学可视化级”质感制作任意题材的 3D / 2.5D 动画视频（宣传片、产品片、讲解片、片头、镜头样片）。当用户给素材和要求、让做一个视频 / 动画 / 3D 镜头 / 片头 / 宣传片，或提到 Blender、达芬奇、Resolve、Fusion 渲染时使用。生物医药题材先加载 bio-video（它建立在本技能之上）。
---

# pncs-video：Blender + DaVinci Resolve 3D 动画视频制作

目标质感：深色海军蓝底、菲涅尔边缘光、体积感光尘、浅景深、柔光晕、AgX 色调、统一的冷蓝 + 暖金配色、镜头始终在运动、转场有设计感（推镜穿越 / 光爆 / 遮罩擦除），字幕粗体白字 + 关键数字亮黄。参考成片：一个生物医药参赛项目的 1 分钟 / 3 分钟宣传片（作者本地项目，未随仓库发布）。

## 0. 环境与硬约束（先确认，再动手）

- 平台：作者环境 macOS（Apple M2，8 GB）；Windows / Linux 可用，路径差异见仓库 README §1.7。**内存 ≤ 16 GB 时 Blender 和 Resolve 绝不同时运行**（同时开会内存换页、渲染卡死或崩溃）。启动一个前先确认另一个没在跑（macOS `pgrep -x Resolve` / `pgrep -f "Blender -b"`；Windows `Get-Process Resolve, blender`）。
- 软件：Blender 4.x/5.x（EEVEE / Cycles；macOS `/Applications/Blender.app/Contents/MacOS/Blender`，Windows `C:\Program Files\Blender Foundation\Blender x.x\blender.exe`，可用环境变量 `BLENDER` 指定），DaVinci Resolve **Studio** 18.x（外部脚本 API 需 Studio 版；macOS 用 `/usr/bin/python3` 调，Windows 用 64 位 Python 3.6–3.11；模块路径已在 `scripts/resolve/rv.py` 按系统自动选择），ffmpeg（不依赖 drawtext 滤镜，文字一律用 PIL 画成 PNG 再叠加）。
- 不安装 / 升级软件、不改系统设置、不买插件 / 素材 / AI 额度、不上传项目数据（远程渲染机也要先问）。不覆盖原始工程：改脚本先 `cp x.py x_backup_before_<改动>.py`，重渲前把旧成片改名保留。
- 磁盘常常只剩 2–3 GB：PNG 序列用完即转视频，及时删自己产生的中间文件（只删自己生成的）；Blender 无落盘需求时直接出 H.264（`--video`）。
- 不假装成功：每次渲染 / 编码后用 ffprobe 查时长、分辨率、帧数，并抽帧目检。

## 1. 工作流总览

1. **读需求 → 写镜头表**：每个镜头写清 时长、画面、运动、转场、字幕 / 配音、素材来源。总时长先按配音语速倒推（见 §6）。
2. **素材审计**：列出用户素材（图、视频、图表、logo），标记不能用的。需要外部素材时见 §7。
3. **样片先行**：每个 3D 镜头先出 `--test` 关键帧或 `--preview`（540p、低采样 mp4）给用户确认，再正式渲染。用户说“直接做 / 我去睡了”时可跳过确认，但仍自查。
4. **3D 镜头**（Blender，§2）→ **合成 / 转场**（Resolve Fusion，§3；简单镜头可跳过，直接用 Blender 合成器）→ **2D 动效镜头**（§4）→ **装配**（ffmpeg，§5）→ **调色**（Resolve，§10）→ **配乐 / 真人配音 / Fairlight 混音**（§11–13）→ **逐帧质检**（§8）→ 试听 → 交付（§14）。
5. 长任务挂后台（`run_in_background`），用日志文件 + 完成标记串联；夜间流水线脚本按阶段 `touch logs/<stage>_done`。

## 2. Blender（3D 镜头）

库：`scripts/blender/common.py`（复制到项目的 `blender/` 下，按项目改 `V2` / `PHOTOS` 路径与配色）。示例场景：`scripts/blender/example_scene_centrifuge_lab.py`。

- 运行：`Blender -b --factory-startup --python shot.py -- [--test --tf 30,75] [--preview] [--video] [--fast-shadows] [--samples 32] [--end 150] [--outdir DIR]`
  - `--test --tf`：只渲指定帧 PNG（几秒一张），用来查构图 / 朝向。
  - `--video`：直接出 H.264 CRF16（`render/<SHOT>/video_0001-0150.mp4`）。
  - `--fast-shadows`：只保留最强灯光阴影、小物体不投影 → 约 5× 提速，画面几乎不变。
  - `--end N`：只渲前 N 帧（局部修正后再与旧片拼接）。
- `scene()`：EEVEE、AgX “Medium High Contrast”、海军蓝世界色、30 fps。
- 材质：`principled(...rim_col, rim, alpha)` = Principled + 菲涅尔边缘自发光（统一的“医学可视化”质感）；`emit()` 自发光带透明关键帧；`photo_panel()` / `text_panel()` 把照片 / 文字 PNG 做成 3D 卡片。
- 氛围：`dust()` 光尘粒子、`comp_glow()` 合成器辉光 + 暗角 + 色散、`camera(fstop=)` 浅景深、`keys()` 镜头关键帧、`show_from()` 按帧显隐（隐藏物体不参与渲染 → 提速）、`hard_cuts()` 关键帧改成硬切。
- 性能经验：小物体 `visible_shadow=False`；粒子 / 实例数控制在几百；不用的物体按帧隐藏；EEVEE 采样 16（测试）/ 32（成片）足够。三维照片“画廊”类镜头贴图多、8 GB 内存会换页卡死 → 改用 2D 动效做。
- 朝向坑：放射状排列的物体（离心管、花瓣、辐条）用 `rotation_mode="XYZ"`、`rotation_euler=(0, tilt, angle)`：先在自身坐标倾斜、再绕中心轴分布。用 `ZYX` 会让所有物体朝同一方向倒（看起来很假）。
- 文字尽量不放进 3D（会随镜头漂出画面）：做成 2D 标签在合成 / 装配时叠加；必须放 3D 时用 `face_camera()`。
- 局部修正：只重渲出问题的帧段（`--end`），再用 ffmpeg `trim + concat` 与旧片拼接，检查拼接点前后帧。

## 3. DaVinci Resolve（Fusion 合成、转场、调色）

文件：`scripts/resolve/rv.py`（连接已运行的 Resolve）、`example_fusion_comp.py`（整套节点搭建模板：Loader / Merge / Transform / ZoomBlur / SoftGlow / BrightnessContrast / 遮罩闪光 / 文字图层，`anim()` 关键帧）、`fusion_render.py`（加 Saver，用 `comp.Render()` 出 PNG 序列——绕过 Deliver 页对脚本改动的合成不生效的问题）、`resolve_ctl.sh`（macOS：`quit_resolve` / `start_resolve` / `chunk` 分段渲染函数）/ `resolve_ctl.ps1`（Windows：`Stop-Resolve` / `Start-Resolve` / `Test-ResolveApi`）。

- macOS 必须用 `/usr/bin/python3` 运行 Resolve 脚本（Windows 用 64 位 Python 3.6–3.11）；Resolve 要先开着（macOS `open -a "DaVinci Resolve"`，Windows `resolve_ctl.ps1` 的 `Start-Resolve`，然后轮询 API 就绪）。
- 工程命名固定，脚本里“有则载入、无则新建”，时间线同名先删再建；节点名用前缀分组（BASE_ / PARTICLES_ / TRANSITION_ / TEXT_ / FINAL_COLOR_），方便后续脚本按名字改。
- **屏幕锁定时**“Render completed!”提示框关不掉，会阻塞 API（调用返回 None）：每个渲染任务前后 `quit_resolve` → `start_resolve`。不要往锁屏界面打字。用户在旁时由我自己关掉 Resolve 弹窗。
- 大合成（>200 帧）分段渲染（每段 110–220 帧，段间重启 Resolve），逐帧 `mv` 合并进主序列（不要 `rm -rf` 后整体移动——磁盘满时会丢帧）。Resolve 内存不足会崩（出现 `-reportCrash` 进程）。
- Fusion Loader 读 ProRes 4444 mov（`ffmpeg -c:v prores_ks -profile:v 4444 -pix_fmt yuva444p10le`）比读 PNG 序列稳；改了 Blender 帧后记得重建这个 mov，否则合成里看不到改动。
- 强转场做法（用户点名要的“高级转场”）：前镜头 Transform 推近（Size 1→3.2）+ ZoomBlur 0→.55，后镜头从关键点 Bloom（Size .35→1，中心从关键点移回画面中心）+ ZoomBlur .45→0，中间遮罩闪光 + SoftGlow 光爆（gain 0→2.2→0，约 24 帧）。光爆后要压一下亮度（BrightnessContrast Gain .72）避免整屏发白。
- 渲染完统一用 ffmpeg 编码：`-c:v libx264 -crf 16 -pix_fmt yuv420p -movflags +faststart`。

## 4. 2D 动效镜头（PIL → ffmpeg）

库：`scripts/motion2d/mg.py`；示例：`example_shots2d.py`（S05 分屏、S08 流程扫描揭示、S09R 柱状图、S10 竖幅三联 + 圆形展开、S14 商业模式闭环 / 同心圆市场 / 五年柱状图、S16 拼块墙 → 合影 → 胶片带横移、B2/B3 章节卡）。

- `run(path, N, draw, --check)`：逐帧 `draw(f)` 生成 RGBA，管道给 ffmpeg（rawvideo → libx264 CRF16）；`--check 40,120,230` 只出几帧 JPG 先看构图。
- 背景 `background()` 与 3D 镜头同色（径向海军蓝 + 暗角）+ `Dust` 光尘 → 2D / 3D 无缝衔接；照片统一 `grade()` 冷调。
- 照片入场方式要多样（不要全一种）：`reveal()` 的 iris / wipe / blinds / tiles、翻牌、Ken Burns `kb()`、卡片下落 `eback`、分屏推移、胶片带横移、拼块墙推进。
- 文字：`type_on()` 逐字上浮 + 深色模糊阴影；浅色照片上先 `side_scrim()` 压暗再放字。数据来源小字 `tag(y=1040)`，避开字幕区。
- 图表：`bar_chart()` 柱子生长 + 误差线 + 金色显著性括线；柱高用真实数据（数据从原图像素测量见 bio-video）。画柱子时高度 < 1 px 要钳制，否则 PIL 报 `y1 must be >= y0`。

## 5. 装配（ffmpeg）

模板：`scripts/assemble.py`（复制到项目根目录改 SEG / LINES）。

- `SEG = [(名字, 文件, 入点, 时长, 进入转场, 转场时长, 字幕键)]`；转场用 xfade：fade / dissolve / zoomin / smoothleft / slideleft / wipeleft / circleopen / radial / fadeblack。同一节奏里交替使用，不要全是 fade。
- 同一源文件拆成多段（为了去掉中间一段或按镜头挂字幕）：相邻段重叠 0.2 s、入点同步后移（两侧是同一时刻的帧，交叉淡化看不出）。**不要用 1 帧的 xfade**（ffmpeg 会出错，成片只剩十几秒）。
- 局部补丁：`PATCH` 在某段的某时间窗叠加 PNG（例如 3D 标签漂出画面时用固定 2D 标签盖住）。
- 字幕：PIL 画成 1920×200 透明条（粗体 54 px、6 px 深色描边、关键词亮黄 (255,210,60)），`-loop 1 -t dur` + `setpts=PTS+t0/TB` + `overlay eof_action=pass` 依次叠加；同时输出 SRT 和无字幕版。fade 参数写 `0.4` 不要写 `.4`。
- `--short` 分支示范了同一套素材出 1 分钟版：各镜头取精华段 + 独立文案（`LINES` / `SEG` 覆盖）。
- `--check` 只打印时间线和字幕时间，不编码。

## 6. 文案、字幕与配音稿

- 语速基准：中文配音 **1.0 倍速实测约 5.4 字/秒，规划按 5.2 字/秒**（含逗号停顿）；0.8 倍速约 4.5 字/秒。先问用户用几倍速，最好让用户给一两句样例配音实测（数字、英文缩写按读出来的字数算：500 → 五百、AUC → A U C）。每段配音 ≤ 画面可见时长（时长 − 转场）；超了就加长镜头或删字。
- 说法参照用户给的示例片：一条连续的叙事，用“当下 / 为此 / 我们 / 并 / 同时 / 目前 / 预计”串起来，短句、有数字；不要逐镜头各说各话。
- 每个版本都生成配音稿 md：| 段 | 画面 | 时间 | 字幕 | 配音输入（缩写改成可读形式）| 预计配音时长 |，超时段标 ⚠，写明导出命名（`short_01.mp3`…）和放置目录。配音到位后：按 §12 切句对齐、字幕改为跟随语音，按 §13 在 Fairlight 混音。

## 7. 外部素材（视频网站下载）

- 只用免费且许可允许商用 / 比赛使用的来源，例如 Pexels、Pixabay、Mixkit、Coverr、Wikimedia Commons（看具体许可）、NIH / NIAID 等公共领域科研图库；不用付费素材，不用带第三方 logo / 水印的画面，不冒充真实机构。
- **每次下载前先在对话里问用户**：说明文件名、来源网址、大小、许可类型，得到同意再下。下载文件放项目的 `02_Research_Assets/stock/<来源>/`，并在 README 里记录来源与许可（需要署名的在片尾或字幕处署名）。
- 优先用用户自己的素材；外部素材只用来补实拍 / 空镜，统一过 `grade()` 或 Resolve 调色，保证色调一致。

## 8. 质检（交付前必做）

- 每次成片后：ffprobe 查 1920×1080、30 fps、时长；做**半秒一帧的接触表**（`fps=2,scale=256:-1,tile=10x7`，一行 = 5 s，方便换算时间）逐格看。
- 必查：任何画面停留 < 1.5 s 的“一闪而过”（尤其是镜头入点 / 出点落在源片的溶解中间）、整屏发白 / 发灰的转场帧、空画面、文字被裁或重叠、字幕与来源小字相撞、结尾 logo / 标题是否停留够（≥ 2 s）。
- 发现问题 → 改入点 / 出点或转场类型 → 重编码 → 只抽问题区间复查（用 `-ss` 单独抽，不要用 `select` 多区间 + `fps`，会补帧误导）。
- 汇报时如实说明：做了什么、检查了什么、哪些还没做（例如还没有配音 / 音乐）。
- 关键节点给用户发预览（接触表或低码率 mp4），重大改动（重排叙事、换镜头）先确认。

## 9. 交付物

- `09_Final_Export/<片名>_正式版.mp4` + `_上传版.mp4`（命名与试听流程见 §14）、`_无字幕.mp4`、`.srt`；配音稿 md；README 记录每个镜头的脚本 / 参数 / 改动史，方便下次只改一处重出。
- 用户只要某一版时（例如“以后只改 1 分钟版”），记到记忆里，后续只维护那一版，但不要删掉另一版的脚本和参数。

## 10. Resolve 调色（成片级）
脚本：`scripts/resolve/grade_by_shot_cdl.py`。
- 字幕是烧在画面里的，**先给无字幕母版调色，再叠字幕**（否则白字 / 黄字会被调偏）。
- 按镜头切段（切点取相邻转场中点），每段套 CDL（`TimelineItem.SetCDL({NodeIndex, Slope, Offset, Power, Saturation})`），按镜头类型分三套：
  - 3D 机制：Slope 1.03/1.015/0.99，Offset −0.008/−0.004/+0.004，Power 1.08/1.065/1.045，Sat 1.10（海军蓝更深、高光微暖、更有层次）；
  - 2D 数据图：只轻提对比（Power ≈1.035，Sat 1.03）——不能改数据配色；
  - 实拍 / 照片：Slope 1.04/1.02/0.985，Offset 暗部微冷，Power ≈1.055，Sat 1.06（自然偏暖）。
- 调色时间线出 ProRes 422 HQ 中间文件 → 叠字幕 → 进混音时间线。调完做调色前 / 后对比图给自己核对。

## 11. 配乐
脚本：`scripts/audio/music_key_tempo.py`（色度谱 + Krumhansl 模板判调式，估 BPM、亮度）。
- 先分析用户的示例片（调式 / 速度 / 亮度），作为选曲目标。宣传片默认：**大调、有钢琴、明亮、逐渐推进、有自然结尾**。小调曲子用户会觉得“阴森森的”。
- 免费来源首选 Mixkit（页面 JSON-LD 里有曲名 / 风格 / 时长 / mp3 直链，用 curl 抓 `tag/piano|inspirational|uplifting|cinematic` 列表），许可 Mixkit Stock Music Free License（可商用、无需署名）。下载前列候选表（曲名 / 风格 / 时长 / 大小 / 许可）请用户确认，下载后分析，只留选中的一首 + LICENSE 说明，其余移废纸篓。
- 剪法：用 ebur128 短时响度看段落结构，选入点让**曲子的自然结尾落在片尾 logo**，高潮落在数据 / 商业段；开头 1.5 s 淡入。

## 12. 配音（真人优先）
脚本：`scripts/audio/split_voice.py`。
- 用户会嫌 AI 配音“太假”。AI 配音只当占位 / 测时长用；最终以真人录音为准。用户只给一整条录音（m4a）时：
  1. 测噪声底与响度（10 ms 能量分位、ebur128）；不在 ffmpeg 里降噪——**降噪、混音都在达芬奇做**（用户要求）。
  2. 无语音识别也能对齐：`split_voice.py` 按停顿切句 + 动态规划按读音字数对齐到字幕行（数字 / 英文按读音估长，复杂读法给 `say`），连读的长句自动在能量最低点加“软切点”并标 ↔；逐句核对标 ⚠ 的行（录音结尾的拖尾 / 杂音常让最后两句偏移，在参考项目的真人录音上实测 1–20 句与人工核对一致，21–22 句需手动修正）；“一口气读完”的两句**整段放一个片段、只按时间拆字幕**（切开会在“区”这类字头产生咔哒杂音——真实踩过）。
  3. 需要逐字转写时：本机 Buzz / MacWhisper 默认没有模型，下载模型需征得同意；HF 直连慢可走 hf-mirror.com（实际仍跳转 HF CDN，约 0.6 MB/s），`curl -C -` 断点续传。来不及就先不依赖转写。
  4. 排句：每个镜头的句子从“镜头起点 + 0.35×转场”开始，句间停顿保留原录音的 0.12–0.3 s；允许句尾跨过切点 ≤ 0.6 s（J/L-cut，自然）；最后一句必须在片尾前结束。
  5. 字幕跟随配音：起 = 句起 − 0.02 s，止 = 句止 + 0.2 s（不与下一句重叠）。

## 13. 混音（Fairlight，必须在达芬奇里做）
脚本：`scripts/resolve/build_audio_mix_timeline.py`（V1 字幕画面、A1 逐句配音按 recordFrame 定位、A2 原始音乐，只建时间线，不做处理）。
- Resolve 18.1 脚本 API 不能设音量 / EQ / 动态 / 音轨效果（音频 TimelineItem.GetProperty() 为空），只能在 Fairlight 页界面里操作，两种方式：
  - **助手有屏幕控制能力**（如 Claude Code 的 Computer Use）：自己操作。先请用户别动鼠标；指针被用户动过会报错，重新激活 Resolve 再试；用户说“等下”立刻释放控制。下面的像素坐标 / 拖动比例按 1389×868 逻辑分辨率、中文界面记录，环境不同先截图重新定位。
  - **没有屏幕控制**（Codex CLI、Gemini CLI 等纯命令行助手）：把下面的人声 / 音乐参数整理成逐步清单（哪条轨 → 哪个窗口 → 哪个旋钮 → 目标值）交给用户在 Fairlight 里手动设置，用户保存后再由脚本渲染、测响度、查杂音。
- 操作要点（调音台在右侧，向下滚动可看到“均衡器”行）：
  - 推子直接上下拖（约 3.7 px/dB），看推子上方数值核对；
  - Track FX “Voice Iso”（语音隔离 = 降噪）**单击**开关（黄色 = 开）；双击会再切换一次，别双击；
  - 双击“动态”/“均衡器”缩略图打开窗口，左上 × 关闭；开关、“发送 / 查听”按钮单击即可；
  - **旋钮只能左右横向拖**（上下拖、滚轮、数值框输入都无效），拖完 zoom 读数值再微调；
  - EQ 频段按钮（Band 1 等）单击启用；
  - 改完 cmd+S 保存工程。
- 人声（A1）：Voice Iso 开（默认强度）；EQ Band1 高通 ~75 Hz、Band4 4 kHz +1.6 dB；压缩器开（默认 −15 dB 2:1）+ 侧链“发送”。
- 音乐（A2）：推子 −11 dB；EQ Band3 ~458 Hz −2.3 dB、Band4 ~3.1 kHz −4.5 dB（给人声让频，比压音量自然）；压缩器开 +“查听”（侧链）：阈值 −24、比例 1.6:1、拐点 60、启动 40 ms、保持 84 ms、释放 1.2 s（只压 1–3 dB）。**不要用 ffmpeg 硬闪避 6–8 dB**——用户听出“泵感”。
- 渲染后测：ebur128 响度（目标成片 −16 LUFS、峰值 ≤ −1 dB；Fairlight 出来约 −17.7 → 导出时整体 +1.7 dB 并限幅）、点击 / 爆音扫描（10 ms 窗口 max|Δx|/RMS，正常 < 5）。

## 14. Resolve 交付与常见坑
- 时间线从 01:00:00:00（帧 108000）开始：`AppendToTimeline` 的 `recordFrame` 必须加 `tl.GetStartFrame()`，否则画面放在渲染范围外 → 整片黑屏（真实踩过）。
- Deliver 渲染 H.264：`SetRenderSettings({"VideoQuality": 40000})`（kbps）；写 0 会得到几十 kbps 的废片。
- 不要覆盖已导入 Resolve 的同名媒体文件（会报“未能被正确解码”而渲染失败）：写新文件名，再 `MediaPoolItem.ReplaceClip(新路径)`；只换某几句配音用 `Timeline.DeleteClips([items], False)` + `AppendToTimeline`，不要重建时间线（重建会丢掉 Fairlight 设置）。
- 音频片段 `GetClipProperty("Frames")` 可能为空，用秒数 × fps 计算。
- **用户要先试听时**：先出 `试听_*.mp4`，等确认再出正式版；中途用户说“不用渲染了”就停。
- 交付命名：`<片名>_正式版.mp4`（Resolve 原始码率，约 300 MB）+ `<片名>_上传版.mp4`（CRF17，约 55 MB，推荐提交）+ `.srt`；试听件、中间件在确认后删除（移废纸篓，并告诉用户可恢复）。
