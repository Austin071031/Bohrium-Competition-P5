# SUBMISSION — 可行替代闭环

## 好任务

实验参数审查不能把“题面预选版本不可行”误写成整案无法判断。三个版本均已完成有限域、组合互锁和预算核算时，拒绝错误预选与推荐其他可行版本是两个可以同时完成的结论。父版 attempt 175651（75.3333）在前一种情况下返回 `cannot_judge`、退出 2 且 `selected_plan=null`，即使另一版本已通过全部检查，也不会交付可执行替代；未指定预选但存在可行版本时同样可能无推荐。

本版以 175651 为唯一父版，针对任务完成度增加可行替代闭环。最终建议仍限于组织方给出的三个原始版本，不把局部修复自动采纳为第四版，不把约束可行性写成实测响应优越性、全局最优或安全批准。

## 好作品

保留父版的精确证书投影、条件序贯搜索、来源逐字回查和 Decimal 算术，只改变原三版的选择代数：

- 预选可行：维持 `accepted` 与原预选，选择依据为 `requested_plan_is_feasible`。
- 预选不可行或 unknown：分别记录 `rejected_infeasible` / `rejected_unknown`，继续完成整案审查；有可行版本时推荐声明顺序中最新可行版本，仅一个可行版本时标记 `sole_feasible_declared_plan`，并设置 `fallback_applied=true`。
- 未指定预选：采用同一原三版回退规则，避免 `complete` 却没有推荐。
- 没有可行原版本：保持 `complete + selected_plan=null` 的科学停止，不强行推荐，不消除 unknown。

`requested_selection_disposition`、`selection_basis`、`fallback_applied`、可行版本清单及停止结果同步进入原 `output_contract` 的 `optimization_summary` 和 `search_strategy`，而非只留在侧证书。`contract_projection.py` 对这些新增槽位逐值校验，篡改预选处置或回退依据返回退出码 2。`selection_recovery_selftest.py` 覆盖合法预选、不可行预选恢复、空预选恢复、全部 unknown 停止、算术守成和投影篡改。

说明与合成示例同时补齐响应指标的目标方向、来源验收口径、测量/预测/缺失状态及参数关系证据分级。显式 prospective resource/price/booking 硬条款若不能进入已有确定性检查，必须列入相应版本的 `unknowns`；前瞻性条款满足不等于实际预约成功。

## 好效果

以下均为本机真实运行的合成机制测试，不是正式三案例成绩，也不声称相对基础 Agent 的定量增益：

- 合法预选守成：`run` 与投影校验退出 0，`status=complete`，v3 保持 `accepted`，`fallback_applied=false`。
- 父版失败分支修复：将同一合成审计的预选从 v3 改为不可行 v1，本版退出 0、`status=complete`、`valid=true`，记录 `rejected_infeasible` 并推荐 v3；`validation.json` 仅含 `feasible_alternative_selected` 警告。父版在同类分支返回 2、`cannot_judge` 和空选择。
- 空预选恢复：退出 0，推荐唯一可行 v3，`requested_selection_disposition=not_requested`。
- 未解决条款停止：为三版加入未解决 prospective booking unknown 并预选 v3，退出 0、`status=complete`、`selected_plan=null`、`requested_selection_disposition=rejected_unknown`，没有强行回退。
- 守成与防篡改：合法/回退运行的三版 `plan_evaluations` 完全一致，响应、对照和资源字段不变；篡改主摘要中的预选处置后，独立投影校验退出 2。
- 根编排：prepare → finalize → 独立投影 → `publish_duo` → 发布后投影全链路退出 0，根结果 `status=complete`、`selected_plan=v3`、序贯模块按证据条件为 `not_applicable`。

## 出分卡

- 目标评分点：**任务完成度，15 分**——给定研究问题与设备材料约束后，交付可执行参数方案，包含关键参数、建议值、可行区间、响应口径与验证方式。
- 输入槽：`/input/case.json`、`/input/task.md` 和实际材料中的三版本、预选、有限域、资源/价格/booking 条款。
- 输出槽：原合同的 `optimization_summary.certified_candidate_review`、`search_strategy.certificate.stop_outcome`、顶层 `selected_plan` 与 `validation.json`。
- 失败夹具：不可行预选使父版整案失败；本版保留拒绝原因并交付已认证可行替代。
- 守成夹具：合法预选选择不变，三版算术及非选择科学字段不变；无可行版本仍不强行选择。
- 本次真实 model / harness：`SciMaster` / `SciMaster local tools`。
- auth 邮箱：`austin0710@163.com`，提交前已由 `playground auth status` 核对。
- 真实轨迹：`5th/实验方案设计/ec02b694__selection-recovery/trace.jsonl`，不进入 Skill 资源目录。
- 父版：attempt `175651`，终分 75.3333；本版 attempt `178273`，已终分 70.6667（`scored`，`scoreIsFinal=true`）。
- 代码 Commit：`7a9204ee028f635baf3658f935803eb89350f812`，已推送到期次仓库 `main`；公开版本目录与 `SKILL.md` 未登录访问均返回 HTTP 200。
- 包自检：39 个 UTF-8 文本文件、375,516 字节；JSON 可解析、Python 可编译、无缓存或符号链接，满足 50 文件/单文件 500KB/总计 2MB 限制；真实轨迹校验通过。首次 dry-run SHA-256 `b1e92ee37d1ff6d1ca90dd2da93017618983089b6aa2aff8147f2264e159eab6`；清洗包真实复现、39 个输出哈希与原生轨迹一致性均通过，最终清洗包为 134,776 字节，SHA-256 `8de83bbd0c0d830159e45418ecc459e468c5caf88ed02669f1a00a8aed96fc0d`，与平台接收哈希一致。

## 平台终分

- Attempt：`178273`
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：70.6667
- 本题最高终分仍为 attempt `175651` 的 75.3333。
- 提交配额：`limit=5`、`used=5`、`refused=false`，本题最后一次额度已使用
- Bundle：134,776 字节，SHA-256 `8de83bbd0c0d830159e45418ecc459e468c5caf88ed02669f1a00a8aed96fc0d`，与平台接收哈希一致
- 查询命令：`playground status --attempt-id 178273 --json`
- 查询时间（北京时间）：2026-12-23 15:32:44 CST

<!-- platform-verbatim attempt=178273 -->
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog: null
<!-- /platform-verbatim -->
