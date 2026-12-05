# 字段口径与规则表（v1.2.0-结论核验）

本表是给其他库/其他案例复用的字段映射与判定口径。所有 rule_id 稳定，`recheck.py` 按同一口径重算。

## 1. 号码类型表（`numbers[]`）

每条号码字段：`raw`、`normalized`（大写、去分隔、保号）、`core`、`country`、`serial`、`kind`、`number_type`、`document_role`、`type_basis`（`kind_code` / `format` / `field_label` / `inferred`）、`type_confidence`（`high` / `medium` / `low`）、`fields_seen_in[]`。

| 形态 | 例子 | number_type | document_role | basis | 置信 |
| --- | --- | --- | --- | --- | --- |
| US 7 位（或 2001 年前 6 位）+ kind B | `US 8,697,359 B1` | `grant` | `granted_patent` | kind_code | high |
| US 7 位 + kind A 且序号 < 7,000,000（2001 年前授权惯例） | `US 4,683,202 A` | `grant` | `granted_patent` | kind_code | high |
| US 7 位无 kind，序号 ≥ 7,000,000 | `US 8,697,359` | `grant_or_publication` | 不指定 | format | medium |
| US 7 位无 kind，序号 < 7,000,000 | `US 4,683,202` | `grant` | `granted_patent` | format | medium |
| US 4 位年 + 6/7 位序号（±kind A） | `US 2014/0123456 A1` | `publication` | `pre_grant_publication` | format/kind_code | high |
| 2 位系列 + 6 位（06–19 等） | `14/054,414` | `application` | `non_provisional_application` | format | high |
| 60/61/62 系列 | `61/736,527` | `provisional` | `provisional_application` | format | high |
| 29 系列 | `29/123,456` | `design_application` | `design_patent` | format | high |
| 90 系列 | `90/000,123` | `reexam` | `reexamination` | format | high |
| `PCT/…` | `PCT/US2013/074819` | `pct_application` | `international_application` | format | high |
| WO + 年/序号 + kind | `WO 2014/093622 A1` | `wo_publication` | `international_publication` | kind_code | high |
| WO + 年/序号，无 kind | `WO 2014/093622` | `wo_publication` | `international_publication` | format | medium |
| EP 7 位 + A | `EP 2 800 000 A1` | `ep_publication` | — | kind_code | high |
| EP 7 位 + B | `EP 2 800 000 B1` | `ep_grant` | — | kind_code | high |
| 其他国别 + kind B/C | `CN 102… B` | `grant` | `granted_patent` | kind_code | high |
| 其他国别 + kind A | `JP 2014-… A` | `publication` | `pre_grant_publication` | kind_code | high |
| 其他国别无 kind | — | `grant_or_publication` | 不指定 | format | medium |
| 裸数字 ≥5 位无国别无 kind | — | `grant_or_publication` | 不指定 | inferred | low |

判定优先级：

1. **系列特化形态是决定性的**（provisional/design/reexam/PCT/WO/US 年格式/EP）：`61/736,527` 无论出现在 `priority_number` 字段还是 "Provisional application No." 行，都是 `provisional`；字段位置记入 `fields_seen_in[]` 与 `document_role`，不改类型。
2. **字段名**（`patent_number`→grant、`publication_number`→publication、`application_number`→application）用于消解歧义形态（如 7 位无 kind）；`priority` 标签只给 `document_role: priority_claimed`，不产生类型。
3. **kind code**（B→grant，A→publication；2001 年前 US 序号 <7M 的 A 按授权惯例）。
4. **纯形态推断**。

冲突处理：标签与形态不一致 → `number_conflicts[]`（`raw`、`field`、`by_label`、`by_format`、`resolved_as`、`rule_id: NUM-LABEL-FORMAT`）。

**全篇单一类型**（`NUM-CORE-CONSISTENCY`）：同一 `core` 在 records/documents/queries 各处只允许一个 `number_type`；取证据最强的一次判定（置信 high>medium>low，basis field_label/kind_code>format>inferred）作为规范类型，其余出现处改写并记入 `number_conflicts[]`。查询侧号码用同一套规则，不得为 `unknown`。

`grant_or_publication` 或 low 置信的号码 → `review_queue` 必有 `resolve_number_type` 动作。

## 2. 实体模型与文献归并（`ENTITY-DOC`）

- 归并键：公开号/授权号/申请号（含 EP、WO 公开号、design/reexam 申请号）任一 `core` 相同 → 同一 `doc_id`。PCT 号只标识自身记录，不把进入国家阶段的记录并入国际公开。
- 论文按 DOI 归并。
- `doc_id` 取主号码（授权 > EP 授权 > 公开 > EP 公开 > WO > PCT > 申请），无号码时用 DOI 或记录号，确定性排序。
- `title` 取成员记录第一个非空题名；首页摘录不得单独成为候选。
- 候选与命中都指向 `doc_id`；一个 `doc_id` 在一次查询里最多出现一次。

## 3. 同族关系与反例

| 关系 | rule_id | family_scope | 依据 |
| --- | --- | --- | --- |
| `simple_family` | `FAM-PRIORITY-SHARED` | `simple_family_local` | ≥2 篇文献共享同一优先权号（DocDB 简单族口径）；`basis` 写共享号与各自 `file:line` |
| `observed_link`（进 `observed_links[]`，不进 `families[]`） | `FAM-OBSERVED-LINK` | `observed_link_local` | 仅正文/首页/OCR 互引，未见结构化优先权字段 |

族内边：`priority_links[]`，`rule_id: FAM-PRIORITY-EDGE`，每个 simple_family 至少一条，两端 `doc_id` + 共享优先权号的 `file:line`。

**不构成同族**（记 `near_misses[]`，带 `reason` 与 `not_family_because`）：

1. 只共享申请人（`shared_applicant_only`）
2. 只共享发明人（`shared_inventor_only`）
3. 只共享 IPC/CPC（`shared_ipc_only`）
4. 题名相似（`similar_title_only`，词集 Jaccard ≥ 0.8）

共享申请号不是族关系，是同一文献（第 2 节已归并）；两篇文献只共享申请号核心却未归并 → `recheck` FAIL。`family_scope` 只允许 `simple_family_local` / `observed_link_local`；扩展族需要外部数据，本地写不出，不得写 `extended`。所有族 `exhaustive: false`、`equal_claim_scope: false`。

## 4. 法律状态类（只对专利）

| register_class | 判定 | current_official_status | rule_id |
| --- | --- | --- | --- |
| `official_extract` | 来源字符串写明 official 登记摘录 | 只抄摘录原文词，不改写 | `STATUS-OFFICIAL` |
| `reprint` | 转载/博客/聚合站，或来源无 official | **null** | `STATUS-REPRINT` |
| `absent` | 无状态字段 | **null** | `STATUS-ABSENT` |
| 冲突（任何类） | ≥2 个不同状态说法 | **null**，两端原文与日期进 `status_conflict[]` | `STATUS-CONFLICT` |

- kind code B、授权日、号码命中都推不出「有效/在审/失效」；这三个词只允许出现在 official_extract 引文里。
- `events[]` 只收带日期的状态句：`date`（ISO）、`quote`（原文）、`locator`（file:line）、`source`。缺日期不进。
- `as_of`：本地运行时间（`queried_at_kind: local_run`）；`lag_note` 说明登记滞后可能。
- 论文、查询文件不进 `legal_status[]`（夹具断言卡死）。

## 5. 期限推算（`term_estimate`，计算值非法律意见）

输入：`filing_date`（非临时申请）、`grant_date`、`priority_date`、材料写明的 `pta_days`（未写明按 0 并在 note 声明）。

| 条件 | 公式 | rule_id |
| --- | --- | --- |
| filing_date < 1995-06-08 | `max(grant_date+17y, filing_date+20y)` | `TERM-PRE1995-TRANSITION` |
| filing_date ≥ 1995-06-08 | `filing_date+20y+PTA` | `TERM-POST1995-20Y` |
| 缺 filing_date 或 grant_date | `computed: null`，basis 写缺哪个字段 | — |

输出：`inputs`、`formula`、`computed`、`label: "computed_estimate"`、`basis`、`note`（未计 PTE 与未载明调整，非法律意见）。闰日加年回落到 2 月 28 日。`recheck.py` 用独立实现重算并比对。

## 6. 权利要求版本与差异

- 标题识别：`What is claimed is` / `What is claimed` / `We claim` / `I claim` / `The invention claimed is` / `Claims` / `Claim N` / `权利要求`。
- 条目识别：`^\s*(\d{1,3})[.)]\s+` 或 `Claim N`；第一条 `claim_no: 1`。
- `version_id = doc_id:kind:date`；kind ∈ grant/publication/unspecified，date 取授权日/公开日/申请日，缺则 `undated`。同一文献 A 文本与 B 文本分别给版本，不合并。
- `quote` 为原文短句（≤220 字符），按行序拼接、空白归一后可在 `locator` 文件中逐字找到；`quote_integrity` ∈ `verbatim` / `includes_boundary_marker`。OCR 粘连标记原样保留，不切开、不改字、不跨标记拼接。
- 双栏：非空行中「行内两段文字、中间 ≥4 空格」占比 >30% → `layout_risk: two_column_suspected`；PDF 用 `-raw` 重抽，两份摘要记 `extraction_variants`，除空白外不一致时 `chosen: raw`。
- 抽取失败：`claims: []` + `claim_text_absent` / `claim_text_garbled` + 队列动作。不得用摘要里的 "we claim" 句式冒充权利要求。
- `claim_diff[]`：同一 doc_id 两个版本都有 claim 1 时生成。`added_terms`/`removed_terms` 为小写词集合差（≥2 字母），`length_change` 为引文长度差，`verdict`：只增词→`narrowed`，只减词→`broadened`，无变化→`unchanged`，有增有减→`indeterminate`。`basis: "claim_1_token_diff"`，note 声明是文本差异不构成范围法律判断。单版本写 `single_version: true`。

## 7. 检索式与打分（`score` 权重）

`expression[]` 每式：`literature_class`（patent/technical）、`numbers[]`、`terms[]`、`ipc_cpc[]`、`applicant`、`fields[]`。主题查询产出专利/技术两式，命中按 `doc_id` 合并。

`terms` 过滤：纯数字、长度 <3、停用词、通用词（system(s)/method(s)/device(s)/apparatus/use(s)/composition(s)）。号码只走 `numbers[]`。

IPC：精确相等记 `ipc_exact`；查询以 `/00` 结尾且记录同组前缀记 `ipc_prefix`（`C12N15/00` 命中 `C12N15/82`）。

| feature | 权重 |
| --- | --- |
| `number_exact` | 1.0 |
| `number_core` | 0.9 |
| `ipc_exact` | 0.5 |
| `ipc_prefix` | 0.35 |
| `title_term` | 0.3 |
| `claims_term` | 0.25 |
| `abstract_term` | 0.2 |
| `applicant` | 0.2 |
| `observed_link` | 0.1 |

`score` = 命中 feature 权重和（4 位小数）；排序 `(-score, doc_id)`，同输入必复现同名次。词命中允许 ≥3 字母前缀互配。号码查询只按号码特征命中。弱命中（score<0.5 且无号码特征）进 `confirm_hit` 队列。

## 8. 五面覆盖定义（`coverage_matrix`）

| 面 | covered | partial | not_covered |
| --- | --- | --- | --- |
| `target_patent` | 目标专利/主题专利命中 | — | 未命中 |
| `family` | （本地不可达，需外部族数据） | 有本地共享优先权族 | 无优先权证据或无专利命中 |
| `technical_literature` | 技术文献命中 | 语料有技术文献但本查询未命中 | 语料无技术文献 |
| `legal_status_and_scope` | 全部命中专利有官方摘录+可定位权项 | 缺其一 | 无专利命中 |
| `access_limits` | 授权边界已审计且无红标 | 有红标降级 | — |

每面 `basis[]`（doc_id/locator）与 `gap`（不缺写 null）。与 `answers[].facts` 用同一份计数。

## 9. 结论分级与守卫

- `A_可核对`：目标命中 + 号码无未决冲突 + 官方摘录 + ≥1 权项版本可定位 + 五面全覆盖。
- `B_线索级`：目标命中且号码可核对，但缺官方状态/缺权项/同族仅本地证据。只能用于技术线索与后续核查。
- `C_不可用于决策`：目标未命中、号码无法规范化或材料不可读。

守卫（写盘前，只作用于结论字段，不改引文）：`status_claim_guard` 删除无官方摘录支撑的未否定状态词（有效/在审/失效/in force/active/pending/expired；「有效性」与否定语境除外）；`legal_conclusion_guard` 删除侵权/自由实施/FTO/infringement/freedom to operate/稳定性结论。计数写 `guards{}`。

## 10. 效率与遗漏审计

- `accounted[]`：每条记录一行，`record_id`、`doc_id`、`hit_query_ids[]`、`excluded_reason`（`not_relevant`/`outside_scope`/`unreadable`/`restricted`/`duplicate`，命中为 null）。
- `efficiency`：`record_field_checks` = 专利记录×6（号码、类型、同族、状态、权项、授权）+ 技术记录×2（题名/DOI、授权）；`actions` = 队列长度；`covered_checks` = Σcovers；`consolidation = actions/record_field_checks`（三位小数）。条目数，不是工时。
- `human_review_item_count` = `review_queue` 长度，禁止手写常量。

## 11. 字段映射表（套新库时改这里）

见 `result.evidence_records.field_map`（源字段 → 输出字段），与 `scripts/gains.py` 的 `FIELD_MAP` 一致：`patent_number→numbers[grant]`、`publication_number→numbers[publication]`、`application_number→numbers[application]`、`priority_number→numbers[provisional|application, role=priority_claimed]`、`filed→term.inputs.filing_date`、`grant_date→term.inputs.grant_date`、`legal_status_source→register_class`、`license→authorization.grade` 等。
