# Munkres Topology 复刻项目

> 状态数字见工作区 `工程化/PROJECT_STATE.md`（不在本 repo）；本文件数字按 **fix5.68 正式产物（629 页）**填写。

James R. Munkres *Topology* (2nd Edition) 的 LaTeX 复刻。产出两个 PDF：

- **`Topology_by_Munkres.pdf`** —— 内文，**629 个 PDF 页 = 前言 xvi 页 + 书印 613 面**（labels `i–xvi`、`1–613`；含 14 章正文、前言、版权页、参考文献 2 页、索引 20 页；统一 21×29.7 cm A4）。图源 **193** 个（`figures_src/fig_*.tex`）、`images/` 内图 PDF **193** 个 + ISBN 条码 PDF 1 个（共 194 PDF）、历史图 PNG 193 个、条码 SVG 1 个。
- **`Cover.pdf`** —— 封面，**单页 455.50 × 303.00 mm = 45.550 × 30.30 cm（含四周 3 mm 出血；成品 449.50 × 297 mm = 44.95 × 29.7 cm）**：封底 21 cm │ **书脊 2.95 cm（29.5 mm = 印厂 629 页道林纸口径 29 mm + 0.5 mm 余量；2026-12-25 调整，原 30.19 mm）** │ 封面 21 cm，外加两侧各 3 mm 出血。

> 封面与内文**分开编译**：合成一个 PDF 时阅读器会按最宽页（45.6 cm）缩放，导致 21 cm 的正文页看起来偏左；且印刷时封面本就单独出片。
> 修改书脊（`chapters/cover2.tex` 的 `\spinewidth`）后必须**重新编译 Cover.pdf**，并同步 `print_edition/PRINT_SPECS.md` / `PAPER_AND_SPINE.md`。

## 编译

```bash
make          # 完整编译（内文 + 封面；latexmk 收敛 → 可复现索引管线 → 最终 PDF）
make cover    # 仅编译封面（Cover.pdf；TikZ overlay 需两趟定坐标）
make index    # 仅重建索引与最终内文（xelatex → 索引管线 → 最终 PDF）
make figures  # 重建全部 TikZ 插图源（figures_src/ → images/）
make quick    # 单次快速编译（语法检查/调试）
make bib      # 仅重建参考文献（xelatex + biber + xelatex）
make clean    # 清理中间文件（保留 PDF + .ist）
make dist     # 深度清理（只保留源码）
make index-legacy  # 旧版纯 makeindex 索引重建（仅调试；不是发布用索引）
```

- 使用 **XeLaTeX**，TeX Live 2025+（本项目在 2026 版实测）；Python 3.10+；索引 FB-07 求解需要 **PyMuPDF (`fitz`)**。
- **`make`** = `latexmk -pdf -xelatex --shell-escape`（自动收敛，自动跑 `biber`/`makeindex`），随后执行
  `python -I tools/index/build_index.py --repo . --rebuild-pdf`：后者运行可复现索引管线并用最终 `.ind` 重新出 PDF。
- 若环境没有 `make`，等价命令为：
  ```bash
  latexmk -pdf -xelatex -interaction=nonstopmode --shell-escape Topology_by_Munkres.tex
  python -I tools/index/build_index.py --repo . --rebuild-pdf
  ```
- 发布构建（含 Cover）：先 `make Topology_by_Munkres.pdf`（或 `make`），再 `make cover`。
  从干净源码（无 `.aux/.idx/.ind/.pdf`）构建的结果：**629 页**，`.idx` sha256 `9519ad54…4d58`，`.ind` sha256 `af63d0d6…d5c9`，20 页索引文本与发布 PDF 逐页一致（仅 PDF 创建时间不同）。

## 索引管线（可复现）

发布 PDF 的索引不是单次 `makeindex` 的直接产物，而是以下确定性后处理的结果（脚本与数据全部在仓库 `tools/index/` 内；运行需 TeX Live + Python 3 + PyMuPDF）：

1. `apply_sort_keys.py` + `mapping_full.json`：给 1768 条 `.idx` 条目写入隐藏排序键（映射 682 顶层 + 781 子项）。
2. `makeindex -r -s Topology_by_Munkres.ist`：`-r` 关闭隐式页码范围（2000 原书逐页列页码，如 `252, 253, 254` 而非 `252--254`）。
3. `fix_ind_seealso.py`：去掉 see/seealso 前 makeindex 多出的逗号（56 处）。
4. `postprocess_frontback_ind.py`：把条目前导 `via ` / `vs. ` 包成 `\textit{...}`（`via` 10 处、`vs.` 76 处）。
5. `apply_index_display_keys.py` + `display_key_mapping.tsv` + `indlib.py`：按内容寻址映射改写显示键（127 处 / 109 行）。
5b. `apply_index_page1_kludge.py`：在 FB-07 求解前为第 1 页右栏插入 `\enlargethispage{-7pt}`。
6. `fb07/solve_fb07.py`（+ `fb07_loop.py`、`apply_fb07_continuations.py`、`fb07/sandbox/`）：在独立 20 页索引沙盒里求 FB-07 页首续行表头 `\fbcont{... (cont.)}` 的不动点（format B、empty seed；收敛出 12 个表头）。沙盒运行前会复制当前仓库的 `TopologyBook.sty` 与 `fb07/sandbox/fonts/` 的 4 个 Times OTF。
6b. `apply_index_lastpage_balance.py`：根据沙盒 PDF 在最后索引页条目起点插入 `\vfill\penalty-10000`，平衡末页两栏。
7. 安装最终 `.ind` → `xelatex -no-pdf` ×2 + `xdvipdfmx -E`；最后对重新生成的 `.idx` 再跑一次 `apply_sort_keys.py`（保证仓库 `.idx` 始终是排序后版本，下次 `make` 不会用未排序 `.idx` 覆盖发布 `.ind`）。

中间产物与哈希写入 `.index_build/index_pipeline_report.json`（`make clean`/`dist` 清理）。**对 `Topology_by_Munkres.tex` / `TopologyBook.sty` 无需额外改动**：索引所需宏（`\idx*`、`\fbcont`、index 间距/栏宽等）已在当前 `TopologyBook.sty` 中；管线只写 `.idx/.ind` 与（`--rebuild-pdf` 时）PDF/aux。
历史外部脚本（`工程化/work/.../index_sort`、`index_display_layout`、`round2/fb07`）保留原样，兼容说明：其功能已等价收录到 `tools/index/`。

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
- 重建后核对页数（629）、目录/索引/PageLabels（末页 label 613）、`Cover.pdf` 尺寸（45.55×30.30 cm）与书脊（2.95 cm），再由你提交 PDF

## 文件结构

```
├── chapters/                   # 14 章正文 + 前言/版权 + cover2.tex（封面/书脊/封底合版）
├── figures_src/                # 插图源（193 个 fig_N.M.tex）
├── images/                     # 插图 PDF（193）+ ISBN 条码（pdf/svg）+ 历史 PNG（193）
├── tools/
│   ├── check_figures.py        # 图引用检查
│   └── index/                  # 可复现索引管线：build_index.py、排序/显示映射、FB-07 求解沙盒
├── preview/                    # 只读章级/实时预览工具（不参与 make/CI）
├── _symbols/                   # 图源共用的符号宏（13 个 figures_src 图源引用，勿删）
├── fonts/                      # 字体文件（XeTeX）
├── TopologyBook.sty            # 样式文件（内文）
├── Topology_by_Munkres.tex     # 主文件（内文）
├── Cover.tex                   # 封面主文件（独立编译）
├── Topology_by_Munkres.ist     # makeindex 样式
├── Bibliography.bib            # 参考文献（25 条）
├── Makefile                    # 编译脚本
└── README.md
```

> 注：原始扫描 PDF 及 OCR/索引中间产物已 `.gitignore`（`OCR_files/` 等），存放于本仓库外
> `..\论文素材\3.Munkres原始扫描文本 (Doc2X)\`，不以目录形式出现在仓库内。
> `.idx/.ind/.ilg` 仍按 TeX 习惯 gitignore；它们由 `make`/`make index` 可复现生成。
>
> 工程文档（`PROJECT_STATE` / `CONTRIBUTING` / `CHANGELOG` / `docs/` / `.devcontainer/`）
> 在工作区 `../工程化/`，不在本 repo。

## 现状（Round30 正式）

- 主 PDF：**629 页**（xvi 前言 + 书印 **613 面**，末页 label 613），A4；印刷版 `print_edition/Topology_print.pdf` 同样 629 页（95% 缩放、镜像边距）。
- 封面：`Cover.pdf` **455.50 × 303.00 mm**（45.55×30.30 cm，含 3 mm 出血；成品 44.95×29.7 cm）；书脊 **2.95 cm**（29.5 mm = 29 mm + 0.5 mm 余量，2026-12-25）。
- 图源 **193** 个（`figures_src/fig_*.tex`）、`images/` 中图 PDF **193** 个（另 1 个 ISBN 条码 PDF）、历史 PNG 193 个、条码 SVG 1 个。
- 目录 TOC 已与原书对齐；outline **111** 条（L1 6 / L2 14 / L3 91）；PDF 内部链接 **2289** 条（图引用 199 个编号/215 个链接矩形、索引 1663、TOC 111、其他 316）；`/PageLabels` 经 latexmk 收敛，阅读器页码与书印一致（`i–xvi`、`1–613`）。
- 索引已进书：**20 页**（labels 594–613）。源中 1768 条索引命令（`\index` 1650 + `\idx` 88 + `\idxit` 12 + `\idxrm` 18）→ makeindex 1768 条 accepted → `.ind` 1463 条目（682 顶层 `\item` + 781 `\subitem`，另 13 个 `\fbcont`（1 定义 + 12 页首续行表头）、56 个 see/seealso、76 个 `\textit{vs.}`）。
- `\label` **520** 处（chapters；主 tex 0）、`\hyperref` **424** 处。
- 左右边距 1.55 cm（对齐原书版心占页宽 85% 的实测比例）。
- 版本标识：内文正文/ CIP 记录以 2000 第 7 印次为参照（CIP 原始 ISBN `0-13-181629-2`）；封面按参考照片（Pearson Modern Classics，ISBN `978-0-13-468951-7`）制作，内文版权页底部 ISBN 已同步为 `978-0-13-468951-7`；说明见 `Cover.tex`、`chapters/cover2.tex`、`chapters/copyright.tex` 与 `covers/README.md`。
- 已知布局差异（登记为 accepted）：PDF p378（label 362）现为 Ch8 末页正文，Part II 在 p379（recto，label 363），p380（label 364）为 Part II 后的空白页（2000 书版 p318 有正文、Part II p319；当前正文比书版多占一页）；参考文献起于 p608（verso，label 592），而 2000 书版 Bibliography 起于 recto p517（前有空白 p516）。列入 `工程化/audit/LAYOUT_LEDGER.tsv` 与差异说明。
