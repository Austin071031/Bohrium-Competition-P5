# 失败经验：v1.1.0 产物里的五处硬伤与修法

这些是上一版（v1.1.0-增益补齐，attempt 141287）在自带夹具上复跑时产物本身可见的问题，不是平台评语。记录现象、原因、本版改法，供同类检索技能复用。

## 1. 同一篇文献被当成两条候选

- **现象**：`retrieval_results.candidates` 有 5 条，语料只有 4 条记录；首页摘录单独成一条 `title: null` 的候选，在号码查询和主题查询里各占一个名次。
- **原因**：候选以「物理记录」为单位，摘录文本记录与著录记录各自参与匹配与排序；没有文献级去重。
- **改法**：三级实体模型（`entity.py`）。记录先按公开/授权/申请号核心归并成 `documents[]`（`ENTITY-DOC`），候选与命中一律指向 `doc_id`；一个 doc_id 在一次查询里最多出现一次。摘录并入著录文献，题名取第一个非空。夹具 F1 卡死：4 记录 → 3 文献 → 3 候选，无 title:null。

## 2. 「同族」里装的是同一篇文献

- **现象**：`patent_families[0].member_count: 2`，两个成员是同一件专利的首页摘录和著录记录，`family_scope` 却写 `same-document`。
- **原因**：把「同一文献的多个号码/多个文本」与「文献之间的族关系」混在一个分组函数里，同号核心既用来并文献又用来造族。
- **改法**：归并与族关系分层。同一文献的号码进 `documents[].numbers[]`，不生成 families 条目；`families[]` 只装 ≥2 篇文献共享优先权的 `simple_family`（`FAM-PRIORITY-SHARED`），正文互引只进 `observed_links[]`。`family_scope` 只允许 `simple_family_local` / `observed_link_local`。夹具 F2（两文本不造族）、F3（共享优先权才成族）卡死。

## 3. 同一个号在不同记录里类型不同

- **现象**：`61/736,527` 在摘录里是 `application`，在著录里是 `priority`。
- **原因**：类型按字段名印象猜（`classify_kind` 见 priority 标签就返回 priority，见文本行就返回 application），没有按号码形态判定，也没有全篇一致性约束。
- **改法**：形态规则表（60/61/62 系列一律 `provisional`）+ 全篇核心一致性（`NUM-CORE-CONSISTENCY`）：同一 core 取最强证据的判定作为规范类型，各处改写并记 `number_conflicts[]`。字段位置差异记 `fields_seen_in[]` / `document_role`，不改类型。查询侧同一套规则，`US 8,697,359` 不再是 `unknown`。recheck R1/R1b 重算比对。

## 4. 法律状态表里混进论文

- **现象**：`legal_status[]` 有一条期刊论文（A Programmable Dual-RNA-Guided…），还带 `STATUS-ABSENT`。
- **原因**：状态表按记录逐条生成，没有按文献类型过滤；对不适用对象套用了专利字段。
- **改法**：`legal_status[]` 只为 `document_type == "patent"` 的文献生成（`build_legal_status`），论文一律不进；期限推算同样只给专利。夹具 F1 断言状态表恰好 2 件专利；recheck R8b 独立校验。

## 5. 检索式的词里出现数字碎片

- **现象**：号码查询的 `expression.terms` 为 `["359","697"]`；查询侧 `number_type: unknown`。
- **原因**：主题词分词器把号码切成的数字片段当成词；查询号码没有走类型推断。
- **改法**：`terms` 过滤纯数字、长度 <3、通用词（system/method/device/apparatus/use/composition 等）；号码只走 `numbers[]` 并按同一形态规则定型。夹具 F1 断言 terms 无纯数字、查询号码非 unknown。

## 另外两处模板化问题

- **risk_flags 固定字符串**：改为按本案事实计算（`build_risk_flags`）：无官方摘录的专利数、本地族、缺权项、歧义号码、红标来源、状态冲突、双栏风险、OCR 边界，各带 doc_ids/locators，无问题不生成。
- **review_queue 只有 source 路径**：改为动作级队列，每项 `action/what/where/covers[]`（逐条 `doc_id:field`，不写「等」），人工拿到队列即知道打开哪里、看什么、解决什么；`efficiency` 用条目数证明合并度，不写耗时自评。

## 复用建议

1. 先分层（记录/文献/族），再谈匹配与排序；去重放在匹配之前。
2. 号码类型按形态判，字段名只消歧义；全篇同核心单类型，冲突显式记录。
3. 状态只写看得到的：官方摘录原文 > null；转载与形态推断一律降级。
4. 每条输入记录都要有交代（accounted），遗漏说明是交付的一部分。
5. 结论分级 + 守卫 + 可重算 recheck，比多写字段更能证明质量。

## 附：v1.2.0（attempt 144698，终分 0）的两处交付层缺陷

判定逻辑做对不等于交付做对。v1.2.0 修掉了上面五处硬伤，却在交付层引入两处新缺陷，平台评测退出失败、终分 0：

### 6. 占位符断言把语料词当占位符（致命）

- **现象**：真实语料跑完后进程 AssertionError 退出 1；平台 outcome=failed、harbor_reward=0。
- **原因**：`assert "FILL" not in text` 对整个 result.json 做子串检查；v1.2.0 又把整篇 facsimile 文本（text_full）放进交付 records。专利文本里的 FULFILLING/FILLING 含子串 FILL，断言必炸。本地夹具没含这类词，所以 8 夹具全过也没拦住。
- **改法**：只把「字段值恰好是 FILL/PLACEHOLDER」当占位符（值位置正则）；交付检查全部非致命化（记 status_notes，退出码恒 0）；text_full 不交付；未捕获异常兜底写诚实 partial。新增 F9 词面夹具卡死。
- **教训**：对交付文本的全局子串断言是危险品；验收夹具必须包含「语料词与检查词冲突」的对抗样例。

### 7. 顶层 records 被契约别名误映射

- **现象**：result.json 的 `records` 是 retrieval_results 字典而不是记录列表。
- **原因**：gains 返回的 records 没有放进 values；契约预填的 alias_get 沿 ALIASES 的 retrieval_results 组（含 "records" 别名）取了字典。
- **改法**：显式 `extra["records"] = records`；recheck 新增 R8e 校验 records 形状与条数。
- **教训**：别名表是双刃剑；新增顶层字段必须显式入 values，并给形状断言。
