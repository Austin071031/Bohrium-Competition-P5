---
name: evidence-spine-discussion
description: 先将研究记录、来源状态提纲和任务要求解析为带来源状态、数字锚点与限定词的「证据脊柱」，再按发现与机制、设计与方法、适用边界与放大范围、待核实问题与后续工作四层直接综合出可编辑的学术讨论正文，并在交付前用 V1–V5 五条不变量复核（待核实项不写成缺陷、无无支撑退让、数字/区间/阴性结果/限定不丢、覆盖与字数达标），失败时自动回退到逐字综合版并如实标注 partial。
---

# Evidence-Spine Discussion（v2.0.0-证据脊柱起草）

面向「学术论文讨论起草中的冗余防御性表达预防」。与「先写初稿再用正则删改」的后置闸门不同，本 Skill 采用**综合优先（synthesis-first）**路线：把材料解析成一份类型化、带锚点的证据脊柱，再按四层学术语篇直接成段；开放问题从落笔起就是问句，没有缺陷陈述可删，也没有多余退让需要后处理。

## 运行契约

| 项 | 约定 |
| --- | --- |
| 输入目录 | `/input`（评测时挂载当前案例：`case.json` 或 `input.json`、`task.md`、`materials/` 等） |
| 工作目录 | `/app/work`（写 `spine.json`：类型化证据单元、来源定位、锚点与限定词） |
| 输出目录 | `/app/output`（写 `discussion.md`、`result.json`、`verification_report.json`） |
| 入口脚本 | `python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output` |
| 交付正文 | `/app/output/discussion.md`，自然正文（Markdown 段落），不包 JSON，不另附来源表或自评表 |
| 机器结果 | `/app/output/result.json`：含 `case_id` 与 `output_contract` 全部字段；`status` 为 `complete` / `partial` / `failed`，`partial` 时在 `status_reason` 与 `limits` 如实写明缺口 |
| 审计报告 | `/app/output/verification_report.json`：`passed`、`findings`、`counts`（V1–V5）、`word_count`、`verbatim_fallback` |
| 自检 | `python3 /skills/weekly-skill/scripts/selfcheck.py`（16 项断言，退出码 0 为通过） |

任务文本和字数范围从 `case.json` / `input.json` 的 `task` 字段、`task.md`、`task-instruction.txt` 多源读取；官方 C01–C03 把「350—500 字」「500—700 字」写在 `input.json.task`。材料路径按 `material_base` 相对 `case.json`/`input.json` 解析。字数按中文汉字数加英文/数字词数计。

## 流程

1. **读题与材料**：加载 `case.json`/`input.json`，收集 `materials` 列出的文件及 `materials/` 目录下的文本材料；解析语言与字数范围（`scripts/spine.py`）。
2. **构建证据脊柱**：提纲（`case.outline`、Markdown 表格、标题分组列表）、结构化 `evidence.json`、带标签的记录行三源合并，按归一文本去重并取锚点最富的措辞；把每条主张分类为 11 种语篇角色（点估计、阶段/独立验证、阴性结果、机制、设计、方法、边界、放大范围、功效、待核实、后续、可选支撑），同时记录受保护锚点、置信区间、数值与限定词（`scripts/spine.py`）。
3. **合并同源结果**：携带同一组数值的点估计与阴性结果合并为一句（如点估计 + 「差异未达到显著（p = 0.31）」），避免重复陈述与极性丢失。
4. **四层直接综合**（`scripts/compose.py`，综合优先，不做后置删改）：
   - **第一层 发现与机制**：点估计与区间成句，阴性结果以转折/递进衔接，机制陈述保留原有「可能/部分」等限定；
   - **第二层 设计与方法**：分组方式、批次、培养条件、检测、取样与统计各自成句或成组；
   - **第三层 适用边界与放大范围**：设计边界只保留未被第二层覆盖的实质项（同义与关键词覆盖判定，避免同义反复），再交代功效涉及的效应范围与放大验证边界；
   - **第四层 待核实问题与后续工作**：待核实项从落笔即写成开放问句（「……是否存在差异？现有材料尚未记录这一点，仍有待后续试验核实。」），后续建议写成可执行的下一步。
5. **不足下限的地基补足**：优先使用脊柱中未用的可选单元按角色织入各自语篇层；仍不足时只做不引入新事实/新数字/新退让的**接地重排**（第二层逐句展开、边界与范围的衔接句），绝不机械追加参数清单。
6. **验证**（`scripts/verify.py`）：对成稿跑 V1–V5 审计；若轻度自然化导致任一不变量失败，自动回退到**逐字综合版**并重验（`verbatim_fallback` 记入报告）。
7. **写回**：写出 `discussion.md`、`verification_report.json`、`result.json`；任何缺口（缺材料、缺 `case_id`、超/欠字数、正文出现表格、未通过不变量）都以 `partial`/`failed` 诚实标注。

## 五条不变量（详见 `references/evidence-spine-architecture.md`）

| 代号 | 名称 | 判定 |
| --- | --- | --- |
| V1 | 开放问题完整性 | 每个待核实项都以问句/开放结构出现在正文；同主题句不得出现缺陷动词（`未控制`/`设计缺陷`/`did not control`…） |
| V2 | 无无支撑退让 | 正文不得出现材料中不存在的退让短语（`由于本研究的局限`/`有待进一步研究`/`further research is needed`…） |
| V3 | 锚点忠实 | 每个必选单元的受保护数字、单位、置信区间与 p 值逐字保留；正文不得出现材料中没有的数值 |
| V4 | 限定与极性忠实 | 机制陈述保留原有「可能/部分/may/partly」等限定；阴性结果保留阴性极性且不被反转为显著；不得出现「证明/导致/proves」等力度膨胀词 |
| V5 | 覆盖与交付 | 每个必选单元在正文有对应；正文不含表格/来源表/自评表；字数落在目标范围 |

## 明确不处理

- 不判断材料本身的事实真假，也不联网补证或补写材料中没有的数字。
- 不改写结论、不换近义词、不替作者增删科学限定；自然化仅限不改变语义的语序/连接调整。
- 不在正文后追加来源表、核对表或自评表。
- 待核实项只写成开放问题，不写成研究缺陷或已证实的结论。

## 资源清单

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口与运行契约 |
| `scripts/spine.py` | 读题、材料解析、提纲/JSON/记录多源合并、角色分类、阴性结果合并、锚点与限定词记录 |
| `scripts/compose.py` | 四层直接综合、边界覆盖判定、层内补足与接地重排 |
| `scripts/verify.py` | V1–V5 五条不变量审计与表格检测 |
| `scripts/run.py` | 端到端流水线、逐字回退、`result.json` / `verification_report.json` 写回 |
| `scripts/selfcheck.py` | 16 项断言：中文合成示例、C03 形态多源示例、英文示例、V1–V5 植入缺陷反断言、缺输入/缺 `case_id` 降级、无退让词 |
| `references/evidence-spine-architecture.md` | 11 种语篇角色、四层结构与 V1–V5 判定规则 |
| `examples/synthetic/` | 中文合成示例 `SYN-DW01-01`（非官方固定案例） |
| `SUBMISSION.md` | 好任务 / 好作品 / 好效果说明 |
| `CHANGELOG.md` | 相对 v1.0.0-预防闸门（attempt 162839, 73.6667）的改进 |
| `README.md` | 安装、调用、复用、限制 |
| `GITHUB_URL.txt` | 公开作品链接 |
