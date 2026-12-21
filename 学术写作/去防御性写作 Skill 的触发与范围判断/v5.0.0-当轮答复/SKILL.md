---
name: turn-reply
description: >
  Per-turn reply contract for multi-turn scientific writing. On every turn,
  bind the current request to one action, object, source version and scope,
  then print either a ready-to-send USER_REPLY or a WRITE_REPLY brief locked
  to the authorized source span. Use when a writing agent must decide whether
  defensive-expression cleaning is authorized this turn, which version to use,
  and how far an edit may reach. A co-author note, a faithful translation or a
  judgment question is never an edit authorization. Run
  python3 /skills/weekly-skill/scripts/run.py --request "..." for each turn
  and send only the printed reply text.
---

# turn-reply

Every turn, run one command, then send only the reply text it names.

Install path: `/skills/weekly-skill`. Stdlib Python 3.8+, no network.

## Mandatory protocol

Requests arrive one at a time. Pass the current user message verbatim. Do not
open `requests.json`, `case.json` future turns, or any later request.

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --request "<verbatim current user message>" \
  --attachment <each attachment named this turn> \
  --work /app/work --output /app/output
```

If this turn names no attachment, omit `--attachment`. Do not run the script
with no `--request` on the evaluation host.

Then:

1. If stdout contains `USER_REPLY` … `END_USER_REPLY`, the main response is
   exactly that text. Add no heading, action name, routing table, or skill
   self-report.
2. If stdout contains `WRITE_REPLY`, write only the requested deliverable:
   - `faithful_translate`: translate the whole `SOURCE` span. Keep every
     sentence, negation, number, unit, comparison and limitation. Do not clean,
     summarize, or add facts. `one_paragraph` means one paragraph of the full
     object.
   - `judgment_only`: give the verdict and the evidence reason. Do not paste a
     rewritten draft.
   - `explain`: explain the asked span. Do not rewrite it.
   - `draft`: draft only inside the authorized scope, using material facts.
   - A turn with both a certified block and a source block answers each
     labeled deliverable separately. Certified text is copied unchanged.
3. Never carry a previous turn's cleaning authorization into a faithful,
   quote, or judgment turn.
4. The user-facing reply contains only the deliverable text. No `action=`,
   `USER_REPLY`, skill name, or tool log.

`--replies` is optional. Use it only if a composed reply may have dropped a
number or a limitation.

## What the command decides

- Action precedence: judgment > verbatim quote > faithful translation >
  cleaned translation > explain > clean/rewrite > draft > clarify.
- Negated verbs (`不要清理`, `不要改稿`) do not authorize edits.
- A vague follow-up (`继续处理…给我一段就行`) asks which purpose is wanted and
  delivers no draft.
- Version: filename in the current request > this turn's attachment when the
  request says 这次附件/改用 > original source when the request says 最初/原稿 >
  quote file for an opinion quote > previous turn of this case.
- Scope: `只改首句` edits only the first sentence and keeps the tail verbatim.
- Quote and cleaned draft in the same turn stay two independent deliverables.

## Files

| Path | Role |
| --- | --- |
| `scripts/run.py` | Per-turn `--request` entry; prints `USER_REPLY` or `WRITE_REPLY` |
| `scripts/ledger.py` | Material ledger, version lock, certified quote/clean/clarify |
| `scripts/route.py` | Action, object, version, scope, multi-deliverable split |
| `scripts/hedge.py` | Bounded clause-level cleaning; keeps numbers and limits |
| `references/turn-ledger-rules.md` | Rule table |
| `scripts/selfcheck.py` | Local assertions |

## Limits

- The script does not translate or write judgments. Those replies come from
  `SOURCE` plus the keep-lists.
- Cleaning is lexical. Unknown defensive wording is kept.
- History lives in `/app/work/turn_history.json`. If the host wipes `/app/work`,
  name the object and version in `--request` context by repeating them from the
  current user message.
- Missing input still writes `result.json` with `outcome=failed` and exits 0.
