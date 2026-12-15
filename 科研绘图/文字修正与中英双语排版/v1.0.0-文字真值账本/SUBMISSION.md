# v1.0.0-文字真值账本｜提交说明

## 好任务

**适用对象与场景**：已有科研位图（流程图、机制图、技术路线图、文中示意图）上的文字修订。它面向的是“文案已经由输入给出、只需要把错误/旧版标签换成正确版本”的任务：拼写与缩写错误、科学符号与单位、给定词表的中英转换或双语、长标签，以及删除阈值等冗余标注。

**典型输入与期望产出**：`/input/original.png`、`task.md`、`case.json`、`capability_scope.json`、`font_rules.json`，可选 `terms.json`。产出为 `figure.png`、逐条 `labels_check.json`、满足 `output_contract` 的 `result.json`。

**明确不处理**：不改画布、节点、箭头、颜色和图形关系；不做没有词表依据的自由翻译；不编造科学结论；不在复杂照片/热力图背景上凭空补画。

**为什么值得做**：这类返修的失分点往往不是“画得不好”，而是“字写错了/语言版本错了/为了塞进框删了限定语”。把正确文案先固化成账本，再让像素服从文案，可以把文字准确性、语言版本和可核验性从主观判断变成可复算的结果。

## 好作品

**入口与分工**：`SKILL.md` 是入口，规定语言锁、词表唯一真值、运行契约和核验口径；`scripts/ledger.py` 是唯一执行管线；`references/ledger-rules.md` 记录词表解析、场景命令、OCR 兜底和核验语义；`examples/minimal/` 是纯文本合成示例，运行时才在临时目录生成 PNG。

**主要步骤**：`inventory` 读全部输入并锁定目标语言 → 人工或 `--auto-task` 把请求转成 `--pair` / `--rewrite` / `--delete` / `--terms` → OCR 在多个尺度、PSM 和重叠瓦片上定位标签，按几何拆开被合并的流程图行 → 构造 `edit_plan.json` → `apply` 只擦除文字色轴上的旧墨、按边缘插值重建背景、用真实字库按测量字号与基线重贴 → `verify` 逐项核对字面 Unicode、字库覆盖、新墨、语言、编辑区外像素与删除残墨 → `finish` 按契约写出三件产物。

**关键判断规则**：中文 prompt 不等于要翻成中文；语言版本按 capability_scope、case、task 的明确要求、默认保持原语言的优先级判断；词表是唯一翻译源，未命中就保持原文并标 `needs_confirmation`；一个 token 只改 token，整串 rewrite 才改整串；不删限定语，靠换行和受限缩字解决排版；无法定位就记入 `unmatched_requests`，不能静默丢请求；`status` 只有全部完成才是 `success`。

**如何复用**：把新案例的 `original.png`、`case.json`、`task.md`、`font_rules.json`、`capability_scope.json` 放进 `/input`；按场景选 `--pair`、`--rewrite`、`--delete` 或 `--terms` 跑同一条命令。若 OCR 没命中，按 `ocr_lines.json` 补 box 到 `edit_plan.json` 再 `apply` / `verify`。

## 好效果

**本地真实跑过的验证（全部为自建合成数据，不是官方隐藏案例）**：

| 验证 | 输入 | 实测结果 |
| --- | --- | --- |
| 词表转中文 | `examples/minimal`（1100×680 英文流程图，6 个术语 + 1 个公式） | 6/6 标签替换，公式 `p < 0.05` 标记 `formula_or_number` 保持不变；`changed_pixels_outside_edits = 0`，`all_verified = true` |
| 定点错字 | 合成英文 RA 图，`MAPs` 同时出现在标题和节点 | 2/2 处 `MAPs→MMPs`，`ocr_readback` 为 `MMPs`，编辑区外 0 像素改变 |
| 长标题 + 删除 | 合成英文图，旧短标题改为长标题并删 `p < 0.05` | 2/2；长标题被排成两行，删除区域重建为背景，`changed_pixels_outside_edits = 0` |
| 输出契约 | 上述案例 | 均生成 `figure.png`、`labels_check.json`、`result.json`；`result.json` 含 `case_id` 与全部契约字段 |

**仍会失败或有限制**：OCR 对希腊字母、上下标和极小字可能误读，`labels_check` 会如实给出 OCR advisory，不把它当唯一真值；词表外的翻译不会自动生成；强纹理/渐变背景上的修补只能做局部插值，必要时需要干净底图或人工 box；系统缺少指定字体时只能回退到覆盖字符的替代字体并记录，不能保证与原图完全同形。官方隐藏数据、平台在线模型和最终分数不在本仓库内，本说明不声称任何平台分数。
