# SUBMISSION — 版本化资源证据与结论一致性审查

## 好任务

实验方案的可行性结论必须与其逐项检查发现一致。父版能够核验来源、资源状态和算术，但允许同一版本在设备维度仍为 `issue`、关键资源已为 `unavailable` 时输出无条件 `go`，也允许原始契约中的决定与内部审查决定不一致。这会使可执行结论覆盖尚未解除的阻塞项。本版只增加结论一致性守卫，不扩展实验执行或安全审批范围。

## 好作品

Agent 仍先运行 `prepare` 保存原始契约完整的 `partial`，再阅读 `/input/case.json`、`/input/task.md` 和实际材料，完成七类审查、资源匹配、Decimal 算术与相邻版本记录，最后运行 `finalize`。新增两条确定性约束：

- 任一维度为 `issue`/`unknown`，或同版本资源为 `purchase`/`unavailable`/`unknown` 时，不得将 `plan_reviews.overall` 写为 `go`；应依据证据改为 `conditional_go` 或 `no_go`。
- 原始 `contract_results.plan_reviews` 中可识别的 `version`/`plan_version` 与 `decision`/`overall` 必须和已审查的 `overall` 一致。

校验失败保留 `partial` 和具体错误，不自动篡改科学判断。其余输入、输出、来源锚点、资源五态和计算流程均继承父版。

## 好效果

父版 `v1.0.0-资源证据核验` 的 attempt 168661 已终分 85.6667；本版只改变上述结论一致性检查。

失败夹具在父版三版本合成示例中把 v3 的设备维度改为 `issue`，并加入同版本 `unavailable` 关键设备，但保留 `go`：父版退出 0，新版退出 1，明确指出冲突维度与资源。另一同构夹具只把原始契约中的 v3 决定改为与内部 `go` 相反的 `no_go`：父版退出 0，新版退出 1。守成夹具使用未修改的父版合成示例，新版退出 0，`result.json` 和 `resource_ledger.json` 均与父版输出逐字节一致。

这些均为明确标注的合成机制测试，不是正式案例结果或相对基础 Agent 的定量增益。平台仅返回总分，不能据此拆分单项得分。

## 单点归因表

现有两个终分版本是首次独立方向，没有满足规则的“相对自身父版只改一项”的终分差，因此不作涨分归因。

| 评分点 | 分值 | 判断（推断） |
|---|---:|---|
| 任务完成度 | 15 | 还没碰过：无合格单点终分对照 |
| 结果正确性 | 15 | 本版目标；无合格单点终分对照 |
| 结果完整性 | 5 | 还没碰过：无合格单点终分对照 |
| 结果可核验性 | 5 | 还没碰过：无合格单点终分对照 |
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

- 评分点：实际效果／结果正确性，15 分；评价审查判断是否与方案原文、实际能力及时间样本约束一致。
- 输入槽：`/input/case.json`、`/input/task.md` 与全部案例材料；失败和守成夹具沿用同构 JSON/Markdown。
- 输出槽：`/app/output/result.json` 的原始 `output_contract` 字段，以及 `plan_reviews.overall` 和 `contract_results.plan_reviews` 中的决定。
- 失败夹具：父版退出 0，新版退出 1；契约投影冲突夹具同样为父版 0、新版 1。夹具位于作者侧验证目录，不进入提交包。
- 守成夹具：父版与新版均退出 0；主 JSON 与资源台账逐字节不变。
- 真实轨迹：`bohrium/2e2c5820-v1.1.0/trace.jsonl`，记录本次实际分析、修改和测试。
- 本次模型与 Harness：SciMaster / SciMaster；认证邮箱：austin0710@163.com。
- 包自检：dry-run 后删除重复 `results/`、`logs/`，替换占位 reproduce 与待独立表征项；21 个包文件均为 UTF-8 文本，主 Skill 资源 9 个、51,453 字节；JSON、Python 编译、无符号链接、native/raw 轨迹逐字节一致和压缩包完整性均通过。`src/reproduce.py` 实际回归退出 0（守成 0、矛盾 go 1）。
- 清洗 bundle：31,679 字节，SHA-256 `99104ad6b41d98a04c4cb9eace40a16aa801b32a734373a965c26edcf7b0c5bd`。
- 已推送版本内容 commit：`117418f9a546603ae6b86fd96c09716b30945dc9`；本登记行随后单独提交。
- Playground attempt：174158；首次提交返回 `submitted/queued`，本题额度 3/5；未重复提交、未轮询成绩。
- 本地合成测试不代表隐藏案例表现；正式结果由平台三案例、三次重复运行产生。

## 平台终分

- Attempt：174158
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：78.3333
- 查询命令：`playground status --attempt-id 174158 --json`

<!-- platform-verbatim attempt=174158 -->
> Received and graded in full. Solid — refine for a more complete and rigorous solution.
<!-- /platform-verbatim -->
