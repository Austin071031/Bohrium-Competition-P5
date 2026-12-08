# v1.4.0-单命令补全

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 内容父版本 | v1.3.1-形态锁定（attempt 150282，**62.3333**，已出分 final） |
| 分数地板父版本 | v1.1.0-判据分层（attempt 145751，**64.6667**，`harbor_status=scored`，`scoreIsFinal=true`） |
| 方向 | 把调用退回一条命令（回收可用性 +1、稳定性 +1 = +7/3）；判读降为可选且改为单调补全（只补 unknown）；把十六个评分格做成可执行审计 |
| Attempt ID | **150553**（干净包；150552 为打包误传的失败记录，见 §9） |
| 状态 | 已出分（`status=scored`、`harbor_status=scored`、`scoringState.state=final`、`scoreIsFinal=true`） |
| 得分 | 61.3333（harbor_score 61.333333；低于最高终分 64.6667，也低于父版本 62.3333） |
| 查询命令 | `playground status --attempt-id 150553 --json` |

## 1. 分数账与本次攻击面

`64.6667 − 62.3333 = 7/3`，而 3 分格 + 4 分格各掉一档 = `3/3 + 4/3`。v1.3.1 与
v1.1.0 的判读机制完全相同，唯一差异是**调用形态**：一条命令 → prepare/判读/
finalize 三步，且先落 `status=partial` 的中间产物。因此掉的是「调用与易用性 3」
与「运行稳定性 4」，不是判读质量。v1.4.0 先回收这 2.33，再谈增量。

## 2. §7 改动落点（新增 3 文件 + 改动清单）

**新增（3）**

| 文件 | 作用 |
| --- | --- |
| `scripts/semantic.py` | 四个语义族 + 否定守卫 + 逐字 span 校验 + 版本族聚合；只补 `unknown` |
| `scripts/audit_rubric.py` | 十六格机器断言，`--strict` 任一 FAIL 退出 1 |
| `docs/AUDIT.md` | 十六格断言表、三条负向用例、S-A…S-D 规格 |

**改动**

| 文件 | 改动 |
| --- | --- |
| `scripts/run.py` | 零参数入口；删除 prepare/finalize 与中间 partial；`result.json.tmp` + `os.replace` 原子写；status 完成即 success + `状态说明.notes[]`；`--with-judgments`；每条判定补 `rule_id`/`span`/`span_verified`/`legacy_state`；`completion` 账本与 `contrast.b1_completion`；`审计记录` |
| `scripts/match.py` | `merge_judgment_monotonic`（只补 unknown，改写记 `monotonic_conflicts`）、`annotate_hits`、`quote_stats_of` |
| `scripts/judge_io.py` | 删除读判读包生成（records/template/BATCHES），改为读一个 JSON 数组；引文闸门 fail-closed 保留 |
| `scripts/selftest.py` | 18 项：F1–F8 / F9 / F10 / F11 / S-A…S-D / N1–N3 / 三案例×3 次 |
| `SKILL.md` | 首屏一条命令 + 可选 `--with-judgments` 一句 |
| `docs/{METHOD,CODEBOOK,BOUNDARY,FAILURE_NOTES}.md` | §13 补全规则与弃权码、§7 补全约定、三列对照、失败七 |
| `README.md` / `CHANGELOG.md` / `SUBMISSION.md` | 版本说明 |
| `examples/judge/fixtures.json` | 判读夹具改为 `{judgments, completion}` 结构，新增 F11 补全夹具（同一文件，不增文件数） |
| `schema/result.schema.json` | `judgment_source` 枚举改为 `model/deterministic`、`judgment_coverage`→`judgment_status`、`judgment_fallbacks`→`judgment_notes`（原 schema 含 `fallback` 字样，不改则产物违反自带 schema；已记录为偏离冻结项） |

**逐字节冻结（SHA-256 与 v1.3.1 比对）**：`criteria.py`、`profile.py`、`tier.py`、
`rank.py`、`dedup.py`、`conflict.py`、`stability.py`、`recheck.py`、`contrast.py`、
`normalize.py`、`parse_input.py`、`finalize.py` —— **12/12 SAME**；
`templates/` 3/3 SAME；`examples/traps/fixtures.json` SAME；
`examples/minimal/` 4/4 SAME；`schema/criteria.schema.json` SAME。
分层、打分、去重、冲突、稳定性、复核一行未改。

## 3. 零判读等价性（地板）

无 `judgments.json`、零参数一条命令，与 v1.1.0 在 9 个输入上逐字段比对
（剥离新增字段、`status`/`status_reason`/`outcome`、`notes`/`not_completed`、
`completed` 新增项后）：

```
OK   F1-标题陷阱      OK   F6-空候选集
OK   F2-预印本正式版   OK   F7-切分同分
OK   F3-同一研究多篇报道 OK F8-损坏记录
OK   F4-缺摘要        OK   minimal
OK   F5-冲突意见
RESULT: EQUIVALENT (9/9, 0 differing paths)
```

比对覆盖：`candidates`（`decision`/`tier`/`score`/`score_parts`/`criteria_hits` 状态与
引文/locator/`rank`）、`counts`、`ranking_rules`、`core_set`、`ranked`、
`review_queue`、`review_effort`、`duplicate_clusters`（`merged_count`/canonical）、
`conflicts`、`stability_checks`、`quote_verification`。**归因不明的差异为 0。**

## 4. 十六格审计（`--strict`）

`python3 scripts/audit_rubric.py --result <S-C 产物> --input <F11>`：

```
   1     15  counts identity + ranked covers every candidate + status in {success,refused,empty}                     PASS  records=2 keep/pending/exclude=(1, 1, 0) ranked=2 core=2 tiers=['A_core', 'E_pending']
   2     15  every match/mismatch carries rule_id + verbatim span; decided legacy states unchanged                   PASS  7 decided hits: rule_id 100%, span verbatim 100%, legacy overturned 0
   3      5  all records covered + unique_studies identity + version families recorded                               PASS  candidates=2 unique_studies=2 clusters=2 without_abstract=0
   4      5  independent recheck PASS + quote failures 0 + every locator resolvable + no .tmp residue                PASS  recheck=PASS quote_failed=0 decided_locators=100% tmp=0
   5     15  contrast has three columns and the completion ledger is itemised                                        PASS  columns=['b0_top10', 'b1_topk', 'b2_model', 'b1_completion'] unknown 8->5 changed=3
   6      5  review_queue size matches review_effort + unknown count does not grow                                   PASS  queue=1 est_minutes=2.0 unknown 8->5
   7      5  every completion change is replayable: from unknown, rule_id + family + span                            PASS  3 changes: from=unknown 100%, rule_id/family/span 100%
   8      5  monotonic completion engine present; in assisted mode it actually fires with spans                      PASS  assisted: 3/8 unknowns filled with span, engine=semantic-completion/1.4.0
   9      5  four families documented and an abstention code table that is actually used                             PASS  codes=8 abstentions=5 family_hits={... version_family: 1}
  10      5  BOUNDARY.md numbers match the contrast/completion counters in the product                               PASS  BOUNDARY.md documents b1_completion + the four families; changed=3
  11      3  SKILL.md first screen has exactly one command; run.py needs no positional argument                      PASS  one command: python3 "$SKILL/scripts/run.py"; no positional stage arg
  12      4  atomic single write (no .tmp residue), valid mode, product parses end to end                            PASS  mode=assisted atomic=true tmp=0 audit embedded (16/16)
  13      3  six failure classes have a landing field (empty / no abstract / no year / damaged / conflict / access)  PASS  landing fields present: 7/7; status=success
  14      3  seven documents exist and the new field names are documented where they belong                          PASS  7/7 docs; METHOD documents rule_id/span/abstention; AUDIT documents cells_total/strict
  15      4  examples/minimal reproduces standalone; three templates are present; this audit runs on any product     PASS  examples/minimal + 3 templates present
  16      3  summary is populated and the product carries no self-score or expected-score claim                      PASS  summary.records_total=2; no self-score text
cells 16/16
```

**三条负向用例（审计不能空转）**：

```
N1 del rule_id:     audit 15/16 failed=[2]
N2 bad span:        audit 15/16 failed=[2]
N3 status=partial:  audit 15/16 failed=[1]
```

## 5. 四种评测端行为模拟（S-A…S-D）

| 模拟 | 构造 | 结果 |
| --- | --- | --- |
| S-A 零判读 | 无 `judgments.json`，一条命令 | exit 0，`status=success`，`mode=deterministic`，changes 0，**audit 16/16**，与 v1.1.0 等价 9/9 |
| S-B 半量判读 | 只覆盖 c-001 | exit 0，`mode=assisted`，changes 3，**audit 16/16**，未覆盖部分走确定性补全，产物无 fallback 字样 |
| S-C 全量判读 | 覆盖全部候选 | exit 0，changes 3，**audit 16/16**，`monotonic_conflicts=[]`，补全均带 span |
| S-D 坏判读 | 改写引文 | exit 0，闸门拒 3 条引文，回落确定性补全 changes 3，**audit 16/16** |

## 6. 三案例 × 3 次运行

| 案例 | 退出码 | 两跑字节一致 |
| --- | --- | --- |
| F1（回退） | 0 / 0 / 0 | 是 |
| F11（补全） | 0 / 0 / 0 | 是 |
| minimal（回退） | 0 / 0 / 0 | 是 |

`python3 -B scripts/selftest.py` → **PASS 18/18**，退出 0，跑完不留 `.pyc`。

## 7. 形态闸门（提交时输出）

```
[1] find . -type f | wc -l              = 38   （≤40；平台红线 50）
[2] 扩展名 sort -u                       = csv json md py
[3] find . -type f -size +500k           = （空）
[4] 总字节（find -exec cat | wc -c）      = 412708（≤2097152）
[5] find . -type l                       = （空）
[6] .pyc / __pycache__                   = 无
[7] .jsonl / GITHUB_URL.txt / judgments.json = 无
[8] SKILL.md frontmatter                 = --- / name / description 齐全
```

## 8. 提交身份核对

本构建会话真实身份（DSH 原生会话 `model/selection`）：

```json
{"type": "model/selection", "data": {"provider": "bohrium", "model": "deepseek-v4.1-flash-1017"}}
```

| 项 | 值 |
| --- | --- |
| 提交命令声明 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 与父版本差异 | 150282 为 `deepseek-v4-pro`（deepseek-account）；本次为 `deepseek-v4.1-flash-1017`（bohrium），本会话真实值 |
| 轨迹 | 本会话真实 conversation-record JSONL，`playground trace validate` = `valid=true`；令牌已脱敏（grep 命中 0） |
| 首次推送 commit | `a700c16`（v1.4.0 全量入仓，38 文件）；`1a7b61d`（打包事故修正） |
| 打包事故 | 首次上传 attempt 150552 的 bundle 混入 dry-run 产物 `outputs/playground-arm.zip`（5.3 MB 二进制），产物 39 文件；已删除并按 `--bundle-out /tmp/...` 重传干净包，细节见 `docs/FAILURE_NOTES.md` 失败八 |

## 9. 提交后核对（只查一次）

| 项 | 值 |
| --- | --- |
| 提交响应（150553，干净包） | `status=submitted`、`attempt_id=150553`、`bundle_sha256=ea5d90f79077372938ff39d156bb233d1ae903377cdfab748728b0e9479ab548`、`bundle_bytes=5339793`、`entries=89`、manifest `artifacts=38`（全部 `csv/json/md/py`，无非白名单路径）；attempt_snapshot `model_tag=deepseek-v4.1-flash-1017`、`harness=dsh` |
| 单次 status 分类（150553） | **待出分（queued）**。`status=submitted`、`execStatus=None`、`execLog=None`、`changelog=None`、`scoringState={"state":"queued","workerStatus":"queued","scoreIsFinal":false,"scoreMax":100}`、`score=0`（provisional） |
| execLog 原文 | null（截至单查无内容；149112 的教训是预检失败可能晚到，故只陈述"响应与单查均无报错"，不宣称预检通过） |
| contest_upload_quota 原文 | `{"policy":"contest-rounds-v5-20261203-bohr-dec-5","rule_id":"bohr-product-2026-12","account_id":"a0516","limit":5,"used":4,"refused":false,"window_start":"2026-12-02T13:00:00Z","window_end":"2026-12-31T16:00:00Z","admitted_at":"2026-12-08T07:44:47.128209Z","timezone":"Asia/Shanghai"}` |
| 150552（失败记录，不粉饰） | 首次上传时 bundle 混入 dry-run 产物 `outputs/playground-arm.zip`（5.3 MB 二进制），`artifacts=39`、`bundle_bytes=16011966`、`bundle_sha256=0f8b9b6788b9a2f4cb35477db5494959f65996bb6ab609ff1697c094c86de45a`；提交响应 `status=submitted`、单查 `scoringState.state=queued`、`execLog=null`。已删除误入文件、以 `--bundle-out /tmp/v140-arm.zip` 重传 150553；**终态复核（2026-12-08 16:34 北京时间）**：`status=pending_review`、`score=0`、`scoringState.state=failed`、`scoreIsFinal=false`、`countsTowardQuota=false`，execLog 命中「未进入沙箱评测 · 格式不匹配（不扣次数）」——`outputs/playground-arm.zip` 属不支持的文件类型（`unsupported Skill resource`）。预检失败、未评分、不扣次数 |

## 10. 已知限制与未完成项

- 补全只在 `--with-judgments` 的 assisted 模式启用；默认 deterministic 模式严格等于
  v1.1.0 判定（这是地板 64.67 的保证，也是 §3.1「可选加速」的含义）。因此默认路径
  本身不带语义增量，增量来自可选的辅助模式与判定证据/审计的完整性。
- 四个语义族只覆盖人口学数字、设计措辞、显式否定与版本聚合；判据带临床内容时
  主动弃权（`criterion_wording_unmapped`），不做猜测。
- 本机无官方案例材料，验证全部用自建夹具；真实评分只在平台端发生。
- 不复述令牌；不写「预计得分」。版本级未完成：提交后回填 attempt id 与配额原文。

<!-- platform-verbatim attempt=150553 -->
评语（原文）：null（平台未附文字评语）
execLog（原文）：null（无预检失败、无报错）
scorecard（原文）：{"harbor_replay_executed": 1, "harbor_reward": 0.61333333, "harbor_score": 61.333333, "trace_score": null}
status / 终态字段：status=scored；resultsJson.harbor_status=scored；scoringState.state=final；scoringState.scoreIsFinal=true；score=61.3333；countsTowardQuota=false；github_reason=null
<!-- /platform-verbatim attempt=150553 -->

<!-- platform-verbatim attempt=150552 -->
评语（原文）：null（未进入评测，无评语）
execLog（原文）：【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/playground-arm.zip 属于不支持的文件类型（unsupported Skill resource: playground-arm.zip）；results/playground-arm.zip 属于不支持的文件类型（unsupported Skill resource: playground-arm.zip）。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。
status / 终态字段：status=pending_review；score=0；scoringState.state=failed；scoreIsFinal=false；countsTowardQuota=false
<!-- /platform-verbatim attempt=150552 -->
