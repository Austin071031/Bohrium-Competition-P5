# context-boundary-gate

Context-judgment skill for `ai-53cb5f80` (科研写作｜语境判别：AI 特征是否构成编辑问题).

Center of gravity: **downstream editorial-function adjudication and invariant boundary protection**.
The candidate set is already fixed by the upstream script; this skill decides each candidate's
contextual function, emits the protected boundary contract, and runs a fail-closed invariant gate so
that definitions, scope limits, method order, evidence boundaries, comparison baselines and
enumeration navigation are never mistakenly revised (which would trigger the severe-misjudgment cap
`R = min(40, R2+R3+R4)`).

## Run

```bash
python3 scripts/gate.py                    # /input -> /app/work -> /app/output
python3 scripts/gate.py --input DIR --work DIR --output DIR
python3 scripts/gate.py --overrides decisions.json   # optional agent override, always gated
python3 scripts/selftest.py                # synthetic end-to-end check
```

Python 3.8+ standard library only. The `.docx` manuscript is read-only throughout.

## Outputs

- `/app/output/result.json` — `case_id`, `result.judgments[]`, `evidence`, `status`, `uncertainties`, `output_contract`.
- `/app/work/verdict_trace.json` — per-candidate role, verdict, decision rule/source, gate notes.

## Synthetic example

`examples/synthetic/` is a **synthetic example**, not C01–C03 and not P01. It builds a minimal
OOXML Word file at run time (the package ships text only) with 8 yellow-highlight candidates, one
native comment and one paragraph-internal ordinal group. `python3 scripts/selftest.py` checks
baseline adjudication, the INV-1 severe-misjudgment flip, revision-scope narrowing, missing
manuscript, highlight-only candidate intake, and an over-extrapolated prescription fixture
(56 assertions).

## Key rules

- 句首空泛引导语与空泛评价 → 应修改，但只清理引导语/评价本身；命题、数字、引证与限定全部保留。
- 定义/适用条件/否定、方法顺序、证据边界、测量互证/比较基线、逻辑衔接、段内枚举 → 应保留。
- 观察性/相关性研究中的强处方 → 应修改，仅降为与设计相称的限定表述。
- INV-1 保护矩阵禁止把受保护功能的候选改为应修改；INV-2 修改范围不得超出锚点；INV-4 处理方向不得整段/全文重写。
- 不改写原稿、不扩大候选范围；状态用 成功/部分完成/无法判断/失败。

See `SKILL.md`, `SUBMISSION.md`, `CHANGELOG.md`, `references/BOUNDARY_MATRIX.md`.
