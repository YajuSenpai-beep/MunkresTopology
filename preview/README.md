# 章级预览（只读工具）

> **新会话先读本页。** 只会 `make` 的旧会话，先看下面的“新旧结构对照”。
> 工程文档（`PROJECT_STATE` / `CONTRIBUTING` / `CHANGELOG` / `docs`）在工作区 `工程化/`，不在本 repo。

把“改一点就编译整本书”换成“按反馈单位编译”：

| 改动 | 看什么 | 命令 | 耗时 |
|---|---|---|---|
| 正文/公式 | 单章预览 | `preview/preview.py build 9` | 8–11 秒 |
| 全部 14 章正文 | 批量章预览 | `preview/preview.py build --all` | 约 2 分钟 |
| 单张 TikZ | 现有单图编译 | `make figures` / `figures_src` | 约 1 秒 |
| 目录/索引/页码/浮动体 | 整书 PDF | `make` | 验收门 |

## 新会话 30 秒

这个目录是**只读预览工具**；发布构建仍是仓库根目录的 `make`。

| 层 | 入口 | 怎么用 |
|---|---|---|
| **L1 章级 PDF** | `preview/generated/preview-chNN.tex`（fast / refs / full） | `python preview/preview.py build N` / `build --all` / `verify --all` |
| **L2 rtex 实时** | `preview/preview-rtex-chNN.tex`（14 个） | `python preview/preview.py rtex N`；`mainFile` 指向其中一个 |
| **全书** | 仓库根目录 `make` | 只在最终收工/发布时构建并提交 PDF |

目录地图：

```
preview/
  preview-rtex-ch01..14.tex   # L2 入口，14 个，gitignored
  chapters -> ../chapters     # 目录 junction，指向真实章节
  images   -> ../images       # 目录 junction，指向真实图片
  TopologyBook.sty            # 自动复制，gitignored
  Bibliography.bib            # 自动复制，gitignored
  generated/                  # L1 生成物，gitignored
  out/                        # L1 输出，gitignored
  l2/                         # L2 脚本、结果与 UI 验收
  preview.py / generate_previews.py / verify_previews.py / baseline.json
```

**不要手改**：`generated/`、`out/`、`preview-rtex-ch*.tex`、两个 junction、样式/参考文献副本。

> L2 的 `Ctrl+Alt+Shift+V` 是**用户级** `keybindings.json`，不在仓库里。新机器用命令面板 “Realtime TeX: Open Live Preview to the Side”，或自行绑定。

## 新旧结构对照

| 项目 | 旧结构 | 现在 |
|---|---|---|
| 日常构建 | 根目录 `make` 整书 | L1 章级 PDF；整书仍 `make`，只在验收门 |
| 章级入口 | 无 | `preview/generated/preview-chNN.tex`（L1） |
| 实时入口 | 无 | `preview/preview-rtex-chNN.tex`（L2，14 个） |
| 根目录 | 只有书源和 `make` | 仍然没有预览文件；全部收纳在 `preview/` |
| `make` / CI / 样式 / PDF | — | **未改** |
| 文档 | 只有根 README | 根 README 加“快速预览”“PDF 发布策略”，详细内容在本页 |

桌面上的 `Munkres_preview_test/` 是历史测试目录，已迁移到本目录，可忽略或删除。

**边界**：本目录不参与 `make`、CI 或发布 PDF；不修改 `TopologyBook.sty`、`preface.tex`、`Makefile`、`.github/`。最终 PDF 永远由仓库根目录的 `make` 生成。

## PDF 发布策略

`preview/` 只写 `preview/out/`，**绝不重写**仓库根目录的 `Topology_by_Munkres.pdf` / `Cover.pdf`。整书 PDF 只在**最终收工/发布**时用 `make` 重建，核对页数、目录、索引、PageLabels 后由用户提交。阶段计划见 [ROADMAP.md](ROADMAP.md)。

## CI

`.github/workflows/preview.yml` 在 PR/push 触及 `preview/`、`chapters/`、`TopologyBook.sty`、TOC、`Bibliography.bib` 或 `images/` 时运行 `preview/ci.sh`：

- 容器内先跑两遍 `xelatex`，生成 gitignored 的 `Topology_by_Munkres.toc`
- 再执行 `python3 preview/preview.py verify --all --no-baseline`

CI 用**同一容器生成的 TOC**做相对页数校验（Linux 字体与 Windows 基线不同，不能直接套 `baseline.json`）；`--diff9` 的文本比对留本地跑。它不替代原来的 `Book` workflow；两边都绿才算通过。

> 2026-12-24：修复 Preview 长期红。根因是 `preview-context.tex` 手抄导言区与主文件宏漂移（缺 `\munkreslongarrow`/`\ptilde` 等），以及 TOC 区间把章间 `\part` 分隔页计入。现由 `generate_previews.py` 自动内联主文件导言区并扣除 part 页；本地 `verify --all --no-baseline` 14/14 OK；2026-12-25 CI `Preview #38` 已 success（首次转绿）。

## 用法

```bash
# 0. 环境自检（TOC/aux/xelatex/PyMuPDF/rtex/junction）
python preview/preview.py doctor

# 1. 生成 14 章预览主文件（写入 preview/generated/，已 gitignore）
python preview/preview.py generate

# 2. 编译一章 / 监视一章
python preview/preview.py build 9
python preview/preview.py build 9 --full     # xr-hyper + 参考文献（多 1 页）
python preview/preview.py build 9 --refs     # 仅 xr-hyper，跨章链接；页数与 fast 一致
python preview/preview.py watch 9            # latexmk -pvc -view=none

# 3. 页数一致性检查（默认第 9 章；--all 检查 14 章）
python preview/preview.py verify 9
python preview/preview.py verify --all
python preview/preview.py verify --all --diff9   # 需要 PyMuPDF
python preview/preview.py verify --all --update-baseline   # 故意改版面后更新基线
python preview/preview.py verify --all --no-regenerate     # 用现有生成文件，不重新生成

# 4. rtex 实时入口：生成全部 14 个，并选中第 N 章
python preview/preview.py rtex 9

# 5. 按图号定位：章 / 预览页 / 书页
python preview/preview.py figure 51.1
```

> 干净 clone 没有 `Topology_by_Munkres.toc`（gitignored）。先跑一次
> `xelatex -interaction=nonstopmode -shell-escape Topology_by_Munkres.tex`
> 或 `make quick` 生成它；CI 里由 `preview/ci.sh` 自动做这一步。

以上命令**在仓库根目录执行**。如果当前目录已经是 `preview/`，去掉前缀：

```bash
python preview.py build 9
python preview.py watch 9
python preview.py verify --all
```

也可以在仓库根目录直接调用：

```bash
python preview/generate_previews.py
python preview/verify_previews.py --all
xelatex -interaction=nonstopmode -shell-escape \
  -output-directory=preview/out/ch09 preview/generated/preview-ch09.tex
```

所有命令都**不会打开查看器或浏览器**。

## 最小可用流程（实测）

在仓库根目录：

```bash
python preview/preview.py generate
python preview/preview.py build 9
```

如果当前目录已经是 `preview/`：

```bash
python preview.py generate
python preview.py build 9
```

`build` 的章号可以是 1–14；一次编译全部 14 章：

```bash
python preview/preview.py build --all
# 已在 preview/ 里：
python preview.py build --all
```

输出在 `preview/out/ch01/` 到 `preview/out/ch14/`。

成功时终端最后会出现：

```
Output written on ...\preview\out\ch09\preview-ch09.pdf (64 pages).
```

然后手动打开：

```
preview\out\ch09\preview-ch09.pdf
```

要看“保存即刷新”：

```bash
python preview.py watch 9
```

再用支持文件变化自动重载的 PDF 查看器打开 `preview/out/ch09/preview-ch09.pdf`。`watch` 本身不会弹查看器。

## 预览用的代码

生成的 `preview-chNN.tex` 是一个完整文档。共享导言区由生成器**自动取自主文件
`Topology_by_Munkres.tex` 的 `\begin{document}` 之前全部内容**（含 Round25–30 宏），
再追加 `preview-context.tex` 中的预览专用后缀（`xr-hyper`、`\graphicspath`），因此不会再与主文件宏漂移。
以第 9 章为例，结构如下：

```latex
% ==== 主文件 preamble（自动内联，含 TopologyBook / 字体 / 数学 / Round25-30 宏） ====
\documentclass[12pt,openany]{book}
\usepackage{TopologyBook}
...（与 Topology_by_Munkres.tex 完全相同）...
% ==== preview/preview-context.tex 后缀 ====
\graphicspath{{images/}}

\begin{document}
\mainmatter
\setcounter{chapter}{8}      % 第 9 章
\setcounter{section}{50}     % 首节 §51
\setcounter{page}{365}       % 书内起始页
\large
\setlength{\parskip}{0.3\baselineskip}
\setlength{\parindent}{1.62em}
\input{chapters/Chapter_9_The_Fundamental_Group.tex}
\end{document}
```

不要手改 `preview/generated/` 里的文件；改 `preview-context.tex` 或生成器后重新运行 `generate`。
TOC 区间页数计算会扣除章间的 `\part` 分隔页（例如 ch8 的实际章内容页数 = 29，不含 Part II 的 2 页分隔页）。

## 常见警告（正常）

编译第 9 章时会看到：

- `Package hyperref Warning: Token not allowed in a PDF string (Unicode): \hskip 14.4pt`
  书里的标题/页眉宏被写进 PDF 书签字符串，hyperref 用空格替代；不影响版面。
- `LaTeX Font Warning: Font shape ... not available`
  `Size substitutions ... up to 0.5pt`
  Times New Roman 在 OT1 下的回退；XeLaTeX 正常替代。
- `Output written ... (64 pages)`
  这是成功标志。

这些警告在整书 `make` 里也会出现，不是 preview 引入的。

## 度量

`preview.py` 会把本地命令写入 `preview/usage.jsonl`（gitignored；CI 环境自动不写）。汇总：

```bash
python preview/usage.py --days 7
```

输出命令次数、build 模式、章节分布、成功率、总耗时。整书 `make` 次数不在 preview 内，需要人工或 CI 统计。

## 文件

| 文件 | 用途 |
|---|---|
| `preview.py` | 单一入口：generate / build / watch / verify / rtex / figure |
| `figure.py` | 按图号定位所在章、预览页、书页；必要时构建该章预览 |
| `usage.py` | 汇总 `usage.jsonl` 的本地使用度量 |
| `generate_previews.py` | 从 TOC、主文件、章节源生成预览主文件 |
| `verify_previews.py` | 编译并对比页数；`--diff9` 做逐页文本比对 |
| `baseline.json` | 已验收的页数基线；`verify` 默认对比它 |
| `ROADMAP.md` | L2/L3/L4 的目标、工作包、验收与风险 |
| `l2/` | 实时预览测试脚本、结果与 UI 验收步骤（只读） |
| `tools/` | `health.py`、`check_refs.py`、`check_log.py`、`figure_catalog.py` |
| `figure_catalog.json` | 图号 → 章/源/PDF/状态（供 `figure` 回退） |
| `preview-context.tex` | 预览专用导言区后缀（`xr-hyper`/`\graphicspath`）；主导言区由生成器自动取自主文件 |
| `generated/` | 生成物：`preview-chNN.tex` / `-refs.tex` / `-full.tex`（gitignored） |
| `out/` | 编译产物（gitignored） |
| `usage.jsonl` | 本地使用日志（gitignored；CI 不写） |

## 版面前提

正文是教材复刻的 **14.4pt**，由 `preface.tex` 的 `\large` 对全书生效，不是 12pt。预览主文件显式复刻这三行：

```latex
\large
\setlength{\parskip}{0.3\baselineskip}
\setlength{\parindent}{1.62em}
```

`verify_previews.py` 的页数检查会兜底：如果正文版面发生变化，预览页数会对不上。

## 已验证

- 14/14 章页数与 TOC 区间一致（2026-12-24；ch8 的 TOC 区间已扣除 Part II 2 页分隔页，章内容 29 页）
- 第 9 章当前 65 页；`--diff9` 当前验证 65 页 min 0.990 mean 1.000，pages<0.95=0（2026-12-25；修复前 9 页 <0.95；同次 `--no-baseline` 14/14 OK）
- 14/14 章 `--refs` 页数与 fast 一致；第 13 章链接数 26 → 35
- 单章约 15–26 秒（本机 2026-12-24 实测）

## 页数基线

`baseline.json` 记录已验收的页数，`verify` 默认对比它，而不是每次都只看 TOC。这样即使 TOC 和实际排版同时变化，也能发现回归。

故意修改版面（例如样式、导言区、章节结构）后：

```bash
python preview/preview.py verify --all --diff9 --update-baseline
```

然后 review `baseline.json` 的 diff 再提交。`verify` 默认会先重新生成预览文件；要复用现有生成物时加 `--no-regenerate`。

CI 里用 `--no-baseline`：容器先生成 TOC，再对比同一环境的章区间，避免 Windows/Linux 字体差异造成误报。

## 已知限制

- 章级预览只覆盖该章；目录、索引、全书浮动体位置仍以 `make` 为准
- `--refs` 只解析跨章 `\hyperref` 链接，页数与 fast 一致；`\cite` 仍可能 `[?]`
- `--full` 解析引用并打印参考文献，会多 1 页，并产生重名标签警告（本地标签优先，无害）
- `figure` 定位依赖图题文字 `Figure N.M`，并需要 PyMuPDF 才能读页码；没有图题或没有 PyMuPDF 时只报告所在章和预览 PDF
- `figure` 只定位/构建章预览；单图本身仍用 `make figures` 或 standalone 编译
- Realtime TeX（rtex）未包含在默认流程：L2 试验结果与 UI 验收步骤见 [`l2/README.md`](l2/README.md)。启用时运行 `python preview/preview.py rtex N`，它会在 `preview/` 下生成 `preview-rtex-chNN.tex`，并准备 `chapters`/`images` junction 与样式/参考文献副本；同时打开对应章节文件。`Ctrl+Alt+V` 与 LaTeX Workshop 冲突，用 `Ctrl+Alt+Shift+V` 或命令面板 “Realtime TeX: Open Live Preview to the Side”
- 生成物不要提交；`preview/generated/`、`preview/out/` 已在 `preview/.gitignore` 中忽略
