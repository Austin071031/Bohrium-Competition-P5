# v1.1.0-四维闭环｜提交说明

## 提交

| Attempt ID | 挑战 ID | 提交时间（北京时间） | 状态（查询时） | 得分 | 查询命令 |
| --- | --- | --- | --- | --- | --- |
| 166317 | `challenge-f2630d48` | 2026-12-16 15:45 | 已出分（scored / final） | 90 | `playground status --attempt-id 166317 --json` |

本版本目录已写入 Attempt ID；后续成绩同步按此对应。

<!-- platform-verbatim attempt=166317 -->
status：scored
score：90
outcome：partial
resultsJson.harbor_status：scored
scoringState.state：final
scoringState.scoreIsFinal：true
scoringDetails.summary：Received and graded in full. Strong submission.
execLog：无
<!-- /platform-verbatim attempt=166317 -->


## 好任务

**适用对象与场景**：已有科研位图（流程图、机制图、技术路线图、文中示意图）上的文字修订与中英双语排版。它面向“正确文案已由输入给出”的任务：拼写/缩写/科学符号与单位修正、按确认词表中译或双语、长标题换行、阈值删除，以及必须同时满足语言版本、最小字号、双语顺序和非目标图形保真的交付。

**典型输入与期望产出**：`/input/original.png`、`task.md`、`case.json`、`capability_scope.json`、`font_rules.json`，可选 `terms.json`；运行环境另有 `environment/resources.yaml` 时用来识别平台声明的生图/VLM/OCR 工具。产出为 `figure.png`、逐条 `labels_check.json`、满足 `output_contract` 的 `result.json`。

**明确不处理**：不改画布尺寸、节点、箭头、颜色和图形关系；不做没有词表依据的自由翻译；不编造科学结论；不把模型生成的文字当作最终文字，也不在不核对的情况下接受模型改图。

**为什么值得做**：文字返修的失分点往往不是“画得不好”，而是错字/符号错、语言版本错、双语主副行失衡、为了塞进框删了限定语，或为了改标题误伤了相似的节点。把正确文案先固化成账本，再让像素服从账本，可以把这四类风险变成可复核的字段。

## 好作品

**入口与分工**：`SKILL.md` 是入口，规定语言锁、词表唯一真值、OCR 原子标签、字体规则、双语行栈、模型干净底片和核验口径；`scripts/ledger.py` 是唯一执行管线，提供 `inventory` / `scan` / `build` / `prompt` / `apply` / `verify` / `finish`；`references/ledger-rules.md` 记录规则与限制；`examples/minimal/` 是可运行的中英双语合成夹具（运行时才生成 PNG，包内不存图片）。

**相对 v1.0.0 的四维补齐**：

1. **语言/OCR**：`--ocr-lang auto` 在中英文源图上合并 `eng` 与 `chi_sim+eng` 两次 OCR；中文行保留，英文行以 `eng` 为准，跨语言重复行按重叠过滤。双语标签生成显式两行 `lines`，按 `font_rules.bilingual_order` 排序，副行按声明比例（默认 0.86）缩小，每行独立选字库。
2. **排版**：读取 `font_rules.min_font_size` 作为硬下限，读取 `line_spacing`；明显变长的标题强制平衡两行（中文在标点处优先断句，而不是从词中间切断）；`labels_check` 记录每行字体、字号、scale 和 `min_font_size_ok`。
3. **文字准确/不误伤**：OCR 先拆成原子标签段；整串 `--rewrite`/`--delete` 要求命中覆盖目标字符串至少 85%，短节点 `Feature Extraction` 不会因与标题 `Feature Extraction Pipeline` 相似而被连带改写；`--pair` 仍保持 token 级替换。
4. **生图模型**：读取 `environment/resources.yaml`；提供 `prompt --mode clean` 生成精确的“只去旧字、留干净底片”提示词。平台声明的生图工具可先做干净底片，再用 `apply --base` 上确定性字库重贴；`verify` 仍以原图为基准审计编辑区外像素。没有模型或底片不合规时自动回到纯确定性路径。VLM/视觉工具用于最终图稿的独立复核。

**关键判断规则**：中文题面不等于要翻成中文；语言版本按 `capability_scope`、`case`、`task.md` 的明确要求、默认保持原语言；词表是唯一翻译源，未命中就保持原文并标 `needs_confirmation`；一个 token 只改 token，整串 rewrite 才改整串；不删限定语，靠换行和受限缩字解决排版；无法定位就记入 `unmatched_requests`；`status` 只有全部完成才是 `success`。

**如何复用**：把新案例的 `original.png`、`case.json`、`task.md`、`font_rules.json`、`capability_scope.json` 放进 `/input`；按场景选 `--pair`、`--rewrite`、`--delete` 或 `--terms` 跑同一条命令。若 OCR 没命中，按 `ocr_lines.json` 补 box 到 `edit_plan.json` 再 `apply` / `verify`。需要生图模型时先运行 `prompt`，再用 `apply --base` 与 `verify` 审计干净底片。

## 好效果

**平台成绩**：父版 v1.0.0 在本账号的平台终分为 **97/100**；v1.1.0 平台终分为 **90/100**（scored / final），低于父版。v1.1.0 是据此补齐语言/OCR、双语行栈、字号规则、标题断行和误伤控制后的新版本。

**本地真实跑过的验证（全部为自建合成数据，不是官方隐藏案例）**：

| 验证 | 输入 | 实测结果 |
| --- | --- | --- |
| 中英双语词表 | `examples/minimal`（1100×680，6 个术语 + 1 个公式） | 6/6；每项两行、中文主行 + 英文副行（Arial / STHeiti，副行 0.86），`all_verified=true`，编辑区外改变像素 0 |
| 中文源图 OCR | 合成 1100×680 中文技术路线图（标题 + 3 个节点 + 阈值） | `chi_sim+eng` 定位标题/节点；长标题在冒号处断成两行；阈值删除；2/2，编辑区外 0 像素 |
| 原子标签防误伤 | 合成英文流程图，标题 `Feature Extraction Pipeline` 与节点 `Feature Extraction` 并存 | 长标题重写只改标题 1/1，节点未被连带改写；标题两行；编辑区外 0 像素 |
| 标题 + 阈值删除 | 合成英文图 | 长标题两行、`p < 0.05` 删除，2/2；编辑区外 0 像素 |
| 干净底片路径 | 用合成图在目标框内抹掉旧字，得到模拟 `model_plate.png` | `apply --base` 后 6/6，`edit_method=deterministic_ocr_ledger_retypeset_on_base`，`all_verified=true`，编辑区外 0 像素 |
| 输出契约 | 上述案例 | 均生成 `figure.png`、`labels_check.json`、`result.json`；`result.json` 含 `case_id` 与全部契约字段 |

**仍会失败或有限制**：本机未实际调用平台声明的生图模型/VLM，干净底片路径只做了模拟底片验证；模型若移动节点/箭头/颜色或印上新字，仍须用 VLM/OCR 复核并回到确定性路径。OCR 对希腊字母、上下标和极小字可能误读，`labels_check` 会如实给出 OCR advisory；词表外的翻译不会自动生成；强纹理/渐变背景上的局部插值有限，必要时需要干净底片或人工 box；系统缺少指定字体时只能回退到覆盖字符的替代字体并记录。中文源图转英文词表方向尚未作为主要支持路径；官方隐藏数据与平台最终分数不在本仓库内。
