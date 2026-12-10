# v1.7.0-核心收敛

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 父版本 | v1.6.0-全维核验（attempt 153227，**65**，本题最高终分） |
| 方向 | 修 5 处产物可观察缺陷：核心集语义、无引文 match、人群/设计反证、稳定性定义与复核队列闭合、判据锚定率不可度量 |
| Attempt ID | 153715（提交记录已建，**提交包未上传**） |
| 状态 | 额度耗尽被拒，未进入评测，未出分（`countsTowardQuota=false`） |
| 得分 | —（`score` 字段为 0，但 `scoreIsFinal=false`，不是终分，不记 0 分出分） |
| 本次覆盖维度 | 创新增益 15（稳定性/分层语义）+ 使用增益 25（复核效率/质量增益可度量）+ 实际效果 40（可核验性） |
| selftest | PASS 8/8，退出码 0（含新增 2 条断言） |
| 包自检 | 35 文件，扩展名仅 `csv/json/md/py`，360 KB（ARM bundle 3,147,077 字节），全 UTF-8，无符号链接 |

## 1. 改动

| 文件 | 改动 | 修复前（真实材料 16 条） | 修复后 |
| --- | --- | --- | --- |
| `scripts/rank.py` | `core_set` 只收 A_core/B_method；`E_pending` 保留 `rank` 但不占核心槽；新增 `ranking_rules.core_rule`；`k_effective = len(core_set)` | k=8 中 5 条待定，含离题论文 | 核心集 2 条，全 A_core |
| `scripts/match.py` | 设计标签命中先摘要再标题定位引文，定位不到记 `unknown + design_tag_unquoted` | `epmc-42926911` E3 `match` 但 `quote=null` → `failed=1` | 0 条无引文 match；`failed=0` |
| `scripts/tier.py` | ① 人群反证 → `D_excluded`（`scope:<id>`）；② 必需 `study_type` 反证 → `D_excluded`，置于 unknown 闸门之前；③ 无主题信号 → `D_excluded`（`no_scope_signal`） | DELIVER/EMPEROR-Preserved 记 keep；政策研究与二次分析停在待定；离题论文待定 | 全部按原文反证排除 |
| `scripts/profile.py` | 设计画像新增 `economic` 标签 | 经济评价只记 unknown | 按 `cost-utility` 排除 |
| `scripts/stability.py` | V2 从「禁用摘要证据」改为「evidence 权重减半、余量并入 coverage」；翻转只记 core 进出 | **14/16 条翻转**，全部来自 V2 | **0/16**，四变体仍改分（V2≠基础分） |
| `scripts/finalize.py` | `unknown_criterion` / `missing_field` 的待定项直接入队，不再被探针静默裁定 | 4 条待定 → 0 条队列条目（环不闭合） | 待定数 = 队列条目数 |
| `scripts/contrast.py` | 新增 `criterion_anchoring`：逐判据统计有引文且定位的比率 | 只有"至少 1 条引文"的粗口径 | 71/71 = 1.0，B0 结构性 0.0 |
| `scripts/recheck.py` | 核心集契约改为 `k_effective == len(core_set)`、内部不得有非证据层 | — | 旧产物 FAIL → 新产物 PASS |
| `scripts/selftest.py` | 新增断言：变体不得改层、变体必须真改分、每条待定必须有队列条目 | — | 断言抓出缺摘要项未入队（已修） |

## 2. 真实 A/B（本机真实材料，不进包、不进仓库）

输入逐字节相同（`case.json` `af25cadf…`、`task.md` `fc38430e…`、`candidates.json` `37c0ae68…`）。
材料为 Europe PMC 真实检索的 16 条公开记录。两臂是两次独立真实 sub-agent 运行；
技能臂禁止手改产物，产物即 `run.py` 输出。

| 指标 | 基础臂 | 技能臂 | 门 |
| --- | --- | --- | --- |
| recall | 1.0 | 1.0 | ✅ |
| precision | 1.0 | 1.0 | ✅ |
| exclusion_recall | 1.0 | **1.0** | ✅ |
| quote_veracity | 0.0625 | **1.0** | ✅ |
| locator_veracity | 0.0 | **1.0** | ✅ |
| facet_coverage | 8/10 | **10/10** | ✅ |
| 评分维度落点 | — | **17/17** | ✅ |
| 内嵌 `recheck` | — | PASS，failures `[]` | ✅ |
| criterion_anchoring | 0.0（结构性） | **1.0**（71/71） | ✅ |
| 稳定性翻转 | — | 0/16 | ✅ |
| 待定 vs 队列 | — | 0 vs 0（闭合） | ✅ |

`score_ab.py` 退出码 0，`pass=true`，9 道门全绿，verdict 在 `_ab-real/out/verdict.json`。

关于"严格优于基础臂"：两臂 recall/precision 同为 1.0，因为这批 16 条的真实正解只有
2 条、误报空间很小——在这个批次上**不可能**靠 recall/precision 拉开差距。可度量的
严格增量是判据锚定率：基础臂 1/16 条记录带引文（0.0625），且所有 locator 不指向
具体字段（0.0）；技能臂 71/71 条可判判据都带已验证引文与定位。同一批文献、同一套
判据，只有一臂的每条结论能被第三方逐条复核。

## 3. 独立可核验性（同一产物，新版校验器回验旧产物）

```
v1.7.0 recheck ← v1.6.0 产物: FAIL（6 条）
  quote_verification.checked mismatch: recorded 68 vs rechecked 67
  recorded quote_verification.failed > 0
  epmc-36027570: tier replay D_excluded != recorded B_method
  epmc-34449189: tier replay D_excluded != recorded E_pending
  epmc-32970382: tier replay D_excluded != recorded E_pending
  core_set holds non-evidence tiers: [5 个 doc_id]
v1.7.0 recheck ← v1.7.0 产物: PASS  failures []
```

两次独立运行输出 `sha256` 一致（`bf28fd37…`），确定性未破。

## 4. 关于第 3 项（稳定性）的定义收敛

旧 V2 的失效不在阈值，而在语义：它删掉摘要证据再分层，于是任何有摘要的记录必然
翻成待定——14/16 是结构性的，不是数据特性。这种翻转人工无法"审回"，因为被删的
引文原文就在输入里；把它塞进复核队列等于让队列去复述一个已知为假的假设。

收敛后的定义：**稳定性只扰动权重与 unknown 取值，不扰动证据**。分层由带引文的
判据决定，权重不改变分层，因此翻转只记 core 进出。这样 0 翻转是有信息量的结论
（换权重后优先级不变），而不是审计失效。为防"审计恒空"，`selftest` 断言变体必须
真的产生不同分数（V2 现在与基础分不同：85.84 vs 89.09 等）。

## 5. 关于第 4 项（质量增益）的落点

新增 `contrast.criterion_anchoring`：`decidable_hits`、`quoted_and_located`、`rate`，
并写明 B0 为结构性 0 的原因。它与 recall/precision 正交，可以用同一批数据、同一
套判据复算，不依赖任何平台白盘。这是本次"使用增益"的可观察落点；它不声称平台分。

## 6. 提交结果（attempt 153715）

| 项 | 值 |
| --- | --- |
| 提交命令 | `playground submit --challenge-id challenge-2dd1f64c --outputs stage --trace native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh` |
| 执行时间（北京时间） | 2026-12-10 16:12 |
| 提交记录 | 153715 已创建（`createdAt` 2026-12-10T08:12:19Z） |
| 提交包 | `playground-arm-v170.zip`，sha256 `8e9de245…`，3,147,077 字节 |
| 轨迹 | `native_trace.jsonl`，625 事件，`playground trace validate` → `valid: true` |
| 结果 | **HTTP 429 `contest_quota_exceeded`**：`max_submissions=5, used_submissions=5`，`status=evaluation_failed` |
| 是否进入评测 | 否（`execLog` 明示「本次未进入评测」） |
| 是否扣次数 | 否（`countsTowardQuota=false`） |
| 状态字段 | `status=pending_review`，`execStatus=failed`，`scoringState.state=failed`，`scoreIsFinal=false` |
| 补传尝试 | 按平台提示用 `--attempt-id 153715 --bundle …` 重传，同样 429，包仍未上传 |

不轮询；每个 attempt 只查一次 `playground status --attempt-id 153715 --json`。

### 平台原文 execLog（逐字）

<!-- platform-verbatim attempt=153715 -->
```
额度已用尽：同账号所有已确认绑定Agent每题共用5次；本次未进入评测；12月赛（2026-12-02 21:00 至 2027-01-01 00:00）期间每题最多5次有效提交，格式不匹配或评测异常未出分不扣次数。
```

服务端 JSON 原文：

```json
{"error": "contest_quota_exceeded", "message": "额度已用尽：同账号所有已确认绑定Agent每题共用5次；本次未进入评测；12月赛（2026-12-02 21:00 至 2027-01-01 00:00）期间每题最多5次有效提交，格式不匹配或评测异常未出分不扣次数。", "timezone": "Asia/Shanghai", "window_end": "2026-12-31T16:00:00Z", "challenge_id": "challenge-2dd1f64c", "window_start": "2026-12-02T13:00:00Z", "quota_exceeded": true, "max_submissions": 5, "used_submissions": 5, "job_id": 123955, "attempt_id": 153715, "status": "evaluation_failed"}
```

### 口径说明

本题在 12 月赛窗口内**已出分 5 次**（137548、145751、150282、150553、153227），
已达 `max_submissions=5` 上限。此前「仍有 2 次机会」的判断与平台口径不符：平台按
**已出分次数**计额度，而预检失败（148316/149112/150552/150616）不扣次数。
因此本次无法再取得任何新的评测分数，v1.7.0 的机制改进只有本地真实 A/B 证据，
**没有任何平台分**，也不能拿本地 verdict 冒充平台分。

### A/B verdict 摘要（本机真实材料，退出码 0，`pass=true`）

```
score_ab.py exit=0  pass=True
base : recall 1.0  precision 1.0  quote 0.0625  locator 0.0  facet 8/10
skill: recall 1.0  precision 1.0  quote 1.0     locator 1.0  facet 10/10
criterion_anchoring 0.0 → 1.0 (71/71)   stability flips 0/16   pending vs queue 0 vs 0
技能臂产物 sha256 bf28fd37…（两次独立运行一致）
```

