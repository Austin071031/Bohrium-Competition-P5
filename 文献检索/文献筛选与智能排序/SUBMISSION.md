# 文献筛选与智能排序

- 赛道：文献检索
- 挑战 ID：`challenge-2dd1f64c`
- 题目链接：https://play.bohrium.com/challenge/challenge-2dd1f64c

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | v1.0.0-探针/ | 137548 | 已出分 | 60 | 最小全记录筛选与排序骨架，不加方向检查 |
| v1.1.0-判据分层 | v1.1.0-判据分层/ | 145751 | 已出分 | 64.6667 | 三值判据网格+画像+硬闸门分层+稳定性审计，判据/引文/分层/排序全部可复算 |
| v1.2.0-判读入环 | v1.2.0-判读入环/ | 148316 | 预检失败 | —（未评测） | 判读入环：读和引交给评测 Agent（三值状态+六槽画像+逐字引文），脚本做引文闸门与确定性组装；缺判读逐条回退，9 夹具与 v1.1.0 逐字段等价，selftest PASS 10/10；包内 54 文件超过 50 上限被预检拒绝 |
| v1.3.0-判读合规 | v1.3.0-判读合规/ | 149112 | 预检失败 | —（未评测） | 包体合规 54→35 过 50 文件上限 + 判读执行率加固；14 内核脚本 SHA-256 冻结，selftest PASS 10/10、回退等价 9/9；随包 `examples/judge/fixtures.jsonl` 属不支持文件类型，被预检拒绝（未进入沙箱评测、不扣次数） |
| v1.3.1-形态锁定 | v1.3.1-形态锁定/ | 150282 | 已出分 | 62.3333 | 唯一功能改动：`examples/judge/fixtures.jsonl` → `fixtures.json`（顶层数组，判读内容逐字搬移，selftest 只换装载函数）；提交形态固化 S1–S8（35 文件、仅 csv/json/md/py、330 KB、无符号链接、全 UTF-8、无禁带内容）；14 个内核脚本 + schema/templates/minimal/traps 与 v1.3.0 逐字节一致，selftest PASS 10/10、回退等价 9/9 |

| v1.4.0-单命令补全 | v1.4.0-单命令补全/ | 150553 | 已出分 | 61.3333 | 一条命令零参数出完整产物（删除 prepare/finalize 与中间 partial，`result.json.tmp`+`os.replace` 原子写，完成即 success + notes）；判读降为可选 `--with-judgments` 且改为**单调补全**（只把 unknown 补成有证据判定，已定判定不得改写）；新增 `scripts/semantic.py`（四语义族+否定守卫+span 校验）与 `scripts/audit_rubric.py`（16 格机器审计）；零判读与 v1.1.0 逐字段等价 9/9，selftest PASS 18/18，审计 16/16，38 文件 |

| v1.5.0-复核收敛 | v1.5.0-复核收敛/ | 150616 | 预检失败 | —（未评测） | 回到 v1.1.0 基线，只改复核队列一处：候选按五个信号收集后做敏感性试算（纳入型 unknown 逐条改 match/mismatch，用 tier/rank 纯函数在副本重算），只留会改变 core 归属/层/排除状态的条目，其余就地裁定并写 resolved_by_rule；队列带 impact/impact_detail 并按后果排序；9 夹具 decision/tier/score/rank/criteria_hits 与 v1.1.0 逐字段相同，flips_queued==flips_total 9/9，队列与工时 7/9 严格下降，minimal under_limit false→true；包内 51 文件超过 50 上限被预检拒绝 |
| v1.6.0-全维核验 | v1.6.0-全维核验/ | 153227 | 已出分 | 65 | 全维度补齐：在父版 v1.1.0 一条命令出产物的骨架上，修父版判据内核六处语义错误（短词词边界、否定窗口、标题 design 优先、判据只来自入选标准、数值阈值互斥、试验级 linked_report 去重），让 40/25/15/10/10 五段考察内容都落到可复算字段；真实材料 A/B 七门全过（recall/precision/quote/locator/facet/研究单元数），35 文件、仅 csv/json/md/py、808 KB |
| v1.7.0-核心收敛 | v1.7.0-核心收敛/ | 153715 | 额度耗尽被拒（未评测、未出分） | — | 修 5 处产物可观察缺陷：核心集只收证据层（E_pending 不占槽）、无引文 match 归 unknown、人群/设计反证判排除、稳定性只扰动权重不删证据（翻转 14/16→0/16）、待定项全部入复核队列、新增 criterion_anchoring（1.0 vs B0 0.0）；selftest PASS 8/8、A/B `pass=true`、35 文件 360 KB。平台 `HTTP 429 contest_quota_exceeded`（5/5），包未上传 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 5 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 4（attempt 148316 outputs 54 文件 > 50；149112 随包 `fixtures.jsonl` 不支持类型；150552 随包 `outputs/playground-arm.zip` 不支持类型；150616 outputs/results 51 文件 > 50。均未进入沙箱评测、不扣次数） |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 65（attempt 153227；harbor_score 65.0） |
| 榜单分 | 65.0（与仓库最高终分一致） |
| rank | 25 |
| 上一名差距 | 0.33（rank 24，bohrbc7e92，65.33，1 次提交） |
| 下一名差距 | 0（rank 26，Mingjun Xu，65.0，2 次提交） |
| 查询时间（北京时间） | 2026-12-10 16:14 |

<!-- 说明：已出分记录 137548=60、145751=64.6667、150282=62.3333、150553=61.3333、153227=65；本题最高终分取最大值 65（attempt 153227）。预检失败 148316、149112、150552、150616；待出分 0。榜单接口为 GET /api/leaderboard?challenge_id=challenge-2dd1f64c，共 38 行；本账号 rank 25、score 65.0、attempts 5。github_reason 为空，未出现 not_found。 -->

### attempt 153715（v1.7.0-核心收敛）

| 项 | 值 |
| --- | --- |
| 版本 | v1.7.0-核心收敛 |
| 状态 | 未出分：提交记录已建，提交包上传被额度拒绝 |
| 平台响应 | `HTTP 429 contest_quota_exceeded`，`max_submissions=5`、`used_submissions=5`、`status=evaluation_failed` |
| 是否进入评测 | 否（execLog：「本次未进入评测」） |
| 是否扣次数 | 否（`countsTowardQuota=false`） |
| 得分 | 不记（`score=0` 但 `scoreIsFinal=false`，非终分） |
| 补传 | `--attempt-id 153715 --bundle …` 重试同样 429，包仍未上传 |

<!-- 说明：12 月赛额度按「已出分次数」计，本题已用满 5 次（137548/145751/150282/150553/153227），因此 153715 无法取得平台分。此前「还剩 2 次机会」的估计与平台口径不符。v1.7.0 仅有本地真实 A/B 证据（`pass=true`，quote/locator 1.0，anchoring 1.0 vs 0.0，稳定性翻转 0/16），没有任何平台分，不得以本地 verdict 充当平台分。 -->
