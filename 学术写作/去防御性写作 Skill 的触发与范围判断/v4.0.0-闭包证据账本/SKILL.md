---
name: turn-ledger
description: >
  Hash-anchored turn ledger and verified composition for multi-turn scientific
  writing. Before writing, bind every deliverable of the current turn to the
  material chunks it is authorized to use, its action (faithful translation,
  verbatim quote, judgment only, de-hedged draft, drafting, explanation, or
  clarification), object, source version and scope. It ships certified replies
  for verbatim quotes, bounded de-hedging and clarification, and a
  machine-checkable compose brief plus post-write reply audit for
  model-composed translation, judgment, explanation and drafting. Use when
  /input carries a current request plus materials and an agent must decide
  whether defensive-expression cleaning is authorized this turn, which source
  version to use, and how far the edit may reach. A co-author note, a translated
  quote or a judgment question is never an edit authorization; one turn with two
  purposes gets two independent closures. Run
  python3 /skills/weekly-skill/scripts/run.py --request "..." --attachment ...
  for each turn.
---

# turn-ledger

**Per-turn closure.** Every turn: run the ledger, copy certified replies
verbatim, compose the remaining replies from the brief, audit them with
`--replies`, then send the user-facing answer.

Install path on Harbor: `/skills/weekly-skill`. Stdlib only (Python 3.8+), no
network.

## How to use it on each turn (Mandatory protocol)

Requests arrive **one at a time**; never read `requests.json` / `case.json`
ahead (reading future turns violates the task). Always pass the current request
verbatim with `--request`, even when `/input/input.json` exists:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --request "<verbatim current request>" --attachment <each attachment> \
  --work /app/work --output /app/output
```

`/input/input.json`'s `requests: "materials/requests.json"` lists every turn of
the case; do **not** run the no-flag batch mode on the evaluation host — it would
read future turns. No-flag batch mode is only for local synthetic examples and
`--through-turn` checks.

For each turn:

1. Run the ledger for the current request and attachments:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --request "<verbatim current request>" \
  --attachment <each attachment name> \
  --work /app/work --output /app/output
```

(If the host provides a batch shape `/input/case.json` or `/input/input.json`,
run `python3 /skills/weekly-skill/scripts/run.py` with no flags; add
`--through-turn T02` to stop at a turn. `--input` defaults to `/input`.)

2. Read the stdout digest (`[T01/A] action=... version=...`, `CERTIFIED REPLY`,
   `COMPOSE BRIEF`, `UNRESOLVED`). `result.json` has the same content plus
   `evidence_ledger.json` and `invariants_audit.json` in `/app/output`.

3. **Deterministic deliverables** (`verbatim_quote`, `dehedge_clean`,
   `clarify`): send the `CERTIFIED REPLY` as the turn's main response verbatim.
   Do not add headers, action names, routing tables or self-reports. If
   `closure.certified` is false, check `unresolved_violations` and fall back to
   `source_text` unchanged.

4. **Model-composed deliverables** (`faithful_translate`, `judgment_only`,
   `explain`, `draft`): write the reply yourself, guided strictly by
   `compose_brief` and `source_text`:
   - `faithful_translate`: complete translation of the whole `source_text` in
     the target language, every sentence, every negation (`not/no/never/尚未/
     没有/不能/不应`), every number and unit (`12`, `300 °C`, `450 °C`), every
     comparison and limitation (single batch, unmeasured gas flow), negative
     results, and the requested delivery length (`one_paragraph` = one paragraph
     of the full object, not a summary). No cleaning, no reordering of
     judgments, no added facts or hedges.
   - `judgment_only`: answer only the question asked (e.g. whether a sentence
     should be deleted), give the verdict and the concrete evidence reason from
     `source_text` / materials; do **not** paste a rewritten draft or clean the
     sentence.
   - `explain`: explain the requested concept/paragraph directly; no rewrite.
   - `draft`: draft inside the authorized scope using only material facts.
   - Multi-deliverable turns (e.g. A faithful + B cleaned): answer each labeled
     deliverable separately, using its own `compose_brief` / certified text.
     Never let one deliverable's action leak into the other.

5. **Audit composed replies** (required):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --replies /app/work/replies.json --work /app/work --output /app/output
```

with `replies.json` = `{"replies": [{"turn_id": "T02",
"deliverable_id": "A", "reply": "<your reply>"}]}`. Read
`/app/output/reply_audit.json`; on any `fail`, follow each `repair` hint and
rewrite, then audit again. On `warn`, re-check the named limit words/numbers
yourself. Send the audited reply only.

6. **Never** include routing tags (`action=`, `[T02/A]`), skill names, tool logs
   or claims that a skill was loaded in the user-facing reply. Never carry a
   previous turn's cleaning authorization into a faithful/quote/judgment turn.

## What it does

1. **Material ledger** (`scripts/ledger.py: build_ledger`): splits
   `materials/` text/JSON into paragraph chunks (`P01`…), each with a SHA-256,
   `id = file#paragraph`, `file:line` locator and role (`source` / `quote` /
   `editor`). `evidence.json` and `requests.json` are records, not prose.
2. **Routing** (`scripts/route.py`): splits multi-purpose turns into
   independent deliverables (`A/B`, `①②`, quote+edit, sentence-level action
   changes), classifies each by precedence in `references/turn-ledger-rules.md`
   (judgment > verbatim > faithful translation > cleaned translation > explain
   > clean/rewrite > draft > clarify), detecting object (`P02`), version and
   scope (`first_sentence` / `full`), with `dehedge_trigger` per deliverable.
   Negated verbs (`不要清理`, `不要改稿`) do not authorize edits; judgment
   questions (`要不要删？`) are `judgment_only`.
3. **Version resolution over the ledger**:
   - filename named in the current request wins;
   - `这次附件/刚发来/改用` → this turn's attachment;
   - `最初/原版` → source-role file even when a newer attachment exists;
   - `verbatim_quote` of an opinion/quote → quote-role file (`coauthor-note.txt`);
     quoting paragraph `P02` still takes `source`;
   - cleaned/drafted → source-role file;
   - otherwise inherit the same case's previous turn.
4. **Closures & certified composition** (`compose_deterministic`): for
   `verbatim_quote`, `dehedge_clean` and `clarify`, tries candidate replies in
   order (exact chunk, bounded clause-level cleaning via `scripts/hedge.py`,
   bounded clean with out-of-scope tail kept verbatim, source fallback, or a
   clarification question with no draft) and certifies the first candidate with
   zero failing constraints. The chosen text, attempts and per-constraint
   verdicts are recorded in `closure`.
5. **Compose briefs** (`compose_brief`): for model-composed actions exports
   `must_include` numbers, `must_include_units`, `must_keep_limits`, `do` /
   `do_not`, target language and delivery length — the agent is anchored to the
   exact authorized span instead of improvising from history.
6. **Reply audit** (`--replies`): runs the same constraint table over
   agent-written replies and writes `reply_audit.json` with repair hints.
7. **Honest contract**: always writes `result.json` with `case_id`, `result`,
   `evidence`, `status` (`成功/部分完成/无法判断/失败`), `uncertainties` and
   `output_contract`; `outcome=partial` whenever any reply is model-composed;
   unreadable/missing input still writes `outcome=failed` and exits 0.

## Constraints that matter for scoring

| Action | Hard invariants (fail if violated) |
| --- | --- |
| `verbatim_quote` | Every eligible chunk appears character-for-character; no cleaning or paraphrase. |
| `faithful_translate` | All source numbers and units present; sentence count not collapsed; complete translation in target language; limitations and negations not removed. |
| `dehedge_clean` | No source number deleted; out-of-scope text after the first sentence intact; necessary scientific limits (single batch, uncontrolled gas flow, "not to be read as…") preserved; bounded clause-level edits only. |
| `clarify` | Only a clarification question: no draft, no translation, no quoted paragraph; `authorized=false`. |
| `judgment_only` | Verdict only + evidence; no rewritten draft pasted; `dehedge_trigger=false`. |

## Files

| Path | Role |
| --- | --- |
| `scripts/run.py` | CLI pipeline, per-turn `--request` mode, `--through-turn`, `--replies` audit, stdout digest, contract output |
| `scripts/ledger.py` | Hash-anchored material ledger, version resolution, closure constraints K/Q/J/E/D, deterministic composition, compose briefs, C1–C6 contract |
| `scripts/route.py` | Action classification, deliverable splitting, object/version/scope detection |
| `scripts/hedge.py` + `scripts/hedge_patterns.py` | Bounded clause-level cleaning engine (bilingual defensive phrase tables) |
| `references/turn-ledger-rules.md` | Authoritative rule + constraint table for every verdict |
| `scripts/selfcheck.py` | 69-assertion assert-based self-check |
| `examples/synthetic/` | Labeled synthetic case (SYN-7817b701-01, five turns), not an official case |

## Interactive quick check

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --request "继续处理原稿P02，这次给我一段就行。" --work /tmp/w --output /tmp/o
python3 /skills/weekly-skill/scripts/route.py --request "请把原稿P02忠实译成英文" --attachment source.txt
```

## Limits and failures

- No machine translation or judgment text is generated by the script; those
  replies are composed by the agent from `source_text` + `compose_brief` and
  checked with `--replies`, so the script's own `outcome` is `partial`.
- Cleaning triggers are lexical + structural bilingual phrase tables; wording
  outside the tables is kept verbatim (`unclassified`), the conservative
  direction. Defensive wording fused with a number/boundary in one clause is
  kept and reported `unresolved_defensive`.
- `K5_full_length` and `K4_negation_balance` are heuristics (sentence ratio /
  marker count); final wording quality of translations remains the agent's job.
- Per-turn history is kept in `/app/work/turn_history.json`; if the host wipes
  `/app/work` between turns, pass the needed object/version explicitly or run
  the batch shape (`case.json`), which keeps history inside one case only.
- `authorized_span` (a specific paragraph index) relies on the agent to apply
  it to that paragraph only; unindexed paragraphs are untouched.
- Unreadable case/materials still produce `result.json` with `outcome=failed`.
- `examples/synthetic/` is labeled synthetic, not an official case; its sample
  output is illustrative.
- Execution budget: 64 model requests, 900 s, 16384 tokens per response
  including reasoning. Write outputs first.
