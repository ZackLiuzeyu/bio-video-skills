# AGENTS.md — 给任何 AI 编程助手（Codex CLI、Gemini CLI、Cursor、Copilot、Claude Code 等）的入口

当用户要做视频 / 动画 / 3D 镜头 / 宣传片，或提到 Blender、达芬奇（DaVinci Resolve）、Fusion、Fairlight 时：

1. 先完整阅读 `pncs-video/SKILL.md`（通用流程、软件用法、质检、交付）。
2. 生物医药 / 医学 / 科研成果题材，再阅读 `bio-video/SKILL.md`（科学与合规底线、叙事、数据可视化规则）。
3. 脚本在 `pncs-video/scripts/`、`bio-video/scripts/`、`bio-video/examples/`：**复制到用户的项目目录再改**，用法见 `pncs-video/scripts/README.md`。
4. 项目根目录用环境变量 `PROJECT_ROOT` 指定；软件路径可用 `BLENDER`、`RESOLVE_PY`、`RESOLVE_SCRIPT_API`、`FONT_PATH` 覆盖（见 README §1）。

硬性规则（摘要，全文见 SKILL.md）：
- 不安装 / 升级软件、不买任何付费插件 / 素材 / AI 额度；下载任何文件前先向用户说明文件名、来源、大小、许可并得到同意。
- 不覆盖用户原始文件；不假装成功——每次渲染后实际检查文件、抽帧、测响度。
- 数据只用用户的真实材料；机制动画标注“机制示意”。
- 内存小的机器上 Blender 与 Resolve 不同时运行。
- 用户要求先试听时，只出 `试听_*.mp4`，确认后再出正式版 / 上传版。
- Fairlight 混音（音量、EQ、压缩、Voice Isolation）无法用 Resolve 脚本 API 完成：若你有屏幕控制能力就按 `pncs-video/SKILL.md` §13 操作；没有就把 §13 的参数整理成逐步清单交给用户手动完成，然后继续用脚本渲染与检查。
