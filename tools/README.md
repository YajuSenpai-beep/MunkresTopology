# tools/ — 构建辅助工具

本目录是 `Makefile` 构建链的一部分（`make` / `make index` / `make cover` 会直接调用），
不是可选脚本集。总体构建说明见 [`../README.md`](../README.md)。

| 路径 | 作用 | 依赖 |
| --- | --- | --- |
| `check_figures.py` | 检查 `\munkresfig` / `\includegraphics{images/...}` 引用是否都有对应 PDF（`figures` CI job 使用） | 仅 Python 标准库 |
| `index/` | 可复现索引管线：从 LaTeX 生成的 `.idx` 复现发布版 20 页索引 | Python 标准库 + `makeindex` + `xelatex` + `xdvipdfmx` + **PyMuPDF (`fitz`)** |
| `cover/postprocess_cover.py` | 封面 PDF 印前后处理（出血/裁切框、元数据、`/Lang`） | **PyMuPDF (`fitz`)** |

## 依赖

- **TeX Live**（完整安装，2025+；本项目在 2026 版实测）：`xelatex`、`latexmk`、`biber`、`makeindex`、`xdvipdfmx`。
  索引 FB-07 沙盒直接调用 `xelatex`；发布重建调用 `xelatex -no-pdf` + `xdvipdfmx`。
- **Python 3.10+**，以及唯一的第三方 Python 包 **PyMuPDF**：
  ```bash
  python3 -m pip install pymupdf
  ```
  （Debian/Ubuntu 的 PEP 668 环境需加 `--break-system-packages`，或用 venv。）
- **`Makefile` 调用的是不带版本号的 `python`**（`python -I tools/index/build_index.py ...`、
  `python tools/cover/postprocess_cover.py ...`）。若系统只有 `python3`，请先让 `python` 可见，例如：
  ```bash
  ln -sf "$(command -v python3)" /usr/local/bin/python   # 容器/CI 写法
  # 或使用自带 python 的 venv
  ```
  否则 `make` 会在索引/封面后处理步骤报 `python: not found`。

> 说明：根 README 索引节里“全部在仓库 `tools/index/` 内，无外部依赖”的说法不准确：
> 管线脚本除 Python 标准库外，FB-07 求解、末页平衡与封面后处理都调用 PyMuPDF (`fitz`)，
> 且运行时需要 `makeindex` / `xelatex` / `xdvipdfmx`（根 README 编译节已注明 PyMuPDF，索引节待同步更正）。
> 本文件是依赖口径的准据。

## tools/index/ — 可复现索引管线

入口是 `build_index.py`，由 `Makefile` 的 `$(TARGET).pdf` 目标与 `make index` 以
`python -I tools/index/build_index.py --repo . --rebuild-pdf` 调用。它只写 `.idx` / `.ind`、
`--rebuild-pdf` 时的 PDF/aux，以及工作目录 `.index_build/`（gitignored），不改 `.tex` / `.sty`。

文件：

- `build_index.py` — 编排器；`--repo`、`--tex`、`--ist`、`--work`、`--rebuild-pdf`、
  `--expect-ind-sha256`（可选的 `.ind` 哈希门禁）。中间产物与哈希写入
  `.index_build/index_pipeline_report.json`。
- `apply_sort_keys.py` + `index_canon.py` + `mapping_full.json` — 给 `.idx` 条目写隐藏排序键。
- `fix_ind_seealso.py` — 去掉 makeindex 在 see/seealso 前多出的逗号。
- `postprocess_frontback_ind.py` — 把条目前导 `via ` / `vs. ` 包成 `\textit{...}`。
- `apply_index_display_keys.py` + `indlib.py` + `display_key_mapping.tsv` — 按内容寻址映射改写显示键。
- `apply_index_page1_kludge.py` — 在 FB-07 求解前为第 1 页右栏加 `\enlargethispage{-7pt}`。
- `fb07/` — FB-07 页首续行表头 `\fbcont{... (cont.)}` 不动点求解：
  `solve_fb07.py`、`fb07_loop.py`、`apply_fb07_continuations.py`、`indlib.py`；
  `fb07/sandbox/probe_index.tex` 与 `fb07/sandbox/fonts/Times-*.otf`（4 个 OTF）是独立探针沙盒，
  运行时复制到 `.index_build/sandbox/` 并复制当前仓库的 `TopologyBook.sty`，
  由 `solve_fb07.py`（format B、empty seed）在 `xelatex` 里迭代求解，`apply_fb07_continuations.py`
  用 PyMuPDF 读取探针 PDF 的行/页信息。**沙盒字体与 probe tex 必须随仓库提交**，否则版面度量不可复现。
- `apply_index_lastpage_balance.py` — 根据探针 PDF 在最后索引页条目起点插入
  `\vfill\penalty-10000`，平衡末页两栏。

流程（见 `build_index.py` 头部说明）：

1. 保存 LaTeX 原始 `.idx`（`00_latex_raw.idx`）；
2. `apply_sort_keys.py` 写排序键并回写 `.idx`；
3. `makeindex -r -s Topology_by_Munkres.ist`（`-r` 关闭隐式页码范围）；
4. `fix_ind_seealso.py` → `postprocess_frontback_ind.py` → `apply_index_display_keys.py`
   → `apply_index_page1_kludge.py`，得到 `05_base.ind`；
5. `fb07/solve_fb07.py` 在沙盒中求不动点 → `06_fb07_B.ind`；
6. `apply_index_lastpage_balance.py` 生成 `06b_final_balanced.ind`，安装为
   `Topology_by_Munkres.ind`；
7. `--rebuild-pdf`：`xelatex -no-pdf -synctex=1 -interaction=nonstopmode --shell-escape` ×2，
   `xdvipdfmx -E` 出最终 PDF，并对重新生成的 `.idx` 再跑一次 `apply_sort_keys.py`
   （保证仓库 `.idx` 始终是排序后版本）。

单独运行（不重建 PDF）：`python3 -I tools/index/build_index.py --repo .`（要求已有 `.idx`）。

## tools/cover/ — 封面后处理

`postprocess_cover.py` 由 `Makefile` 的 `Cover.pdf` 目标在两次 `xelatex --shell-escape Cover.tex`
之后自动调用；详见 [`cover/README.md`](cover/README.md)。需要 PyMuPDF。

## 从干净 clone 使用

在仓库根目录执行（干净 clone 不含 `.aux/.idx/.ind`；仓库内已提交的 `Topology_by_Munkres.pdf` /
`Cover.pdf` 会在构建时被覆盖；`.idx/.ind`、`.index_build/`、`__pycache__/` 均已被 `.gitignore` 忽略）：

```bash
make          # 完整构建：latexmk -pdf -xelatex → 索引管线（--rebuild-pdf）→ Cover.pdf 后处理
make index    # 仅重建索引与最终内文（xelatex → build_index.py --rebuild-pdf）
make cover    # 仅重建 Cover.pdf（两趟 xelatex → postprocess_cover.py）
```

图引用检查（`figures` CI job 使用）：`python tools/check_figures.py`。

若环境只有 `python3` 而没有 `python`，`make` 会在 Python 步骤失败；可先建立 `python` 别名/符号链接
（见上“依赖”），或手动执行等价的 Python 步骤（TeX 步骤见根 README 编译节）：

```bash
python3 -I tools/index/build_index.py --repo . --rebuild-pdf
python3 tools/cover/postprocess_cover.py Cover.pdf
```

清理：`make clean` / `make dist` 会删除 `.index_build/`；`make clean` 保留 PDF 与 `.ist`。

## 可复现性事实

根 README 记录的干净源码构建（无 `.aux/.idx/.ind/.pdf`）结果：

- 内文 **629 页**（xvi 前言 + 书印 613 面），索引 20 页（labels 594–613）；
- `.idx` sha256 `9519ad54df35a38112fa781168541191d1b83200d60ae507d0f437b8ba254d58`；
- `.ind` sha256 `af63d0d66c3150a4899fce70e2ead419fc08f8ca7bf769ac1fa60f7fec0d55c9`；
- 20 页索引文本与发布 PDF 逐页一致（仅 PDF 创建时间不同）；
- FB-07 求解 `converged=true`、12 个页首续行表头；`idx_stable_after_pdf=true`。
  完整指标见 `.index_build/index_pipeline_report.json`（构建后生成）。

## CI

- `.github/workflows/ci.yml` 的 `book` job 在 `texlive/texlive:latest` 容器里安装
  `make python3 python3-pip ca-certificates` 与 PyMuPDF，建立 `python -> python3` 符号链接后执行 `make`，
  并上传 `Topology_by_Munkres.pdf` 与 `Cover.pdf`。
- `figures` job 用 `actions/setup-python` 运行 `tools/check_figures.py`。
- `preview.yml` 走 `preview/ci.sh`，当前 `verify --all --no-baseline` 不强制需要 PyMuPDF
  （`--diff9` 等可选功能才需要）。

## 未跟踪文件的提交

`tools/index/` 与 `tools/cover/` 在 Round30 之前未纳入 git；提交时请 `git add tools/index tools/cover tools/README.md`
（`__pycache__/`、`*.pyc` 已被 `.gitignore` 忽略，不会误入）。若同时保留 `covers/`（封面变体封装与产物），
另需 `git add covers/`（其 `*.aux` / `*.log` 已被忽略）；`covers/` 的说明见 `covers/README.md`。
`.index_build/` 为构建临时目录，已被 `.gitignore` 忽略，无需提交。
