# tools/cover/ — 封面印前后处理

`postprocess_cover.py` 在 `Cover.tex` 经两趟 `xelatex --shell-escape` 生成 `Cover.pdf` 后运行，
由 `Makefile` 的 `Cover.pdf` 目标自动调用（`make` 与 `make cover` 都会触发）：

```make
$(COVER).pdf: $(COVER).tex $(SRC_DIR)/cover2.tex tools/cover/postprocess_cover.py
	$(XELATEX) --shell-escape $(COVER).tex
	$(XELATEX) --shell-escape $(COVER).tex
	python tools/cover/postprocess_cover.py $(COVER).pdf
```

## 作用

`xdvipdfmx` 只写 MediaBox（TrimBox = BleedBox = MediaBox）。封面成品为
44.95 × 29.7 cm（21 + 书脊 2.95 + 21 cm），四周各 3 mm 出血，页面 45.55 × 30.30 cm（2026-12-25 书脊调整）。
脚本将该单页 PDF 设为：

- `/TrimBox` = `/ArtBox` = MediaBox 四边内缩 3 mm（= 成品 44.95 × 29.7 cm）；
- `/BleedBox` = MediaBox（含出血 45.55 × 30.30 cm）；
- `/CropBox` 保持 MediaBox 不变（`page.rect` 仍为 45.55 × 30.30 cm，印刷审计可见含出血尺寸）；
- 文档元数据：Title `Topology (Second Edition)`、Author `James R. Munkres`、Subject `Topology`、
  Keywords 与内文 PDF 一致；
- 目录 `/Lang` = `en-US`。

## 用法

```bash
python postprocess_cover.py Cover.pdf            # 原地替换（先写临时文件再原子替换）
python postprocess_cover.py in.pdf out.pdf       # 另存
```

- 要求输入为**单页** PDF（否则报错退出）。
- 幂等：重复运行得到相同的框与元数据。
- 依赖：Python 3 + PyMuPDF（`import fitz`，`pip install pymupdf`）；完整依赖与从干净 clone 的
  构建说明见 [`../README.md`](../README.md)。
