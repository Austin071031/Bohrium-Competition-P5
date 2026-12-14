# 方法

## 1. 材料发现与提取

`extract.material_files` 遍历 `/input`（跳过 `case.json`、`task.md`、点文件、`__pycache__`），按扩展名分派：

- `.pdf`：两路提取。`pdftotext` 默认模式给阅读顺序文本（双栏论文的散文行序正确），`pdftotext -layout` 给表格行。两路都按 `\x0c` 分页，页码对齐。两路都空时退回 `pypdf`（逐页容错，单页异常不影响其余页）。每级都写工具账（含真实返回码与失败类）。
- `.json`：若结构像记录集（含 `records`/`references`/`entries` 等列表，且元素有 `title`/`arxiv_id`/`doi`/`year`/`authors`），标为 `kind=metadata`，只作溯源，不入检索。
- `.txt/.md/.csv/.xml/.html/.bib/.tex`：原生文本。
- `.docx/.pptx/.xlsx`：优先读同名 `.txt` 旁车文件；没有则标为不可读并说明需要离线解析器。
- 图片：本运行未绑定 OCR，标 `kind=image` 不可读，不猜测内容。

## 2. 片段与定位

`build_passages` 产出带定位的片段：

- **散文**：先按空行把折行重新拼成段落，去掉紧贴正文的裸标题行，再切句。句长 24–700 字符，字母占比 ≥0.55，引用条目（`[12] A. Author, ...`）与 arXiv/页眉行丢弃。每句通过折叠字符串查找映射回"起始行号"。
- **表行**：`-layout` 文本里数字 token ≥3、数字密度 ≥0.18 且含列间距的行，标 `kind=table`。
- **表/图题**：`Table N` / `Figure N` / `Algorithm N` 开头，标 `kind=caption`。

由此每个片段的文本都是其来源某一视图规范化后的子串——这正是闸门随后要复核的性质。

## 3. 问题拆解

十个方面恒全部实例化，排序只决定子问题编号，不决定取舍：

| 方面 | 依赖 | 考察 |
| --- | --- | --- |
| proposal 研究设想与对象 | — | 研究对象、任务边界与上下文 |
| screening 证据范围与纳排规则 | SQ1 | 检索范围、纳排规则与可比字段 |
| 其余八个（testability/prior_work/comparability/novelty/feasibility/conflict/boundary/gap） | SQ1,SQ2 | 各自角度的可检索子问题 |

方面先按问题与 task 文本里的线索词计分排序（`_aspect_cues`），`proposal`/`screening` 固定为前置（SQ1/SQ2）；十方面**恒全部实例化**，排序只决定编号，不决定取舍，所以可检验性、已有工作、创新点、可行性、冲突、边界、空白这些被判分的分支不会被线索词少而丢掉。

## 4. 检索规划与去重

逐子问题、逐来源给出检索式（子问题检索词以 ` OR ` 连接）。去重是**内容级**的：维护每个来源已检索的词集，当新子问题 60% 以上的词在该来源上已被覆盖时，该目标记为 `skip-duplicate` 并指名 `deduplicated_from`；否则执行并合并词集。停止条件写死为"每条存续主张至少 1 条支持、若存在则 1 条挑战片段；已覆盖词集不重复检索"。

## 5. 候选检索

打分 = Σ_t idf(t) · tf/(tf+1.2) + 0.35·结果词命中 + 0.12·小数数字个数 + 片段类型加成（prose +0.5 / caption +0.15 / table +0.1 / reference −0.4）。

**相关性门槛**：无任何检索词命中且无结果词命中时打 0 分。要点扫描同样过这道闸门，另加 junk 过滤（表行、公式行、页眉不进入证据）。因此离题材料得到空检索与空证据矩阵（并诚实报缺口），不会产出看似合理的候选。

**每来源上限** 3 条，避免一篇长论文占满所有束。**覆盖率回填**：未进入任何候选的可检索来源，用其最高分片段补一个候选位，避免 `source_coverage` 因词汇距离而虚低。

## 6. 判读

- **自动判读**：散文句用 `_polarity`；句中出现比较动词时按比较标记与正负词判立场（不再假设某一族模型）。所有线索词都用**词边界匹配**（`common.term_hits`）：短词整词匹配、长词词首匹配，避免 `cast` 命中 `forecast` 这类污染。表/图题需含 ≥2 个数值才作为 `quantitative` 证据。判读为中性且无具体数值的句子不进入证据（不再兜底塞入）。
- **Agent 判读**：读 `judgments/*.json`，并在可选四块（`problem_definition` / `prior_work` / `novelty` / `feasibility`）里给选题评估交付；Agent 给的值优先，空缺由自动装配补齐。
- **单调合并**：以 (来源, 引文, 子问题) 为键去重；Agent 条目不被覆盖；同一子问题 Agent 已有 ≥5 条时自动条目不再补。同一片段可以服务两个子问题，且如实显示。

## 6b. 四交付装配

`finalize.build_topic_assessment` 只从过闸门的证据装配四交付：`problem_definition`（可检验问题陈述 + `statements`）、`prior_work`（`comparison_matrix`，relation 判 prior_work_reference / reported_comparison / context）、`novelty`（`increment_ledger`，innovation_type 判 method/data/scenario/conclusion）、`feasibility`（`premises` 逐条 supported + basis，缺来源的记为 `assumption_unverified`，`conditional_conclusion` 取 feasible/conditional/undetermined）。四交付写进顶层键与 `topic_assessment`；无证据的交付写 `status=no_evidence`，不填占位。

## 7. 闸门

见 `README.md`。要点：引文真实性用"规范化后子串"判定（NFKC + 连字符断行合并 + 空白折叠 + 弯引号归一），定位真实性按页校验，唯一命中即修复并记录，多页命中或零命中即拒绝。被拒条目进入 `rejected_evidence` 与 `uncertainty.undetermined`。

## 8. 结论、冲突与缺口

- **结论**：Agent 结论优先；自动结论按子问题归纳支持/反对/限定计数、来源数与主引文，每条带 `evidence_ids`。
- **冲突**：同一子问题内同时存在 `supports` 与 `challenges` 时成对列出，给出两侧来源数、带数值条数与口径差异说明。
- **缺口**：四类真实依据——材料自述缺口（逐字引文+定位+线索词）、检索缺口（候选数/拒绝数）、复现缺口（单一来源）、材料缺口（不可读来源）。没有依据的套话不写入。

## 9. 确定性与预算

管线内模型请求数为 0，不使用网络，不读时钟（除非 `--timestamp`）。真实材料上 9 篇全文 PDF 约 3.7 秒完成全链。Agent 判读是唯一的模型开销，受 64 请求 / 900 秒预算约束。
