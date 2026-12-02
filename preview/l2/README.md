# L2：实时正文预览（进行中）

只读试验，不改变 `make`、CI、样式或发布 PDF。L2 的目标是：正文/公式从章级 8–11 秒降到毫秒级；TikZ 不在范围内。

## 当前结果（2026-12-03）

| 工作包 | 结果 |
|---|---|
| L2.1 UI 协议 | **通过（preview/ 主文件）**：64 页、152 个可实时段落，编辑路由 `fast`，段落 **1.3–2.9 ms**（最近 1.34 ms）。实际 `Ctrl+Alt+Shift+V` 为可选体验确认，不阻塞入库 |
| L2.2 整书性能 | **595 页、1575 个可实时段落、收敛 130.3 秒、峰值 2.03 GB**；正文/参考文献与 XeLaTeX 一致，差异仅在 Index（Lua 3 页 vs Xe 4 页） |
| L2.3 双引擎 | **14/14 章页数一致**；第 9 章文本 min 0.981、mean 0.999、`<0.95` 页数 0 |
| L2.4 编辑器集成 | `.vscode/tasks.json` 与 `.vscode/settings.json` 已配（本机，gitignored） |
| L2.5 护栏 | 发布 PDF 仍由 XeLaTeX `make` 生成；rtex Export 不作为交付物；失败回 L1 |

## 脚本

```bash
# 整书性能 + 峰值内存（写 preview/build/rtex-full）
python preview/l2/fullbook_probe.py

# 14 章 LuaLaTeX 编译 + 页数/文本对比（写 preview/l2/out/lua）
python preview/l2/compare_engines.py

# 仓库内多缓冲区 + 编辑快路径（写 preview/build/rtex-ui）
python preview/l2/ui_probe.py

# 跨章引用盘点（L3.2；优先读 full-book .aux，缺失时回退 literal labels）
python preview/l2/inventory_refs.py
```

所有输出目录都在 `preview/.gitignore` 覆盖范围内。

## 为什么入口放在 preview/，而不是仓库根目录

扩展的 `Session` 把：

```ts
this.projectRoot = path.dirname(mainFile)
```

所以主文件放在 `preview/generated/` 时，rtex 的工作目录变成 `preview/generated/`，`\input{chapters/...}` 和 `\graphicspath{{images/}}` 全部解析失败，章节缓冲区也会因为 `relPath` 拒绝 `..` 而无法同步。

入口现在放在 `preview/` 顶层：

```
preview/preview-rtex-ch09.tex
```

`preview.py rtex` 会自动准备：

- `preview/chapters` → `../chapters`（目录 junction）
- `preview/images` → `../images`（目录 junction）
- `preview/TopologyBook.sty`、`preview/Bibliography.bib`（自动复制）

这样：

- `projectRoot` = `preview/`
- `\input{chapters/...}` 通过 junction 解析到真实章节
- `\graphicspath{{images/}}` 通过 junction 解析到真实图片
- 章节文件通过 `preview/chapters/...` 打开，仍在 projectRoot 内，缓冲区可以同步
- 仓库根目录不再出现零散文件

`preview.py rtex N` 会一次性重新生成全部 14 个入口 `preview-rtex-ch01..14.tex`，并把 `mainFile` 指向第 N 章。换章只是换 `mainFile`，入口文件都已存在。

## 整书 595 vs 596

LuaLaTeX/rtex 整书是 **595 页**，XeLaTeX 当前源码是 **596 页**。逐页对齐后，差异只在书末 **Index**：Lua 3 页，Xe 4 页；正文和 Bibliography 的页码一致。

结论：rtex 可以用于正文预览；整书 Index 的分页差异不影响这个用途，但**不能把 rtex 的整书 PDF 当发布物**。最终 PDF 仍以 XeLaTeX `make` 为准。

## UI 体验确认（可选，不阻塞入库）

> **快捷键冲突**：`Ctrl+Alt+V` 同时被 LaTeX Workshop 的 “View LaTeX PDF” 占用。按下后如果出现 `.pdf` 标签或 “LaTeX Workshop”，说明是 LaTeX Workshop 抢到了。用命令面板 **Realtime TeX: Open Live Preview to the Side**，或使用已绑定的 **Ctrl+Alt+Shift+V**（用户级 `keybindings.json`，不在仓库；新机器需自行绑定）。

1. 在仓库根目录运行 `python preview/preview.py rtex 9`
2. VS Code 打开仓库根目录
3. 打开 `preview/preview-rtex-ch09.tex`
4. 同时打开 `preview/chapters/Chapter_9_The_Fundamental_Group.tex`（走 junction 路径）
5. 确保 `preview/preview-rtex-ch09.tex` 是活动编辑器，按 `Ctrl+Alt+Shift+V`（或命令面板）
6. 预期：预览打开，状态条出现 `Live`；在章节文件里改一段正文，预览跟随

`.vscode/settings.json` 已设：

```json
"realtimeTex.mainFile": "preview/preview-rtex-ch09.tex"
```

换章时运行 `preview.py rtex N`，它会自动更新这个值；不需要手动改。

如果失败：

- 看 Output 面板的 “Realtime TeX” 日志
- 执行 “Realtime TeX: Restart Engine”
- 确认章节文件是通过 `preview/chapters/...` 打开的，且确实在 VS Code 里
- 确认 `preview/chapters`、`preview/images` 两个 junction 存在

## 判定

- 性能、双引擎一致性、多缓冲区协议均已通过
- UI 的 `Ctrl+Alt+Shift+V` 是体验确认，**不阻塞 L1/L2 入库**
- L2 作为可选 profile，不设默认
- 如果实际 UI 体验不通过，再决定是否保留 L2；不影响已入库的章级预览

## 护栏

- 发布 PDF 永远由仓库根目录的 XeLaTeX `make` 生成
- rtex 的 Export PDF 不作为交付物
- 不改 `Makefile`、CI、`TopologyBook.sty`、`preface.tex`
- 生成物/输出目录全部 gitignore
- rtex 版本固定为 `rtex-release/current` 指向的 0.0.8；升级单独验证
