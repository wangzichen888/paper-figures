# paper-figures

[![License: AGPL-3.0-or-later](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue.svg)](LICENSE)

**[English](README.md)** | 简体中文

面向**科研论文与数学建模竞赛**的独立、可复现绘图工具包与 Agent Skill：用声明式 `figures.yaml` 驱动出图，内置三套论文主题（`journal`、`engineering`、`competition`）、全宽/半栏原生字号适配、可移植 SHA-256 图表台账，以及 PDF / PNG / SVG / DOCX 自动化提交前质检。

![paper-figures 示例：区间对比图](docs/gallery/F01.png)

查看全部 12 张纯合成可复现示例图：**[docs/GALLERY.md](docs/GALLERY.md)**。

## 核心特性

- **清单驱动构建（`figures.yaml`）**：严格 Schema 校验、6 个内置安全配方（`builtin:interval`、`builtin:distribution`、`builtin:trend`、`builtin:multi_trend`、`builtin:matrix`、`builtin:flow`）、写前归属校验与失败全量回滚、`status: final` 默认严格缺字拦截，以及带相对路径与 SHA-256 的 `figure_registry.csv`。
- **防踩坑科研绘图配方**：
  - 水平区间图与单因素敏感性龙卷风图（垂直基线 `ax.axvline`、重点强调带、右对齐数值列）
  - 1–8 组分布图（小提琴 + IQR 箱线 + 白描边中位点 + 颜色/形状双编码散点）
  - 阶梯/线性趋势与置信带（`post` 阶梯顶点对齐、显式 `allow_gaps=True` NaN 缺口断开）
  - 双编码交叉折线图（颜色 + 线型 + 标记点 + 交叉标注）
  - 混淆矩阵热图（严格区分 `counts` / `proportions`，支持不等分母行总数显示）
  - 角色配色圆角流程图
- **多层自动化质检（`paper-figures check`）**：
  - 静态清单检查（`--spec`）：零代码执行
  - 单图检查（`--figure`）：PDF 宽度、字体嵌入、矢量/混合/位图判定、PNG 双轴/目标宽度 DPI 与透明底检测、SVG 缩放与 CSS 选择器/继承字号联算
  - 稿件检查（`--paper` / `--docx`）：独立检查 PDF 与 DOCX（扫描/不可提取页降级为 `UNKNOWN`，不误报 `PASS`）、编号连续性与首引顺序检查
  - 台账检查（`--registry`）：相对路径完整性与逐格式 SHA-256 校验
- **自带 Agent Skill**：`skills/paper-figures/SKILL.md`（缺数据即停机、未知统计量保留 `[TBD]`、只读质检边界清晰）。

## 快速开始

### 1. 创建虚拟环境并安装

**macOS / Linux (bash)**
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[docx]"
```

**Windows (PowerShell)**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[docx]"
```

### 2. 校验、构建并审计示例图

**macOS / Linux (bash)**
```bash
.venv/bin/paper-figures check --spec skills/paper-figures/assets/demo/figures.yaml --strict
.venv/bin/paper-figures build --spec skills/paper-figures/assets/demo/figures.yaml --out build/demo --svg
.venv/bin/paper-figures check --registry build/demo/figure_registry.csv --figure build/demo/Figure_Demo.pdf --figure build/demo/Figure_Demo.png --figure build/demo/Figure_Demo.svg --strict
```

**Windows (PowerShell)**
```powershell
.\.venv\Scripts\paper-figures.exe check --spec skills/paper-figures/assets/demo/figures.yaml --strict
.\.venv\Scripts\paper-figures.exe build --spec skills/paper-figures/assets/demo/figures.yaml --out build/demo --svg
.\.venv\Scripts\paper-figures.exe check --registry build/demo/figure_registry.csv --figure build/demo/Figure_Demo.pdf --figure build/demo/Figure_Demo.png --figure build/demo/Figure_Demo.svg --strict
```

### 3. 复现全部 12 张 Gallery 示例图
```bash
python tools/render_gallery.py --out build/gallery
```

## 运行测试
```bash
# macOS / Linux
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -B -m pytest tests -q

# Windows (PowerShell)
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -B -m pytest tests -q
```

## 安全边界说明
- 默认仅允许运行内置构建器（`builtin:*`），`check --spec` 不会导入或执行任何外部脚本。
- 外部 `script:` 构建器默认禁用，须显式传入 `--allow-external-scripts --trusted-root <dir>`；授权脚本在**同进程**内执行（提供路径白名单与符号链接/联接拦截，**不是** OS 容器沙箱）。

## 开源协议
本项目采用 **[GNU AGPL v3.0 or later（`AGPL-3.0-or-later`）](LICENSE)** 协议开源，与核心 PDF 解析依赖 `pymupdf` 的 `AGPL-3.0` 许可条款保持一致。依赖详情见 [SOURCES.md](SOURCES.md)。
