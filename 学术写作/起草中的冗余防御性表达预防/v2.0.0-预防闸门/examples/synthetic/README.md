# 合成示例 SYN-DW01-01（非官方固定案例）

这是为本地演示与自检准备的**合成示例**，不是官方固定案例 C01/C02/C03，也不是任何真实研究的数据；请勿把它当作官方材料或评测答案。

- `case.json`：模拟官方 `input.json` 的字段形态（`case_id`、`task` 写明 350—500 字、`materials`、`output_mode: natural_text`）。
- `task.md`：中文任务说明。
- `materials/evidence.json`：带 `source_status` 的结构化研究记录。
- `materials/evidence.md`：Markdown 版记录（含合成标注）。
- `materials/outline.md`：Markdown 表格提纲（编号 / 来源状态 / 内容），覆盖研究事实、阴性结果、设计边界、待核实与后续。

运行：

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/syn-work --output /tmp/syn-out
```
