# 最小调用示例（示例，不是正式案例结果）

## 输入

- `case.json`：`case_id` 为 `example-patent-tech-001`，`materials` 指向本地专利、论文、查询和首页摘录。
- `task.md`：在本地材料中定位 `US 8,697,359`，并检索 CRISPR-Cas 改变基因表达相关的专利与技术文献。
- 本地文件：公开 USPTO 著录项 `US 8,697,359 B1`（申请号 `14/054,414`、临时申请 `61/736,527`）与 `US 4,683,202 A`，前者的首页字段摘录，以及公开论文 `10.1126/science.1225829`。法律状态未作为官方登记结果提供。

## 调用

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /path/to/example/input \
  --work /tmp/work \
  --output /tmp/output
```

零参数默认即 Harbor 路径（`--input /input --work /app/work --output /app/output`）。

## 示意输出（示例，illustrative）

`/tmp/output/result.json`（本目录 `minimal-output.result.json` 是一份真实夹具运行的示意副本）：

- `entity_model`：4 条记录 → 3 篇文献 → 0 个同族（首页摘录并入著录文献，不单独占名次）。
- `retrieval_results`：号码查询命中 `DOC-US8697359B1`；主题查询命中该专利与论文，共 3 条候选，无 title:null；terms 无数字碎片；查询侧号码类型为 `grant`（与语料 B1 证据一致）。
- `legal_status`：只含 2 件专利，均 `absent`、`current_official_status: null`；`term_estimate` 分别为 `2005-10-25`（TERM-PRE1995-TRANSITION）与 `2033-10-15`（TERM-POST1995-20Y）。
- `answers`：两条查询均 `B_线索级`，结论声明可用于技术线索、不能用于有效性或范围判断；`coverage_matrix` 五面各有 status/basis/gap。
- `review_queue`：4 个动作（verify_status×2、obtain_claims、confirm_hit），各带 where 与逐条 covers；`efficiency.consolidation = 0.2`。
- `accounted`：4 条记录各有命中查询或排除原因；`verification`：recheck 18/18 pass。

以上输出仅为接口示意，不是正式测试案例的答案。
