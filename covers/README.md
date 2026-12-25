# covers/ —— 封面变体封装与产物

本目录只放**封面变体**的可复现封装（`.tex`）及其编译产物（`.pdf`）。
**正式封面仍是仓库根目录的 `Cover.pdf`**（由 `Cover.tex` + `chapters/cover2.tex` 生成），不要用本目录的 PDF 交印。

## 版本一览

| 文件 | 源文件 | 尺寸（MediaBox） | 版面 | 用途 |
|---|---|---|---|---|
| `../Cover.pdf`（正式） | `Cover.tex` → `chapters/cover2.tex` | 45.550 × 30.300 cm（含四周 3 mm 出血） | 封底 21 cm │ 书脊 2.95 cm │ 前封 21 cm；成品 44.95 × 29.7 cm | 印刷 / 交印厂 |
| `cover2.pdf`（本目录镜像） | `covers/cover2.tex` → `chapters/cover2.tex` | 45.550 × 30.300 cm（含四周 3 mm 出血） | 与 `../Cover.pdf` 同源同版式（封底介绍文/出版社/ISBN、书脊、前封） | 完整对照；交印仍以 `../Cover.pdf` 为准 |
| `cover1.pdf` | `covers/cover1.tex` → `chapters/cover1.tex` | 45.0 × 29.7 cm（无出血） | 早期三栏：封底 21 cm（**空白底色**）│ 书脊 3 cm │ 前封 21 cm；书脊文字 `ZY6412 / Topology / 2nd` | 历史版本对照，非印刷件 |
| `cover_no_spine.pdf` | `covers/cover_no_spine.tex` → `chapters/cover_no_spine.tex` | 21.0 × 29.7 cm | 仅前封（无封底、无书脊） | 单页 / 电子版预览，非印刷件 |

### 正式封面 `../Cover.pdf`（当前基线，2026-12-25 书脊调整）

- 1 页；MediaBox = BleedBox = CropBox = 45.550 × 30.300 cm；
  TrimBox = ArtBox = 44.950 × 29.700 cm（= 21 + 2.95 + 21 cm）。
- 元数据：Title `Topology (Second Edition)`，Author `James R. Munkres`，Subject `Topology`，
  Keywords `Topology; general topology; algebraic topology; Second Edition`；`/Lang en-US`。
- 书脊 2.95 cm = 29.5 mm（2026-12-25：印厂 629 页道林纸口径 29 mm + 0.5 mm 余量；原 3.019 cm/30.19 mm 为 2026-12-24 按 80 g/m² 公式制作，历史轮次保留）；封底含介绍文、出版社信息与 ISBN 条码。
- 当前 sha256（2026-12-25 重编）：
  `30bcb68d863f914696e092f422b2bc80107260e15ff25db6617c7beb8a2f4d23`（70,910 bytes）。
  上一版（30.19 mm 书脊）为 `dff8949ffb93860815df0942d95ab1bfe4c75a3f193e7d4dfd5d8cc9f0250b9a`。
  注意：xelatex 会写入时间戳，重编后文件 sha256 会变化；版式/尺寸/元数据应保持一致。
- 本目录 `cover2.pdf` 为同一源文件封装编译 + postprocess 的镜像：1 页，Media 455.500×303.000 mm，
  Trim/Art 449.500×297.000 mm，ISBN `ISBN 978-0-13-468951-7`，sha256
  `98cb4728a5d59202dc1bf6817b7efc1196e8c4273f58775c556dc89e30336b73`（仅时间戳与 `../Cover.pdf` 不同）。

### ISBN 说明（与实体照片的差异）

参考照片 `论文素材/11_准备工作 (2025.1.28-2026.5)/封面样式a.jpg` 中，封底条码下方的 ISBN 文字
印成 **`ISBN 978-0-1346-8951-7`**（分组错位，是实物/原版印刷的笔误）。
当前 `images/isbn_barcode.svg` / `images/isbn_barcode.pdf` 与 `Cover.pdf` 文字层统一为
**`ISBN 978-0-13-468951-7`**，即有意纠正照片中的印刷笔误，使文字与条码数字
`9780134689517`（EAN-13）及 ISBN-13 分组一致。
条码本身未改：与 git HEAD 对比，43 条黑色竖条坐标/尺寸完全一致；新旧 PDF 的条码区渲染后
EAN-13 均解码为 `9780134689517`（新版仅在文字区增加一块白色遮底矩形，用于覆盖旧文字）。

### 内文版权页 ISBN 同步（Round30）

- 内文正文仍以 **2000 第 7 印次**为参照（`copyright.tex` 的 CIP 记录保留 2000 原始
  `ISBN 0-13-181629-2`、`QA611 M82 2000`、`99-052942` 等）。
- 但出版标识按封面图片（Pearson Modern Classics）同步：`copyright.tex` 底部 ISBN 行已改为
  **`ISBN 978-0-13-468951-7`**，与 `Cover.pdf`/`cover2.tex` 封面条码一致。
- 说明同步写在 `Cover.tex` 与 `chapters/cover2.tex` 顶部注释，以及 `chapters/copyright.tex` 该行上方注释；
  封面版式本身未改（仅条码文字分组由照片笔误更正为标准分组）。

## 变体与历史预览的关系

- `chapters/cover1.tex`、`chapters/cover_no_spine.tex` 是历史 snippet 文件（无 `documentclass`）。
  2026-12-24 为消除各 1 条 `Overfull \hbox (5.28731pt too wide)`，把作者行
  `\hspace{0.3em}` 改为与正式 `cover2.tex` 相同的 `\hspace{0.22em}` 并重编 PDF：
  `cover1.pdf` sha256 `a32046a22892f19d05ecfc96f5a8da5f62a32a506f5e4c8104d8d8ce7fab3e2d`，
  `cover_no_spine.pdf` sha256 `2afea17df889585428b75f1b69b6bccb2f105da764e59de10bb71dfc24bbf9e4`。
  150 dpi 对比旧版仅作者行区域变化（cover1 14,880 px / cover_no_spine 14,730 px），其余像素不变；
  三个变体日志均 0 overfull / 0 Missing character。
- 2026-12-07 的旧封装位于
  `论文素材/11_准备工作 (2025.1.28-2026.5)/Munkres_cover_preview_2026-12-07/`
  （`cover1_preview.tex`、`cover_no_spine_preview.tex`、`对比说明.md`），
  其 preamble 与本目录封装相同，但 `\input` 使用绝对路径 `C:/Users/.../chapters/...`，不可移植。
- 本目录封装改为仓库内相对 `\input{../chapters/...}`（配合 `\input@path`），
  在仓库根目录编译；输出 `cover1.pdf` / `cover_no_spine.pdf` 在 2026-12-24 作者行修复前与旧预览
  `cover1_preview.pdf` / `cover_no_spine_preview.pdf` 在 150 dpi 下逐像素一致；修复后仅作者行区域变化，其余不变。
- 旧 `对比说明.md` 中的 `cover2_current.pdf` 是出血前的旧版（45.0 × 29.7 cm 级，无 3 mm 出血、旧书脊宽度），
  仅作历史参考；当前正式版以 `../Cover.pdf` 为准（45.550 × 30.300 cm，含出血；书脊 2.95 cm）。
- 已消除历史 overfull：`cover1.tex` / `cover_no_spine.tex` 作者行 0.3em→0.22em（同 `cover2.tex`）；
  `cover1.log` / `cover_no_spine.log` 均为 0 overfull，正式版 `Cover.log` 也为 0 overfull。

## 如何重新编译

### 变体（本目录）

**必须在仓库根目录执行**（`chapters/cover*.tex` 内字体路径 `Path=fonts/` 与 `Package` 的 `Path=./fonts/` 都相对根目录）：

```bash
# 在 MunkresTopology/ 下：
xelatex -interaction=nonstopmode -halt-on-error -output-directory=covers covers/cover1.tex
xelatex -interaction=nonstopmode -halt-on-error -output-directory=covers covers/cover1.tex

xelatex -interaction=nonstopmode -halt-on-error -output-directory=covers covers/cover_no_spine.tex
xelatex -interaction=nonstopmode -halt-on-error -output-directory=covers covers/cover_no_spine.tex

# cover2 是正式印刷封面的同源封装，需要与 Cover.tex 相同的后处理：
xelatex -interaction=nonstopmode -halt-on-error -output-directory=covers covers/cover2.tex
xelatex -interaction=nonstopmode -halt-on-error -output-directory=covers covers/cover2.tex
python tools/cover/postprocess_cover.py covers/cover2.pdf
```

- 每个变体跑**两遍**（TikZ `remember picture/overlay` 需第二遍定位书脊/分界线）。
- `.aux` / `.log` 生成在 `covers/`；`cover1` / `cover_no_spine` / `cover2` 均 **1 页、0 error、0 Missing character**。
- `cover1` / `cover_no_spine` 是历史变体，不做后处理；`cover2` 与正式 `Cover.pdf` 相同，必须运行 `postprocess_cover.py` 才有 TrimBox/BleedBox/metadata/Lang。
- 若在 `covers/` 目录内直接运行，封装会因找不到 `fonts/` 而报错并提示回到仓库根目录。

### 正式封面（根目录）

```bash
# 在 MunkresTopology/ 下：
xelatex -interaction=nonstopmode -halt-on-error Cover.tex
xelatex -interaction=nonstopmode -halt-on-error Cover.tex
python tools/cover/postprocess_cover.py Cover.pdf
```

`postprocess_cover.py` 设置 TrimBox/ArtBox（内缩 3 mm）、BleedBox（= MediaBox）、元数据与 `/Lang en-US`，可重复运行（幂等）。
本目录的 `.tex` preamble 与 `Cover.tex` 保持一致（book + fontspec/xcolor/tikz/graphicx + geometry 21×29.7 + AdobeTimes）。
