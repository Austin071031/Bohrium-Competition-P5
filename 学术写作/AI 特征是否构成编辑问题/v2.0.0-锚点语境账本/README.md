# anchor-context-ledger

Context-judgment skill for `ai-53cb5f80` (科研写作｜语境判别：AI 特征是否构成编辑问题).

Center of gravity: **upstream anchor discovery, context window and evidence truth ledger**.
Before any verdict is trusted, the skill pins down which Word paragraph/highlight/comment/group is
each candidate, records a verbatim quote with `word/document.xml#p<n>` + `candidates.txt:<line>`
locators, resolves the surrounding outline heading and a 5-paragraph window, honors author edit
scope/locks, and runs a fail-closed gate that blocks deleting protected academic functions.

## Run

```bash
python3 scripts/ledger.py                 # /input -> /app/work -> /app/output
python3 scripts/ledger.py --input DIR --work DIR --output DIR
python3 scripts/ledger.py --genre 社会学项目论证 --author-scope "锁定 C03-1 段落为只读"
python3 scripts/ledger.py --stage prepare ...      # write ledger only
python3 scripts/ledger.py --stage finalize ...     # merge decisions.json + gate -> result.json
python3 scripts/selftest.py               # synthetic end-to-end check
```

Python 3.8+ standard library only. `.docx` is read as OOXML zip; no third-party packages.

## Outputs

- `/app/output/result.json` — `case_id`, `result.judgments[]`, `evidence`, `status`, `uncertainties`, `output_contract`.
- `/app/output/evidence_ledger.json` — full anchor ledger (offsets, context window, section context, comments, discovery source, gate audit).
- `/app/output/run_record.json` — reproducibility record (version, input hashes, config, outcome, uncertainties).
- `/app/work/candidates.txt` — paragraph dump backing the locators.

## Synthetic example

`examples/synthetic/` is a **synthetic example**, not C01–C03 and not P01. It builds a minimal OOXML
Word file at run time (the package ships text only) with 8 yellow-highlight candidates, one native
comment, and one paragraph-internal ordinal group. `scripts/selftest.py` checks baseline judgments,
gate flipping, scope restriction, missing manuscript, highlight-only discovery, an
over-extrapolated prescription fixture, a sociology-style proposal fixture (ethics/theory/method/
research design/causal overreach/slogan/ordinal grouping), author scope locking, Word-note locking,
and grouped-enumeration gate blocking (100 assertions).

## Key rules

- 形式命中只作为 `observed_features` 记录，不自动代表应修改。
- 句首空泛引导语（值得注意的是，/ 综上所述，/ 首先，）应修改，但只清理引导语；其后若承担强保护功能则判应保留，命题受保护。
- 定义、适用条件、否定范围、方法顺序、伦理审查与知情同意、理论框架、研究设计、证据边界、测量互证、比较基线、带限定语的结果解释 → 应保留；门禁强制翻转越权修改。
- 段内序数枚举（其一…其五 / 第一…第六）按 `candidate_groups` 合并为一个候选、输出一次，应保留。
- 观察性/相关性研究中的强处方（必须全面推行…）与强因果断言（直接导致…）→ 应修改，降为与设计相称的限定表述。
- 作者范围或锁定要求点名只读的候选/段落 → 应保留，门禁阻止任何修改。
- 不改写原文，不扩大候选范围；缺失在 `uncertainties` 中如实记录，状态用 成功/部分完成/无法判断/失败。

See `SKILL.md`, `SUBMISSION.md`, `CHANGELOG.md`, `references/ANCHOR_RULES.md`.
