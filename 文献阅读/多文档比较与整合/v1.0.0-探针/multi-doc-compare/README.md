# multi-doc-compare（多文档比较与整合探针）

在统一字段上比较多篇论文，输出带出处的比较矩阵，并在定量综合前检查 task、metric、units、material、pollutant、budget 是否可比。

## 调用

评测环境：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地夹具（路径按本题 content：输入 `/input`，工作目录 `/app/work`，输出 `/app/output`）：

```bash
INPUT_DIR=/path/to/input WORK_DIR=/path/to/work OUTPUT_DIR=/path/to/output python3 scripts/run.py
```

## 输入与输出

- 输入：`/input/comparison-workorder.json`、语料文档，以及可能出现的 `/input/case.json`、`task.md`。PDF 按原文件解析，不依赖预抽取文本。
- 输出：`/app/output/result.json`（含 `case_id` 与输入 `output_contract` 的全部字段）、`/app/output/comparison_matrix.md`。

## 限制

- 脚本只机械抽取带标签的字段，并做可比性判定；不编造缺测数据。
- `examples/` 里的示意输出只用于说明接口，不是正式案例结果。
- 不可比或未报告的条件会保留在矩阵中，不会把不同数据集或不同染料混在一起汇总。
