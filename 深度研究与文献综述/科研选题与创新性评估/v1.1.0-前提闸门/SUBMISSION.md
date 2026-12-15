# SUBMISSION - Topic premise audit

- 挑战：`challenge-041f89c5` 科研选题与创新性评估（深度研究与文献综述）
- 技能名：`topic-premise-audit`（前置闸门方向）
- 版本：1.0.0
- GitHub：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/深度研究与文献综述/科研选题与创新性评估/v1.1.0-前提闸门

## 好任务

科研人员在立项前都要回答"这个设想能不能做成"。真实工作中最常见失败形式，是把没核过的前提当成已知条件：句子里写"数据公开可用""算力够"，报告里写"技术路线可行"。这类结论无法支撑决策，因为读者既不知道哪条前提被核过、核在原文哪一句、也不知道哪些前提其实只是假设。

这道题的价值在于它把可行性判断变成可检查的对象：每条前提要么有原文定位，要么明确标为假设；可行性结论必须是带条件的，不能靠一句"可行"收尾。

## 好作品

`topic-premise-audit` 只做一件事：把可行性拆成前提台账，逐条做准入。

1. **提前提**：从 case 的 `proposal`、`constraints`、`premises` 里抽取可检验的前提——带数量、具名数据集、时间窗、算力、权限、人员承诺的句子。没有承诺任何东西的散文不会被造出前提。
2. **过闸门**：一条引文只有在 NFKC+连字+去连字符折叠加固后仍在具名原文中逐字出现、页码对得上、且行号能落到该页真实行上，才算支持。否则保留诚实失败名：`quote_not_verbatim` / `locator_mismatch` / `source_missing`。
3. **可用性主张单独判**：像"能拿到现场准入协议"这种句子，材料里只是重复这个需求不算支持，必须有处置性表述（已签署/已批准/无限制）。这一条挡住了本题最常见的假证据：把计划的愿望当证据引用回来。
4. **判反证**：只有"同一名词上的数字冲突"才判 `refuted`。散文里的否定词不当作反证，沉默更不当作反证。
5. **给带条件的结论**：`blocked` / `undetermined` / `conditional` / `feasible` 由前提状态直接算出，没有阈值。任一前提仍是假设，结论就不可能是 `feasible`。

输入输出：读 `/input/case.json`、`/input/task.md` 与 `/input/**` 材料（`.txt` / `.md` / `.pdf`，PDF 走 `pdftotext` → `-layout` → `pypdf` 三档并记录真实状态）；写 `/app/output/result.json`（`case_id` + 全部 `output_contract` 字段），另出 `premise_ledger.csv` 与 `audit_report.md`。

适用条件：有设想 + 有条件材料。不适用：要求写综述、要求论证创新性——那是另一份作品（`novelty-boundary-dossier`）的事。

## 好效果

本机合成示例端到端跑通（示例材料为虚构，非平台案例）：

```
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
DONE: /tmp/o/result.json  verdict=blocked  premises=14  supported=10
```

| 指标 | 值 |
| --- | --- |
| 前提总数 | 14 |
| 支持 | 10 |
| 假设未核 | 3 |
| 反证 | 1（P8：计划写 8%，材料写 15%） |
| quote veracity | 1.0 |
| locator veracity | 1.0 |

对比基础 Agent 的同题输出，差别不在篇幅而在可反驳性：基础 Agent 会写"技术路线总体可行，建议进一步确认数据可得性"；本技能只能输出"blocked，阻塞项 P8，仍开放的前提 P3/P4/P6"，并且每个"支持"都带 `file:page:line`。前者无法被证伪，后者可以被逐行复核。

自检：`python3 scripts/selftest.py` → `selftest PASS 38/38`，覆盖正常路径与五种降级（无材料、材料跑题、伪造引文、定位错位、源不可读）以及确定性复跑字节一致。

诚实边界：本机示例是合成示例，不是平台三个固定案例的结果；本地通过是必要不充分条件，未据此写任何平台分数。

## 平台运行契约

- 输入：`/input/case.json`、`/input/task.md`、`/input/**` 材料
- 工作区：`/app/work`（写 `premises.json`）
- 输出：`/app/output/result.json`，含 `case_id` 与全部 `output_contract` 字段
- 降级：无材料 / 全部不可读 / 无可检验前提 → `run_status.status = "partial"` + 结论 `undetermined`；异常 → `failed` + traceback 写入 `audit_report.md`，仍写出可解析的 `result.json`
- 依赖：Python 3 标准库；`pdftotext` 有则用，`pypdf` 可选；不联网、不调用模型、输出确定
