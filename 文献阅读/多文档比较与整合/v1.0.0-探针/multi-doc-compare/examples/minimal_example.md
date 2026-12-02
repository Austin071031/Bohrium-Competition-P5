# 最小调用示例（示意，不是正式案例结果）

输入：`/input/comparison-workorder.json` 列出两篇以上语料，`/input/case.json` 提供 `case_id` 与 `output_contract`。

调用：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

示意输出（节选，仅说明接口）：

```json
{
  "case_id": "synthetic-public-example-01",
  "status": "partial",
  "comparison_matrix": [
    {
      "field": "pollutant",
      "cells": [
        {
          "source_document_id": "doc-A",
          "value": "methylene blue",
          "paragraph_id": "p3",
          "locator": "corpus/doc-A.md:9",
          "status": "reported"
        }
      ]
    }
  ]
}
```

上面的数值和路径都是示例，不能当作正式测试案例的答案。
