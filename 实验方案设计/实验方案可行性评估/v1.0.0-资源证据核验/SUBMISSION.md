# 版本化资源证据核验 Skill

- 赛道：实验方案设计
- 题目：实验方案可行性评估
- 挑战：`challenge-2e2c5820`
- 方向：上游证据真实性与资源合同核验

## 好任务

实验方案的技术合理性不能证明其具备开工条件。设备型号、精度与附件，耗材规格，样本来源与数量，排期、价格、审批和 SOP 往往分散在不同材料中；若将未写内容默认为满足，或只给“进一步确认”的泛化建议，审查结果无法进入实际决策。本作品把每个候选版本的判断绑定到原文位置，并将资源状态与数量、成本、时间计算分开复核。

## 好作品

`SKILL.md` 定义 `/input`、`/app/work`、`/app/output` 运行契约。Agent 先执行 `scripts/resource_audit.py prepare` 保留诚实 partial，再阅读实际案例与科研材料，编写 `resource_review.json`，最后执行 `finalize`。脚本仅依赖 Python 3 标准库，完成以下确定性检查：

- 三版本及七类约束的覆盖、原始 `output_contract` 字段保留；
- 证据 ID、路径、JSON Pointer/文本行号和逐字引文回查；
- `available`、`outsource`、`purchase`、`unavailable`、`unknown` 资源状态及匹配依据；
- 使用十进制运算重算样本、成本、差值和串行耗时；
- 相邻版本变化链、条件放行的条件与负责人；
- `result.json`、`review.md`、`resource_ledger.json`、`validation.json` 和来源哈希清单。

`references/evidence-resource-rules.md` 给出证据状态、资源匹配与估算边界。`examples/synthetic/` 是完整可运行的合成示例，不是正式案例答案。正式运行不得把示例数据复制到案例结果中。

## 好效果

本地已真实执行合成示例，三版本、21 个维度判断和 12 条证据锚点通过校验，退出码为 0，`status=complete`。脚本重算得到 18、14、−4、20、280 和 32.5，与相应样本、成本及时间台账一致；主 JSON 和 Markdown 报告已回读目检。

负向试验将 18 改为 19 后，脚本报告 `expected 19, recomputed 18`，退出码为 1 且结果为 partial。空输入 prepare 也能保留明确的缺失说明。未在本地伪称完成平台固定案例或基础 Agent 对照；相对增益由平台在相同固定案例上评估。

## 使用边界

本作品审查规划场景，不执行实验、不做统计分析、不认证真实伦理或安全审批，也不把预期价格、排期或资源记录改写为现实供应状态。无法读取的材料、缺失合同字段和校验失败均保留为具体限制。

## 平台终分

- Attempt：168661
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：85.6667
- 查询命令：`playground status --attempt-id 168661 --json`

<!-- platform-verbatim attempt=168661 -->
> Received and graded in full. Strong submission.
<!-- /platform-verbatim -->
