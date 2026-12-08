# v1.3.1-形态锁定

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 内容父版本 | v1.3.0-判读合规（attempt 149112，预检失败：`fixtures.jsonl` 属不支持的文件类型；`countsTowardQuota=false`，沙箱评测未开始、未评分） |
| 分数地板父版本 | v1.1.0-判据分层（attempt 145751，终分 64.6667，`harbor_status=scored`，`scoreIsFinal=true`，`deepseek-v4-flash-0731`/`dsh`） |
| 方向 | 形态锁定：唯一功能改动是 `examples/judge/fixtures.jsonl` → `fixtures.json`（`.jsonl` 命中平台扩展名闸门）；把「能过预检的包」固化成 S1–S8 八条机器验收并逐条留证 |
| Attempt ID | 150282 |
| 状态 | 已出分（`status=scored`、`harbor_status=scored`、`scoringState.state=final`、`scoreIsFinal=true`） |
| 得分 | 62.3333（harbor_score 62.333333；低于最高终分 64.6667） |
| 查询命令 | `playground status --attempt-id 150282 --json` |

## 1. 父版本与两次预检失败（两条死因不同）

| Attempt | 版本 | 终态 | 死因 | 扣次数 |
| --- | --- | --- | --- | --- |
| 137548 | v1.0.0-探针 | scored 60 | —（通过） | 是 |
| 145751 | v1.1.0-判据分层 | scored 64.6667 | —（通过） | 是 |
| 148316 | v1.2.0-判读入环 | failed | 文件数 54 > 50 | 否 |
| 149112 | v1.3.0-判读合规 | failed | `unsupported Skill resource: fixtures.jsonl` | 否 |

148316 的 execLog 原文：
「outputs/ 文件总数 54 超过上限 50；results/ 文件总数 54 超过上限 50」。

149112 的 execLog 原文：
「outputs/examples/judge/fixtures.jsonl 属于不支持的文件类型（unsupported Skill resource: fixtures.jsonl）；results/examples/judge/fixtures.jsonl 属于不支持的文件类型（unsupported Skill resource: fixtures.jsonl）」。

两条死因说明**数量与类型是两道独立闸门**：v1.3.0 已把文件数从 54 压到 35（数量闸门通过），却因为一个随包 `.jsonl` 死在类型闸门。四个数据点（v1.0.0 9 文件 json/md/py 过；v1.1.0 51 文件 csv/json/md/py 过；v1.2.0 54 文件拒；v1.3.0 35 文件含 jsonl 拒）共同界定白名单为 `csv / json / md / py`。

另一条教训（149112）：提交响应是 `status=submitted`、`scoringState.state=queued`，看起来像"预检通过"，数小时后才变为 `failed`。**提交响应的 queued 不是预检结论**，只能靠提交后单次 `status --json` 的 `execLog` 定终态。

## 2. 本次改动（§4 四处，功能只一处）

| # | 文件 | 改动 |
| --- | --- | --- |
| 1 | `examples/judge/fixtures.jsonl` → `examples/judge/fixtures.json` | 顶层 JSON 数组 `[{fixture_id:"F9-幻觉引文",…},{fixture_id:"F10-模型纠标题陷阱",…}]`；判读内容逐字搬移（`criteria_hits`、`profile`、`note` 逐字段相等，已用 `json` 反序列化逐对象比对 `True`） |
| 2 | `scripts/selftest.py` | 只换装载函数：`json.load` 读数组替代逐行 `json.loads`；`JUDGE_FIXTURES` 路径改 `.json`；docstring 版本号与路径同步。物化与断言逻辑一行未改 |
| 3 | `SKILL.md`、`docs/FAILURE_NOTES.md` | `fixtures.jsonl` 路径引用替换为 `fixtures.json` |
| 4 | `docs/FAILURE_NOTES.md` | 增补失败六：v1.3.0 文件数合规（35/50）却死于扩展名闸门；数量与类型双查；queued 不是预检结论 |

**路径字符串的额外同步（已记录，非功能改动）**：`README.md`（2 处）与 `CHANGELOG.md`（v1.3.0 段落 1 处）也把该随包路径改为 `fixtures.json`。
原因：交付前第 7 问要求包内不再把 `fixtures.jsonl` 当作随包资源引用；若保留会在包内留下"本包含 `fixtures.jsonl`"的错误陈述。这两处 diff 仅路径字符串（见 §4 差异清单），无内容改写。`CHANGELOG.md` 另按提交规范新增 v1.3.1 段落。

## 3. 包自检（§3 S1–S8 验收输出全文）

```
===== §3 提交形态验收（S1–S8）=====

[S1] 文件数 / 命令: find . -type f | wc -l
35
判定: PASS (标准 ≤40)

[S2] 扩展名白名单 / 命令: find . -type f | sed 's/.*\.//' | sort -u
csv
json
md
py
判定: PASS (标准: 仅 csv json md py)

[S3] 单文件 >500KB / 命令: find . -type f -size +500k
（空）
判定: PASS

[S4] 总大小 / 命令: du -sk . + 精确字节
  du -sk: 408 KB
  精确字节: 332524 (上限 2097152；提交时形态 330793 字节)
判定: PASS

[S5] 符号链接 / 命令: find . -type l
（空）
判定: PASS
```

```
===== [S6] 编码与类型 =====
非白名单扩展名: （空）
.pyc/__pycache__: （空）
非 UTF-8 / 二进制: （空）
判定: PASS

===== [S7] 禁带内容 =====
judgments.jsonl / GITHUB_URL.txt: （空）
任何随包 .jsonl 文件: （空）
判定: PASS

===== [S8] SKILL.md frontmatter =====
首行以 --- 开头: True
解析到字段: {"name": "literature-screen-rank", "description_present": true}
判定: PASS
```

**八条全 PASS。** 补充核验：

```
[Q6] 无参 run.py（无判读）退出码与 stdout
wrote /tmp/v131-q6/o/result.json status=partial case_id=example-screen-rank-001 records=6 judgments_model=0 judgments_fallback=6 quotes_rejected=0
judgments: model=0/6, fallback=6, quotes_checked=0, quotes_rejected=0
NOTE: no agent judgments found; all records used the keyword fallback.
EXIT: 0

[Q7] 随包 .jsonl 文件数 = 0；grep "jsonl" 命中仅在两类位置：
     (a) 运行期工作目录路径（/app/work/judge 下的 records.jsonl / judgments*.jsonl / BATCHES.md），
     (b) 失败六对 149112 报错的原文引用（描述历史，不是随包资源）。
```

## 4. SHA-256 冻结比对（v1.3.0 → v1.3.1，逐文件）

命令：对 v1.3.0 每个文件在 v1.3.1 中取 SHA-256 比对。

```
DIFF  ./CHANGELOG.md          ← 路径字符串 ×1 + 新增 v1.3.1 段落
DIFF  ./README.md             ← 路径字符串 ×2（无内容改写）
DIFF  ./SKILL.md              ← 路径字符串 ×1（§4 第 3 条）
SAME  ./SUBMISSION.md         ← 本文件在提交前重写，其余基线一致
SAME  ./docs/BOUNDARY.md
SAME  ./docs/CODEBOOK.md
DIFF  ./docs/FAILURE_NOTES.md ← 路径字符串 + 失败六（§4 第 3、4 条）
SAME  ./docs/METHOD.md
GONE  ./examples/judge/fixtures.jsonl
SAME  ./examples/minimal/case.json
SAME  ./examples/minimal/materials/candidates.json
SAME  ./examples/minimal/materials/queries.json
SAME  ./examples/minimal/task.md
SAME  ./examples/traps/fixtures.json
SAME  ./schema/criteria.schema.json
SAME  ./schema/result.schema.json
SAME  ./scripts/conflict.py
SAME  ./scripts/contrast.py
SAME  ./scripts/criteria.py
SAME  ./scripts/dedup.py
SAME  ./scripts/finalize.py
SAME  ./scripts/judge_io.py
SAME  ./scripts/match.py
SAME  ./scripts/normalize.py
SAME  ./scripts/parse_input.py
SAME  ./scripts/profile.py
SAME  ./scripts/rank.py
SAME  ./scripts/recheck.py
SAME  ./scripts/run.py
DIFF  ./scripts/selftest.py    ← 装载函数 + docstring（§4 第 2 条）
SAME  ./scripts/stability.py
SAME  ./scripts/tier.py
SAME  ./templates/case_template.json
SAME  ./templates/criteria_template.csv
SAME  ./templates/ranking_template.csv

NEW   ./examples/judge/fixtures.json
```

**逐字节一致的核心项**：15 个脚本中 14 个 SAME（含 `run.py`、`judge_io.py`、`tier.py`、
`rank.py`、`dedup.py`、`conflict.py`、`stability.py`、`recheck.py`、`match.py`、
`contrast.py`、`finalize.py`、`criteria.py`、`profile.py`、`normalize.py`、
`parse_input.py` 中的 14 个，仅 `selftest.py` 按 §4 改动）；`schema/`（2/2 SAME）、
`templates/`（3/3 SAME）、`examples/minimal/`（4/4 SAME）、
`examples/traps/fixtures.json`（SAME）、`docs/{METHOD,CODEBOOK,BOUNDARY}.md`（3/3 SAME）。
**判读协议、引文闸门（fail-closed）、五层分层、打分、去重、冲突裁定、稳定性、
复核、recheck、回退路径全部未动。**

## 5. 夹具与自检（§6）

- `python3 -B scripts/selftest.py` → **PASS 10/10，退出 0**（跑完不留 `.pyc` / `.selftest`）。
- 逐夹具退出码（F1–F8 走回退路径，F9/F10 走判读路径）：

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

- 每个夹具另断言：两跑字节一致、`recheck.py` PASS、counts 恒等式、引文闸门计数正确。
- **全量回退等价**：无判读目录跑无参 `run.py`，与 v1.1.0 在 9 个夹具（F1–F8 + minimal）
  上逐字段一致（剥离新增字段/回退条目/`codebook_version` 后）：

```
OK   F1-标题陷阱      OK   F6-空候选集
OK   F2-预印本正式版   OK   F7-切分同分
OK   F3-同一研究多篇报道 OK F8-损坏记录
OK   F4-缺摘要        OK   minimal
OK   F5-冲突意见
RESULT: EQUIVALENT (9/9)
```

## 6. 提交身份核对

本构建会话**真实**身份（来自 DSH 原生会话文件
`session-bcfe8c3a-.../session.v4.jsonl.zstd` 的 `model/selection` 事件；
本会话中途发生一次模型切换，末条为本次提交所用）：

```json
{"type": "model/selection", "data": {"provider": "bohrium", "model": "deepseek-v4.1-flash-1017"}}
```

| 项 | 值 |
| --- | --- |
| 提交命令声明 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| harness | `dsh`（与 145751 / 148316 / 149112 相同） |
| model 与内容父版本差异 | 149112 为 `deepseek-v4-pro`（provider deepseek-account）；本次 `deepseek-v4.1-flash-1017`（provider bohrium），为本次构建会话真实值，不伪造 |
| 轨迹 | 本构建会话真实 conversation-record JSONL（从 DSH 原生会话文件导出：system/user/assistant/tool 逐条），`playground trace validate` 返回 `valid=true` |
| 轨迹脱敏 | GitHub PAT 与 Playground token 已替换为 `[REDACTED_*]`；正则兜底 `ghp_*` / `asp_*` 全量替换，`grep` 命中 0 |
| 提交命令 | `playground submit --challenge-id challenge-2dd1f64c --outputs 文献检索/文献筛选与智能排序/v1.3.1-形态锁定 --trace <trace.jsonl> --model deepseek-v4.1-flash-1017 --harness dsh` |
| 首次推送 commit | `6419536`（v1.3.1 全量入仓，35 文件） |

## 7. 提交后核对（§3.1 纪律：只查一次）

| 项 | 值 |
| --- | --- |
| 提交响应 | `status=submitted`、`attempt_id=150282`、`bundle_sha256=d3e3fb7f02535de12a9a10b6c0bc5b6534919982eb734f147b53fb034cda2178`、`bundle_bytes=3590628`、`entries=83`、`native_trace_sha256=63cf5d2e0fdcc1a065edead4d6a5150ac9244d77c6d309ec70e89209ef2674d3`、`job_id=120558`、`worker_tenant=primary`；attempt_snapshot：`model_tag=deepseek-v4.1-flash-1017`、`harness=dsh`、`created_at=2026-12-08T01:33:14` |
| bundle 形态核对（dry-run 与提交一致） | `expected_outputs=35`（unique 35），全部在 `outputs/` 下，扩展名仅 `csv/json/md/py`，无任何 `.jsonl`；`declared_model=deepseek-v4.1-flash-1017`、`declared_harness=dsh`、`model_source=declared`、`harness_source=declared` |
| 单次 status 分类（§3.1） | **待出分（evaluating）**。`status=submitted`、`execStatus=None`、`execLog=None`、`changelog=None`、`scoringState={"state":"evaluating","workerStatus":"evaluating","scoreIsFinal":false,"scoreMax":100}`、`score=0`（provisional，非终分） |
| 终态核对（150282，2026-12-08 14:57 北京时间） | **已出分**。`status=scored`、`harbor_status=scored`、`scoringState.state=final`、`scoreIsFinal=true`、`score=62.3333`、`countsTowardQuota=false`；`scorecard`：`harbor_replay_executed=1`、`harbor_reward=0.62333333`、`harbor_score=62.333333`、`trace_score=null`；`execLog=null`、`github_reason=null`。提交时读到 evaluating 属于评测进行中的中间态 |
| execLog 原文 | null（截至本次单查无内容；149112 的教训是预检失败可能晚到数小时，故本文不宣称"预检通过"，只宣称"提交响应与单查均无预检报错"） |
| contest_upload_quota 原文 | `{"policy":"contest-rounds-v5-20261203-bohr-dec-5","rule_id":"bohr-product-2026-12","account_id":"a0516","limit":5,"used":3,"refused":false,"window_start":"2026-12-02T13:00:00Z","window_end":"2026-12-31T16:00:00Z","admitted_at":"2026-12-08T01:33:16.408383Z","timezone":"Asia/Shanghai"}` |

## 8. 已知限制与未完成项

- 预检形态（S1–S8）可机器保证，本版已锁定；**评测端能否抬档取决于评测 Agent 是否
  执行判读三步**——SKILL.md 三步指令、`prepare` 的 NEXT-ACTION 输出、`finalize`
  覆盖播报与无参警告三处加固原样保留，这是可加固的极限。
- 若评测 Agent 跳过判读，产物即 v1.1.0 等价物（地板 64.67），`judgment_source`
  全为 `script_fallback`，不冒充模型判读。
- 本机无法拿到官方案例材料，全部验证用自建夹具；真实模型判读只会在评测端发生。
- 不联网、不引入第三方依赖、脚本零模型调用。
- 版本级结论：attempt 150282 终分 **62.3333**（已出分），低于分数地板 64.6667。形态锁定目标达成（预检首次通过、包首次进入沙箱并完成 3 案例评测），但判读入环未带来质量增益：62.3333 落在 v1.1.0 的 64.6667 以下，说明本版相对 v1.1.0 至少丢了一个小格，或判读路径在评测端未被完整执行（`judgment_source` 覆盖情况需看平台产物）。attempt id 已写回本节、题目级 SUBMISSION.md 与根 README.md。

<!-- platform-verbatim attempt=150282 -->
评语（原文）：null（平台未附文字评语）
execLog（原文）：null（无预检失败、无报错）
scorecard（原文）：{"harbor_replay_executed": 1, "harbor_reward": 0.62333333, "harbor_score": 62.333333, "trace_score": null}
status / 终态字段：status=scored；resultsJson.harbor_status=scored；scoringState.state=final；scoringState.scoreIsFinal=true；score=62.3333；countsTowardQuota=false；github_reason=null
<!-- /platform-verbatim attempt=150282 -->
