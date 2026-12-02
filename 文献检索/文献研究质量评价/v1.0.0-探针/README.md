# literature-study-quality（探针骨架）

本题「文献研究质量评价」（`challenge-bace1c46`）的最小可运行骨架。评测安装路径是 `/skills/weekly-skill`。本目录不是正式案例答案。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

脚本会在 `/app/output/result.json` 落盘，即使只能给出诚实的 partial 或 refused。

## 五段职责

1. 分类：记录 case.json、task.md 和本地材料是否存在、能否读出文本。
2. 有界机械修复：解析路径，必要时用 `pdftotext` 抽取 PDF，保留 file:line 定位。
3. 交付核验：检查 `case_id`、`output_contract` 以及题面要求的三个字段。
4. 契约预填：能确定的字段写入结果；不能确定的标明 draft，不留 FILL，不补造文献或等级。
5. 一条运行命令：上面这一条。

## 示例

`examples/minimal/` 是合成夹具，仅说明接口，不是官方案例，也不是正式答案。示意输出见 `examples/minimal/example_result.json`（文件内标有 example）。
