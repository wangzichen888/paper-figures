# paper-figures

[![CI](https://github.com/wangzichen888/paper-figures/actions/workflows/ci.yml/badge.svg)](https://github.com/wangzichen888/paper-figures/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Release v0.3.1](https://img.shields.io/badge/Release-v0.3.1-00A087.svg)](https://github.com/wangzichen888/paper-figures/releases)

**[English](README.md)** | 简体中文

面向**科研论文与数学建模竞赛**的独立、可复现绘图工具包与 **Agent Skill**：内置 **12 套纯 Matplotlib + NumPy 科研配方**、**5 套出版级主题**、**7 组期刊/会议/汇报预设（`--venue`）**、**声明式多面板组合图（`builtin:composite`）**、**SHA-256 溯源台账**，以及**一键目录质检报告（`check --dir --report`）**。

![默认 Matplotlib 与 paper-figures v0.3.1 效果对比](docs/gallery/hero-comparison.png)

### 最短一键复现命令
```bash
paper-figures build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs
paper-figures check --dir build/showcase --report build/showcase/qa_report.md
```

---

## 5 套出版级主题 & 7 组版面预设（`--venue`）

![五套内置主题横向对比](docs/gallery/themes-5.png)

| 预设（`--venue`） | 全宽 | 半栏宽度 | 默认主题 | 基准字号 | 适用场景 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `nature` | `180.0 mm` | `89.0 mm` | `nature` | `8.0 pt` | Nature / NPG 系列期刊 |
| `science` | `178.0 mm` | `85.0 mm` | `nature` | `8.0 pt` | Science 系列期刊 |
| `ieee` | `181.6 mm` | `88.9 mm` | `ieee` | `8.0 pt` | IEEE Transactions（黑白打印友好） |
| `neurips` | `139.7 mm` | `67.5 mm` | `journal` | `8.0 pt` | NeurIPS 会议 |
| `icml` | `171.5 mm` | `82.6 mm` | `journal` | `8.0 pt` | ICML 会议 |
| `mcm` | `146.4 mm` | `71.0 mm` | `competition` | `8.0 pt` | 美赛/国赛与 A4 论文 |
| `slides` | `240.0 mm` | `116.0 mm` | `competition` | `11.0 pt` | 学术汇报 / 组会 PPT |

---

## 12 个内置配方 + 声明式组合图（`builtin:composite`）

浏览全部 19 张纯合成可复现示例图（`F01`–`F19`）：**[docs/GALLERY.md](docs/GALLERY.md)**。

- **对比与分布**：`builtin:interval`（区间/龙卷风敏感性）、`builtin:bar_grouped`（分组柱状/消融/显著性括号）、`builtin:stacked_bar`（绝对/100% 堆叠）、`builtin:distribution`（1–8 组小提琴+IQR+抖动散点）、`builtin:radar`（3–10 维雷达图）
- **趋势与关系**：`builtin:trend`（阶梯/线性+置信带+NaN 缺口）、`builtin:multi_trend`（双编码交叉折线+直接末梢标注）、`builtin:scatter_reg`（OLS 回归+近似 95% 置信带+Pareto 前沿+防重叠标签）、`builtin:cdf_roc`（ROC 自动 AUC/Youden + 经验 CDF 分位点）
- **矩阵与流程**：`builtin:matrix`（混淆矩阵，行列对齐+不等分母行总数）、`builtin:heatmap`（通用发散/下三角相关性热图）、`builtin:flow`（圆角角色流程图）
- **多面板组合**：**`builtin:composite`**（纯 YAML 声明 2×2 等组合图，支持缺子图 CSV 静态拦截）

---

## 快速开始

> **分发说明**：目前通过 GitHub 源码及 Release 附件（wheel / sdist）分发，尚未发布至 PyPI。`wheel` 包含 Python 包与 `paper-figures` CLI；`sdist` 与源码仓库额外包含 `examples/paper-showcase/`、`tools/render_gallery.py`、`docs/`、`tests/` 与 `skills/paper-figures/`。

**macOS / Linux (bash)：**
```bash
git clone https://github.com/wangzichen888/paper-figures.git
cd paper-figures
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[docx]"
.venv/bin/paper-figures check --spec examples/paper-showcase/figures.yaml --strict
.venv/bin/paper-figures build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs
.venv/bin/paper-figures check --dir build/showcase --report build/showcase/qa_report.md --strict
```

**Windows (PowerShell)：**
```powershell
git clone https://github.com/wangzichen888/paper-figures.git
cd paper-figures
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[docx]"
.\.venv\Scripts\paper-figures.exe check --spec examples/paper-showcase/figures.yaml --strict
.\.venv\Scripts\paper-figures.exe build --spec examples/paper-showcase/figures.yaml --out build/showcase --venue nature --svg --strict-glyphs
.\.venv\Scripts\paper-figures.exe check --dir build/showcase --report build/showcase/qa_report.md --strict
```

**仅检查已有图片或稿件（无需 `figures.yaml`）：**
```bash
.venv/bin/paper-figures check --figure path/to/fig.pdf --figure path/to/fig.png --strict --json
.venv/bin/paper-figures check --paper manuscript.pdf --docx manuscript.docx --strict --json
```

**一键复现全部 19 张 Gallery 示例图：**
```bash
.venv/bin/python tools/render_gallery.py --out build/gallery
```

## 接入 AI Agent Skill（Antigravity / Claude Code / Cursor / Codex）

与纯提示词 Skill 不同，`skills/paper-figures/SKILL.md` 背后有确定性的 Python CLI 护栏：**缺 CSV 静态失败停机、未知统计量保留 `[TBD]`、自动检测灰度对比度与字号下限**。
- 将 `skills/paper-figures/` 复制到对应客户端的 skills 目录（如 `.agents/skills/paper-figures/` 或 `~/.claude/skills/paper-figures/`），并安装本包即可使用。

## 测试与隐私自检
```bash
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -B -m pytest tests -q -ra
python tools/privacy_scan.py --target . --ignore-dev-dirs --json
```

## 安全边界与开源协议
- 默认仅执行内置安全配方（`builtin:*`），`check --spec` 不导入外部脚本；外部 `script:` 需显式传入 `--allow-external-scripts --trusted-root <dir>`，且为**同进程执行**（非 OS 容器沙箱）。
- 本项目自身代码采用 **[GNU AGPL v3.0 or later（`AGPL-3.0-or-later`）](LICENSE)** 协议开源；核心依赖 `pymupdf` 独立适用 Artifex 的 AGPL-3.0 或商业双许可（替换依赖或购买 `pymupdf` 商业授权不会改变 `paper-figures` 本身的开源许可）。详见 [SOURCES.md](SOURCES.md) 与 [CHANGELOG.md](CHANGELOG.md)。
