# pdf-column-order

这道题要解决的是科研 PDF 双栏串读：`pdftotext -layout` 会把左右栏拼到同一行，后续翻译和问答会读到假句子。

这份 Skill 让使用者少做的步骤：

- 不用手工按栏重排正文，`reading_order` 按左栏后右栏给出。
- 不用手工删页眉页脚，重复出现的页眉页脚从正文隔离。
- 不用自己猜页码，每个 block 带 `page` 和 `bbox`。

运行：`python3 scripts/run.py`。输入是 `/input/case.json` 与真实 PDF。输出是 `/app/output/result.json`。

合成示例：`python3 scripts/selfcheck.py`。示例不是正式案例。
