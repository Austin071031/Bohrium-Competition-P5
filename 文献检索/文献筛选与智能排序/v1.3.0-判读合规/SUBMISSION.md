# v1.3.0-判读合规

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 内容父版本 | v1.2.0-判读入环（attempt 148316，预检失败：outputs/results 各 54 文件 > 50 上限，`countsTowardQuota=false`，沙箱评测未开始、未评分） |
| 分数地板父版本 | v1.1.0-判据分层（attempt 145751，终分 64.6667，`harbor_status=scored`，`scoreIsFinal=true`，`deepseek-v4-flash-0731`/`dsh`） |
| 方向 | 把从未上过考场的判读入环合规地送进考场：包体 54 → 35 过 50 文件硬上限；判读执行率加固堵死「Agent 跳过判读直接跑一条命令收工」 |
| Attempt ID | 149112 |
| 状态 | 预检失败（未进入沙箱评测，不扣次数，`countsTowardQuota=false`） |
| 得分 | —（未评测） |
| 查询命令 | `playground status --attempt-id 149112 --json` |

## 1. 父版本与地板

- **内容父版本 v1.2.0-判读入环（attempt 148316）**：预检失败。execLog 原文：
  「outputs/ 文件总数 54 超过上限 50；results/ 文件总数 54 超过上限 50。本次未走完
  完整评测，不扣除您的提交次数」。拦截发生在**格式预检**阶段，沙箱评测、对照运行、
  评审打分全部没有开始；判读入环的设计、SKILL.md、脚本质量从未被评判。
  `countsTowardQuota=false`，本题有效评分记录仍是 2 次。
- **直接原因**：文件预算按「相对父版本增量」设定（v1.1.0 = 51，预算写成 +3 = 54），
  恰好越线。预算必须相对平台硬上限 50 设定。
- **分数地板 v1.1.0-判据分层（64.6667）**：`64.6667 − 60 = +14/3`，只能由小格拼出
  （5+5+4 或 5+3+3+3）。增量来自机制小格（判据编号、引文、版本族、稳定性、recheck），
  而三个 15 分格（任务完成度、结果正确性、质量增益）没有整体抬档——因为 v1.1.0 的
  所有「判断」由关键词正则完成，语义判断（同义改写、隐含人群、方法学措辞）会判错或
  判 unknown。判读入环正是针对这三格设计，所以它必须被送进考场并让评测 Agent 真的
  执行判读。

## 2. 本次两件事

### 2.1 包体合规瘦身（54 → 35，目标 ≤44）

| 合并 | 前（文件数） | 后（文件数） |
| --- | --- | --- |
| `examples/traps/` F1–F8 | 17（每夹具 case.json+task.md，F8 多 materials/garbled.csv） | 1（`fixtures.json`，selftest 用 `tempfile.mkdtemp` 物化再跑，断言逐条不变） |
| `examples/judge/` F9/F10 | 2（两份预写判读 jsonl） | 1（`fixtures.jsonl`，两行带 `fixture_id`，selftest 拆分物化） |
| `docs/` | 6 | 4（CONTRAST 并入 BOUNDARY、RECHECK 并入 METHOD，内容不删） |

最终 35 文件清单：CHANGELOG/README/SKILL/SUBMISSION（4）+ docs 4 + schema 2 +
scripts 16 + templates 3 + examples/minimal 4 + examples/traps/fixtures.json 1 +
examples/judge/fixtures.jsonl 1。

**冻结留证**：`scripts/` 14 个内核脚本（normalize/parse_input/criteria/profile/
match/tier/rank/dedup/conflict/stability/recheck/contrast/finalize/judge_io）与
v1.2.0 逐字节一致，SHA-256 逐文件相等（14/14 OK）；schema/、templates/、
examples/minimal/ 逐字节一致（9/9 OK）。只改 `selftest.py`（夹具物化）与 `run.py`
（§4 输出加固）。

### 2.2 判读执行率加固

- `run.py prepare` 结束时 stdout 打印固定格式 `NEXT ACTION` 块（读 BATCHES.md →
  逐批写 judgments.jsonl → finalize；预算不够仍跑 finalize）；
- `run.py finalize` 结束时 stdout 打印
  `judgments: model=X/Y, fallback=Z, quotes_checked=.., quotes_rejected=..`（同时写入
  `证据记录.judgment_coverage` 与 `summary`）；
- 无参数 `run.py`（prepare+finalize 连跑全回退）结束打印
  `NOTE: no agent judgments found; all records used the keyword fallback.`（只进
  stdout，不进 result.json）；
- BATCHES.md 明确允许一批拆多次回复（追加写同一文件、doc_id 去重后写覆盖先写）、
  每批头部给 tokens 量级提示与三条纪律（引文逐字、缺证据必 unknown、mismatch 需
  正面反证）。由 `run.py` 在 `judge_io.prepare` 之后叠加，`judge_io.py` 保持逐字节
  不变。

SKILL.md 快速开始只列三步（prepare → 逐批判读写 judgments.jsonl → finalize），
无参数整跑不在快速开始，只出现在「Exceptions and fallback」保底一节。

## 3. 10 夹具退出码与 selftest

`python3 -B scripts/selftest.py` → **PASS 10/10**，退出 0（夹具从 fixtures.json /
fixtures.jsonl 物化到临时目录后跑，断言与 v1.2.0 逐条一致）：

| 夹具 | 退出码 | 路径 | 断言要点 |
| --- | --- | --- | --- |
| F1 标题陷阱 | 0 | 回退 | `title_trap` 生效，不进 A_core，带摘要反证引文 |
| F2 预印本正式版 | 0 | 回退 | `preprint_published` 合并，canonical=正式版，unique_studies=1 |
| F3 同一研究多篇报道 | 0 | 回退 | `companion` 不合并、互链、unique_studies=records_total |
| F4 缺摘要 | 0 | 回退 | title-only 进 E_pending、进 missing_metadata、不进 core（k=2） |
| F5 冲突意见 | 0 | 回退 | 按证据裁定并写 `exclusion_rule` |
| F6 空候选集 | 0 | 回退 | `status=empty`、counts 全 0、不编造 |
| F7 切分同分 | 0 | 回退 | `cut_splits_tie=true`、`k_effective>k`、并列全部纳入 core |
| F8 损坏记录 | 0 | 回退 | `record_errors` 记录且其余记录照常筛选 |
| F9 幻觉引文 | 0 | 判读 | 改写引文被闸门拒 → `unknown`、`quotes_rejected=1`、其余判读保留 |
| F10 模型纠标题陷阱 | 0 | 判读 | 语义判读推翻标题误命中 → `keep`、不进 A_core、`b2_model` 记 1 次翻转 |

每个夹具均断言：两跑字节一致、`recheck.py` PASS、counts 恒等式、引文闸门计数正确。

## 4. 回退等价性

无判读目录跑无参 `run.py`（= prepare + finalize），与 v1.1.0 产物逐字段一致。
对 9 个夹具（F1–F8 + minimal）分别跑 v1.1.0 与 v1.3.0，剥离新增字段
（`judgment_source`/`evidence_flags`/`judgment_coverage`/`contrast.b2_model`/
`状态说明.judgment_fallbacks`/`summary.judgments_*`）、`codebook_version`、
`completed` 新增项「引文闸门与判读覆盖审计」、`uncertainty`/`change_records` 的
回退条目后逐字段比对：

```
OK F1-标题陷阱  OK F2-预印本正式版  OK F3-同一研究多篇报道
OK F4-缺摘要    OK F5-冲突意见      OK F6-空候选集
OK F7-切分同分  OK F8-损坏记录      OK minimal
=> EQUIVALENT（归因不明的差异数为 0）
```

候选集、`criteria_hits`、`tier`/`decision`/`score`/`score_parts`/`rank`/`core_set`/
`ranking_rules`/`counts`/`duplicate_clusters`/`conflicts`/`stability_checks`/
`quote_verification`/`status`/`outcome`/`status_reason` 全部一致。

## 5. 包自检（§8 闸门输出全文）

```
[1] 文件数（find . -type f | wc -l）     = 35   ≤ 48（平台红线 50）
[2] 单文件 > 500KB（find -size +500k）   = 无
    总计大小（find -exec cat {} + | wc -c）= 321446 字节 ≤ 2097152
[3] 符号链接（find . -type l）            = 无
[4] 二进制 / .pyc / __pycache__          = 无
    扩展名分布 = csv:2, json:7, jsonl:1, md:9, py:16（全部 UTF-8 文本）
[5] judgments.jsonl / GITHUB_URL.txt / 官方案例输出 / 预制答案 = 无
[6] selftest.py（python3 -B）            = PASS 10/10，退出 0，不留 .pyc
[7] 回退等价性比对                       = 9/9 EQUIVALENT（见 §4）
[8] SKILL.md frontmatter                 = 合法（name=literature-screen-rank，description 完整）
[9] 提交身份                             = 构建会话真实值（见 §6）
[10] 本闸门输出全文                       = 已写入本节
```

## 6. 提交身份核对

本构建会话**真实**身份（来自 DSH 原生会话文件 `session-bcfe8c3a-.../
session.v4.jsonl.zstd` 的 `model/selection` 事件）：

```json
{"type": "model/selection", "data": {"provider": "deepseek-account", "model": "deepseek-v4-pro"}}
```

| 项 | 值 |
| --- | --- |
| 提交命令声明 | `--model deepseek-v4-pro --harness dsh` |
| harness | `dsh`（与 145751 相同） |
| model 与父版本差异 | 内容父版本 148316 为 `deepseek-v4.1-flash-1017`（provider bohrium）；本次 `deepseek-v4-pro`（provider deepseek-account），为本次构建会话真实值，同一账号，不伪造 |
| 轨迹 | 本构建会话的真实 conversation-record JSONL（从 DSH 原生会话文件导出：system/user/assistant/tool 逐条，`playground trace validate` 返回 `valid=true`，usable_events=280） |
| 轨迹脱敏 | GitHub PAT 与 Playground token 已替换为 `[REDACTED_*]`（不含任何真实密钥，`grep` 命中 0） |
| 提交命令 | `playground submit --challenge-id challenge-2dd1f64c --outputs 文献检索/文献筛选与智能排序/v1.3.0-判读合规 --trace <trace-2dd1f64c-v130.jsonl> --model deepseek-v4-pro --harness dsh` |
| 首次推送 commit | `2d1ea3b`（v1.3.0 全量入仓，35 文件） |
| 提交响应核对 | `attempt_id=149112`、`status=submitted`、`model_tag=deepseek-v4-pro`、`harness=dsh`、`model_source=declared`、`harness_source=declared`、`bundle_sha256=9bc97f65c7ed893a93a49656d4b6335907cfd740f40bc5fbb7fef3e2c6e444d4`、`bundle_bytes=2782727`；`contest_upload_quota{limit=5, used=3, refused=false}`（交完剩 2 次） |
| status 核对（149112） | `modelTag=deepseek-v4-pro`、`harness=dsh`、`status=submitted`、`scoringState.state=queued`、`execStatus=null`（无预检失败，区别于 148316 的 `execStatus=failed` + 格式不匹配） |
| status 复核（149112，2026-12-07 19:24 北京时间） | `status=pending_review`、`score=0`、`scoringState.state=failed`、`scoreIsFinal=false`、`countsTowardQuota=false`；`execLog` 命中「未进入沙箱评测 · 格式不匹配（不扣次数）」，原因为 `examples/judge/fixtures.jsonl` 属不支持的文件类型（`unsupported Skill resource`），`outputs/` 与 `results/` 各一次。提交当时读到 `status=submitted/queued` 是预检尚未跑完的中间态，最终态以本行为准 |

## 7. 已知限制与未完成项

- 判读质量取决于评测 Agent 是否按 `SKILL.md` 三步执行第 2 步；本版用 stdout 指令、
  覆盖播报、无参警告三处加固提高执行率。若仍跳过，产物即 v1.1.0 等价物（地板
  64.67），`judgment_source` 全为 `script_fallback`，不冒充模型判读。
- 本机无法拿到官方案例材料，全部验证用自建夹具；判读路径端到端用预写判读
  （F9/F10）跑通并通过 recheck/selftest，真实模型判读只会在评测端发生。
- 不联网、不引入第三方依赖、脚本零模型调用。
- 版本级未完成：本版未进入沙箱评测。attempt 149112 预检失败：随包 `examples/judge/fixtures.jsonl`
  属不支持的文件类型，`countsTowardQuota=false`，不扣次数，未评分。attempt id 已写回本节、
  题目级 SUBMISSION.md 版本表与根 README.md 新行。不轮询、不重交。
- 预检教训（供下一版）：平台预检有两道独立闸门——文件数量（≤50）与文件类型（`unsupported Skill resource`）。
  包内 `.jsonl` 一律被拒，夹具合并后必须落成 `.json`；`/app/work` 下的运行期 `.jsonl` 不受此限。

<!-- platform-verbatim attempt=149112 -->
评语（原文）：null（未进入评测，无评语）
execLog（原文）：【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/examples/judge/fixtures.jsonl 属于不支持的文件类型（unsupported Skill resource: fixtures.jsonl）；results/examples/judge/fixtures.jsonl 属于不支持的文件类型（unsupported Skill resource: fixtures.jsonl）。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。
<!-- /platform-verbatim attempt=149112 -->
