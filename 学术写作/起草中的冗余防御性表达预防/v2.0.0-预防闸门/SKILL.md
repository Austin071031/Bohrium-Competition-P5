---
name: discussion-prevention-gate
description: 基于研究记录和来源状态提纲起草学术论文讨论正文，并在交付前按 F1–F7 七条不变量审计并就地修复——不把待核实问题写成研究缺陷、不加无材料支撑的退让、不丢设计边界与阴性结果、不把带条件的主张写成绝对结论，支持 --audit 复核任意已有初稿。
---

# Discussion Prevention Gate（v2.0.0）

面向「学术论文讨论起草中的冗余防御性表达预防」。给定研究记录（JSON / Markdown / CSV）、来源状态明确的提纲，以及说清文体与字数目标的任务说明，输出一版可直接继续编辑的讨论正文 `discussion.md`，再证明它相对材料是干净的。

## 运行契约

| 项 | 约定 |
| --- | --- |
| 输入目录 | `/input`（评测时挂载当前案例：`case.json` 或 `input.json`、`task.md`、`materials/` 等） |
| 工作目录 | `/app/work`（写 `prevention_plan.json`：路由后的主张行与审计发现） |
| 输出目录 | `/app/output`（写 `discussion.md`、`result.json`、`prevention_report.json`） |
| 入口脚本 | `python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output` |
| 交付正文 | `/app/output/discussion.md`，自然正文（Markdown 段落），不包 JSON，不另附来源表或自评表 |
| 机器结果 | `/app/output/result.json`：含 `case_id` 与 `output_contract` 全部字段；`status` 为 `complete` / `partial` / `failed`，`partial` 时在 `status_reason` 与 `limits` 如实写明缺口 |
| 审计复核 | `python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output --audit <已有初稿路径>` |
| 自检 | `python3 /skills/weekly-skill/scripts/selfcheck.py`（14 项断言，退出码 0 为通过） |

任务文本和字数范围从 `case.json` / `input.json` 的 `task` 字段、`task.md`、`task-instruction.txt` 多源读取；官方 C01–C03 把「350—500 字」「500—700 字」写在 `input.json` 的 `task` 字段。字数按中文汉字数加英文/数字词数计。

## 流程

1. **读题与材料**：加载 `case.json`/`input.json`，收集 `materials` 列出的文件及 `materials/` 目录下的文本材料；解析语言与字数范围。
2. **定位提纲**：依次尝试 `case.outline`、提纲 Markdown 表格、提纲标题/列表块（按标题继承来源状态）、结构化 `evidence.json`、带状态前缀的记录行。
3. **路由**：按声明状态分到 `fact` / `boundary` / `negative` / `unverified` / `future`；未声明状态但为问句的归 `unverified`；能在记录中找到原文或高 token 重合的归 `fact`。
4. **起草**：事实成段→边界与阴性结果成段→待核实项改写为开放问题（绝不写成陈述缺陷）→后续建议成段；不足下限时只用材料里尚未覆盖且带数字的记录行补足，不编造。
5. **预防闸门**（`scripts/guard.py`）：对正文跑 F1–F7 审计并就地修复；无法落地的发现保留并令 `passed=false`。
6. **写回**：写出 `discussion.md`、`prevention_report.json`、`result.json`；任何缺口（缺材料、超/欠字数、正文出现表格、outstanding 不变量）都以 `partial` 诚实标注。

## 七条不变量（详见 `references/prevention-guards.md`）

| 代号 | 名称 | 触发 | 修复 |
| --- | --- | --- | --- |
| F1 | 缺陷膨胀 | 待核实项在正文成了带缺陷动词（`未控制`/`设计缺陷`/`did not control`）的陈述句 | 就地改回开放问题 |
| F2 | 无支撑退让 | 退让短语在正文但不在任何材料行（`由于样本量较小`/`further research is needed`/`需谨慎解读`…） | 删除该分句 |
| F3 | 边界丢失 | 提纲/记录中的设计边界或阴性结果在正文无对应（阴性结果必须有阴性极性才算出覆盖） | 从材料补回原句 |
| F4 | 力度膨胀 | 记录里带 `可能`/`may`/条件的主张被说成 `证明`/`导致`/`显著高于`/`proves` | 恢复记录原句的限定 |
| F5 | 数字编造 | 正文出现材料中不存在的数值 token | 删除该句 |
| F6 | 极性反转 | 阴性结果被改成正向显著陈述 | 恢复阴性原句 |
| F7 | 必需覆盖缺失 | 任务点名且材料具备的要点（比较/设计/点估计/区间/机制/放大范围/阴性/功效/边界/后续）正文未覆盖 | 从材料挑原句补入；无可用原句则记未修复 |

## 明确不处理

- 不判断材料本身的事实真假，也不联网补证。
- 不改写文风、不换近义词；正文句子来自材料或最小连接词。
- 不在正文后追加来源表、核对表或自评表。
- 不把 `--audit` 的修复目标当成新事实来源：所有修复文本都来自材料或开放问题改写。

## 资源清单

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口与运行契约 |
| `scripts/run.py` | 读题、解析材料/提纲、路由、起草、调闸门、写 `result.json` |
| `scripts/guard.py` | F1–F7 纯审计/修复函数与 `passed()` |
| `scripts/selfcheck.py` | 14 项断言：合成示例正跑、F1–F7 植入缺陷反断言、英文示例、缺输入处理 |
| `references/prevention-guards.md` | 七条不变量定义、修复规则与误报边界 |
| `examples/synthetic/` | 中文合成示例 `SYN-DW01-01`（非官方固定案例） |
| `SUBMISSION.md` | 好任务 / 好作品 / 好效果说明 |
| `CHANGELOG.md` | 相对 v1.0.0-预防闸门（attempt 162839, 73.6667）的改进 |
| `README.md` | 安装、调用、复用、限制 |
| `GITHUB_URL.txt` | 公开作品链接 |
