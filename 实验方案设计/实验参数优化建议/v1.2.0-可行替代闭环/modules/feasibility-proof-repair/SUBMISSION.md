# SUBMISSION — 三版本可行替代闭环

## 好任务

固定三版本审查需要同时回答“预选是否可行”和“是否存在可执行的原版本替代”。此前把不可行或 unknown 预选作为整案验证错误，会丢弃其他版本已经完成的确定性检查；没有预选时也可能完成审查却不给推荐。本模块将方案级拒绝与整案有效性分离，仍不自动采纳修复或预测未来响应。

## 好作品

`scripts/feasibility_audit.py` 沿用 prepare/finalize/run、Decimal 有限域/线性互锁/资源预算检查、逐字引用和输入哈希。三版按来源版本顺序排列。可行预选被接受；不可行或 unknown 预选被记录拒绝，随后选择声明顺序中最新可行版本，唯一可行版本单独标记；空预选采用同一规则；没有可行版本则保持空选择。

选择处置、回退依据、可行版本和停止结果写入 `feasibility_certificate.json` 以及原合同的摘要和搜索策略保留槽。`contract_projection.py` 独立检查主结果与证书一致。响应指标说明增加目标方向、验收口径、候选值证据状态和参数关系分级；未纳入确定性检查的 prospective resource/price/booking 硬条款进入相应 `plans[].unknowns`，不视为实际预约或批准。

## 好效果

`python3 scripts/selection_recovery_selftest.py` 实际输出 `selection_recovery_selftest=PASS`：合法预选 v3 被接受；不可行 v1 预选得到 `complete + rejected_infeasible + fallback v3`；空预选得到 v3；全部版本 unknown 时得到 `complete + selected_plan=null`。回退前后三版 `plan_evaluations` 及响应、对照、资源字段保持一致，篡改投影中的预选处置返回退出码 2。根发布链路和不适用序贯搜索路径也已通过。

这些是合成接口与守成测试，不是正式案例成绩、实测实验效果或基础 Agent 定量对照。当前修复仍仅为 `proposed_not_adopted`；回退只在原三版内发生，不声称响应最优、全局最优、真实 booking、安全或伦理批准。
