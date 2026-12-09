# 引用与事实核验：v1.0.0-审证链

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-cbe96f01 |
| 赛道 / 题目 | 学术审查 / 引用与事实核验 |
| Attempt ID | 150429 |
| 状态 | 已出分 |
| 得分 | 0 |
| 查询命令 | `playground status --attempt-id 150429 --json`（2026-12-09 09:04 北京时间） |
| 出分时间 | 2026-12-08T06:35:46+00:00（北京时间 2026-12-08 14:35:46），提交于 2026-12-08T05:51:42+00:00（13:51:42），约 44 分钟 |
| 方向 | 一条 prepare→判读→check→finalize 审证链：分层队列、四值判定、逐字引文/快照闸门、契约透传与 audit_report |
| 父版本 | 无 |
| GitHub 附加分 | 未领取（未提交 `GITHUB_URL.txt`，期次仓库保持私有；平台未返回 `github_reason`） |
## 好任务

真实问题是“引用格式正确”不等于“引文支持结论”。同一条主张换一个版本、换一个
分析样本，数字和方向就可能变化；一条参考文献条目存在，只证明条目存在。科研
流程要接受一份审查结论，必须能回答：问题在哪一行、原文是什么、来源是谁、状态
如何、换个人按记录能不能复核出同一批结论。因此本题值得做的不是多报问题，而是
把“发现问题—给出证据—判定严重度—提出修改”做成可回查的链路。

## 好作品

本作品是一条 `prepare → 判读 → check → finalize` 的审证链。

- 输入：`/input/case.json`、`/input/task.md`，以及案例提供的论文全文、PDF、
  附录或被引来源。PDF 按 `pdftotext -layout`、`pypdf`、字节级抽取、可选 OCR
  顺序处理；取不到文本层就退化到页级定位，并在 inventory 里记录降级。
- 第一条命令：`python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work`。
  prepare 只做机械抽取：文本、行号/页码映射、主张、引用绑定、数值三元组、
  任务要求、三档队列。它不下任何结论，并打印 `NEXT ACTION:`。
- 判读：模型按队列逐批读被引行段，每批写一个 `findings/batch_NN.json`。每条
  入队项必须有 finding 或 `checked_clean`；major 及以上先做反证检查。
- 闸门：`python3 /skills/weekly-skill/scripts/check_evidence.py --work /app/work --strict`。
  逐字引文、定位边界、来源身份、枚举、规则号、快照哈希、`case_id`、变更计数
  对不上都退出 1。
- 主产物：`python3 /skills/weekly-skill/scripts/finalize_result.py --input /input --work /app/work --output /app/output`
  写出 `/app/output/result.json`，并渲染 `/app/output/audit_report.md`。契约键
  按 `output_contract` 原样并列透传；同一份数据重复运行逐字节相同。
- 适用条件：有可解析正文或可退化到页级的材料，任务要求逐条审查引用支持、事实
  一致性、方法设计、统计报告、论证链、学术规范。
- 不适用：没有正文且任务要求具体数值判断，需要联网核验 DOI/撤稿状态，需要
  学科专属事实裁决，或需要润色、综述写作、数据建模。

## 好效果

本作品实际产出的是可核对的事实，不是自评分：

- 每条 finding 带 `locator`、逐字 `quote`、`source`（含版本/出版状态与快照）、
  四值 `verdict`、`support_gap`、`severity`、`revision`、`basis`、`rule_id`、
  `recheck`。
- 没有问题的句子写进 `evidence.checked_clean`，带定位与一句依据；六类问题和
  摘要/方法/结果/讨论/参考文献五个章节都记 `checked`、`findings`、
  `not_applicable` 或 `not_checked` 理由。
- 误报压在两处：fail-closed 逐字引文闸门要求 `claim_quote` 与 `source.quote`
  都出现在定位区间内；每条 major/critical 先做反证检查，找不到补足证据才报。
- 来源不在输入内时判 `undetermined` 并写 `source_not_in_input`，不补造 DOI、
  页码或撤稿状态；来源身份未联网核验固定写进 `limits`。
- `changes` 记录每批判了几条、报了几条、降级了哪几条；`finalize` 可按
  `claim_locator` 稳定排序，同一份数据连跑三次两份产物逐字节相同。
- 平台在同一批固定案例上生成基础 Agent 与加载技能 Agent 的对照；本包不写
  差值、百分比、名次，也不代平台判断基础 Agent 的表现。

## 覆盖表（16 行）

| 维度 | 分值 | 评分点 | 平台据此看什么 | 必须落在 | 打包前核对 |
| --- | --- | --- | --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15 | 是否条目化：位置、原文、判定、严重度、修改建议五件齐；是否逐条回答了 `task.md` 点名的检查项 | `findings[]` 七字段齐全；`requirements[]` 覆盖 `task.md` 与 `case.json` 的审查面，逐条有 `addressed_by` 或 `not_applicable` 理由 | 有 |
| 实际效果 | 40 | 结果正确性 15 | 判定与引文语义是否一致；来源是否真实存在；定位能否落到具体行/页/表；严重度是否与问题性质匹配；是否把「引用存在」当成「引用支持」 | 每条 `verdict` 四值 + `support_gap` + `rule_id`；`check_evidence.py` 的逐字引文闸门；`source.access` 标明来源在不在输入内 | 有 |
| 实际效果 | 40 | 结果完整性 5 | 六类问题（事实核验、引用支持、方法设计、统计报告、论证链、学术规范）与方法/结果/讨论等关键章节是否都被处理 | `coverage.categories` 六类各一态；`coverage.sections` 按章节记 checked/clean、findings、not_checked | 有 |
| 实际效果 | 40 | 结果可核验性 5 | 别人按记录能否回查到同一处原文、同一份来源、同一个版本 | 每条含 `locator`、`quote`、`source`（含版本/出版状态与快照）、`basis`、`recheck` | 有 |
| 使用增益 | 25 | 质量增益 15 | 相同材料、相同权限下，召回、定位精度、误报控制的净变化 | `prepare` 分层入队：六类各一条 + 摘要/方法/结果/讨论各一条 + 其余全部带引用/带数字句与 `task.md`/`case.json` 要求（召回）；逐字闸门与反证检查压误报（精度） | 有 |
| 使用增益 | 25 | 效率增益 5 | 是否减少逐条回查、重复检索和人工返工 | 一条命令产出审查队列与证据锚点；判读只读被引行段；每批落盘、随时可交付 | 有 |
| 使用增益 | 25 | 增益可验证性 5 | 是否留下同输入可复算的记录 | 每条 `rule_id` 可回查规则表；`coverage` 与 `checked_clean` 记全量与未做项；不写自评分、不写对照分 | 有 |
| 创新增益 | 15 | 新增能力 5 | 是否做出基础 Agent 不稳的能力 | 引用—结论语义对齐、段落/行级定位、来源版本与撤稿状态、严重度分级，四者都落成字段而非叙述 | 有 |
| 创新增益 | 15 | 方法改进 5 | 判定规则、证据组织、分级策略是否带来实质改进 | 过度推断六型 + 四值判定 + fail-closed 引文闸门 + 三源数字比对，写进 `references/` 并带规则号 | 有 |
| 创新增益 | 15 | 创新证据 5 | 是否证明创新点的边界与价值 | `rule-registry.md` 每条规则写「能判什么、判不了什么、与人工审查相比省了哪一步」；`examples/minimal` 给同一份材料的判读示例；不写「比基础 Agent 高多少」 | 有 |
| 可靠体验 | 10 | 调用与易用性 3 | 能否被正确触发，用户能否按说明独立跑完一次 | frontmatter 的 `description` 写清触发条件与第一条命令；README 有 quickstart | 有 |
| 可靠体验 | 10 | 运行稳定性 4 | 电子全文、扫描 PDF、仅摘要、跨学科文本、重复运行是否都能出可复核结论 | 输入形态分支 + 文本层缺失降级 + 三次重跑 `result.json` 逐字节相同 | 有 |
| 可靠体验 | 10 | 异常处理 3 | 取不到原文、PDF 解析失败、引文歧义、来源撤稿或版本不一致、无库权限的识别与处置 | `references/failure-modes.md` 至少 10 条，每条对应 `status` 与 `limits` 写法 | 有 |
| 生态贡献 | 10 | 文档完整性 3 | 说明、依赖、配置、示例、适用范围、限制、维护信息 | `SKILL.md` + `README.md` + `SUBMISSION.md` 三份分工不重复 | 有 |
| 生态贡献 | 10 | 资源可复用性 4 | 本体、判定规则、定位模板、题集与金标准能否被他人复跑 | `references/rule-registry.md`、`locator-format.md`、`examples/minimal`、`scripts/selftest.py` | 有 |
| 生态贡献 | 10 | 分享推广价值 3 | 是否沉淀可分享的审查案例与真实价值 | `SUBMISSION.md` 的好任务/好作品/好效果三块，只写可核对的事实 | 有 |

## 本地实测

- `python3 scripts/selftest.py` 退出码 0；六类各一条 finding，逐字引文、假 DOI、
  越界快照、变更计数四类负例均退出 1；三次 finalize 逐字节相同。
- 退化输入四种（纯扫描 PDF、仅摘要、参考文献条目缺失、`case.json` 无
  `output_contract`）均写出 `result.json`，两条命令退出码均为 0；纯扫描 PDF
  因无文本层写 `failed`，其余三种写 `partial`。
- `findings: []` 时 finalize 仍写出 `status: success` 和 0 行数据表；同一份
  输入连跑三次逐字节相同。

## 出分说明

- `status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`scoringState.state=final` 四项齐，按已出分记一次；`score` 为 0，0 分也计入已出分。
- 判词为 “The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting.”，`gradable=true`、`trace_factor=1`、`harbor_errors=0`、`execLog=null`。属内容判断，不是预检失败、缺包或被取代。
- 本题目前有三次尝试（150429/150926/151249），最高终分 72.3333（attempt 151249）；本目录 0 分。榜单 rank 14（共 31 名），榜单分 72.33。详见题目级 `SUBMISSION.md` 的「榜单」一节。

<!-- platform-verbatim attempt=150429 -->
```json
{
  "id": 150429,
  "status": "scored",
  "score": 0,
  "execLog": null,
  "outcome": "failed",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0,
    "harbor_score": 0,
    "harbor_status": "scored",
    "score_percent": 0,
    "scored_by": "playground-worker/harbor-lbg"
  },
  "scoringDetails": {
    "gradable": true,
    "playground_score": 0,
    "total_score": 0,
    "trace_factor": 1,
    "summary": "Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting."
  },
  "scoringState": {
    "displayScore": 0,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "zeroReason": null
  },
  "createdAt": "2026-12-08T05:51:42+00:00",
  "updatedAt": "2026-12-08T06:35:46+00:00"
}
```
<!-- /platform-verbatim -->
