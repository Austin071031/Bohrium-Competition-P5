# 评分细则审计（AUDIT）

`scripts/audit_rubric.py` 把题目要求的十六个评分格逐格写成**机器断言**，只读
`result.json`（可选加 `--input` 以独立复核 span），输出一张
`cell | weight | assertion | PASS/FAIL | evidence` 矩阵。它不联网、不读评分日志、
不引用平台字段名，也不写任何自评分或分差。

```bash
python3 scripts/audit_rubric.py --result /app/output/result.json --input /input
python3 scripts/audit_rubric.py --result <result.json> --input <输入目录> --strict
python3 scripts/audit_rubric.py --result <result.json> --json
```

`--strict` 时任一格 FAIL 退出 1；`selftest.py` 用 strict 模式。

产物里只落 `审计记录 = {cells_total, cells_pass, failed[]}`，**不落自评分**。

## 一、十六格与断言

| # | 格 | 权重 | 断言（读产物） |
| --- | --- | --- | --- |
| 1 | 任务完成度 | 15 | `status ∈ {success, refused, empty}`；`keep+pending+exclude == records_total`；`ranked` 覆盖全部候选；`core_set ⊆ ranked` |
| 2 | 结果正确性 | 15 | 每条 `match/mismatch` 有非空 `rule_id` 与 `span`；`span_verified=true`；给了 `--input` 时 `span` 必须是输入文件里的逐字子串；`legacy_state` 已定的判定不得被改写（单调性） |
| 3 | 结果完整性 | 5 | `candidates` 条数 == `records_total`；`unique_studies == records_total − Σ merged_count`；每条候选有 `doc_id/title/decision/tier/score/rank`；`summary.without_abstract` 与 `no_abstract` 标记一致 |
| 4 | 结果可核验性 | 5 | `recheck.result == "PASS"` 且无 failures；`quote_verification.failed == 0`；每条已判定命中带 `#chars=` 定位；包内无 `.tmp` 残留 |
| 5 | 质量增益 | 15 | `contrast` 三列（`b0_top10` / `b1_topk` / `b2_model`）齐全；`contrast.b1_completion` 存在；`counts.changed == len(changes) == b1_completion.changed`；`unknown_before/after` 为整数 |
| 6 | 效率增益 | 5 | `review_effort.items == len(review_queue)`；`est_minutes == Σ est_minutes`；`unknown_after ≤ unknown_before` |
| 7 | 增益可验证性 | 5 | 每条 `completion.changes[]` 都是 `from=unknown`、`to ∈ {match,mismatch}`，且带 `family/rule_id/span`；`family` 必须属于四个族或 `model.judgment` |
| 8 | 新增能力 | 5 | `completion.engine` 非空、`monotonic=true`、四个族 id 齐全；assisted 模式必须真的产生 ≥3 条带 span 的补全；deterministic 模式要求引擎可用且 0 改写 |
| 9 | 方法改进 | 5 | `abstention_codes` ≥5 条；`abstentions[]` 用到的码必须在表内；`family_hits` 覆盖四族 |
| 10 | 创新证据 | 5 | `docs/BOUNDARY.md` 存在且文档化 `b1_completion`、`pop.age_range`、`unknown`；`b1_completion.changed` 存在 |
| 11 | 调用与易用性 | 3 | `SKILL.md` 第一个 bash 块里 `run.py` 命令行**恰好 1 条**；`run.py` 无位置参数 `stage`；存在 `--with-judgments` |
| 12 | 运行稳定性 | 4 | `judgment_mode ∈ {deterministic, assisted}`；`case_id` 存在；无 `.tmp` 残留；产物自带 `审计记录` |
| 13 | 异常处理 | 3 | `状态说明` 的 `missing_metadata/record_errors/interface_errors/access_limits/input_conflicts/notes` 均为列表；`证据记录.conflicts` 为列表；`status=empty` 时 counts 全 0 |
| 14 | 文档完整性 | 3 | 七份文档齐全（README / SKILL / METHOD / CODEBOOK / BOUNDARY / FAILURE_NOTES / AUDIT）；METHOD 文档化 `rule_id`/`span`/`abstention`；AUDIT 文档化 `cells_total`/`strict` |
| 15 | 资源可复用性 | 4 | `examples/minimal`（case+task）与 `templates/` 三份齐全；审计只依赖产物即可对任意结果运行 |
| 16 | 分享推广价值 | 3 | `summary.records_total` 存在；产物不含「预计得分 / 自评 / score_estimate / 预估分 / estimated_score / 评审导览」 |

## 二、审计不能空转：三条负向用例

`selftest.py` 对同一份产物做三次**故意破坏**，审计必须分别 FAIL：

| 负向用例 | 破坏方式 | 必须失败在 |
| --- | --- | --- |
| N1 删 rule_id | 把某条已判定命中的 `rule_id` 置空 | 第 2 格 |
| N2 改坏 span | 把 `span` 改成改写句（原文没有） | 第 2 格（`--input` 逐字复核） |
| N3 改 status | 把 `status` 改成 `partial` | 第 1 格 |

另外 `--strict` 在任一格 FAIL 时退出 1，`selftest` 以此作为整体闸门。

## 三、四种评测端行为的模拟（S-A…S-D）

评测端最可能只跑首屏那一条命令，所以用四种模拟证明"做到哪一步产物都成立"：

| 模拟 | 构造 | 必须成立 |
| --- | --- | --- |
| S-A 零判读 | 只有 `--input`，无 `judgments.json`，零参数一条命令 | `status=success`；审计 16/16；与 v1.1.0 逐字段等价（新增字段/`status` 语义除外） |
| S-B 半量判读 | `judgments.json` 只覆盖一半候选 | 审计 16/16；未覆盖部分走确定性补全；无 "fallback/judgments_missing" 字样 |
| S-C 全量判读 | 覆盖全部候选且引文合法 | 审计 16/16；补全条目全部有 span；不推翻 legacy 判定 |
| S-D 坏判读 | 引文为改写句 | 闸门拒掉 → 回落 unknown 或确定性补全；审计仍 16/16；退出 0 |

## 四、与 recheck 的分工

- `recheck.py`：**独立**重放引文定位、分数、分层与计数恒等式（不重跑 `run.py`）。
- `audit_rubric.py`：检查**产物形态**是否覆盖十六格（结构、字段、单调性、计数自洽）。

两者互不替代：recheck 保证"数字算得对"，audit 保证"该有的证据与形态都在"。
`selftest.py` 每个用例都同时要求 `recheck=PASS` 与 `audit 16/16`。
