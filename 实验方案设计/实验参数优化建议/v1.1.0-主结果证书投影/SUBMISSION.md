# SUBMISSION — 主结果证书投影

## 好任务

实验参数优化不仅要算出可行候选，还要让评分与使用者直接读取的原始合同字段携带同一个结论。父版 174270 已能精确检查有限参数域、组合互锁、成本和时间，但候选状态、认证选择及算术明细主要位于独立证书；`optimization_summary`、`parameters`、`cost` 与 `search_strategy` 仍依赖 Agent 手写摘要，可能出现主摘要与复算证书不一致。

## 好作品

本版保留父版的可行性门控与条件序贯搜索，只增加证书到主结果的确定性投影。 finalize 将实际认证选择、三个候选的状态与原因、逐参数可行域及检查、精确成本/分钟/资源/预算明细和固定候选审计轮次写入原 `output_contract` 的保留槽；响应指标、对照、资源说明、假设、风险与人工确认仍由 Agent 根据实际来源撰写，不由脚本改写。

`modules/feasibility-proof-repair/scripts/contract_projection.py` 可独立核验 `/app/output/result.json` 与 `feasibility_certificate.json`。缺失、过期或遭篡改的投影，以及顶层字段与 `contract_results` 不一致，均返回退出码 2。投影只声称固定候选中的约束可行性，不声称实测响应优越性、全局最优或安全批准。

## 好效果

- 父版失败夹具：对 174270 同格式合成主结果运行新校验，6 类投影缺失，退出码 2。
- 新版修复夹具：完整 `run` 与投影校验均退出 0；主结果直接给出 v1/v2 不可行原因、v3 认证选择及其 `118.00 SYN`、`200 min` 精确账目。
- 守成夹具：父版与新版的 `response_metrics`、`controls`、`resources`、`assumptions`、`risks_exceptions`、`human_confirmation` 六项逐值相同，三个候选的 `plan_evaluations` 算术记录相同。
- 稳定性：两个干净目录重跑的六份可行性产物逐字节一致；根发布器不适用序贯搜索路径退出 0，发布后的主结果投影校验退出 0；篡改认证选择后校验退出 2。

这些是合成机制检查，不是正式三案例成绩或基础 Agent 定量增益；正式对照仍由平台生成。

## 单点归因（均为推断）

平台只返回总分，174270、174288、174289 是不同方向的版本而非同一父版上的单点实验，因此不能把总分差归因到具体评分点。

| 评分点 | 分值 | 归因 |
| --- | ---: | --- |
| 任务完成度 | 15 | 还没碰过单点检查 |
| 结果正确性 | 15 | 本版目标：主结果与复算证书一致 |
| 结果完整性 | 5 | 还没碰过单点检查 |
| 结果可核验性 | 5 | 还没碰过单点检查 |
| 质量增益 | 15 | 还没碰过；由平台对照判定 |
| 效率增益 | 5 | 还没碰过；由平台对照判定 |
| 增益可验证性 | 5 | 还没碰过；由平台对照判定 |
| 新增能力 | 5 | 还没碰过单点检查 |
| 方法改进 | 5 | 还没碰过单点检查 |
| 创新证据 | 5 | 还没碰过单点检查 |
| 调用与易用性 | 3 | 还没碰过单点检查 |
| 运行稳定性 | 4 | 还没碰过单点检查 |
| 异常处理 | 3 | 还没碰过单点检查 |
| 文档完整性 | 3 | 还没碰过单点检查 |
| 资源可复用性 | 4 | 还没碰过单点检查 |
| 分享推广价值 | 3 | 还没碰过单点检查 |

## 出分卡

- 评分点原文：**结果正确性，15 分**——建议参数落在设备量程、材料限制与安全阈值内，响应指标与参数关系成立，成本与单位口径自洽。
- 输入槽：正式运行读取 `/input/case.json`、`/input/task.md` 与实际来源材料；夹具使用相同 JSON/Markdown 结构。
- 输出槽：原 `output_contract` 的 `optimization_summary`、`parameters`、`cost`、`search_strategy`，不是额外说明文件。
- 失败夹具：父版主结果缺少证书投影，校验退出 2；新版修复后完整运行与校验退出 0。
- 守成夹具：六项非目标合同字段不变，候选算术记录不变；干净重跑逐字节一致。
- 本次真实 model / harness：`SciMaster` / `SciMaster local tools`。
- auth 邮箱：`austin0710@163.com`，提交前已由 `playground auth status` 核对。
- 真实轨迹：`5th/实验方案设计/ec02b694__contract-certificate-projection/trace.jsonl`，不进入 Skill 资源目录。
- Attempt：`175651`，已终分 **75.3333**（`scored`，`scoreIsFinal=true`）；正式 bundle SHA-256 `413de03f8bf00c9260b373f7fab59aff405a18e679357f17a9b763c59d6abdb7`。
- 代码 Commit：`b3271d7`，已推送到期次仓库 `main`。
- 包自检：38 个 UTF-8 文本文件、349,898 字节；JSON 可解析、Python 可编译、无缓存或符号链接；真实轨迹校验通过；dry-run 后已替换占位复现脚本并实际运行通过。

## 平台终分

- Attempt：175651
- 状态：`status=scored`，`harbor_status=scored`，`scoreIsFinal=true`，`state=final`
- 终分：75.3333
- 查询命令：`playground status --attempt-id 175651 --json`
- 查询时间（北京时间）：2026-12-23 15:32:44 CST

<!-- platform-verbatim attempt=175651 -->
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog: null
<!-- /platform-verbatim -->
