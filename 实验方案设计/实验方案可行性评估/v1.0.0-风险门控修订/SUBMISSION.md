# 实验风险门控与版本修订控制 Skill

- 赛道：实验方案设计
- 题目：实验方案可行性评估
- 挑战：`challenge-2e2c5820`
- 方向：下游风险门控、异常恢复与版本迁移

## 好任务

候选方案修订后，旧版本的资源、审批或参数结论不能直接继承；设备故障、样本不足、参数越界和对照失效也需要明确的停点、恢复证据与责任人。本作品聚焦“何时不得启动、何时有条件放行、异常后如何停下与恢复”，用机器可复核的门控规则替代笼统风险提示。

## 好作品

`SKILL.md` 规定 `/input`、`/app/work`、`/app/output` 契约。Agent 先运行 `scripts/gate_control.py prepare` 生成 partial 与模板，再依据实际来源填写 `gate_review.json`，最后运行 `finalize`。独立引擎只使用 Python 3 标准库，负责：

- 保留全部原始 `output_contract` 字段并覆盖每案的 `case_id`、状态、来源、不确定性和变化记录；
- 逐字引文及 JSON Pointer/文本行号回查；
- 每版本七类审查矩阵及重复/遗漏检测；
- 数值或枚举有限参数域、端点包含关系和非法域识别；
- 参数门与对应 `parameter_check_id` 的版本及状态一致性；
- 阻塞失败强制 `no_go`、阻塞未知或非阻塞失败强制 `conditional_go`，无开放条件时才允许 `go`；
- 风险触发、后果、即时动作、降级路径、恢复标准和人工负责人；
- 相邻版本差异及下游门控重评。

输出包括 `result.json`、`gate_matrix.json`、`risk_register.json`、`revision_report.md`、`validation.json` 和运行清单。`references/gate-and-recovery-rules.md` 说明门控代数与异常路由。`examples/synthetic/` 为合成最小示例，不含正式测试答案。

## 好效果

本地合成示例已端到端真实执行，三版本、21 个七类判断、3 个有限域检查和 9 个门均通过校验，退出码为 0。引擎独立计算 `r1=no_go`、`r2=conditional_go`、`r3=go`，分别对应温度越界、审批待确认及全部门通过；主 JSON、参数表、门控表和异常恢复报告已回读目检。

将 r1 的提议决定从 `no_go` 篡改为 `go` 后，引擎报告 `proposed go != computed no_go`，退出码为 1 并保留 partial。空输入 prepare 亦能生成具体缺失说明。未虚构固定案例表现、基础 Agent 对比或平台分数；正式对照由平台生成。

## 使用边界

本作品不执行实验、不扩展组织方给定参数域、不认证现实审批、不替代专家签字，也不创造不存在的安全降级路径。材料缺失、无法判断与执行失败分别记录；审查完成状态与方案可行性决定相互独立。

## 平台终分

- Attempt：168662
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：83
- 查询命令：`playground status --attempt-id 168662 --json`

<!-- platform-verbatim attempt=168662 -->
> Received and graded in full. Solid — refine for a more complete and rigorous solution.
<!-- /platform-verbatim -->
