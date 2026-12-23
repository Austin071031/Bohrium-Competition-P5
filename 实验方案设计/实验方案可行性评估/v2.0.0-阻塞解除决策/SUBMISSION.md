# SUBMISSION — 阻塞解除路径与版本选择

## 好任务

可行性审查不能停在“某版本有条件可行”或“建议进一步确认”。课题组还需要知道：当前应选择哪个已有版本，每个阻塞项由谁在开工前完成什么行动，凭何种记录判断行动已完成，以及行动完成后仍有哪些条件。若把重设计或待确认事项直接写成可放行，又会混淆当前事实与未来情景。

本版选择“阻塞解除路径与版本选择”作为新的核心问题。它承接来源、资源和算术审查，但新增能力不是更多参数校验，而是将七类审查中的未解决项组织为可执行、可验收、可重审的开工前路线，并把当前结论与条件预测分开。

## 好作品

`SKILL.md` 规定 `/input`、`/app/work`、`/app/output` 运行契约。Agent 先运行 `prepare` 保存诚实 partial，再阅读实际案例，填写 `resource_review.json`，最后运行 `finalize`。全部脚本仅依赖 Python 3 标准库。

基础审查保留三版本七类约束、原始 `output_contract`、逐字引文回查、资源五态、Decimal 算术和相邻版本记录。新增路线层要求：

- 每条 `release_actions` 绑定版本、来源、行动类型、具体行动、责任角色和可独立检查的 `completion_evidence`；
- 每条行动明确覆盖的七类维度及资源清单项，并记录资源、时间和成本影响；无来源数量保持未知；
- `release_routes` 组合相干行动，分别记录当前决定、`prospective_decision`、剩余条件和理由；重设计形成待复审的新版本，不自动解除原版本硬阻塞；
- `selection` 只从实际审查过的已有版本中作出推荐，并说明取舍，不以阻塞项数量代替科学判断；
- `prospective_decision=go` 只有在全部未解决维度和资源项均有行动覆盖且无剩余条件时才通过结构检查，这不构成科学或审批认证。

新增输出为 `release_routes.json`、`decision_brief.md` 和 `route_validation.json`。路线错误只影响路线层，不改写原 `result.json`、原科学决定、原校验结果或基础退出码。`references/release-route-rules.md` 给出字段、决策代数和失败隔离规则；`examples/synthetic/` 为完整合成示例，不是正式案例答案。

## 好效果

本地完整合成例真实运行退出码为 0，基础 `status=complete`、路线 `status=complete`；3 个版本、21 个维度判断、12 条证据锚点、2 条行动和 2 条路线通过检查。v1 仅在设备窗口确认并重审后具有条件性的 `prospective_decision=go`；v2 的重设计路线保持 `unknown`，当前决定仍为 `no_go`；v3 作为当前唯一 `go` 版本被选择。样本与成本算术 18、14、−4、20、280 和 32.5 均通过复算，主 JSON 与决策简报已回读。

负例删除设备行动的 `completion_evidence` 后，独立路线检查退出码为 1、路线状态为 partial；完整工作流仍保持基础审查 complete 和退出码 0，且 `result.json`、`resource_ledger.json`、`review.md` 与正例逐字节一致。将不含路线字段的最高分父版输入分别交给父版与本版，五个基础输出 `result.json`、`resource_ledger.json`、`validation.json`、`review.md`、`source_manifest.json` 逐字节一致；新增层仅报告三个具体路线缺省警告。独立路线生成连续两次运行逐字节一致。

以上是合成机制与工程守成测试，不是正式固定案例得分，也不声称相对基础 Agent 的定量增益。父版 attempt 168661 终分 85.6667；后续结论一致性和参数域溯源分别为 78.3333、75.6667，未并入本版的强制守卫。

## 使用边界

本作品用于规划场景的开工前审查，不执行实验、不做统计分析、不处理执行中的实时事故，也不认证真实伦理、安全或供应商状态。当前决定适用于未修改输入；条件预测不表示行动已完成、资源已到位或重设计已获批准。材料缺失、无法判断和运行失败分别保留。

## 本次提交

- 版本内容 commit：`8a54dfc`；公开 GitHub 目录未登录访问 HTTP 200。
- 真实轨迹：13/13 可用事件，`playground trace validate` 通过；包内三处轨迹副本逐字节一致。
- 清洗 bundle：23 个包条目、11 个 Skill 文件、38,863 字节，SHA-256 `24ffd8dda3a6d3199c50aca029a3885b2e0e2098354ca35b908a5920ca1e9103`；从最终 zip 解包运行 `src/reproduce.py` 通过。
- Playground attempt：177984；2026-12-23 11:51:47 CST 首次提交返回 `submitted/queued`，平台回传包哈希与本地一致。本题额度已使用 5/5；未重复提交，未轮询成绩；终分见下节。

## 平台终分

- Attempt：177984
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：85
- 查询命令：`playground status --attempt-id 177984 --json`

<!-- platform-verbatim attempt=177984 -->
> Received and graded in full. Strong submission.
>
> execLog: null
<!-- /platform-verbatim -->
