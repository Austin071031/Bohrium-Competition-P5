# 合成示例 SYN-DW01-01（非官方固定案例）

本目录是合成示例，仅用于本地演示 `evidence-spine-discussion` 的运行，不是官方固定案例 C01–C03 的答案或材料。

## 内容

- `case.json`：中文任务，字数目标 350—500 字；材料为 `evidence.json`、`evidence.md`、`outline.md`。
- `task.md`：任务补充说明（文体、字数、必须保留项、待核实项须保持开放问题）。
- `materials/evidence.json`：结构化研究记录（设计、结果、阴性结果、机制、放大范围、待核实）。
- `materials/evidence.md`：带标签的记录行（Design / Culture / Assay / Sampling / Statistics / Primary result / Cell biomass / Mechanism / Yield / Kinetics / QC / Scale-up scope / Open question）。
- `materials/outline.md`：带来源状态的 Markdown 表格提纲（研究事实、阴性结果、设计边界、待核实、后续）。

## 运行

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/work --output /tmp/out
python3 scripts/selfcheck.py
```
