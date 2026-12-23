# SUBMISSION — 有限参数域原文溯源审查

## 好任务

实验方案中的温度、浓度、时间、批次等参数是否满足组织方给定的有限域，不能仅凭审查者转述的数值或一句 `pass` 判断。父版已核验证据引文、资源状态和算术，但参数范围仍由审查者手工判断，无法识别方案值或上下限被误抄、越界值被标为通过的情况。本版将参数值和有限域分别绑定到原始 `case.json` 的 JSON Pointer，由脚本独立复算。

## 好作品

Agent 沿用父版的 `prepare → 实际材料审查 → finalize` 流程，保留原始 `output_contract`、七类审查、资源五态、Decimal 算术和相邻版本记录。新增 `parameter_checks`：

- `value_pointer` 指向对应版本的实际提议值，`domain_pointer` 指向原始有限域；二者均为 `/input/case.json` 内的绝对 RFC 6901 JSON Pointer。
- 数值域支持 `min`/`max` 及 `minimum`/`maximum` 别名、端点包含关系、有限数值集合和枚举域；布尔值与非有限数不作为数值通过。
- 引擎用 `Decimal` 计算 `pass/issue/unknown`，与 `reported_status` 对比；错误定位、缺失版本覆盖、声明有限域却没有检查、单位冲突均保留为 `partial` 并返回非零退出码。
- `parameter_ledger.json` 保存解析后的值、域、两个指针、计算状态和解释，供独立复跑。

本版不包含上一版“无条件 `go` 一致性”守卫，也不自动修改科学判断或扩展组织方参数域。

## 好效果

父版 `v1.0.0-资源证据核验` 的 attempt 168661 终分为 85.6667。上一版 `v1.1.0-结论一致性` 的 attempt 174158 终分为 78.3333，未并入本版。

失败夹具将合成 v2 的 30°C（原始有限域 20–28°C）错误标为 `reported_status=pass`：父版忽略该字段并返回 `complete`、退出 0；新版返回 `partial`、退出 1，报告 `reported pass != computed issue (30 above/excluded from maximum 28)`。守成夹具的三个版本均使用正确指针和状态，新版退出 0，原始 `result.json` 与 `resource_ledger.json` 均和父版逐字节一致。另有 9 个边界测试覆盖排除端点、包含端点、数值集合、枚举、布尔值及颠倒上下限，全部通过。

这些为明确标注的合成机制测试，不是正式案例成绩或相对基础 Agent 的定量增益。

## 单点归因表

| 评分点 | 分值 | 判断（推断） |
|---|---:|---|
| 任务完成度 | 15 | 还没碰过：无合格单点终分对照 |
| 结果正确性 | 15 | 碰过但没涨：v1.1.0 仅增加结论一致性守卫，85.6667→78.3333 |
| 结果完整性 | 5 | 还没碰过：无合格单点终分对照 |
| 结果可核验性 | 5 | 本版目标；此前无合格单点终分对照 |
| 质量增益 | 15 | 还没碰过：由平台同输入对照评价 |
| 效率增益 | 5 | 还没碰过：由平台同输入对照评价 |
| 增益可验证性 | 5 | 还没碰过：由平台同输入对照评价 |
| 新增能力 | 5 | 还没碰过：无合格单点终分对照 |
| 方法改进 | 5 | 还没碰过：无合格单点终分对照 |
| 创新证据 | 5 | 还没碰过：无合格单点终分对照 |
| 调用与易用性 | 3 | 还没碰过：无合格单点终分对照 |
| 运行稳定性 | 4 | 还没碰过：无合格单点终分对照 |
| 异常处理 | 3 | 还没碰过：无合格单点终分对照 |
| 文档完整性 | 3 | 还没碰过：无合格单点终分对照 |
| 资源可复用性 | 4 | 还没碰过：无合格单点终分对照 |
| 分享推广价值 | 3 | 还没碰过：无合格单点终分对照 |

## 出分卡

- 评分点：实际效果／结果可核验性，5 分；每条参数判断可由第三方从原始值和有限域独立复算。
- 输入槽：`/input/case.json`、`/input/task.md` 与全部案例材料；失败和守成夹具沿用同构 JSON/Markdown，并使用原始 JSON Pointer。
- 输出槽：`/app/output/result.json` 的原始 `output_contract`、`parameter_ranges` 判断、运行状态与不确定性；失败时由父版的 `complete` 变为新版的 `partial` 并给出具体错误。`parameter_ledger.json` 提供对应复核台账。
- 失败夹具：父版退出 0，新版退出 1；正确守成夹具父版与新版均退出 0，主 JSON 与资源台账逐字节不变。
- 真实轨迹：`bohrium/2e2c5820-v1.2.0/trace.jsonl`，记录本次实际分析、修改和测试。
- 本次模型与 Harness：SciMaster / SciMaster；认证邮箱：austin0710@163.com。
- 包自检：dry-run 后删除重复 `results/`、`logs/`，替换占位 reproduce 与待独立表征项；21 个包文件均为 UTF-8 文本，主 Skill 资源 9 个、61,470 字节；JSON、Python 编译、无符号链接、native/raw 轨迹逐字节一致均通过。`src/reproduce.py` 实际回归退出 0（守成 0、错误参数通过 1）。
- 清洗 bundle：33,273 字节，SHA-256 `12d156f93a67be6a691f9564aad32408b4bb77208d7132d75454d4e649b190a8`。
- 已推送版本内容 commit：`6fe1b7d3f2f7036c9e87c238075dc4546a78ccf3`（变基后）；本登记行随后单独提交。
- Playground attempt：175635；首次提交返回 `submitted/queued`，本题额度 4/5；未重复提交、未轮询成绩。
- 本地合成测试不代表隐藏案例表现；正式结果由平台三案例、三次重复运行产生。

## 平台终分

- Attempt：175635
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：75.6667
- 查询命令：`playground status --attempt-id 175635 --json`

<!-- platform-verbatim attempt=175635 -->
> Received and graded in full. Solid — refine for a more complete and rigorous solution.
<!-- /platform-verbatim -->
