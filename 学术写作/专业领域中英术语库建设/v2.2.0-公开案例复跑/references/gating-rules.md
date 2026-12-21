# 闸门与账本规则（term-evidence-gate v2.2.0）

本文件解释 `scripts/run.py` 的判定逻辑为什么这样设计。代码是唯一执行者，本文件是评审对照说明。

## 一、七道闸门（按序，记录第一个失败）

| 顺序 | 闸门 | 判定 | 失败去向 |
| --- | --- | --- | --- |
| G1 | `pair_complete` | 中英文清洗后非空 | `pending.json`，`evidence_ids` 保留 |
| G2 | `evidence_present` | 有引文、有定位符，且来源文件在本案例内 | `pending.json` |
| G3 | `quote_verified` | 引文去首尾空白后，在来源文件实际文本内做字面子串查找（两边折叠连续空白） | `pending.json` |
| G4 | `locator_present` | 定位符为 `相对路径:行号`（可带 `L`），且该行确实含引文 | `pending.json` |
| G5 | `scope_recorded` | 来源有 `read_scope` 且状态为 `read` | `pending.json` |
| G6 | `support_typed` | 引文内中英两形式被显式配对（括号写法）或该行给出定义句 | `pending.json` |
| G7 | `concept_match` | 未命中下方机械错配表 | `pending.json` |

`missing`、`unread`、`access_failed` 三种声明状态优先级高于"文件能读"：未读来源不能授权任何条目。

## 二、支持类型 `support_type`

- `definition`：引文出现 `中文（English）` 或 `English (中文)` 的配对，且配对后有定义线索（`是指/指的是/定义为/称为/即/是` 或 `refers to / is defined as / means / denotes / describes / is the / is a / is an`）。同时抽取定义句（取到首个句号/分号/问号），写入 `definition`，`definition_status = stated_in_excerpt`。
- `bilingual_mapping`：引文显式配对了两种形式，但没说定义。不编造定义，`definition_status = not_stated_in_excerpt`。
- `term_usage`：
  - 既有行（audit/maintain）的引文只证实了单语用法（引文出现中文或英文形式本身）；此时映射来自旧表，`status_reason` 明确标注"仅单语用法，交人工复核"，并在 `concept_note` 记明。
  - 引文中两形式未显式配对、又没有定义线索时，不视为成立映射，判 `support_typed` 失败（仅出现关键词不能立表）。

定义抽取只取同一引文中的字面句子，不改写、不补全；引文没有定义时 `definition` 留空而不是从常识生成。

## 三、概念错配表（只判机械可判的方向/量/对象）

命中条件：中文含左列关键词，且英文含"错配"任一 token，且不含"正确"任一 token。

| 中文含 | 错配英文 token | 正确英文包含 | 判定 |
| --- | --- | --- | --- |
| 吸附 | desorption | adsorption | 方向相反 |
| 吸附 | absorption | adsorption | 吸附≠吸收 |
| 吸收 | adsorption | absorption | 吸收≠吸附 |
| 脱附 | adsorption | desorption | 方向相反 |
| 孔容 | surface area | pore volume | 量不同 |
| 比表面积 | pore volume | surface area | 量不同 |
| 孔宽 | particle size | pore width, pore size | 对象不同 |
| 孔径 | particle size | pore width, pore size, pore diameter | 对象不同 |
| 微孔 | mesopore, macropore | micropore | 孔级不同 |
| 中孔/介孔 | micropore, macropore | mesopore | 孔级不同 |
| 大孔 | micropore, mesopore | macropore | 孔级不同 |
| 毛细凝聚 | capillary evaporation | capillary condensation | 方向相反 |

表外情况一律通过，并在 `usage_boundary` 写入"仅按所引局部原文用法，无更广主张"；宁可放过交人工，也不做不可复现的语义推断。

## 四、去重与合并规则

只在以下情形合并，并写入 `changes.json`：

1. 中英文规范化后完全相同（`identical_forms`）。
2. 英文复数与单数（去除尾部 `s`，排除 `ss/us/is`）且中文相同（`plural_form`）。
3. 中文仅差"积"字（`孔容` / `孔容积`）且英文相同（`variant_form`），被并方中文进 `aliases`，证据 ID 并入保留行。
4. 既有行中有一行是已收录行的重复词形（`A-006 孔容积`、旧证据仅出现该词形），将其折叠进保留行（写 `merge`，`merged_from` 记旧 ID，留 `before/after`），不重复收录也不塞进待补证。

英文同义但中文不同不合并；没有中文依据英文不同的不合并。合并保留被保留行的稳定 `term_id`。

## 五、变更请求决策顺序（maintain）

1. 解析请求类型：`same_paper`（"同一论文/不同入口"，且请求不含"核对/check"）→ `note`（"说明/影响/explain"）→ `merge` → `add` → `check`。
2. 解析目标 ID：先按 `term_ids` 精确匹配（含旧 ID、折叠去向行）；缺失时用别名表（旧表的中英文、别名）反查；仍缺失时用请求文本中的中文/英文词匹配别名表。
3. 每类结果：
   - `merge`：目标不足两行或被并方非可收集/待补证行时 `refused`；被并方为待补证或已折叠行时在账本上仍记为 `merge` 并补记变更；不改变保留行 ID。
   - `add`：只在本地材料找到通过全部闸门的候选时新增（新行带 `version_added = version_to`）；若主题已在 `pending.json`，链接现有待补证行并 `refused`（不造第二条）；否则 `refused` 并记录原因。
   - `check`：已收集行重新核验后 `revise`（`review_status = reverified`，`version_last_changed = version_to`）；待补证行保持 pending 并写 `check`（首次为 `hold` 时补写 `hold`）。
   - `note`：列出所有非 `read` 来源及状态，记 `note` 动作，不替代缺失证据。
   - `same_paper`：按 `work_id` 列出同论文多入口，记 `note` 动作，不把它们计成独立文献，不新造引文。
4. 每个请求必有一条挂 `request_id` 的账本记录（`applied` / `partial` / `refused` 计数入 `run-log.json` 与 `result.json`），不会因无法执行而静默丢失。
5. 处置覆盖：旧表每行在 `result.json.dispositions` 有且仅有一个 `retain / merge / revise / hold`；`ledger_balanced` 只有全部覆盖时为 true。

## 六、数量目标与诚实状态

`target_term_count`（或 `quantity_target`）只入账不达标：不补编、不复制、不把 pending 挪进正式表。差额写 `quantity_gap` 与 `summary.md`；`result.json.status` 为 `complete` 仅在八件齐、证据全部 `verified`、无未读来源、无未完成事项时成立；否则 `partial`，`outcome` 同为 `partial`。

## 七、来源身份与冲突

- `sources.json` 以 `work_id`/`literature_id` 归组；`same_paper_entries` 罗列同论文的其他入口，不重复计数。
- 每条被引用的原文短引文在 `sources[].excerpts` 生成 `excerpt_id`（`EX-<source>-L<line>`，同行多句加后缀），保留 `quote` 与 `locator`，不放入编者转述。
- 冲突行（概念错配、来源未读、无证据 ID）一律进入 `pending.json` 并写 `hold`，不静默删除。

## 六、抽取、清洗与使用边界（v2.1.0）

- 配对模式：`中文（English）`、`English (中文)`、`中文（English，简称ABBR）`、`中文 [English]`、`中文 / English`。
- 括号内可带语言标签 `英語：/英语：/英文：/English:`；别名线索 `简称/缩写/又译/又稱/亦称为` 后可带冒号。
- 中文变体 `又譯/又称`（如 `金属有机框架又譯金属有机骨架`）拆主词入 `zh`，变体入 `aliases`。
- 句首连词/系词（`与/和/及/…的/…是`）剥离；`m2/g`、`MPa` 之类的单位型捕获被拒绝，不生成术语。
- `usage_boundary`：优先取引文中含限定线索（仅/只/通常/适用于/仅限于/only/typically/usually/range/when/if/…）的子句；无则记 `Confirmed only in the local excerpt at <locator>; no broader usage claim.`。引文与所在行都不含限定子句时不推断更广用法。

## 七、受控对照（v2.1.0）

- 基线臂 `scripts/baseline.py`：复用同一 `load_case/load_sources/extract_from_records`，但不做任何闸门核验，所有配对一律 `collected`。
- 闸门臂 `scripts/run.py`：同输入、同 Python 运行时、同离线预算。
- 每次运行把 `comparison` 写入 `run-log.json` 与 `result.json`；`scripts/compare.py` 对全部五个示例跑双臂并汇总到 `examples/comparison/results.json`（含 `totals`）。
- 基线中不被闸门臂收录的配对记为 `accepted_wrong_or_unsupported`（概念错配、来源未授权、缺证据或仅关键词）。
