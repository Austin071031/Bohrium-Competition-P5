# Admissibility rules

The gate is the whole point of this skill. These are the rules, verbatim, so a
reviewer can re-derive every verdict without reading the code.

## What counts as a premise

A sentence in the proposal, or a declared constraint, that commits to something
the material could confirm or contradict:

- a quantity (`600 GPU-hours`, `41,208 records`, `18 months`)
- a named dataset, licence or permission
- a personnel commitment
- a time window

Prose that commits to nothing ("the area is promising") is not turned into a
premise. The skill does not add premises the plan never stated.

## Admissibility gate

A quote may support a premise only if all three hold:

1. **Verbosity.** After NFKC normalisation, ligature folding (`ﬁ`→`fi`),
   de-hyphenation of wrapped words, and whitespace collapse, the quote occurs in
   the named source. Failure name: `quote_not_verbatim`.
2. **Page.** The recorded page exists in the source and contains the quote.
   Failure name: `locator_mismatch`.
3. **Line.** The line number resolves to a real line of that page that contains
   the quote. Failure name: `locator_mismatch`.

If the named source could not be read at all, the failure name is
`source_missing`, not `supported`.

When the case itself supplies a quote for a premise (`premises[].quote` +
`source` + `page`), that citation is judged as written. A different passage in
the material is never substituted for the one the case chose. The citation
stands or falls.

## Availability claims

A premise that asserts something is obtainable - "a site access agreement can be
obtained", "two annotators can be hired", "the extract needs no licence" - is not
supported by a passage that merely restates the requirement. It needs a
dispositive passage: available, granted, signed, confirmed, released, approved,
allocated, no restriction.

This is the rule that stops the most common failure in this task: quoting the
plan's own wish back at the plan and calling it evidence.

## Refutation

Exactly one rule, intentionally narrow:

> The premise attaches a figure to a noun; the material attaches a **different**
> figure to the same noun.

`41,208 records` against `412 records` refutes. `600 GPU-hours` against `120
GPU-hours` refutes. A negation in prose ("no agreement has been signed") is
never read as refutation, because that sentence is about the plan's requirement,
not about the world. Silence never refutes anything.

Everything a narrow rule cannot decide stays `assumption_unverified`. That is the
honest answer, and it is the reason the verdict is conditional.

## Verdict

```
any refuted / quote_not_verbatim / locator_mismatch / source_missing -> blocked
no supported premise                                                 -> undetermined
supported premises exist and any assumption stays open               -> conditional
all premises supported                                               -> feasible
```

`feasible` is reachable only when every single premise is supported. There is no
threshold, no weighting, and no way to average an assumption away.
