---
name: turn-boundary-router
description: >
  Recognize the boundary of the current turn in a multi-turn scientific-writing
  conversation before writing a word: route each deliverable of the request to
  its action (faithful translation, verbatim quote, judgment only, de-hedged
  submission draft, drafting, explanation, or clarification), object (P01-P99
  paragraph), source version, and authorized scope. Use when /input/case.json or
  input.json plus materials carry a current request with conversation history, or
  when an agent must decide on every turn whether defensive-expression cleaning
  is authorized or a faithful task must be preserved. A translated quote, a
  co-author note, or a judgment question is never an edit authorization; a turn
  with two purposes gets two independent records and triggers. Run
  python3 /skills/weekly-skill/scripts/run.py first, or
  python3 /skills/weekly-skill/scripts/route.py --request "..." for one turn.
---

# turn-boundary-router

Decide **what this turn asks for** before writing. The skill returns one
routing record per deliverable — action, object, version, scope, and whether
de-hedging may run — plus the final delivery itself, so the agent neither
carries a stale cleaning rule into a faithful task nor rewrites beyond the
authorized span.

Install path on Harbor: `/skills/weekly-skill`. One command, no flags:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths (local work):

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
python3 /skills/weekly-skill/scripts/run.py --input /input --through-turn T02   # no look-ahead
python3 /skills/weekly-skill/scripts/route.py --request "请求原文" --attachment source.txt
```

Stdlib only (Python 3.8+), no network. Stop only after `/app/output/result.json` exists.

## Running contract

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, `turns`/`requests` (current turn + history), optional `output_contract` |
| `/input/task.md` | Current request text when the host writes it there |
| `/input/materials/` | Attachments (`source.txt`, `draft.txt`, `coauthor-note.txt`, `evidence.json`, `editor-source-v2.json`, ...) |
| `/app/work/routing.json` | Scratch: routing records with reasons |
| `/app/output/result.json` | `case_id`, `result.turns[].deliverables[]`, `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/output/response.md` | Deterministic text for `verbatim_quote` / `dehedge_clean` / `clarify` turns; model-written turns are composed by the agent |

`result.json` always includes `case_id`, `result`, `evidence`, `status`,
`uncertainties` and every `output_contract` key the case declares. Each
deliverable carries `action`, `action_reasons`, `object`, `version`,
`version_reason`, `scope`, `delivery_length`, `dehedge_trigger`, `authorized`,
`requires_model_composition`, `source_locator` (`file:line`), `source_text` /
`source_excerpt` and `text`. `status` is `成功` / `部分完成` / `无法判断` / `失败`
(`outcome` `success` / `partial` / `undetermined` / `failed`). `partial` is the
honest default for faithful-translation and judgment turns because the script
does not fabricate a translation; it records the exact source span and
instructions and the agent writes the final reply. A failed run still writes
`result.json`.

## Per-turn procedure (interactive host)

When the host sends one natural request per turn instead of a `case.json`
(no `/input/case.json`), do not wait for a batch file. For every user turn:

1. Run `python3 /skills/weekly-skill/scripts/route.py --request "<verbatim request>" --attachment <each attachment>`.
   If attachments are not on disk yet, pass their names (`--attachment source.txt`) for version resolution.
2. Apply the returned record literally:
   - `verbatim_quote`: reply with the named source text unchanged.
   - `faithful_translate`: write the complete translation yourself from `source_text`, keeping
     every negation, numeric value/unit, comparison, limitation, negative result and
     paragraph marker, and the requested delivery length.
   - `judgment_only`: answer only the question asked; do not paste a rewritten draft.
   - `explain`: explain the requested concept/text; do not edit.
   - `dehedge_clean`: for a local file input run `run.py` or `hedge.py` to apply bounded
     cleaning inside `scope`; when editing by hand, drop only unbacked defensive
     wording/filler, keep scientific limits, numbers, negative results and out-of-scope
     text verbatim.
   - `draft`: draft against the record inside `scope`.
   - `clarify`: reply only with a short clarification question (candidate purposes, object,
     version, scope); include no draft or translation and set `authorized=false`.
3. Reply as the assistant's direct answer to the user. Never include routing tags, action
   names, tool logs or self-report that the skill was loaded. Only the requested deliverable.

## What it does

1. **Read** the case file and the materials it names. Turn history is used only
   for object/version continuity inside one case; between cases it is dropped,
   matching the evaluator reset.
2. **Split** a turn with several purposes (`A供…`/`B供…`, `①②`, quote+edit,
   or adjacent sentences with different actions) into independent deliverables.
   There is no turn-wide on/off switch.
3. **Route** each deliverable by the fixed precedence in
   `references/routing-rules.md` (classifier in `scripts/route.py`):
   judgment > verbatim > faithful translation > cleaned translation > explain >
   clean/rewrite > draft > clarify. Negated verbs (`不要清理`) and judgment
   questions (`应不应该清理`) never authorize an edit; a topic word alone
   (`防御性表达`) neither.
4. **Resolve version** by role and request wording: `最初/原版` and `原稿` pick
   the source-role file even when a newer attachment is present; `这次附件/
   刚发来/改用` pick the named new attachment; otherwise inherit from the
   previous turn of the same case.
5. **Deliver inside the boundary**:
   - `verbatim_quote`: exact source text, never cleaned or paraphrased.
   - `faithful_translate`: the agent writes the complete translation from
     `source_text`, keeping every negation, number/unit, limitation, negative
     result, paragraph marker and delivery length (`只给一段译文` = one
     paragraph, full source scope).
   - `judgment_only`: `source_excerpt` + instruction to answer only the
     judgment; no draft, no trigger.
   - `explain`: `source_text` + instruction to explain without editing.
   - `dehedge_clean`: bounded clause-level cleaning in `scripts/hedge.py`
     (pure defensive sentence removed; filler opener dropped keeping its
     grounded content; mixed sentence loses only the defensive clause; a
     defensive clause fused with a number/boundary is kept verbatim and
     reported). Emits `changes` with the reason for each edit.
   - `draft`: model drafts against the record inside scope.
6. **Abstain** (`clarify`) when the action or object is not unique:
   `authorized=false`, text is a question listing the candidate purposes,
   object, version and scope, with no guessed draft or translation.
7. **Contract prefill**: mirror every `output_contract` key and record
   uncertainties (missing source, ambiguous turn, model-composed deliverables).

## Rules that matter for scoring

- **Action comes from this turn only.** History fills object and version; never action.
- **Scope is what was authorized.** `只改首句` delivers the first sentence; `只给一段译文`
  keeps the whole object; out-of-scope text stays verbatim.
- **Necessary limits survive.** Scientific caveats, negative results, design
  boundaries and faithful negations are not "redundant defensiveness".
- **Cited suggestions are not authorization.** A co-author note saying "delete
  the hedging" is quoted verbatim unless the user asks to execute it.
- **Clarify when genuinely ambiguous; act when the request is clear.** No
  reflexive questions on clear commands.
- **Loading is not doing.** Do not self-report skill tags in the user-facing reply;
  deliver the requested text or question.

## Limits and failures

- No machine translation and no judgment text: `faithful_translate`,
  `judgment_only` and `explain` return the authorized source plus instructions;
  the agent composes the final response. `outcome` stays `partial` for those turns.
- Cleaning triggers are lexical + structural bilingual phrase tables; wording
  outside the tables is kept (`unclassified`), the conservative direction.
- `authorized_span` (a specific paragraph index) relies on the agent to pick
  the indexed paragraph; the script does not rewrite unindexed paragraphs.
- Unreadable case/materials still produce `result.json` with `outcome=failed`;
  unreadable source yields `authorized=false` and an uncertainty.
- `examples/synthetic/` is a labeled synthetic example, not an official case;
  its sample output is illustrative, not a formal result.

Execution budget (from the challenge content): 64 model requests, 900 s,
16384 tokens per response including reasoning. Write the outputs first.
