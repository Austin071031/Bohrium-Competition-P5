# Nanopublication 探针骨架

本目录是第五期「文献阅读 / Nanopublication」的可运行探针，不是完整系统。一份命令把论文结论按句拆成断言，绑定原文引文和来源字段，并按 live `output_contract` 写出 `result.json`。

挑战 ID：`product-arena-09-0e8befd4`。评测输入是 `/input/case.json` 与 `task.md`，工作目录 `/app/work`，产物在 `/app/output/result.json`。技能安装后也可能出现在 `/skills/weekly-skill`。

## 调用

```bash
SKILL="$(cd "$(dirname "$0")" && pwd)"
# 平台若安装到 /skills/weekly-skill，改用该路径
python3 "$SKILL/scripts/run.py"
```

可选参数：`--case`、`--input-root`、`--work`、`--output`。

## 输入 / 输出

- 输入：`case.json`（含 `case_id`、`materials`、可选 `paper_provenance` 与 `output_contract`）、`task.md`、源文件（PDF/Markdown/文本）。PDF 按真实文本层抽取，不使用预抽答案。
- 输出：`/app/output/result.json`，包含契约字段和 `case_id`、诚实的 `status`、`sources`、`uncertainty`、`change_records`。结果不全时为 `partial`，并写明缺什么。不编造正文、年份或 DOI。

`examples/minimal/` 只是接口示例，不是正式案例，也不是预制答案。

## 限制

骨架只做分类、有界文本修复、契约预填、交付核验和一句运行命令。不加五个突破方向的专项检查（受控词表、去重合并、质量规则等）。
