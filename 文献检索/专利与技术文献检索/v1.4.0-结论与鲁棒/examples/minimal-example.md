# 最小调用示例（示例，不是正式案例结果）

## 输入

- `case.json`：`case_id` 为 `example-patent-tech-001`，`materials` 指向本地专利、论文、查询和首页摘录。
- `task.md`：在本地材料中定位 `US 8,697,359`，并检索 CRISPR-Cas 改变基因表达相关的专利与技术文献。
- 本地文件：公开 USPTO 著录项 `US 8,697,359 B1`（申请号 `14/054,414`）与 `US 4,683,202 A`，前者的首页字段摘录，以及公开论文 `10.1126/science.1225829`。法律状态未作为官方登记结果提供。

## 调用

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /path/to/example/input \
  --work /tmp/work \
  --output /tmp/output
```

## 示意输出（示例）

`/tmp/output/result.json` 含 `case_id`、`status: "partial"`、号码查询命中 CRISPR 专利及其摘录、主题查询命中该专利、摘录与上述论文、带 `file:line` 的 `sources`/`evidence_records`，以及“未做官方法律状态核验、同族仅按本地号码核心归并、未做在线检索”的 `limits`。同一夹具中的 PCR 专利不是主题命中。

以上输出仅为接口示意，不是正式测试案例的答案。
