# v1.2.0-模型主路账本兜底｜提交说明

## 提交

| Attempt ID | 挑战 ID | 提交时间（北京时间） | 状态（提交时） | 得分 | 查询命令 |
| --- | --- | --- | --- | --- | --- |
| 168460 | `challenge-f2630d48` | 2026-12-18 10:07 | submitted；scoringState=queued；scoreIsFinal=false | —（排队中） | `playground status --attempt-id 168460 --json` |

本版本目录已写入 Attempt ID；后续成绩同步按此对应。

## 好任务

**适用对象与场景**：已有科研位图上的文字修订与中英双语排版，且需要**指导 AI 调用生图/改图模型**完成改图、再独立核验与修复的任务：错字/缩写/符号/单位修正、按确认词表中译或双语、长标签换行、阈值删除，同时保持语言版本、字体规则与非目标图形保真。

**典型输入与期望产出**：`/input/original.png`、`task.md`、`case.json`、`capability_scope.json`、`font_rules.json`、可选 `terms.json`；`environment/resources.yaml` 声明生图/VLM/OCR 工具。产出 `figure.png`、`labels_check.json`、满足 `output_contract` 的 `result.json`。

**明确不处理**：不从零重绘图形；不编造科学结论；不做词表外自由翻译；不在未审计的情况下接受模型改图。

**为什么值得做**：题面要求 Skill 指导 AI 调用生图模型；纯确定性重贴虽稳但放弃了模型对复杂背景/排版的能力，而纯模型又易改坏非目标图形。把“模型主路 + 独立审计 + 确定性账本修复”组合，能同时拿到模型的表现力与账本的可核验性。

## 好作品

**入口与分工**：`SKILL.md` 规定五步闭环与语言锁；`scripts/ledger.py` 提供 `inventory/build/prompt/model-check/apply/verify/finish`；`references/ledger-rules.md` 记录规则与限制；`examples/minimal/` 为中英双语合成夹具。

**主要步骤**：inventory 读全部输入与 resources → build 锁定 edit_plan（OCR 定位、原子拆行、双语行栈）→ prompt 生成盒级精确指令 → 调用声明的生图/改图模型产出 figure.png → model-check 独立审计（画布/编辑区外像素/逐标签 OCR/语言）→ 合格则 finish，不合格用 apply（可选 --base 干净底片）+ verify 确定性修复 → finish 按契约交付。

**关键判断规则**：语言版本按 capability_scope→case→task→preserve；词表只对 zh/bilingual 生效；整串 rewrite/delete 优先完整命中、无完整命中回退宽松命中（不丢定位、不误伤短节点）；不删限定语；min_font_size/overflow 仅建议记录不硬失败；模型产图必须过独立审计否则修复。

**如何复用**：新案例放入 /input；按场景选 --pair/--rewrite/--delete/--terms；有模型走 prompt→model-check，无模型或审计失败走 apply→verify。

## 好效果

**平台成绩脉络**：父版 v1.0.0=97；v1.1.0=90（收紧闸门导致回退）；本版恢复父版语义并加模型主路，平台终分待评测。

**本地真实跑过的验证（全部自建合成数据，非官方隐藏案例）**：

| 验证 | 输入 | 实测 |
| --- | --- | --- |
| 中英双语词表 | examples/minimal 1100×680 | 6/6，两行逐行字体/副行0.86，all_verified=true，编辑区外0 |
| en 含词表不误译/不误伤 | 同图 --pair/--rewrite/--delete --language en | 3/3；英文标签未被词表误译；长标题只改标题不伤短节点；编辑区外0 |
| 中文源图 | 合成中文技术路线图 --ocr-lang chi_sim+eng | 2/2（长标题+阈值删除），编辑区外0 |
| 干净底片 | 模拟 model_plate.png + apply --base | 6/6，edit_method=..._on_base，编辑区外0 |
| model-check 接受 | 合格产图 | all_verified=true，edit_method=image_edit_model |
| model-check 拒绝 | 移动编辑区外图形线条 | all_verified=false，outside=426 → 触发确定性修复 |

**仍会失败或有限制**：本机未实际调用平台生图/VLM，模型路径以模拟产图验证审计逻辑；复杂照片/热力图背景需干净底片或人工 box；旋转/竖排/重叠文字需人工 box；缺字体回退并记录；OCR 对希腊字母/上下标仅建议。官方隐藏数据与平台终分不在本仓库内。
