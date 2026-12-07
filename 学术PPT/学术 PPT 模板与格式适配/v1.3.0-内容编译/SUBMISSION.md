# v1.3.0-内容编译 提交记录

| 字段 | 值 |
| --- | --- |
| Attempt ID | **145350** |
| 挑战 ID | ppt-710fbc72 |
| 方向 | 内容层：模型写计划 + 脚本编译模板 + 自动兜底地板；删除已证减分的行数收束 |
| 评分父本 | v1.1.0-补齐主产物（attempt 140040，第五期最高终分 62.3333） |
| 代码父本 | v1.2.0-增益套用（attempt 140602，终分 61） |
| 本地 selftest 退出码 | v1.1.0=0，v1.2.0=0，v1.3.0=0 |
| 新夹具退出码 | 见下表（F1–F6 / EXAMPLE / 预算 全 0） |
| 状态 | 已出分（scored，final） |
| 得分 | 55.6667 |
| model | qwen4-max（provider bohrium，本会话 request/header 实测） |
| harness | DeepSeek Harness（declared）；平台 worker harness=harbor-lbg |
| bundle sha256 | 5996ad3e3550cb61669459448e378bab2af62d3425b776b6e67cffed931dd2c1 |
| bundle bytes | 828308（清洗后 25 条目；outputs/ 技能包 15 文件 241146 字节，单文件最大 adapt_deck.py 179400<500KB，合计<2MB） |
| native_trace sha256 | 0496c6255a36bcc3b173ac3c2e662770168548915424c1746b399cf93bac8193 |
| 提交时间 | 2026-12-05T11:11:50Z（北京时间 19:11:50） |
| 查询命令 | `playground status --attempt-id 145350 --json`（2026-12-07 10:50 北京时间查询一次） |

## 题面原文抄录（GET https://play.bohrium.com/api/challenges/ppt-710fbc72 的 content，2026-12-05 拉取）

### 分值表（原题满分 100，GitHub 公开链接附加最高 5）

| 评分维度 | 分值 | 评分点及分值 |
| --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15；结果正确性 15；结果完整性 5；结果可核验性 5 |
| 使用增益 | 25 | 质量增益 15；效率增益 5；增益可验证性 5 |
| 创新增益 | 15 | 新增能力 5；方法改进 5；创新证据 5 |
| 可靠体验 | 10 | 调用与易用性 3；运行稳定性 4；异常处理 3 |
| 生态贡献 | 10 | 文档完整性 3；资源可复用性 4；分享推广价值 3 |

题面原文：「质量与增益以平台固定案例、基础 Agent/Skill Agent 对照结果和可核验记录为依据；文字自述不能替代实际运行证据。」评分策略 `scoring.strategy=human_review_only`（API 核验）。

### 输出契约（Runtime contract 原文要点）

- 评测器把 Skill 装到 `/skills/weekly-skill`，用官方 DeepSeek Harness 跑每个固定案例；Skill 是給 Agent 读的指令 + 可执行脚本，不是独立程序。
- 输入 `/input/case.json` 与 `task.md`；PDF 给真实文件、无预抽取文本层；工作目录 `/app/work`；产物在 `/app/output`，`result.json` 带全部 `output_contract` 字段与 `case_id`。
- 「Include honest status, sources, uncertainty and change records.」「A partial result must identify its limits. Do not fabricate missing software state or scientific data.」
- 可编辑 Office/slide 产物须有真实渲染 PDF/PNG 预览。
- 「Technical file checks do not certify presentation science or quality.」

### 预算与文件上限（原文）

- Execution budget: **64 model requests, 900 seconds, 16384 tokens per response including reasoning**. 「Save honest partial deliverables early and improve incrementally.」三案例三重复。
- Skill resources: **at most 50 UTF-8 text files, 500KB each and 2MB total, no symlinks**. Runtime artifacts may be binary and are retained independently of final JSON validity.
- 预装工具：scientific-python、pdf-text-tool(pdftotext)、pdf-render-tool(pdftoppm)、ocr-tool(tesseract)、office-renderer(soffice)、font-discovery(fc-list)、latex-compiler、browser-automation。

## 本版改动（相对代码父本 v1.2.0）

1. **删除 `cap_page_lines` 及 deliver 中的调用**（已证减分：62.3333→61）。brief（audience/minutes/slide_count_requested）仍实测写入 slides.json/result.json/inventory.json，只作记录与 Agent 设计参考，不再据此删行/移行；`lines_per_slide_cap` 字段移除。放得下的内容一律留在页上，只有物理放不下的行才进备注。
2. **新增内容编译层**：`prepare`（抽全部材料 + 立即落盘完整兜底整册，content_mode=autopilot）→ Agent 读真实材料写 `slide_plan.json` → `compile`（schema + 七道守卫校验，通过后字节忠实编译进模板，content_mode=model-plan；任一 error 写 check_report、不覆盖兜底、退出码 2）。`run` 保留为自动兜底；`finalize` 保留数字守卫还原并重盖诚实 content_mode。
3. **放宽 contiguous source text 约束**：模型计划页上文字可以是忠实转述的主张；每个数字逐字来自材料，每条主张挂 inventory 证据，转述不改事实、不把相关改因果。引擎对模型计划不再强制子串匹配，改由 compile 校验计划自带证据。
4. **图号注册表**（图1..图N / Fig1..FigN，材料出现顺序，起始稿媒体/图表/表格纳入）；**OCR 全页**（≤120 秒，超时如实记录）；**导出字体替换检测**（pdffonts→render_report.fonts_in_pdf）；**确定性编译**（write_zip 固定时间戳，同计划同 deck 字节）。
5. 保留 v1.2.0 的行距阶梯（1.35→1.20→1.05 写 a:lnSpc，再 90%/80%，下限标题 20pt/正文 14pt）与同版式标题纵坐标对齐（漂移 >20000 EMU 才收）。保留全部引擎不变量。

## 归因表（三次为什么没提分；判断列全部写「推断」）

| # | 归因 | 依据 | 判断 |
| --- | --- | --- | --- |
| 1 | 内容层是瓶颈（主因）：v1.1.0 无起始稿时走 plans_from_sources（正则切句→关键词分桶→每 3 句一页→角色标签标题），题面四件事只做了后两件的后半段，64 请求/900 秒预算闲置 | 相对父本改了什么 + 题面原文 + SKILL.md 旧版「Do not draft slides yourself」 | 推断 |
| 2 | 第三次收束规则主动减分：cap_page_lines 把放得下的内容赶进备注，页内证据变少 | 62.3333→61 降 1.33；F6 夹具证明父本移 2 行、本版 4 行全留 | 推断 |
| 3 | 版式层单点全部无效：第四期六个单点全低于父本；第五期表格移植涨幅 0 | 第四期出分记录 + v1.1.0 涨幅 0 | 推断（版式非失分主因） |
| 4 | 增益格不是写进 JSON 就得分：v1.2.0 把 brief/spacing_steps/title_align 写进记录，分数没涨反降 | 题面「文字自述不能替代实际运行证据」 | 推断 |

结论：第四次不再碰版式层单点，改内容层；同时删掉已证减分的收束规则，保住 62.33 地板。

## 评分点包围表（每行有主产物可证伪差异；不写自评分数/增益对照分）

| 评分点（分值） | 本版主产物差异 | 验证夹具 |
| --- | --- | --- |
| 任务完成度 15 | deck 标题是页级主张而非角色标签；封面→结论页类型齐全；主线四段有序 | F1 / EXAMPLE |
| 结果正确性 15 | 数字逐字守卫 + 证据定位解析 + 图号↔图文件一致；母版/版式字节继承 | F1 / F3 |
| 结果完整性 5 | 六类要素逐页覆盖（主线/页结构/图表引用/讲解逻辑/模板约束/导出渲染） | F1 |
| 结果可核验性 5 | result.json 全契约字段 + content_mode + plan_validation + 逐页 render coverage | F2 |
| 质量增益 15 | 模型叙事 + 字节级模板继承，对照基础 Agent 默认模板 deck 的可见质量差 | F1 / EXAMPLE vs 父本 |
| 效率增益 5 | 一条 prepare + 一条 compile 出整册；≤12 请求；记录免人工逐页核对 | 预算夹具 |
| 增益可验证性 5 | 计划→deck 可复算；change_log/render_report 实测；平台同案例对照 | F2 |
| 新增能力 5 | schema 校验的模型计划编译成字节忠实模板 deck | F1 |
| 方法改进 5 | 内容↔版式经计划 schema 映射；行距先于字号；图号注册表；批量一致性校验 | F3 / F6 |
| 创新证据 5 | plan_validation/spacing_steps/title_align/figure_registry/pages[] 实测记录，无自评 | F2 |
| 调用易用 3 | SKILL.md 中文触发词 + 编号工作流 + 内联计划样例 | 文档检查 |
| 运行稳定 4 | 兜底地板 + 确定性编译 + 三重复收敛 | F2 / 预算 |
| 异常处理 3 | 缺版式/占位符/字体/扫描 PDF/导出失败各有处置与 limits | F4 / F5 |
| 文档完整 3 | README 含模板准备规范/参数含义/导出设置/字体要求/限制/维护 | 文档检查 |
| 资源可复用 4 | schema/检查脚本/plan-authoring 指南/版式规则可独立复用 | 文档检查 |
| 分享推广 3 | EXAMPLE 案例 + 实践经验沉淀 | examples/mini |

## 夹具退出码（全部 EXAMPLE ONLY，放开发目录 dev/，不进提交包、不进仓库）

| 夹具 | 父本 | 本版 |
| --- | --- | --- |
| 守成 selftest（v1.1.0 / v1.2.0 / v1.3.0） | 0 / 0 | 0 |
| F1 内容层失败夹具（真实母版模板 + 文本层 PDF 论文 + case，无起始稿；父本 v1.1.0 角色标签标题/补页 → 质量门失败；本版 hybrid 主张标题/主线有序/图号一致/页类型齐全） | 质量门 FAIL（退出 1） | 0 |
| F2 守成夹具（无 brief 简单材料；本版 run 兜底与 v1.1.0 run 逐页 XML 字节一致；契约字段齐全） | 0 | 0 |
| F3 起始稿夹具（原生表格 0.427 / 图表 / 图片；auto + hybrid 部件不丢、contain/noChangeAspect、主题字节不变） | — | 0 |
| F4 扫描 PDF 夹具（无文本层→OCR 全页 ocr-all-pages、来源记录、诚实 uncertainty、deck 仍产出） | — | 0 |
| F5 缺占位符/版式夹具（后备框用主题 Latin+EA 与高对比色对；退出 0；limits 记录） | — | 0 |
| F6 收束回归夹具（6 分钟/8 页/科普，一页 4 行放得下；父本 v1.2.0 移 2 行进备注；本版 4 行全留页上，brief 仅记录） | v1.2.0 移 2 行（回归证明） | 0 |
| 真实论文 EXAMPLE（Attention Is All You Need + 本地模板 + 起始稿；Builder 按 SKILL.md 写计划跑 compile，对照 v1.1.0 自动产物可见差异） | 质量门 FAIL | 0 |
| 预算夹具（prepare+3×compile ≤180 秒不含导出；三重复 deck 字节一致；计划 <16384 token） | — | 0 |

任一 selftest 从 0 变非 0、任一守成夹具被破坏：停，不提交。本次全绿。

### 本地测试环境说明（Windows，与平台 Linux 差异）

- 渲染/抽取工具为本会话安装到 dev/tools 的便携版：poppler 26.09.0（pdftotext/pdftoppm/pdffonts）、LibreOffice 26.8.3（msiexec /a 解压到工作区）、tesseract 5.4.0（UB-Mannheim，OCR 用 tessdata_fast eng+chi_sim）。
- 父本 render_previews 的 `-env:UserInstallation=file://{path}` 在 Windows 反斜杠/非 ASCII 路径下会让 LO 挂起；dev/tools/bin/soffice.cmd  shim 仅把该 URL 转成 as_uri() 再转发真实 soffice.com（平台 Linux 的 file:///tmp/... 原生可用，无需 shim）。本版脚本已改用 `profile.as_uri()`，两平台一致。
- 本地 MiKTeX fc-list 每次 ~15 秒（平台 fontconfig 亚秒级）；预算夹具按规格「不含导出」计时，并用最小 PATH（仅 poppler+System32）排除本地慢 fc-list 与 soffice，测得 prepare+3×compile ≈0.7 秒。
- Python 3.13 的 mkdtemp 在 Windows 沙箱下生成 0o700 ACL 目录导致子目录创建被拒；本地测试统一用 Python 3.12.2（平台 Linux 不受影响）。

## 真实论文 EXAMPLE

- 论文：*Attention Is All You Need*，Vaswani et al., NeurIPS 2017，arXiv:1706.03762（公开 PDF，`https://arxiv.org/pdf/1706.03762`，本会话下载 2215244 字节）。
- 图文件：`pdfimages` 从该 PDF 第 2–4 页抽取的 Figure 1（Transformer 架构图，fig-000.png，126477 字节）作为 fig1.png。
- 模板文件：本会话用 `scripts/adapt_deck.py` 的 `build_package` 生成 `template.pptx`（真实母版/版式/主题，仅开发夹具内，不进包、不进仓库）；起始稿 `attention_draft.pptx` 由该论文摘要原句构成。
- 对照结果（可见差异）：本版 6 页标题为页级主张（Question: can attention alone… / Methods: the Transformer… / Figure 1: the Transformer model architecture / Results: 28.4 BLEU En-De and 41.8 BLEU En-Fr… / Conclusion: attention alone generalizes…），Fig1 放置一致，notes 给讲解顺序与口径（含摘要 41.8 与正文 41.0 的差异提示）；父本 v1.1.0 同输入产出「Abstract / Results / 材料没有更多原句×3」角色标签标题与补页，质量门失败。
- 材料不是平台的 3 个隐藏案例；本地通过不等于平台分数。

## 出分与诚实边界

- 包形状与三次已出分提交一致（UTF-8 文本落 /app/submission，outputs/SKILL.md 在根，一条运行命令契约）。native_trace/补传路径 140602 走通过。
- 分数无人能保证：评委整体对照只回总分。本版第一次改动评委真正比较的内容层，F1/EXAMPLE 证明 deck.pptx 主产物差异、F6 证明删除 -1.33 回归、F2 证明保住 62.33 地板。
- 不写增益对照表/自评分数/「相对基础 Agent 高 X 分」；文字自述不替代运行证据。

## 平台回读（attempt 145350）

提交流程留痕：版本目录先经 GitHub Git Data API 推送 main（commit 846d3222，git TCP 传输被本地网络间歇阻断，node 可达 api.github.com）；清洗后 bundle 以 `playground submit --challenge-id ppt-710fbc72 --bundle dev/pkg/final.zip --raw-messages dev/native_trace.jsonl` 一次提交成功，**未触发** 「bundle must contain exactly one native_trace file」拒绝（bundle 以 --trace 重建，native_trace/ 恰好一份），无需 --attempt-id 补传。attempt id 145350 取自首次输出，未重跑 submit、未打 /score。

<!-- platform-verbatim attempt=145350 -->
status: scored
execStatus: completed
scoringState.state: final
scoringState.scoreIsFinal: true
scoringState.displayScore: 55.6667
resultsJson.harbor_status: scored
resultsJson.harbor_score: 55.666667
resultsJson.harbor_errors: 0
resultsJson.score_percent: 55.666667
scoringDetails.summary: "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution."
scoringDetails.total_score: 55.666667
scoringDetails.gradable: true
execLog: （空）
zeroReason: null
createdAt: 2026-12-05T11:11:50+00:00
updatedAt: 2026-12-05T11:41:33+00:00
modelTag: qwen4-max
harness: harbor-lbg
rawMessagesPath: traces/145350/raw_messages.jsonl
bundle_sha256: 5996ad3e3550cb61669459448e378bab2af62d3425b776b6e67cffed931dd2c1

出分判定（2026-12-07 10:50 北京时间复核）：status=scored、resultsJson.harbor_status=scored、scoringState.scoreIsFinal=true、state=final、harbor_errors=0，四项全部成立，已出分，**终分 55.6667**。相对评分父本 v1.1.0（140040，62.3333）下降 6.6666，相对代码父本 v1.2.0（140602，61）下降 5.3333。按规则本版不作为后续父版本，且不得原样重交。此前的 submitted/evaluating/received 记录已被平台终分取代。