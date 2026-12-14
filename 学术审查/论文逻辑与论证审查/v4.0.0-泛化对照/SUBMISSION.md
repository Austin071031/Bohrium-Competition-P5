# 论文逻辑与论证审查：v4.0.0-泛化对照

## 提交记录

- Attempt：**160754**（本账号本题第 4 次，quota limit=5 used=4 refused=false）
- 提交时间：2026-12-14 09:14（北京时间，平台 `created_at` 2026-12-14T01:14:29Z）
- 状态：`scored` / `scoringState.state=final`，`scoreIsFinal=true`；**得分 66.3333 / 100**（低于父版 v3 的 75.00，负增益）
- 查询命令：`playground status --attempt-id 160754 --json`；查询时间 2026-12-14 10:40（北京时间）
- 包：`outputs/SKILL.md` 一条 + 24 个运行文件，bundle 657,051 字节，sha256 `c0cce5f33d61cefee0c1c48caa22b3711f3241694d76fb7e9581051765cb8ce4`
- 轨迹：真实技能臂子代理会话，`native_trace` 23/23 事件可用
- 提交命令：`playground submit --challenge-id challenge-16d4414d --outputs v4.0.0-泛化对照 --trace <skill-subagent>.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`
- 父版：v3.0.0-同量核验（attempt 153006，75.00）；本版 66.3333，低于父版 8.67

<!-- platform-verbatim attempt=160754 -->
- status：scored；score：66.3333
- resultsJson.harbor_status：scored；resultsJson.harbor_score：66.333333；harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- execLog：无
<!-- platform-verbatim-end -->

## 好任务

论文行文顺畅不等于论证成立。最难查的不是错别字和格式，而是主张与证据之间的断裂：
结论强度超出数据、引用不支持所引句、方法回答不了研究问题、引言承诺的分析没有交付、
只能说明相关性的设计被写成因果。现有 Agent 的失败集中在四处：把审查做成摘要复述、
定位只到章节名、误读立场（把对照组/假设/转述当成作者自相矛盾）、严重度一律「中」。

## 好作品

一条确定性管线加一份判读标尺：

```bash
python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work
# 按 queue.json 分批判读 -> work/findings/batch_NN.json
python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict
python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output
```

- **prepare** 建行列映射、按立场/强度分类主张、抽取承诺与跨节锚点，并跑一次确定性
  扫描（设计标签、逐条证据支撑、无支撑强主张、摘要—正文方向冲突、同量数值）。扫描只
  产出候选，不产出结论。
- **判读** 每批 8 条，每条写一个 finding 或一条 `checked_clean`；先判立场再判问题类型，
  严重度按三问（影响主结论吗 / 可修正吗 / 影响可复现吗）。
- **check** 是 fail-closed 闸门：逐字引文、定位可解析、立场重算、严重度三问、可执行
  修订、规则号存在、重复缺陷、`case_id` 一致。不过就改那一个字段。
- **finalize** 合并批次、透传契约、写 `result.json` 与 `review_report.md`；同一工作目录
  重跑逐字节相同。

输入是 `/input/case.json`、`/input/task.md` 与稿件的 PDF/MD/TXT；输出是
`/app/output/result.json`（含 `case_id`、`status`、`findings`、`evidence`、`coverage`、
`changes`、`limits`、`output_contract`）。退化输入（扫描件、仅摘要、缺章节、缺契约、
超长截断）各有处置并仍写出 `result.json`。

## 好效果

对照用真实子代理，输入逐字节相同（sha256 一致才比较），产物按题面五维度复算：

```bash
python3 /skills/weekly-skill/scripts/compare_runs.py --base BASE.json --skill SKILL.json \
  --base-input BASE_INPUT --skill-input SKILL_INPUT --out /app/output/comparison.json
```

它只统计两份产物里真实存在的字段：六类覆盖、带定位+引文的条数、四组跨节衔接、要求
状态、问题条数、仍需人工回原文定位的条数、是否产出主张—证据对齐。没有基础臂结果时
`result["comparison"]` 为 `null` 并记一行 `limits`，不填猜测。维度口径与边界见
`references/comparison-evidence.md`。

### 本次真实 A/B（本机，材料不入包）

- 材料：公开论文 Vision Transformer（ICLR 2021，arXiv:2010.11929）全文，标题为 letter-spaced。
  两臂输入 `case.json`/`task.md`/`paper.txt` 逐字节相同，`input_sha256`＝
  `4f7da7e9de4bde812097d695f414e757cbac51e2e834d6f88970e6fcefd9eb44`。
- 基础臂：仅给输入与通用 prompt，禁读本包脚本。
- 技能臂：按 `prepare → 逐批判读 → check_evidence --strict → finalize` 真跑。
- 结果：

| 维度 | 基础臂 | 技能臂 | 通过 |
| --- | --- | --- | --- |
| 实际效果-完整性（六类） | 6 | 6 | 是 |
| 实际效果-可核验（引文落定位行比例） | 0.105 | 1.0 | 是 |
| 实际效果-衔接（四组跨节） | 4 | 4 | 是 |
| 使用增益-质量（可核验问题条数） | 2 | 2 | 是 |
| 使用增益-效率（仍需人工定位条数） | 0 | 0 | 是 |
| 创新增益-新能力（主张—证据对齐） | 有 | 有 | 是 |
| 实际效果-任务要求（要求给出状态） | 10/10 | 3/3 | 是 |

- 退出码：`compare_runs.py` 0（verdict `pass`）；`check_evidence.py --strict` 0
  （`{"status": "ok", "batches": 5, "adjudicated": 40, "queue_total": 133, "truncated": false}`）；
  `finalize_result.py` 0（`status=success findings=2 adjudicated=40/133 not_checked=0`），
  且 `result["comparison"].verdict = "pass"`。
- 边界：本地 A/B 只证明机制生效，不等于平台给分；平台 3 个隐藏案例未获取、未入包。

## 边界

不负责文字润色、查重与学术不端判定、参考文献格式检查、原始数据重分析与统计复算、
投稿策略。需要外部数据库才能裁决的学科事实写 `to_recheck`，不凭空补结论。
