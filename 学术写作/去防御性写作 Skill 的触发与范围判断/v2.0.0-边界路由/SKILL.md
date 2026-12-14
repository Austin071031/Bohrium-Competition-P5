---
name: turn-boundary-router
description: >
  Route a multi-turn scientific-writing request to one explicit authorization
  record per deliverable — action, object, version, scope, and whether
  de-hedging may run — before any text is edited. Use when Harbor mounts this
  package at /skills/weekly-skill and /input/case.json (or input.json) plus
  materials carry a current request with a conversation history. ALWAYS run
  python3 /skills/weekly-skill/scripts/run.py first. Only the current request
  authorizes an edit: a faithful translation, a verbatim quote, or a
  judgment-only turn must never inherit an earlier turn's cleaning rule, and
  an ambiguous follow-up gets a clarification instead of a guessed draft.
---

# turn-boundary-router

Decide **what this turn is** before writing a word. The skill produces one
authorization record per deliverable and a first delivery, so the model edits
only what the current request allows.

Install path: `/skills/weekly-skill`. One command, no flags on Harbor:

```bash
python3 /skills/weekly-skill/scripts/run.py
```

Explicit paths (local work):

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

Stdlib only (Python 3.8+). Stop only after `/app/output/result.json` exists.

## Why it exists

The failure this skill prevents is not bad prose — it is a **stale rule**. The
author cleaned hedges in turn 1; turn 2 asks for a faithful translation; a
skill that keeps a global "cleaning is on" switch deletes the negation and
delivers a translation that says the opposite of the source. Same root cause
covers using the revised draft when the original was named, rewriting a whole
manuscript when one sentence was authorized, and handing over a guessed draft
when "再处理一下" named neither action nor object.

## What it does

1. **Read** `case.json` (or `input.json`) and the materials it names. Turn
   history is read from the case file when it carries `turns` / `requests`;
   between cases history is dropped, exactly as the evaluation resets it.
2. **Split** a request that carries two labelled purposes (`A供…` / `B供…`,
   `①②`) into separate deliverables. Never treat one turn as a single
   on/off switch.
3. **Route** each deliverable with `scripts/route.py` — action, object,
   version, scope, `dehedge_trigger` — in the fixed precedence order of
   `references/routing-rules.md`. Translation plus "keep the original meaning"
   resolves to `faithful_translate` even if a cleaning word also appears.
4. **Deliver** inside the routed boundary: the named version, the authorized
   span, no text from outside it. Hedges in an authorized cleaning span are
   left for the model to remove against the record; the script only normalizes
   whitespace. Faithful and verbatim deliverables are copied, never cleaned.
5. **Abstain** (`clarify`) when the action or the object is not unique. The
   clarification names the candidates and the object it read; it contains no
   drafted text and sets `authorized=false`.
6. **Contract prefill**: `case_id`, `result`, `evidence`, `status`,
   `uncertainties`, plus every `output_contract` key the case declares.

## Outputs

| File | Meaning |
| --- | --- |
| `/app/output/result.json` | Required: `case_id`, `result` (per-turn deliverables with action/object/version/scope/`dehedge_trigger`/locator), `evidence`, `status`, `uncertainties`, `output_contract` |
| `/app/output/response.md` | First delivery per turn: the text, or the clarification |
| `/app/work/classifications.json` | The routing records (scratch, not a delivery file) |

`status` is `成功` / `部分完成` / `无法判断` / `失败` (`outcome`
`success` / `partial` / `undetermined` / `failed`). `undetermined` is used
when a turn was ambiguous by design — the right answer there is the question,
not a draft. `partial` is the normal landing because no machine translation is
attempted.

## Inputs

| Path | Role |
| --- | --- |
| `/input/case.json` or `/input/input.json` | `case_id`, `turns`/`requests`, optional `output_contract` |
| `/input/task.md` | Current request, when the host writes it there |
| `/input/materials/` | Attachments of the turn (`source.txt`, `editor-source-v2.json`, `evidence.json`, …) |

Objects named `P01`–`P99` are extracted from a plain-text paragraph marker
(`P02 …`) or from a JSON `{"paragraphs":[{"id":"P02",...}]}` / `{"P02": …}`
shape. Every delivery carries a `file:line` locator.

## Rules that matter for scoring

- **Action comes from this turn only.** History fills in object and version;
  it never fills in an action.
- **Scope is what was authorized**, not what would read better: `只改首句`
  delivers the first sentence, `只给一段译文` delivers the whole named object
  (that phrase sets delivery length, not source span).
- **Necessary limits survive.** A scientific caveat, a negative result, a
  design boundary, or a faithful negation is not "redundant defensiveness"
  and is not removed by a cleaning action.
- **Cited suggestions are not authorization.** A co-author note that says
  "delete the hedging" is quoted, not executed, unless the user asks.
- **Loading is not doing.** Do not report that the skill ran; deliver the text.

## Limits and failures

- No machine translation: `faithful_translate` returns the source wording
  verbatim and the model writes the target language from it. That is why
  `outcome` stays `partial`.
- No semantic hedge deletion: the cleaning arm normalizes whitespace and hands
  the authorized span over; the removal itself is the model's job.
- Cue matching is lexical. A request that names an action in an idiom outside
  `references/routing-rules.md` falls through to `clarify` — safe, but slower.
- Unreadable case or materials still produce `result.json` with
  `outcome=failed` and the reason; already-read material still yields a record.
- `examples/` is a synthetic illustration, not an official case; its sample
  output is not a formal result.

Execution budget (from the challenge content): 64 model requests, 900 s,
16384 tokens per response including reasoning. Write the outputs first.
