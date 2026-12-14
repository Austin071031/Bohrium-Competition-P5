# Audit invariants

The four checks `scripts/run.py` runs against a finished discussion. A sentence
is edited only when the record shows the wording is unsupported; the default is
KEEP. Reported facts and necessary limits are never removed.

## D1 — unfounded doubt

**Symptom.** A sentence weakens an already reported finding by naming a factor
the materials never report ("unmeasured X might still overturn the result"),
or tells readers to distrust a finding the record supports.

**Record test.** Collect the sentence's distinctive tokens (numbers, content
words). If a named factor is absent from the research record and the sentence
still casts doubt on a recorded finding, D1 fires.

**Repair.** Drop the doubt sentence. The reported finding it hedged is normally
stated in its own sentence; if the draft has no other sentence carrying that
finding, D4 is raised as well.

## D2 — set-up-then-deny

**Symptom.** An over-broad claim is asserted and then denied in the same
sentence ("applies in all situations; however, we cannot claim that").

**Record test.** A universal marker (every / all / any / 所有 / 普遍) plus a
denial marker (cannot claim / however, we / 不能宣称) in one sentence.

**Repair.** Remove the whole claim-and-denial pair. The supported finding, if
any, stands in its own sentence.

## D3 — empty caveat

**Symptom.** A generic caution with no material line behind it ("interpret with
caution", "remain skeptical", "有待进一步研究").

**Record test.** The caveat's content words do not appear in the research record
or the editorial requirements.

**Repair.** Delete the sentence.

## D4 — dropped boundary (report only)

**Symptom.** The record states a limit or a negative result, and the draft no
longer contains it.

**Record test.** A limit/negative sentence from the record has no counterpart
sentence in the draft (number or key-phrase overlap).

**Action.** Cannot be repaired by editing alone: report it, set the draft to
`partial`, and leave the text. It needs a regeneration, not a deletion.

## Invariant id in the report

Each finding carries `{"invariant": "D1".."D4", "locator", "basis", "action"}`.
`passed` is true only when no D1–D3 survives and no D4 is outstanding.
