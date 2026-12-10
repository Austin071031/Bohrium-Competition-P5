# 论文逻辑与论证审查：v3.0.0-同量核验

- 挑战：`challenge-16d4414d`
- 赛道：学术审查
- 版本目录：`学术审查/论文逻辑与论证审查/v3.0.0-同量核验`
- 父版：`v1.0.0-论证链`（attempt 150538，73.33 / 100）+ 修 `v2.0.0-一致性核验` 的负增益根因
- Attempt ID：153006
- 状态：已出分（scored / final，scoreIsFinal=true）
- 得分：75.00 / 100（harbor_score 75；本题最高终分 75.00）
- 提交时间：2026-12-10 09:31（北京时间）；bundle sha256 `f534ab45…`，635,779 字节；quota limit=5 used=3 refused=false
- 查询命令：`playground status --attempt-id 153006 --json`；查询时间 2026-12-10 11:39（北京时间）

<!-- platform-verbatim attempt=153006 -->
- status：scored；outcome：partial；score：75
- resultsJson.harbor_status：scored；resultsJson.harbor_score：75；harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final
- scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- execLog：无
<!-- platform-verbatim-end -->
- 本文件随仓库提交，**不进运行包**（运行包 21 文件、204,909 字节 = 200.1 KiB；提交用的 bundle 为 635,779 字节，含 trace 与元数据）

## 为什么不是直接改 v2

v2（attempt 151509）从 73.33 掉到 50.33，outcome `partial`。根因是确定性扫描：

1. `number_conflicts()` 只按物理单位分桶。干净 RCT 上「目标 130 mmHg / 基线 148 / 疗效
   4」落进同一桶，「入组 318 / 分析 320」也是，造出 3 条假冲突。
2. 这些假候选被 `build_queue()` 排进 **tier-1**，挤掉真正的六类检查。
3. 本地 A/B 是循环验证：`make_skill_batch.py` 把答案写死，`baseline.json` 是手写稻草人，
   既没跑模型，也没有干净论文的假阳性测试，所以没发现 1。

## 这一版改了什么

| 方向 | 改动 |
| --- | --- |
| 数值冲突按量分组 | 签名改为 `时间点:单位:数量词`；阈值句、`95% CI`、`p<0.001`、审批号、年份显式跳过 |
| 入组 vs 分析 | 说明排除时记 `enrollment_flow`（合法）；全文无排除说明才标 `unexplained` 并进 tier-1 |
| `unsupported_strong` 收紧 | 结论位 + `confirm` + 全文无数字无引用 |
| 扫描降为候选 | 对齐类一律 tier-2 提示，tier-1 留给六类与跨节代表项 |
| 假阳性回归 | `selftest.py` 内嵌干净 RCT，必须 0 条 `number_conflicts`、tier-1 0 条 `alignment` |
| 判定层硬门槛 | `stance_misread`/`non_defect_anchor`/`duplicate_defect` |
| 承诺交付 | 承诺点名的检验缺失时机械标 `not_delivered` 并进 tier-1 |
| 状态诚实 | 未判读的 tier-2/3 不再拉低为 `partial`，只有 tier-1 缺失才算缺口 |

## 非循环对照（`_ab3/`，不随包提交）

同一篇 72 行稿件、同一份任务；两臂都是真实子代理跑出的产物；金标准按稿件行号独立
定义，不引用扫描正则。

| 臂 | findings | 命中 | 假阳性 | 陷阱误报 | 形式完备 | 主张—证据对齐 |
| --- | --- | --- | --- | --- | --- | --- |
| 基础 Agent | 10 | 6/8 | 1 | 0 | 0.82 | 无 |
| v2 技能 | 11 | 6/8 | 4 | 1 | 1.00 | 有 |
| **v3 技能** | **8** | **6/8** | **0** | **0** | **1.00** | **有** |

结论：命中持平，假阳性从 4 降到 0（低于基础臂 1），形式完备 1.00，且多一项基础臂
不具备的主张—证据对齐证据；finding 数从 10 降到 8，人工复核条目更少。

## 本地实测

| 项 | 实测 |
| --- | --- |
| 文件数 | 21 |
| 扩展名 | 仅 `md`、`json`、`py` |
| 合计字节 | 204,909（200.1 KiB，≤200 KiB）；提交 bundle 635,779 字节，含 trace 与元数据 |
| 符号链接 / NUL / 非 UTF-8 | 无 |
| `__pycache__` / `.pyc` | 无 |
| `SKILL.md` | 根目录恰好一份，frontmatter 含 `name`、`description` |
| `py_compile scripts/*.py` | 退出码 0 |
| `selftest.py` | 退出码 0；含干净 RCT 假阳性门槛 |
| 确定性 | 三次 finalize，`result.json` 逐字节相同（md5 一致） |
| 退化输入 | 扫描 PDF `failed`；仅摘要 / 缺讨论节 / 无契约 `partial`；四者均写出 `result.json` |
| 真实跑复放 | 用最终包重放真实子代理工作目录：`gate ok`（40/40）、`status=success`、0 假阳性 |

## 平台评分维度对应

| 维度 | 分 | 本版对应 |
| --- | --- | --- |
| 实际效果 | 40 | 六类 + 四组跨节代表项进 tier-1；逐字定位与原文核对由 gate 强制；主张—证据对齐表可独立复核 |
| 使用增益 | 25 | 同输入下假阳性 0、形式完备 1.00、finding 数更少（人工复核条目减少）；非循环对照可复核 |
| 创新增益 | 15 | 同量数值核验（时间点 + 度量词 + 单位）、承诺交付机械检测、立场重算门槛 |
| 可靠体验 | 10 | 触发与首条命令写在 description；退化输入均出 `result.json`；tier-2 未读不再误判 `partial` |
| 生态贡献 | 10 | 输入/输出/严重度/失败处置/扫描规格齐全；`examples/` 可复跑；对照方案与金标准可复用 |

## 已知边界

- 数量词靠共现词表，未做实体消解；文风差异大的稿件可能落到 `unspecified` 桶而漏报。
- 承诺交付只判「点名的检验在结果节是否出现」，不判该检验做得对不对。
- 不领取 GitHub 公开链接附加分：期次仓库私有。
