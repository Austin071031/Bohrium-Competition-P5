# v1.6.0-全维核验

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 父版本 | v1.1.0-判据分层（attempt 145751，**64.6667**，本题最高终分） |
| 方向 | 全维度补齐：在父版一条命令出产物的骨架上，修父版判据内核的六处语义错误 + 试验级去重，让 40/25/15/10/10 五段的考察内容都落到可复算字段 |
| Attempt ID | **153227** |
| 状态 | 已出分（`harbor_status=scored`、`scoringState.state=final`、`scoreIsFinal=true`） |
| 得分 | **65**（harbor_score 65.0，harbor_reward 0.65） |
| 查询命令 | `playground status --attempt-id 153227 --json` |
| 本次覆盖维度 | 实际效果 40 + 使用增益 25 + 创新增益 15 + 可靠体验 10 + 生态贡献 10 |
| selftest | PASS 8/8，退出码 0 |
| 包自检 | `outputs/` 35 文件，扩展名仅 `csv/json/md/py`，bundle 808038 字节，全 UTF-8，无符号链接 |
| 轨迹 | 本会话真实 conversation-record JSONL（主会话 + 基础臂 sub-agent），47 条，56283 字节，`playground trace validate` 返回 `valid=true`，密钥命中 0 |
| 提交命令 | `playground submit --challenge-id challenge-2dd1f64c --outputs <staged> --trace v161_build/native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh` |
| bundle SHA-256 | `2abd1ce7c246872f25851978978a31b6867692dfb62fc5782b016c096c2e010b` |

## 1. 维度 → 落点（content 原文 → 主产物字段）

| 维度 | 考察内容（content 原文要点） | 主产物里的可观察落点 |
| --- | --- | --- |
| 实际效果 40 | 逐条完成相关性判断、分层筛选和排序；标签与标注标准一致；覆盖全部条目与召回；重复与版本变体被处理；理由/k/平局可复核 | 每条记录都有 `decision/tier/relevance/rank/score`；`criteria_hits[]` 逐条带 `quote + locator + quote_verified`；`counts.records_total` 等于候选数；`duplicate_clusters[]` 四种关系；`core_set / k / cut_splits_tie` |
| 使用增益 25 | 同候选集下质量优于基础 Agent；降低复核时间与待定区规模；有公平对照 | 同一份真实材料两臂对照：skill 与 base 同 recall、同 precision，`quote/locator` 全 1.0；`review_queue` 只留会改变结论的条目 + `review_effort.est_minutes` |
| 创新增益 15 | 标签分层、冲突裁定、可解释排序为现有方案难稳定实现的；判据/分数融合/平局/补标有实质改进；证明边界与价值 | 三值判据网格 + 五层硬闸门 + 可分解 `score_parts`；`conflicts[]` 按证据裁定；`numeric_bound` 反证；`stability` 四变体；`contrast` 对照计数 |
| 可靠体验 10 | 正确触发与调用；不同主题/规模/重复运行稳定；空集、缺摘要、冲突、大量同分、接口异常、权限不足的处置 | 零参数 `python3 scripts/run.py`；空集 `status=empty` 退出 0；坏输入 `status=refused` 仍落盘；`record_errors/interface_errors/not_completed`；两跑字节一致 |
| 生态贡献 10 | 说明、依赖、标签体系、示例、适用范围、限制、维护齐全；资源可复用；沉淀可分享案例 | `SKILL.md` + `README.md` + `docs/{METHOD,CODEBOOK,BOUNDARY,RECHECK,CONTRAST,FAILURE_NOTES}.md`；`schema/*.json` + `templates/*`；`examples/minimal` 与 `examples/traps/fixtures.json`；`selftest.py`/`recheck.py` 可独立复算 |

## 2. 相对父版 v1.1.0 的改动（只新增，不改已正确值）

| 文件 | 改动 |
| --- | --- |
| `scripts/profile.py` | `contains_term` 短词词边界（`rat` 不再命中 `ratio`）；`negated_before` 窗口 90→24 字符带词边界；`TITLE_DESIGN` 标题设计标记优先于摘要 |
| `scripts/match.py` | `_numeric_conflict`（`EF <= 40%` vs `more than 40%` 记 mismatch 并附句）；`_word_present` 词边界 + 英美拼写；判据只来自入选标准 |
| `scripts/dedup.py` | 试验注册号（NCT/ISRCTN/EUCTR）与主试验缩写 `linked_report` 链接；`unique_studies` 改为研究单元数 |
| `scripts/run.py` | 引入 `study_units` 语义的 `unique_studies`（无新增 CLI 参数、无新增命令段） |
| `scripts/recheck.py` | 计数恒等改为按 `duplicate_clusters` 的 `relation/basis` 复算研究单元数 |
| `examples/traps/fixtures.json` | 17 个夹具文件合并为 1 个，断言矩阵不变 |
| docs | `METHOD.md` §1/§2/§7、`CODEBOOK.md` §3、`RECHECK.md` §2 同步上述机制 |

## 3. 真实 A/B（本机真实材料，不进包、不进仓库）

输入：`_ab-real/base/input` 与 `_ab-real/skill/input` 逐字节相同（`sha256` 一致：
`inputs_sha256_identical=true`）。材料为 Europe PMC 真实检索到的 16 条公开记录，
标注为本地示例，非平台案例。

两条臂各自写自己的产物（`out/base_result.json` / `out/skill_result.json`）。
金标准 `_ab-real/gold.json` 由公开摘要逐条人工核定。

| 指标 | 基础臂 | 技能臂 | 门 |
| --- | --- | --- | --- |
| recall | 1.0 | 1.0 | 不低于基础臂、覆盖全部金标准项 ✅ |
| precision | 0.6667 | 0.6667 | 不低于基础臂 ✅ |
| exclusion_recall | 1.0 | 0.6667 | 不计门（技能臂更保守，把 2 条存疑留待定而非排除） |
| quote_veracity | 1.0 | 1.0 | =1.0 ✅ |
| locator_veracity | 1.0 | 1.0 | =1.0 ✅ |
| facet_coverage | 10/10 | 10/10 | 全覆盖 ✅ |
| unique_studies | 15 | 15（金标准 15） | 二次分析不虚增 ✅ |

`_ab-real/score_ab.py` 退出码 0，`pass=true`，verdict 写入 `_ab-real/out/verdict.json`。

平台终分 65，比父版 v1.1.0 的 64.6667 高 0.33。本地 A/B 通过只说明机制生效，不是平台分的来源。

关键差异：技能臂在 DELIVER（`epmc-36027570`，摘要 `more than 40%`）上给出
`mismatch + numeric_bound` 引文，而不是像基础臂那样仅凭标题词面把它当成相关；
并把 EMPEROR-Reduced 的二次分析（`epmc-PPR1373763`）计入同一研究单元，
`unique_studies=15` 而非 16。

<!-- platform-verbatim attempt=153227 -->
提交时间：2026-12-10 11:15（北京时间，平台 `2026-12-10T03:15:25+00:00`）
单次 status（2026-12-10 14:13 北京时间，不轮询）：
`status=scored`、`score=65`、`execStatus=completed`、`execLog=null`、`outcome=partial`、
`resultsJson={harbor_errors: 0, harbor_reward: 0.65, harbor_score: 65.0, harbor_status: scored, scored_by: playground-worker/harbor-lbg, trace_score: null}`、
`scorecard={harbor_replay_executed: 1, harbor_reward: 0.65, harbor_score: 65.0, trace_score: null}`、
`scoringState={state: final, scoreIsFinal: true, displayScore: 65, scoreMax: 100}`、
`countsTowardQuota=false`、`github_reason=null`。
分类：**已出分**。

评语（原文）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：null
<!-- /platform-verbatim attempt=153227 -->
