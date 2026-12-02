# Munkres Topology 复刻项目

> 状态数字见工作区 `工程化/PROJECT_STATE.md`（不在本 repo）。

James R. Munkres *Topology* (2nd Edition) 的 LaTeX 复刻。产出两个 PDF：

- **`Topology_by_Munkres.pdf`** —— 内文，**596 页**（全书 14 章正文、前言、版权页、参考文献及索引，共 **193 个图源 / 194 个图 PDF**，全页统一 21×29.7cm）
- **`Cover.pdf`** —— 封面，**单页 45×29.7cm 跨页**（封底 21cm │ 书脊 3cm │ 封面 21cm）

> 封面与内文**分开编译**：合成一个 PDF 时阅读器会按最宽页（45cm）缩放，导致 21cm 的正文页看起来偏左；且印刷时封面本就单独出片。

## 编译

```bash
make          # 完整编译（内文 + 封面；latexmk 自动收敛 + 自动 biber/makeindex）
make cover    # 仅编译封面（Cover.pdf；TikZ overlay 需两趟定坐标）
make index    # 仅重建索引
make quick    # 单次快速编译（语法检查/调试）
make clean    # 清理中间文件
```

- 使用 **XeLaTeX**，需要 TeX Live 2025+；Python 3.10+。
- **`make` = latexmk**（`latexmk -pdf -xelatex --shell-escape`）：自动重复编译到收敛，并自动跑 `biber`/`makeindex`，确保 hyperref `/PageLabels` 分界与书印页码一致。`make quick`/`make bib` 为低遍数，仅调试用。

## 快速章级预览（可选）

日常改正文或单章时，可以不跑整书（在仓库根目录执行）：

```bash
python preview/preview.py generate
python preview/preview.py build 9
python preview/preview.py verify --all
```

`preview/` 是只读工具，不参与 `make`、CI 或发布 PDF；详见 [`preview/README.md`](preview/README.md)，阶段计划见 [`preview/ROADMAP.md`](preview/ROADMAP.md)。

## PDF 发布策略

日常改动用 `preview/` 章级预览，**不要**在每次改动后重编并提交整书 PDF：

- 预览输出只在 `preview/out/`（gitignored）
- `Topology_by_Munkres.pdf` / `Cover.pdf` 只在**最终收工/发布**时用 `make` 重建
- 重建后核对页数、目录/索引/PageLabels，再由你提交 PDF

## 文件结构

```
├── chapters/                   # 14 章正文 + 前言/版权 + cover2.tex（封面/书脊/封底合版）
├── figures_src/                # 插图源（fig_N.M.tex）
├── images/                     # 插图 PDF/PNG + ISBN 条码
├── preview/                    # 只读章级/实时预览工具（不参与 make/CI）
├── tools/                      # CI 图引用检查（check_figures.py）
├── fonts/                      # 字体文件（XeTeX）
├── TopologyBook.sty            # 样式文件（内文）
├── Topology_by_Munkres.tex     # 主文件（内文）
├── Cover.tex                   # 封面主文件（独立编译）
├── Topology_by_Munkres.ist     # makeindex 样式
├── Bibliography.bib            # 参考文献（25 条）
└── Makefile                    # 编译脚本
```

> 注：原始扫描 PDF 及 OCR/索引中间产物已 `.gitignore`（`OCR_files/`），存放于本仓库外
> `..\论文素材\3.Munkres原始扫描文本 (Doc2X)\`，不以目录形式出现在仓库内。
>
> 工程文档（`PROJECT_STATE` / `CONTRIBUTING` / `CHANGELOG` / `docs/` / `.devcontainer/`）
> 在工作区 `../工程化/`，不在本 repo。

## 现状

- 14 章正文 + 前言；**源码构建 596 页**（内文）+ 封面跨页；仓库跟踪 PDF 当前 595 页，收工时重建。
- 图源 **193** 个、图 PDF **194** 个（含 ISBN 条码）、历史 PNG 193 个；详见工作区 `工程化/PROJECT_STATE.md`。
- 目录 TOC 已与原书对齐；`/PageLabels` 经 latexmk 收敛，阅读器页码与书印一致。
- 索引已进书（`194` 条 `\idx`，书末含 Index 页）；`\label` 552 处、`\hyperref` 406 处。
- 左右边距 1.55cm（对齐原书版心占页宽 85% 的实测比例）。
