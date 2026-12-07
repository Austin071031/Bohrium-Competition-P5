# v1.2.0-增益套用 提交记录

| 字段 | 值 |
| --- | --- |
| Attempt ID | 140602 |
| 挑战 ID | ppt-710fbc72 |
| 方向 | 使用增益 + 创新增益：听众时长收束、行距先于字号、同版式标题对齐 |
| 父版本 | v1.1.0-补齐主产物（attempt 140040，第五期终分 62.3333） |
| 本地 selftest 退出码 | 0 |
| 新夹具退出码 | 见下 |
| 状态 | 已出分（scored，final） |
| 得分 | 61 |
| 查询命令 | `playground status --attempt-id 140602 --json`（2026-12-07 10:50 北京时间查询一次） |
| model | Kimi (Moonshot AI) |
| harness | SciMaster |
| bundle sha256 | 3cfeaaa30fd53a6ec9fe7bb203d07edf5046f5981322220d0191228c96ebaf5a |

## 本版新增的三处（都改变 deck.pptx 正文 / 段落行距 / 标题坐标）

1. **听众与时长收束页内行数**：`brief_of` 读 `audience`/`listeners`/`minutes`/`duration` 与「N 分钟/听众/组会/同行/科普」；有分钟和页数时每页正文行数上限 `max(2, min(6, round(分钟/页数*2)))`，科普/非专业/public 再减 1（下限 2），组会/同行/expert 用原上限。`cap_page_lines` 在 `cap_plans` 之后、套模板之前，把超上限的行原样移入该页备注。无分钟且无听众不收束。实测 `brief`（audience/minutes/slide_count_requested/lines_per_slide_cap）写入 `slides.json` 与 `result.json`，读不到写 null 并在 `limits` 说明。
2. **先收行距再降字号**：`fit_lines` 先保持原字号按 1.35→1.20→1.05 试行距，选中行距写入段落 `a:lnSpc`（`spcPct`），仍放不下再走 90%/80% 字号，字号下限不变（标题 20pt/正文 14pt）。`change_log.json` 在 `font_steps` 旁增加 `spacing_steps`（形状、from、to）。原字号原行距已放得下的形状不改字号也不改行距。
3. **同一版式标题纵坐标对齐**：`align_titles` 在写出 pptx 前把同一版式漂移 >20000 EMU 的标题 `y` 收到该版式标题占位符的 `y`，只改幻灯片形状，不动母版/版式/主题；对齐后超出页面就放弃并记入 `change_log.json`，无漂移记 `title_align: []`。

记录性增强：`render_report.json` 增加 `pages[]`（slide_index、该页可见词在对应 PDF 页文本的覆盖比例、缺失词≤8、PNG 是否存在），实测非评分，不因个别词缺失改写正文。

## 覆盖表

| 行为 | 输出槽 | 判断 | 夹具 |
| --- | --- | --- | --- |
| 听众/时长收束页内行数 | deck.pptx 正文 + notes + result.json `brief` | 还没做对（父版不读分钟/听众） | 失败夹具：6 分钟、8 页、听众科普、一页 4 行正文。父版这页仍 4 行 exit 1；本版移 2 行进备注 exit 0 |
| 溢出先收行距再降字号 | deck.pptx 段落 `a:lnSpc` + change_log `spacing_steps` | 还没做对（父版先降字号） | 失败夹具：正文框在 1.35 放不下 2 行、1.20 放得下。父版字号 1800→1620、无 lnSpc exit 1；本版写 `a:lnSpc val="120000"`、字号不变 exit 0 |
| 同版式标题纵坐标对齐 | deck.pptx 标题 `a:off y` + change_log `title_align` | 还没做对（父版只记录不改） | 失败夹具：模板 content 版式标题 y 漂移到 900000。父版标题 y 仍 240000 exit 1；本版对齐到 900000 exit 0 |
| 主题/母版/版式字节、两个收率数字、图片 contain/noChangeAspect、表格数字、PDF/PNG | deck.pptx + 各记录 | 守成（父版已做对） | `python3 scripts/adapt_deck.py selftest`，父版与本版都 exit 0 |

「单独交过且降分」的六个单点（页码对齐 62.6667、空白模板实例化 66.3333、缺失占位符补齐 65.6667、图片版式继承 59.3333、媒体部件防撞 58、POTX 转演示稿 65）与「只移植原生表格」不并进本份、也不换名重交。

## 夹具退出码

| 夹具 | 父版（v1.1.0） | 本版（v1.2.0） |
| --- | --- | --- |
| 守成夹具 `python3 scripts/adapt_deck.py selftest` | 0 | 0 |
| 失败夹具一（听众/时长收束，`dev/fixture_brief.py`，EXAMPLE ONLY） | 1 | 0 |
| 失败夹具二（行距先于字号，`dev/fixture_spacing.py`，EXAMPLE ONLY） | 1 | 0 |
| 真实论文 EXAMPLE（`dev/fixture_paper.py`，EXAMPLE ONLY，不进包不进仓库） | —（对照） | 0 |

失败夹具与真实论文 EXAMPLE 只放在开发目录（本机 `/tmp`，本会话），不进提交包；真实论文 EXAMPLE 也不进仓库。

## 真实论文 EXAMPLE

- 论文：*Attention Is All You Need*，Vaswani et al., NeurIPS 2017，arXiv:1706.03762（公开 PDF，`https://arxiv.org/pdf/1706.03762`）。
- 模板文件：本会话用 `scripts/adapt_deck.py` 的 `build_package` 生成 `template.pptx`（仅开发夹具内，不进包、不进仓库），起始稿 `draft.pptx` 由该论文摘要原句构成。
- 对照结果：`brief` 四个字段有实测值（audience=expert、minutes=5、slide_count_requested=5、lines_per_slide_cap=2）；相对父版，「Results」页行数 3→2（收束），「Background/Method/Results/Conclusion」四页标题 y 240000→900000（对齐）。
- 材料不是平台的 3 个隐藏案例；本地通过不等于平台分数。

## 覆盖表依据（不写自我评分，不新增自评表）

评分由平台在同一案例上做公平对照。本份只提供可复算的页级记录：`brief`（听众/分钟/请求页数/每页行数上限）、`change_log.json` 的 `spacing_steps`/`title_align`、`render_report.json` 的 `pages[]`，规则边界与实测步骤写在这些 JSON 里。

## 平台回读（本版 140602）

- status=scored，resultsJson.harbor_status=scored，scoringState.scoreIsFinal=true，scoringState.state=final，终分 **61**。
- 相对父版本 140040（62.3333）下降 1.3333。按规则：本版不作为后续父版本，这三处改动也不得再单独重交。
- zeroReason：无（null）；execLog：空（0 字符）；harbor_errors: 0。
- contest_upload_quota：policy=contest-rounds-v5-20261203-bohr-dec-5，limit=5，used=3，refused=false，admitted_at=2026-12-04T02:12:14Z。
- 提交流程留痕：首次 `--bundle --raw-messages` 被平台校验拒绝（`bundle must contain exactly one native_trace file`），同一条记录 140602 已建好但包未上传；用 `--trace` 重新构建 bundle 得到 `native_trace/native_trace.jsonl`（恰好一份，等于本会话真实轨迹）并清洗后，以 `--attempt-id 140602 --bundle` 补传到同一条记录，未新建提交。

<!-- platform-verbatim attempt=140602 -->
scoringDetails.summary: "Received and graded in full. Solid — refine for a more complete and rigorous solution."
execLog: （空）
zeroReason: null

