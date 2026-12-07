# v1.4.0-保真主线 提交记录

| 字段 | 值 |
| --- | --- |
| Attempt ID | **149748** |
| 挑战 ID | ppt-710fbc72 |
| 赛道/题目 | 学术PPT / 学术 PPT 模板与格式适配 |
| 方向 | 保真叙事重组：原文顺序均分消灭空壳补页 + 标题逐字取自原文；零模型请求 |
| 评分父本与代码父本 | **v1.1.0-补齐主产物**（attempt 140040，第五期最高终分 **62.3333**）；整份代码复制自它，是唯一底稿 |
| 明确不采用的底稿 | v1.2.0-增益套用（61）、v1.3.0-内容编译（55.6667）的代码一律不做底稿 |
| 本地 selftest 退出码 | v1.1.0=0，v1.4.0=0 |
| 开发夹具 | 30/30 断言 PASS（F1–F6 + 真实论文 EXAMPLE），harness 退出码 0 |
| GitHub 附加分 | 否（默认；仓库保持私有，未放 `GITHUB_URL.txt`，未新建公开镜像） |
| 状态 | 已出分（scored / final，scoreIsFinal=true，harbor_errors=0） |
| 终分 | **57.6667**（harbor_score=57.666667，harbor_reward=0.57666667） |
| 相对父本 | 比代码父本 v1.1.0（62.3333）低 4.6666；比 v1.3.0（55.6667）高 2.0 |
| 评委评语 | "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution." |
| 查询命令 | `playground status --attempt-id 149748 --json`（2026-12-07 21:43 北京时间查询一次） |
| bundle sha256 | 7bc3e5ab36d4b61911d023fe42aab1ae7b3fc665dc26544e2d33dee47c3c4fb8 |
| bundle bytes / entries | 875298 / 23（其中 `outputs/` 技能包 12 文件） |
| native_trace sha256 | 848a155aab040706da1f634d12fd6ee5c624150519c517e123da85f0a62ba746 |
| 提交时间 | 2026-12-07T06:49:57Z（北京时间 14:49:57） |
| 额度 | 策略 `contest-rounds-v5-20261203-bohr-dec-5`，limit=5，used=5，refused=false |

## 题面原文抄录（`GET https://play.bohrium.com/api/challenges/ppt-710fbc72` 的 `content`）

> 开工第一步按题面要求直接拉 `content` 字段原文，未读 `abstract`、未读网页摘要、未用提示词转述代替原文。以下为原文抄录要点（全文另存本会话工作区）。

### 分值表（原题满分 100 分，GitHub 公开作品链接额外最高 +5）

| 评分维度 | 分值 | 评分点及分值 | 考察内容（原文） |
| --- | --- | --- | --- |
| 实际效果 | 40 分 | 任务完成度 15 分；结果正确性 15 分；结果完整性 5 分；结果可核验性 5 分 | 是否把源论文与图表真正套进指定模板；页内文字、数字、图号与源材料是否一致，母版与版式继承是否真实发生；是否覆盖封面到结论的主要页类型；源文件、模板、导出件与逐页偏差记录能否支撑独立复跑 |
| 使用增益 | 25 分 | 质量增益 15 分；效率增益 5 分；增益可验证性 5 分 | 相同输入/模板/导出环境下相比基础 Agent 是否提升；是否减少排版耗时与人工核对；是否通过公平对照证明改善 |
| 创新增益 | 15 分 | 新增能力 5 分；方法改进 5 分；创新证据 5 分 | 是否形成基础 Agent 或现成工具不具备的能力；映射/字号/缩放/批量校验是否带来实质改进；是否证明边界与价值 |
| 可靠体验 | 10 分 | 调用与易用性 3 分；运行稳定性 4 分；异常处理 3 分 | 能否正确触发并完成一次“论文+模板→pptx+PDF”；不同模板/页数/字体/重复运行下能否持续产出；对缺版式、缺占位符、溢出、字体缺失、图表失效、导出失败的处置 |
| 生态贡献 | 10 分 | 文档完整性 3 分；资源可复用性 4 分；分享推广价值 3 分 | 模板准备规范/参数/导出/字体/限制/维护是否齐全；作品本体、适配层、页级金标准、检查脚本能否复用；是否沉淀可分享案例与规则 |

原文关键约束：「质量与增益以平台固定案例、基础 Agent/Skill Agent 对照结果和可核验记录为依据；文字自述不能替代实际运行证据。」

### 输出契约（题面「Skill 运行后的输出要求」+ Harbor Runtime contract 原文要点）

- 可编辑演示文件：页级结构、主张、图表、讲稿/备注和模板结果。
- 页级证据映射：每页内容对应论文图、表、章节或数据；引用准确，未改写事实。
- 渲染与版本记录：源文件、导出件、字体/模板和修改记录；可打开、播放、编辑并复核。
- 评测器把 Skill 装到 `/skills/weekly-skill`，用官方 DeepSeek Harness 跑每个固定案例。输入 `/input/case.json` 与 `task.md`；PDF 给真实文件、无预抽取文本层；产物在 `/app/output`，`result.json` 带全部 `output_contract` 字段与 `case_id`；工作目录 `/app/work`。
- 「Include honest status, sources, uncertainty and change records.」「A partial result must identify its limits.」「Do not fabricate missing software state or scientific data.」
- 「Technical file checks do not certify presentation science or quality.」

### 预算与文件上限（原文）

- Execution budget: **64 model requests, 900 seconds, 16384 tokens per response including reasoning**；三案例三重复。
- Skill resources: **at most 50 UTF-8 text files, 500KB each and 2MB total, no symlinks**。
- `scoring.strategy = human_review_only`（API 核验）：评委把加载 Skill 的产物与固定白板对照打分。

## 本版改动（相对代码父本 v1.1.0，只有两类）

### 第一类：保真叙事重组（唯一改动 deck 内容的下注）

替换 `plans_from_sources` 的分组装页逻辑，其余函数签名与引擎路径不变：

1. **保持原文顺序。** 句子按材料中出现顺序排列（`collect_sources` 的 path+locator 顺序），不按角色重排。角色仍逐句标注，写进每页 `notes` 与 `evidence_map`；每页 notes 首句列出该页句子的结构角色，四要素逐页可查；全册缺失的要素如实写进 `uncertainty`（EXAMPLE 中 Limits/Conclusion 缺失即为实例），不为凑要素编造。
2. **按页数均分，消灭补页。** 目标页数 $N$ = `slide_bounds` 的 exact；只有 max 时取 $\min(\text{max}-1, M)$（上限不是下限，绝不为凑 max 补空页）；无上限时按 3 句/页自然页数。内容页 $N-1$，$M$ 句按前余后均分配，**单页句子数硬上限 4**，超出的原句进该页备注与证据映射。**只有 $M<N-1$ 才允许 gap 页**，文案与 v1.1.0 的诚实口径一致。
3. **标题逐字取自原文。** 优先级：(a) 该页首句所属材料小节标题（markdown `#`/`##`；PDF 的编号小节头或「摘要/引言/方法/结果/讨论/结论/Abstract/Introduction/…」整行，整行 ≤60 字符且不以句末标点结尾）；(b) 首句前 20 字（zh）/前 48 字（en）逐字截断，截到最近的子句分隔符，截段 ≥8 字（zh）/≥4 词（en），不以虚词或标点收尾；(c) 都不满足才退回角色标签。标题与正文同过数字守卫。
4. **封面用真实论文标题**（沿用 `paper_title`），作者/出处写该页 notes，不新造。
5. **图表页标题用原文图注逐字句**；图号引用与图片放置保持 v1.1.0 的绑定逻辑不变。
6. **讲稿加确定性过渡句**：每页 notes 首句为「这一页接着原文顺序往下讲，覆盖〈结构角色〉；先给原句，再给定位。」只引用结构角色，无事实无数字，随后是该页原句与 `file:locator`。
7. **页上文字仍只允许逐字原句**：v1.1.0 的 contiguous source text 约束原样保留，不引入 v1.3.0 的转述放宽；放不下的行仍按 v1.1.0 逻辑进备注。

### 第二类：只进 JSON、不改 deck 内容的记录增补（从 v1.2.0 挑选）

- `brief`（audience/minutes/slide_count_requested）实测写入 `slides.json`/`result.json`，**只记录，不收束任何行**。
- `render_report.json` 增加 `pages[]`（slide_index、该页可见词在对应 PDF 页文本的覆盖比例、缺失词 ≤8、PNG 是否存在）与 `role_coverage`（全册六类要素出现/缺失），实测非评分。
- `write_zip` 用固定时间戳（1980-01-01），同一输入三次运行 `deck.pptx` 字节一致。

**明确不做**：不引入 v1.2.0 的行数收束/行距阶梯/标题坐标对齐，不引入 v1.3.0 的 prepare/compile/`slide_plan` 双阶段与转述放宽、OCR 全页改动，不做第四期六个版式单点，不改「材料没有更多原句」的诚实兜底语义。

### 对冲说明（改按原文顺序不等于放弃主线提取）

角色仍逐句标注并写进 notes 与 `evidence_map`，问题/方法/结果/限制四要素在逐页可查的记录层继续成立；主线由原文自身的章节顺序承载，notes 的结构性过渡句显式串起。页级主张（标题）、证据定位、讲解顺序全部由脚本确定性产出并留痕，不是把文本倒进模板。

## 归因表（判断列：无确定证据的一律写「推断」）

| # | 现象 | 归因 | 判断 |
| --- | --- | --- | --- |
| 1 | v1.3.0 内容编译 55.6667（−6.67），评语四次中唯一改变：「Partial credit — push your agent for a more complete, **genuinely-derived** solution」 | 两个设计叠加：(a) 把「页上文字必须是原文逐字句」放宽为「允许转述」，评委对照原文看到非逐字内容；(b) 内容质量依赖运行时 Agent 读材料写 `slide_plan.json`，写坏或校验失败后的产物不如确定性兜底 | 推断（主因） |
| 2 | v1.2.0 增益套用 61（−1.33） | `cap_page_lines` 按 分钟/页数 收束行数，把放得下的内容赶进备注，页内证据变少 | 推断 |
| 3 | v1.1.0 表格移植 +0 | 版式层单点对总分无影响；第四期六个版式单点（58–66.33）全部低于其父本，同向证据 | 已证（版式层不是杠杆） |
| 4 | v1.2.0 把 brief/spacing_steps/title_align 写进 JSON，分数没涨 | 题面：「质量与增益以平台固定案例、基础 Agent/Skill Agent 对照结果和可核验记录为依据；文字自述不能替代实际运行证据。」记录支撑可核验性，增益看 deck 本身 | 已证 |
| 5 | 62.3333 出现两次且逐分相同 | 评分对同一包高度确定；61、55.6667 是真实扣分 | 事实 |

综合五次教训：唯一从未扣分的资产是 v1.1.0 引擎本体（模板字节继承 + 逐字原句 + 证据映射 + 渲染记录）。本版不再「往上加」，只把评委看得到的两个硬伤（空壳补页、叙述顺序被打乱且标题是角色标签）用确定性、逐字保真的手段修掉。

## 评分点包围表（每行写清「评委在产物里能看到什么」，不写自评分数）

| 评分点（分值） | 本版主产物差异 | 验证夹具 |
| --- | --- | --- |
| 实际效果·任务完成度 15 | 无空壳补页；每页有真实原句；标题是原文小节/首句而非角色标签 | F2/F3/EXAMPLE |
| 实际效果·结果正确性 15 | 页上文字与数字全部逐字来自材料（v1.1.0 守卫保留，标题同检）；母版/版式/主题字节继承 | selftest/F4 |
| 实际效果·结果完整性 5 | 封面→结论按原文顺序覆盖；六类要素逐页可查（缺失要素如实入 uncertainty） | F2/EXAMPLE |
| 实际效果·结果可核验性 5 | `evidence_map` file:locator、change_log、`render_report.pages[]`、确定性字节 | F6 |
| 使用增益·质量增益 15 | 对照基础 Agent：模板字节继承 + 原文主线叙事 + 零空页，deck 可见差异 | EXAMPLE 对照父本 |
| 使用增益·效率增益 5 | 一条 `run` 出整册，**零必需模型请求**；记录免人工逐页核对 | 预算夹具 |
| 使用增益·增益可验证性 5 | 同输入三次字节一致；平台同案例对照由组织方做 | F6 |
| 创新增益·新增能力 5 | 无 LLM 依赖的原文结构感知分页（字节继承 + 叙事同时成立） | F2/F3 |
| 创新增益·方法改进 5 | 原文顺序均分算法替代角色分桶 + 补页；contain/noChangeAspect；批量一致性校验 | F2 |
| 创新增益·创新证据 5 | 分布规则、退回条件、边界写进 change_log/render_report，实测非自述 | F2/F6 |
| 可靠体验·调用易用 3 | SKILL.md 一条命令 + 编号三步；中文触发词 | 文档检查 |
| 可靠体验·运行稳定 4 | 确定性输出；缺模板/缺占位符/扫描件各有兜底 | F4/F5 |
| 可靠体验·异常处理 3 | 各异常路径 limits 诚实记录，退出码语义不变 | F5 |
| 生态贡献·文档完整 3 | README 含模板准备/参数/导出/字体/限制/维护 | 文档检查 |
| 生态贡献·资源可复用 4 | 版式规则、result schema、示例可独立复用 | 文档检查 |
| 生态贡献·分享推广 3 | `examples/mini` 标明 EXAMPLE ONLY | 文档检查 |

使用增益与创新增益由平台在同一案例上对照两种 Agent 判定，技能只提供可复算记录；**不写「相对基础 Agent 高多少分」、不新增增益对照表/自评分数文件**。

## 引擎不变量（从 v1.1.0 继承，一条不改）

主题/母版/版式/`p:sldSz` 字节不变；新页克隆模板最近版式，每页保留版式关系；占位符原地替换；图片 contain + `noChangeAspect`，不拉伸不重画，SVG 引用不光栅化；起始稿原生表格 `a:tbl` 与图表 graphicFrame 原样移植（行/列/数字保留）；页脚/日期/页码占位符每页不动；字号阶梯 100%/90%/80%，下限标题 20pt、正文 14pt，放不下的行进备注；缺正文占位符 → 一个后备文本框（主题 Latin+EA 字体、高对比主题色对），不改主题部件；先写 pptx 再尽力导出 PDF/PNG，导出失败 `status=partial`、退出码 0、limits 记原因；`evidence_map` 带 file:locator；`result.json` 带 case_id 与全部 output_contract 字段，对不上的写 null 并在 uncertainty 说明，不留 FILL；`finalize` 数字守卫还原不变。

## SKILL.md 工作流（评测器里的 Agent 读这个，故意压到最短）

frontmatter `name: academic-ppt-template` 不变；description 含中文触发词（学术 PPT 模板、格式适配、模板 pptx + 论文/起始稿、可编辑 pptx + PDF/PNG 预览）。正文工作流三步：① 跑 `run`（产物已完整落盘）；② 读 `check_report.json`，errors 为空即结束、不改任何内容；③ errors 非空才跑 `finalize`，仍非空就如实保留 partial，绝不手改 XML、绝不编数字。明确写进 SKILL.md：**不需要 Agent 起草任何页内容**，页上文字由脚本从材料逐字组织，Agent 手写正文只会降低保真度。

## 夹具（全部 EXAMPLE ONLY，放开发目录 `dev-fixtures/`，不进提交包、不进仓库）

夹具用题面格式（`case.json` + `task.md` + 真实材料文件 + 生成的真实母版/版式 pptx）。harness 对每个夹具分别运行 v1.1.0 与 v1.4.0，共 30 条断言，退出码 0。

| 夹具 | 断言要点 | v1.1.0 结果 | v1.4.0 结果 |
| --- | --- | --- | --- |
| 守成 selftest `python3 scripts/adapt_deck.py selftest` | 主题/母版/版式字节、两个收率数字、contain/noChangeAspect、表格数字 0.427、PDF/PNG | 退出 0 | 退出 0 |
| F1 守成（材料充足、页数自然） | 页数相同（7=7）；句子集合与会话/文件定位完全相同（18 句）；无 gap 页；3 张图片部件一致；主题字节不变；PDF/PNG 成功 | 退出 0 | 退出 0，status=success |
| F2 失败（exact=6，材料 9 句） | 「无 gap 页且每页 ≥1 句原句且原文顺序」 | **2 个「材料没有更多原句」空壳页（严格判定失败）** | 6 页全有真实原句，2/2/2/2/1，≤4 句/页，证据顺序=材料顺序，退出 0 |
| F3 失败（标题取自原文） | 「内容页标题 ∉ 角色标签集 且为材料原文子串」 | 标题为角色标签（问题/结果/限制/结论，判定失败） | 标题 `催化剂制备`、`收率结果`，逐字在材料中，退出 0 |
| F4 起始稿守成（原生表格/图片） | `a:tbl`、`0.427`、contain/noChangeAspect、主题字节不变、3 页 | 退出 0 | 退出 0 |
| F5 扫描 PDF（无文本层） | OCR 路径、来源与 uncertainty 诚实、deck 仍产出 | 退出 0 | 退出 0 |
| F6 确定性 | 同一输入连跑 3 次 `deck.pptx` sha256 相等 | — | 3/3 一致，退出 0 |
| 真实论文 EXAMPLE | 无「材料没有更多原句」页；标题为原文小节/首句；原文顺序；数字逐字在源；PDF/PNG | 11/11 内容页标题为角色标签 | 12 页无 gap；标题 9/11 逐字原文 + 2 个文档化的角色兜底；证据顺序=论文顺序；`check_report.errors` 空；PDF/PNG 成功 |
| 预算夹具 | `run` 全程零模型请求；不含导出 ≤60 秒；三重复字节一致 | — | 真实论文端到端 3.0 秒（含导出），零模型请求，3 次字节一致 |

任一 selftest 从 0 变非 0、任一守成夹具被破坏、或 EXAMPLE 上本版与父本看不出 deck.pptx 内容差异，即停不提交。本次全绿。

### 本地测试环境说明

- 本机原本没有 LibreOffice/poppler/tesseract，本会话用 Homebrew 装 LibreOffice 26.8.3、用 conda-forge 装 poppler（pdftotext/pdftoppm）与 tesseract，用于本地真实渲染/抽取验证；平台 Harbor 预装同类工具。
- 平台 Linux 与本地 macOS 的 `soffice`/`pdftoppm` 路径解析由 `shutil.which` 处理，脚本不写死路径。

## 真实论文 EXAMPLE

- 论文：*Attention Is All You Need*，Vaswani et al., NeurIPS 2017，arXiv:1706.03762（公开 PDF，`https://arxiv.org/pdf/1706.03762`，本会话下载 2215244 字节）。
- 模板文件：本会话用 `scripts/adapt_deck.py` 的 `build_package` 生成的 `template.pptx`（真实母版/版式/主题，仅存在于开发夹具，不进包、不进仓库）。
- `case.json`：`slide_count=12`、`minutes=12`、`language=en`、`title=Attention Is All You Need`、`authors=Vaswani et al., arXiv:1706.03762`、完整 `output_contract`。
- 对照结果（可见差异）：本版 12 页无空壳页；内容页标题为论文小节/首句逐字（如 `1   Introduction`、`5     Training`、`6         Results`）；证据顺序=论文出现顺序；`check_report.errors` 为空；PDF/PNG 导出成功；`uncertainty` 诚实写出 Limits/Conclusion 两类要素全册未出现。父本 v1.1.0 同输入 11/11 内容页标题为角色标签（Question/Results）。
- 材料不是平台的 3 个隐藏案例；本地通过不等于平台分数。

## 出分与诚实边界

- 出分机制已验证：包形状与已出分三次的 v1.0.1/v1.1.0 形状一致（UTF-8 文本落 `/app/submission`，`outputs/SKILL.md` 在根，一条运行命令契约）。native_trace 补传路径 140602 走通过。
- **分数无人能保证**，评委整体对照只回总分。本版的提分逻辑是把评委评语里唯一点名的两个问题（"more complete"、"genuinely-derived"）用确定性手段修掉；地板由 F1/selftest 锁定在 v1.1.0 行为，下注由 F2/F3 证明 deck.pptx 可见差异。
- 不写增益对照表/自评分数/「相对基础 Agent 高 X 分」；文字自述不替代运行证据。

## 平台回读（attempt 149748）

提交流程留痕：版本目录先以 `git -c http.extraHeader`（令牌只走当次请求头，不进 remote/git config/仓库文件/提交说明）推送 main（首次被 remote 新提交拒绝，`fetch` + `rebase origin/main` 后推送成功，commit `5f61a03`）。清洗后 bundle 以 `playground submit --challenge-id ppt-710fbc72 --bundle build/final.zip --raw-messages build/native_trace.jsonl` **一次提交成功**，未触发「bundle must contain exactly one native_trace file」拒绝（bundle 以 `--trace` 重建，`native_trace/` 恰好一份），无需 `--attempt-id` 补传。attempt id 149748 取自首次输出，未重跑 submit、未打 /score。

当前状态：`submitted` / `bundle_response.status=queued`（`scoringState.state=queued`、`scoreIsFinal=false`）。排队中的 score:0 不是成绩，不为它再交一版。

<!-- platform-verbatim attempt=149748 -->
submit response:
  status: submitted
  attempt_id: 149748
  createdAt: 2026-12-07T06:49:57+00:00
  status: submitted
  scoringState.state: queued
  scoringState.scoreIsFinal: false
  scoringQueue.stage: awaiting_receipt
  bundle_response.status: queued
  bundle_response.job_id: 120037
  bundle.sha256: 7bc3e5ab36d4b61911d023fe42aab1ae7b3fc665dc26544e2d33dee47c3c4fb8
  bundle.bytes: 875298
  bundle.entries: 23
  native_trace.sha256: 848a155aab040706da1f634d12fd6ee5c624150519c517e123da85f0a62ba746
  native_trace.bytes: 671840
  manifest.provenance.model: deepseek-v4.1-flash-1017 (declared)
  manifest.provenance.harness: dsh (declared)
  contest_upload_quota: policy=contest-rounds-v5-20261203-bohr-dec-5 limit=5 used=5 refused=false
  execLog: null
  zeroReason: null


出分回读（同一条记录 149748，2026-12-07 21:43 北京时间 `playground status --attempt-id 149748 --json` 查一次，未轮询）：

```
status: scored
score: 57.6667
execStatus: completed
outcome: partial
resultsJson.harbor_status: scored
resultsJson.harbor_errors: 0
resultsJson.harbor_score: 57.666667
resultsJson.harbor_reward: 0.57666667
resultsJson.scored_by: playground-worker/harbor-lbg
scoringState.state: final
scoringState.scoreIsFinal: true
scoringState.scoreMax: 100
scoringDetails.gradable: true
scoringDetails.source: harbor_worker
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
execLog: null
```

出分判定四项全成立（`status=scored`、`harbor_status=scored`、`scoreIsFinal=true`、`state=final`），记为已出分一次。评语与 v1.3.0（145350，55.6667）逐字相同。
