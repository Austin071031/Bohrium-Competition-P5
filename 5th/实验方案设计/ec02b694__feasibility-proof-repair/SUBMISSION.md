# SUBMISSION

## 好任务

本作品解决的是实验参数方案中“单个参数看似合理、组合起来却不可执行”的可复核性问题：设备/材料有限域、跨参数线性互锁、资源数量和成本时间预算往往分散在材料中，候选版本之间又只有少量改动。作品把组织方给定的三个版本作为固定审计对象，提取有限定义域和证据锚点，用 Decimal 精确算术逐版给出 feasible / infeasible / unknown 及理由，并拒绝把不可行版本写成已选方案。它面向约束溯源与可行性证明，不是序贯代理优化器，也不声称预测未来实验响应。

## 好作品

提交根目录的 `SKILL.md` 为入口，唯一执行脚本为 `scripts/feasibility_audit.py`，仅依赖 Python 3 标准库。正式使用先运行 `prepare --input /input --work /app/work --output /app/output --audit /app/work/feasibility_audit.normalized.json`，脚本立即写部分结果并盘点输入哈希；Agent 读取真实输入后填写规范化审计及原始 `output_contract` 字段，再以相同路径运行 `finalize`。`run` 用于已有完整规范化审计的端到端执行。

规范化格式和方法分别见 `references/audit-schema.md`、`references/method.md`。引用支持实际输入/工作文件的 JSON Pointer 或 Lx-Ly 行号，并核对 verbatim；数值域支持开闭边界、有限 allowed、step/origin，线性约束显式声明系数、sense、rhs 和换算后项单位，资源支持数量、单价、启用成本、分钟及预算。最近标量修复只标为 `proposed_not_adopted`，先证明其满足完整标量域，再单独复算跨参数约束，不自动采纳。

输出包括 `result.json`、`feasibility_certificate.json`、`parameter_audit.csv`、`constraint_report.md`、`validation.json`、`run_manifest.json`。结果保留 `case_id`、原始合同字段名称和形状、来源、不确定性、变更记录及 synthetic 标记。缺少材料、无法判断和执行失败分别报告；验证错误非零退出并保留诊断。所有候选均不可行时，科学审查仍可为 complete，但 certified selected_plan 必须为 null。

`examples/synthetic` 是明确标注的虚构良性示例，不是正式案例答案。`inputs/synthetic` 提供相同输入及规范化审计的外层副本。

## 好效果

已完成本地真实 CLI 测试，未提交或宣称任何平台分数：

- 正向端到端 `run` 返回 **0**；`validation.json` 为 `valid: true`、`status: complete`，3 个版本、24 条引用、10 个原始合同字段均通过检查。
- v1 温度为 70 degC，超过 65 degC 上限，状态 infeasible；同时互锁 LHS 为 106.0，大于 90 load_unit。最近标量建议为 65 degC，距离 5，标量域复核通过，但单独互锁复算 LHS 102.0，仍 infeasible，且未被采纳。
- v2 所有标量域通过，但互锁 LHS 99.6 大于 90，状态 infeasible。
- v3 互锁 LHS 89.6 小于等于 90，全部标量和预算通过，状态 feasible，并认证 selected_plan=v3。
- 精确资源算术：v1/v2 各 149.00 SYN、265 min；v3 为 118.00 SYN、200 min。v3 相对 v2 减少 31.00 SYN、65 min；这些是虚构会计单位的接口测试，不是供应商报价。
- 负向测试在 disposable mktemp 目录把 selected_plan 篡改为不可行的 v2，CLI 实际返回 **2**；`validation.json` 为 `valid: false`、`status: cannot_judge`，错误码 `selected_plan_infeasible`，结果和证书中的 certified selected_plan 均为 null，同时保留各版本诊断。
- 额外无可行候选测试把同步溯源的总成本预算收紧至 100.00 SYN、选择置空，三版均因预算不可行；CLI 返回 **0**，`status: complete`、`valid: true`、`scientific_no_feasible_solution: true` 且 selected_plan=null，验证科学无可行解与执行失败被正确区分。

未进行基础 Agent 对照、正式三案例运行、实体实验或平台评测，因此不声称相对质量增益、实验响应改善或平台得分。当前限制是：只认证已声明的约束和会计模型；科学文字、来源真实性、设备可用性、安全/伦理和任何实际修复仍需责任人确认。未知维度的自动量纲推导、连续开放边界上的任意 epsilon 修复及新候选优化均不在范围内。
