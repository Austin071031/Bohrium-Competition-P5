# 系统性文献综述 · 第二次提交（新方向：证据完整性审计）

- 挑战：`challenge-51977f9b`（https://play.bohrium.com/challenge/challenge-51977f9b）
- 赛道：深度研究与文献综述
- 期次仓库：https://github.com/Austin071031/Bohrium-Competition-P5.git
- 本次 attempt：`163339`（2026-12-15 09:40 +08:00 提交；已出分：scored / final，**64.3333 / 100**）
- 上一份：attempt `162002`（v1.0.0-综述流程，59 / 100，rank 34 / 38，partial）

## 方向：与首次提交错位

| | 首次提交 v1.0.0 | 本次提交 |
| --- | --- | --- |
| 工作对象 | 写出综述 | 审计一份已有综述 |
| 方向 | 正向（问题 → 综合） | 反向（论断 → 证据） |
| 主产物 | 证据表 + 结论 | 审计台账 + 逐条判定 |
| 核心问题 | 证据支持了什么 | 这条论断是否真能回链到这份材料 |
| 失败姿态 | fail-closed，丢弃不合格证据 | 报告失败并给出应到的定位，绝不改写修好 |
| PRISMA | 产出计数 | 复算并校验恒等式 |

两份 bundle 零共享文件：无共用模块、无共用词表、无共用输出结构。

## 交付物

位于本目录：

- `skill/` — bundle（`SKILL.md` 合法 YAML frontmatter、`scripts/`、`references/`、`examples/synthetic/`、`README.md`）
- `inputs/` — 合成示例输入（case.json、task.md、materials/）
- `outputs/final/` — 本地端到端运行产物（result.json、audit_ledger.csv、audit_report.md）
- `trace.jsonl` — 会话 trace，`playground trace validate` 通过

未放 `GITHUB_URL.txt`：仓库保持私有，不领公开链接 5 分（沿用既有决定，不改仓库可见性）。

## 四个审计环节

1. **claims** — 六种判定：`supported`、`locator_mismatch`（给出 `locator_recovered` 真实页）、`quote_not_verbatim`、`quantitative_mismatch`、`source_missing`、`unsupported_no_quote`。
2. **screening** — 从两轮筛选记录复算纳入集，与草稿声明的纳入集做差集，点名缺失与多余的文献。
3. **prisma** — 四条恒等式分别 pass/fail（`identified ≥ after_duplicates ≥ screened`、`included = assessed − excluded_full_text`、`included = 复算纳入数`）。
4. **criteria** — 未声明条款号（`unknown_clause`）、排除无理由、缺少优先级与冲突处理规则。

## 真实证据（本机真实执行）

| 核验 | 结果 |
| --- | --- |
| bundle 自带自检 | `selftest PASS 28/28` |
| 合成示例（`examples/synthetic`） | 7 条论断，六种判定各出现一次；`overall = needs_repair`、`run_status = partial`（示例故意含缺失来源） |
| 真实 9 篇 PDF 语料，24 条既有论断 | 24/24 `supported`；`quote_veracity = 1.0`、`locator_veracity = 1.0` |
| 该真实语料注入 5 处缺陷 | 恰好各一次 `locator_mismatch` / `quote_not_verbatim` / `quantitative_mismatch` / `source_missing` / `unsupported_no_quote`；未改动的 19 条仍 `supported` |
| 确定性 | 同输入两次运行 `result.json` 逐字节一致 |
| 无草稿案例 | `audit_scope = material_only`、`run_status = partial`，不凭空造一份综述来审 |
| 缺 `case.json` | 诚实非零退出，无崩溃残留 |

示例中的缺陷是**故意植入**的，用于演示每种判定；审计把它们报成失败，而不是修好。

## 打包与提交事实

- bundle 文本文件 14 个，约 58KB，单文件最大约 12KB；无符号链接、无二进制、无 `__pycache__`；`SKILL.md` frontmatter 可被 YAML 解析（`name`、`description`）。
- CLI dry-run 打包 → 用 `inject.py` 还原真实根文件、删除 CLI 的 `results/`/`logs/` 重复树、写入真实 `execution/run.log` → 逐字节核验：`outputs/` 与技能树 14 个文件 sha256 全等、`submission.json` 内 14 个 artifact 哈希全等、全为 UTF-8 文本。
- 正式提交：`bundle_sha256 = aeceda3cbe83c48047d726e1e5af65b086cc920be028b21241e13fd3161e118e`，`bundle_bytes = 38151`，`native_trace_sha256 = c37a74e033d5dedfd9b8b8f8c13081ed5b22a084c2ea8147bb0f0ea5b3073f5d`；配额 `used = 2 / limit = 5`。
- 运行契约：输入 `/input/case.json`、`/input/task.md` 及 `/input` 下材料；工作 `/app/work`；输出 `/app/output/result.json`（另附 `audit_ledger.csv`、`audit_report.md`）；`result.json` 含 `case_id`、`research_question`、case `output_contract` 全部字段（经 `contract_map` 标注 mapped / unavailable）与审计各节；`run_status.status` 在缺材料或不可判时诚实为 `partial`，`status_breakdown` 分别计数缺材料 / 不可判 / 运行失败。

## 边界

- 只审草稿与材料的一致性与可复算性，不评判研究设计是否契合问题。
- 无可抽取文本的来源（扫描 PDF、元数据 JSON）无法审计，报为 `source_not_quotable`，不静默跳过。
- 数字校验是 token 级：能抓出引文里没有的数字，不处理数字存在但被重新解释的情形。
- 仅标准库；PDF 优先 `pdftotext`，可选 `pypdf` 回退。

<!-- platform-verbatim attempt=163339 -->
`playground status --attempt-id 163339 --json` 原文关键字段（2026-12-16 16:09 北京时间查询）：

```json
"status": "scored",
"outcome": "partial",
"execStatus": "completed",
"score": 64.3333,
"countsTowardQuota": false,
"createdAt": "2026-12-15T01:40:08+00:00",
"updatedAt": "2026-12-15T06:29:53+00:00",
"resultsJson": {"harbor_errors": 0, "harbor_reward": 0.64333333, "harbor_score": 64.333333,
                "harbor_status": "scored", "score_percent": 64.333333,
                "scored_by": "playground-worker/harbor-lbg"},
"scoringState": {"displayScore": 64.3333, "scoreIsFinal": true, "scoreMax": 100,
                 "state": "final", "zeroReason": null},
"scoringDetails": {"gradable": true, "harbor_reward": 0.64333333, "playground_score": 64.333333,
                   "source": "harbor_worker", "total_score": 64.333333, "trace_factor": 1,
                   "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution."}
```

execLog 为空（无预检失败 / 缺包 / 被取代记录）。

<!-- platform-verbatim-end attempt=163339 -->

## 成绩回写（2026-12-16 16:09 北京时间）

| Attempt ID | 状态 | 得分 | 查询命令 |
| --- | --- | --- | --- |
| 163339 | scored / final | **64.3333 / 100** | `playground status --attempt-id 163339 --json` |

- 提交时间：北京时间 2026-12-15 09:40（`createdAt` 2026-12-15T01:40:08+00:00）；出分时间：北京时间 2026-12-15 14:29（`updatedAt` 2026-12-15T06:29:53+00:00）。
- 本次仅查一次 `playground status --attempt-id 163339 --json`（未轮询）：`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`scoringState.state=final`、`harbor_reward=0.64333333`、`harbor_errors=0`、`execStatus=completed`、`outcome=partial`。
- 本题榜单（`GET /api/leaderboard?challenge_id=challenge-51977f9b`）：rank 28，榜单分 64.33（仓库最高终分 64.3333，两者不一致，均记录）。
