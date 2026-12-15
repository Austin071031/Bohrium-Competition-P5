# SUBMISSION — v2.0.0-增益补齐（AI 特征如何改得更好）

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `ai-e194e609` |
| 题目 | AI 特征如何改得更好 |
| 方向 | 增益补齐：AI 特征清单 + 六条保真护栏 + 三段式可核交付 |
| 父版本 | `v1.0.0-探针`（attempt 138073，待出分） |
| 落点 | `outputs/SKILL.md`（Harbor 挂载 `/skills/weekly-skill`，入口 `/app/submission/SKILL.md`） |
| Attempt ID | `162669` |
| 状态 | scored（已出分，`scoreIsFinal: true`，`state: final`，`harbor_status: scored`） |
| 得分 | 56.3333 / 100 |
| 评语 | Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution. |
| 出分时间（北京时间） | 2026-12-15 00:30 |
| 查询时间（北京时间） | 2026-12-15 14:42 |
| 提交时间（北京时间） | 2026-12-14 21:52 |
| 提交命令 | `playground submit --challenge-id ai-e194e609 --bundle work\pkg2\final.zip --raw-messages work\pkg2\x_final\traces\raw_messages.jsonl --model deepseek-v4.1-flash-1017 --harness playground-cli` |
| 提交标识 | `harness: playground-cli`，`modelTag: deepseek-v4.1-flash-1017`，`detail: Submitted by @paper2arm/playground-cli 0.1.61.` |
| 包 | `bundle_sha256: d88f5a837c41440a94fa90f84e494d1cf5c2a227e5cc4cba48a5b052bc02d917`，25 文件，37252 字节 |
| 查询命令 | `playground status --attempt-id 162669 --json` |

## 好任务

题面要求把科研 Word 稿里圈定的编号段落（E01..E0n，黄色高亮）改得去掉 AI 味，
同时一字不丢事实、条件、引文落点、证据关系与论断力度，交付每段可直接粘贴的替换稿
加一段保真核对表。评分细则 `T = 0.4·R + 0.2·V + 0.4·S` 里，R1（事实与技术含义）、
R2（证据与论断）、R4（交付与可核对）合计 65 分全部押在「保真」上；R3 的 35 分押在
「去 AI 味儿」上。父版本只做空白压缩与连续完全重复句删除，没有方向检查，这 65 分
的保真维度几乎裸奔。

## 好作品

本版把「保真改写」拆成可机器判定的三段式，一次补齐细则点名的全部主产物行为：

| 改动 | 对应评分点 |
| --- | --- |
| `references/ai-tells.md`：七类 AI 特征的定义、判定与安全改写动作，含 5 个改写范例 | R3 去 AI 味儿 / S1 诊断与保真改写 |
| `references/fidelity-guards.md`：六条保真闸 G1–G6，逐条可核 | R2 证据与边界保护 |
| `run.py` 护栏核验器：G1 数字、G2 引文、G3 否定范围、G4 研究状态、G5 论断力度、G6 外推边界 | R1 事实与技术含义、R2 证据与论断 |
| 区分「带高亮的编号目标」与「只提到 E0x 的上下文段」，锁定范围逐段留痕 | R3 场景适配·锁定范围 5 分 |
| `extract / verify / emit` 三段式；`verify` 退出码 0 通过 / 1 列出破损护栏 / 2 缺输入 | S4 复现与记录 |
| 每目标核对表带 `guards` 逐条布尔与 `diff_note` | R4 交付与可核对 |
| 双语目标识别、`expected_target_count` 契约、异常路径仍落 `result.json` | S3 输入与复用 |
| `scripts/selfcheck.py` 现场生成迷你案例并断言护栏可拒错误 | S4 复现与记录 |

单一落点 `outputs/SKILL.md`，包内 ≤ 30 个文本文件、合计 < 200 KB，无 `results/`、无占位脚本。

## 好效果

两个 sub-agent 在三个真实夹具上做对照（Base Agent vs 加载 Skill 的 Agent），
用独立评分器（重算 R1–R4，不 import 本 skill，避免自评）打分：

| 夹具 | 陷阱 | Base 最好 | Skill 最好 |
| --- | --- | --- | --- |
| c01-wind-blade | 计划段被写成已完成对比结论 | 100.0 / 94.7 / 88.7 | 100.0 |
| c02-ecology | 否定范围 + 引文落点 | 100.0 / 100.0 / 94.0 | 100.0 |
| c03-code-switching | 研究状态 + 机械枚举 | 100.0 / 100.0 / 94.0 | 100.0 |

- Base 臂均值 **96.82**（a=100.0 / b=98.23 / c=92.23），Skill 臂均值 **100.00**，增益 **+3.18**。
- Base 的失分点全部落在细则点名的重大错误上：`base_b`(c01) 把未验证的对比写成
  「优于」，`base_c` 三例都漏了 `result.passages[].replacement` 契约形状（R4 −6）。
- Skill 臂三例六跑全部六条护栏通过、契约形状正确、无状态泄漏。
- `selfcheck.py` 13 项断言全 PASS，锁住「核验器能拒绝被植入的错误且点名」。

详细对照见 `examples/ab-report.md`。

<!-- platform-verbatim attempt=162669
status: scored
execStatus: completed
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.56333333
scoringState.state: final
scoringState.scoreIsFinal: true
score: 56.3333
outcome: partial
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
execLog: null
createdAt: 2026-12-14T13:52:09+00:00
updatedAt: 2026-12-14T16:30:02+00:00
-->
