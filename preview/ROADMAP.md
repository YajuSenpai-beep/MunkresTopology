# 章级预览路线图

## 当前待办（2026-12-03）

- [ ] **P1 L2 UI 体验确认（可选，不阻塞入库）**：`preview/preview-rtex-ch09.tex` + `preview/chapters/Chapter_9_...tex`，按 `Ctrl+Alt+Shift+V`（或命令面板）。若失败，看 Output “Realtime TeX” 日志
- [x] **P0 提交 `preview/` + 根 README**：已提交并 push（`63d423f`）
- [ ] **P1 最终收工 PDF**：当前跟踪的 `Topology_by_Munkres.pdf` 是 595 页，源码构建是 596 页；最终收工时 `make` 重建、核对后提交
- [ ] **P1 文档**：根 README 文件结构已补 `preview/`、`figures_src/`
- [x] **P1 推送脱敏修复 + preview CI**：已 push（`35692e50`），Preview run #2 通过
- [x] **P2 L3.1 预览 CI**：path-filtered `preview.yml`，run #2 成功
- [x] **P2 L3.2 跨章引用**：新增 `--refs`（xr-hyper，14/14 页数与 fast 一致）；`\cite` 仍用 `--full`
- [x] **P2 L3.3 图在章内定位**：`preview.py figure N.M`，已测 51.1→ch9 p354、1.1→ch1 p9、83.1→ch14 p559
- [x] **P2 L3.4 度量**：`preview.py` 写 `usage.jsonl`（gitignored；CI 不写），`usage.py` 汇总
- [ ] **P2 清理**：历史桌面 `Munkres_preview_test/` 已迁移，可删除

## 现状：L1（已完成）

- 14 章正文预览，`build --all` 可一次编译
- 14/14 章页数与基线一致；第 9 章 64/64 页文本一致
- `watch` 保存即重建（`-view=none`，不弹查看器）
- 只读工具，不改 `make`、CI、样式或已跟踪 PDF
- `verify` 默认对比 `baseline.json`

## 横切策略：整书 PDF 只在最终收工构建并提交

这条适用于 L1–L4 所有阶段：

- 日常只写 `preview/out/`，**绝不重写**仓库根目录的 `Topology_by_Munkres.pdf` / `Cover.pdf`
- 整书 PDF 只在**最终收工/发布**时用 `make` 重建
- 重建后核对页数、目录、索引、PageLabels，再由用户提交 PDF
- `preview/generated/` 和 `preview/out/` 永远 gitignore
- 当前仓库 PDF 是 595 页，源码构建是 596 页；最终收工时重建后确认，不要把旧 PDF 当成日常缓存

## L2：可选的实时正文预览（rtex）

**当前状态（2026-12-03）**：整书性能、双引擎一致性、多缓冲区协议已通过；整书 rtex 595 页 vs XeLaTeX 596 页，差异仅在 Index；UI 体验为可选确认，不阻塞入库。结果与步骤见 [`l2/README.md`](l2/README.md)。

**目的**：把正文/公式的反馈从章级 8–11 秒降到毫秒级；不改变发布构建。

**前提**：L1 稳定使用一段时间，确认 8 秒仍是痛点，且痛点主要在正文而不是图。

**工作包**：

1. **UI 体验确认（约半天，可选）**
   - 在仓库工作区打开 `preview/generated/preview-chNN.tex` 和对应章节文件
   - `Ctrl+Alt+V`，确认章节缓冲区被同步、正文段落路由 `fast`
2. **整书性能（约半天）**
   - 596 页整书的首次布局时间、内存、TikZ 回退行为
   - 设定预算（建议：首次布局 ≤ 3 分钟，不 OOM；超出则不采用）
3. **双引擎一致性（约 1 天）**
   - 在 14.4pt 版面上重测 LuaLaTeX vs XeLaTeX
   - 14 章页数、第 9 章逐页文本；记录可接受差异
4. **编辑器集成（约半天）**
   - 每章 `realtimeTex.mainFile` 的设置方式
   - 本地 tasks/settings（`.vscode/` 已被 gitignore）
5. **护栏与回滚（约半天）**
   - 发布 PDF 永远由 XeLaTeX `make` 生成
   - rtex 的 Export PDF 不作为交付物
   - 任一门失败则回退到 L1，不影响仓库

**验收**：

- UI 实际可用，正文段落 ≤ 10 ms
- 整书首次布局在预算内
- 14/14 章页数一致；第 9 章文本比对通过
- 不改发布构建、不提交生成物

**主要风险**：双引擎偏差、rtex 版本升级、整书内存、TikZ 不可实时、UI 路径限制。

## L3：团队/CI 与集成

**目的**：让章级预览成为默认内环，并把一致性检查自动化。

**工作包**：

1. **CI 预览检查（已通过 run #2）**
   - `.github/workflows/preview.yml` 在 `preview/**`、`chapters/**`、`TopologyBook.sty`、TOC、`Bibliography.bib`、`images/**` 变化时触发
   - Docker TeX Live + python3；`preview/ci.sh` 先跑两遍 xelatex 生成 TOC，再运行 `preview.py verify --all --no-baseline`（同容器 TOC 相对校验；`--diff9` 留本地）
   - 先观察；稳定后再设为必需检查
2. **跨章引用（已实现 `--refs`）**
   - 36 处跨章 `\hyperref`；`--refs` 用 xr-hyper 解析链接，14/14 页数与 fast 一致
   - 第 13 章链接数 26 → 35，页数保持 27
   - `\cite` 仍需 `--full`（多 1 页）；重名标签警告保留但无害
3. **图在章内的位置（已实现 `figure` 命令）**
   - `python preview/preview.py figure 51.1` → 第 9 章、预览第 3 页、书第 354 页
   - 只定位/构建章预览，不替代 `make figures` 的单图编译
4. **流程与文档**
   - 根 README / `preview/README` 的 PDF 发布策略
   - 贡献者一条命令上手
5. **度量（已实现本地 usage 日志）**
   - `preview.py` 写 `preview/usage.jsonl`；`python preview/usage.py --days 7` 汇总
   - 整书 `make` 次数不在 preview 内，需要人工或 CI 统计

**验收**：CI 绿；贡献者无需整书就能改正文；整书 `make` 只在验收门运行。

**主要风险**：CI 成本/时长、TeX Live 镜像体积、Python 依赖、误报、维护成本。

## L4：可选的构建优化

**目的**：如果最终整书 `make` 仍是瓶颈，再优化验收门本身。

**候选**：

- `\includeonly` / `subfiles` 的分章构建
- 预编译导言区（mylatexformat 等）
- TikZ externalization / 图片缓存
- 并行构建、PDF diff/checksum、发布清单

**前提**：L3 稳定，且实测整书构建时间确实影响验收。不要在 L1/L2 阶段提前做。

## 指标

| 级别 | 指标 |
|---|---|
| L1 | 14/14 页数；ch9 64/64；单章 4–11 秒 |
| L2 | 正文 ≤10 ms；整书首次布局在预算内；双引擎页数/文本一致 |
| L3 | CI 时长；每周整书 `make` 次数；贡献者上手成本 |
| L4 | 整书构建时间；发布检查通过率 |

## 非目标

- 不让 rtex 成为必需流程
- 不删除整书 `make`
- 不提交 `preview/generated/`、`preview/out/`
- 不在 L1/L2 阶段改 `Makefile`、CI、样式或已跟踪 PDF
