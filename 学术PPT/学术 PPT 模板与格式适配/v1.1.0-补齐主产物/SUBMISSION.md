# v1.1.0-补齐主产物 提交记录

| 字段 | 值 |
| --- | --- |
| Attempt ID | 140040 |
| 挑战 ID | ppt-710fbc72 |
| 方向 | 补齐主产物：原生表格移植 |
| 父版本 | v1.0.1-打包修复（attempt 138978，第五期终分 62.3333；与 74063 字节同源） |
| 源提交 | be36a0197097e7f8e313f7edb0154d11be8acaad |
| 本地 selftest 退出码 | 0 |
| 状态 | 已出分（scored，final） |
| 得分 | 62.3333 |
| 查询命令 | `playground status --attempt-id 140040 --json`（2026-12-07 10:50 北京时间查询一次） |
| model | Kimi (Moonshot AI) |
| harness | SciMaster |

## 覆盖表（判断列依据主产物与终分，非平台分项分）

| 行为（content 点名的主产物/输出槽） | 输出槽 | 判断 | 依据 |
| --- | --- | --- | --- |
| 可编辑演示文件（模板母版/版式/主题字节继承） | deck.pptx | 父版本已经做对 | selftest 断言主题/母版/版式字节不变，exit 0 |
| 页级证据映射（每页 file:locator） | evidence_map.json | 父版本已经做对 | selftest 断言 evidence_map_path 非空，exit 0 |
| 讲稿/备注（溢出进备注） | speaker_notes.md | 父版本已经做对 | selftest 断言 notes_path 非空、溢出进备注，exit 0 |
| 渲染与版本记录（真实 PDF/PNG 预览） | render_report.json + deck.pdf/preview-*.png | 父版本已经做对 | selftest 断言 PDF %PDF、PNG 存在，exit 0 |
| result.json（output_contract 字段 + case_id） | result.json | 父版本已经做对 | selftest 断言 6 契约字段全非空，exit 0 |
| 图表引用：原生表格（表）数据保留 | deck.pptx 内「表」数据 | 还没做对 | 失败夹具 exit 1（父版丢弃 a:tbl 与表内数字） |

「单独交过且降分」的六个单点（页码、空白模板、占位符、图片继承、媒体防撞、POTX，58–66.33）不并进。

## 本版新进行为：原生表格移植

1. **输入槽**（from content Runtime contract）：`/input/case.json` + `task.md` + 案例材料；起始稿为实际 pptx，含 `<p:graphicFrame>` 内的原生表格 `a:tbl`。夹具用同格式 pptx，不用定制的纯 markdown。
2. **输出槽**（题面点名主产物）：`deck.pptx` 的「图表/表」数据——题面要求「图表引用」「图表是否与数据对应」。
3. **失败夹具**：含原生表格（表内唯一数字 0.427）的起始稿。父版运行后 `a:tbl` 与 0.427 都不在输出，断言命令退出码 1。夹具标明示例，不进包。
4. **守成夹具**：父版已做对的同格式示例（现有 selftest 三用例：主题/母版/版式字节、两个收率数字、图片 contain/noChangeAspect、PDF/PNG）。改动后这些输出槽不变，退出码仍 0。
5. **使用者少做的一步**：研究者演示时不再需要把起始稿里的数据表手工重新粘贴回幻灯片。

## 夹具退出码

| 夹具 | 父版（v1.0.1） | 本版（v1.1.0） |
| --- | --- | --- |
| 失败夹具（原生表格保留） | 1 | 0 |
| 守成夹具（`python3 scripts/adapt_deck.py selftest`） | 0 | 0 |

## 平台回读（父版 138978）

- status=scored，harbor_status=scored，scoreIsFinal=true，state=final，终分 62.3333。
- scoringDetails.summary：`Received and graded in full. Solid — refine for a more complete and rigorous solution.`（原文归档于 v1.0.1-打包修复/SUBMISSION.md，评语不用于决定本版改动。）

## 平台回读（本版 140040）

- status=scored，resultsJson.harbor_status=scored，scoringState.scoreIsFinal=true，scoringState.state=final，终分 62.3333。
- 相对父版 138978（62.3333）涨幅为 0（<3）。按规则：本版不得再作为后续父版本，原生表格移植这一处也不得再单独重交。
- zeroReason：无（null）；execLog：空（0 字符）。

<!-- platform-verbatim attempt=140040 -->
scoringDetails.summary: "Received and graded in full. Solid — refine for a more complete and rigorous solution."
execLog: （空）
zeroReason: null

