# Screening and ranking schema (reusable contract)

本文件是 `screening` 与 `ranking` 两个产物对象的可复用契约。它随技能一起交付，供他人脱离本仓库复用：按这里的字段与规则号实现，就能产出与 `scripts/modules.py` 同形的判定。

## 1. `screening`

```
screening: {
  criteria: [{
    criterion_id,        # SC-01, SC-02, ...
    text,                # 案例原文里的判据语句，截断到 240 字符，不改写措辞
    source,              # "task.md:N" | "case.json:path" | "not_stated_in_case"
    kind,                # year_window | doc_type | required_field | topic | declared_only | none
    evaluable,           # 只有 year_window / doc_type / required_field 可机械判定
    ...                  # year_window 带 min_year/max_year；doc_type 带 doc_type；required_field 带 field
  }],
  decisions: [{
    record_id,
    decision,            # include | exclude | uncertain
    matched_criteria: [],
    failed_criteria: [],
    reasons: [],
    rule_id,             # SCREEN-INCLUDE | SCREEN-EXCLUDE | SCREEN-UNCERTAIN
    evidence             # 该记录第一条来源的 file:line
  }],
  counts: {include, exclude, uncertain},
  rule_ids: [...],
  notes: []
}
```

硬规则：

1. **判据只能来自案例原文**。`source` 必须逐条落到 `task.md:N`、`case.json:path`，或整体写成 `not_stated_in_case`。案例没写的判据不得添加。
2. **不可机械判定的判据只登记、不参与判定**。`declared_only` 与 `topic` 进 `criteria[]`，但不决定 `decision`；`decision` 只由 `evaluable` 的三类判据和（若案例给了研究问题）词面重叠决定。
3. **案例完全没有判据时，全部记录写 `uncertain`**，`notes` 写明「案例未给判据」，不凭推测纳入或排除。
4. `exclude` 只在某条可判定判据**明确不通过**时使用，`failed_criteria` 指向那条判据的 `criterion_id`，其 `source` 给出原文行号。

## 2. `ranking`

```
ranking: {
  basis,               # lexical_overlap+recency+multidb | no_lexical_signal
  weights_file,        # resources/ranking.json
  weights,             # 从上面那份文件实际读到的三个权重（回显，便于复算）
  tie_break,           # score desc, then record_id asc
  ranked: [{
    record_id, rank, score,
    signals: {lexical, recency, multidb},
    rank_reasons: []
  }],
  rule_ids: ["RANK-LEXICAL", "RANK-RECENCY", "RANK-MULTIDB"],
  notes: []
}
```

硬规则：

1. **只排 `include`**。`ranked` 长度必须等于 `screening.counts.include`。排除与待定记录不进榜。
2. **可复算**：`score = w_lexical*lexical + w_recency*recency + w_multidb*multidb`，权重从 `resources/ranking.json` 读，不写死在代码里；`weights` 回显读到的值。
3. **同分稳定**：按 `record_id` 升序打破同分，绝不依赖输入顺序。
4. **不用模型打分**：`lexical` 是研究问题词与题名/期刊词的交集比例，`recency` 是年份的 min-max 归一，`multidb` 是来源库数目的结构信号。三者都可从产物字段直接重算。

## 3. 复用方式

1. 复制本文件与 `resources/ranking.json` 到你的技能目录。
2. 按 §1 从你的 `case.json` / `task.md` 抽取 `criteria[]`，只把可机械判定的三类接进 `decision`。
3. 按 §2 计算 `signals` 与 `score`，用 `record_id` 打破同分。
4. `scripts/selftest.py` 里有最小可运行样例，可直接改成你的夹具入口。

## 4. 不适用范围

判据抽取与排序不做语义理解、不做引文计量、不判断论文质量或新颖性；`screening` 只复述案例原文给的判据并把不通过项指出来，`ranking` 只给相对名次，不给「这篇更好」的结论。
