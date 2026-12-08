# Reasoning rules RSN-01 to RSN-07

Each rule has one discriminating question and one guard against over-reporting.
A finding may cite only one primary rule. If two rules apply, report the one that
explains why the conclusion fails and mention the other in `basis`.

## RSN-01 — Conclusion jump

**Question:** Does the stated conclusion require an intermediate step that the
paper never supplies (a mechanism, a comparison, a temporal order, a dose
contrast)?

**Report when:** the result is a single association or a single group observation
and the conclusion moves to a recommendation, a policy claim or a general law
without the missing step.

**Do not report when:** the missing step is conventional in the field and the
paper explicitly limits the conclusion. The limitation must be in the input.

**Example anchor:** a cross-sectional survey result followed by "policy should
change".

## RSN-02 — Undeclared load-bearing assumption

**Question:** Which assumption must be true for the inference to work, and is it
stated and defended?

**Report when:** the inference depends on an assumption that is neither stated nor
tested (for example, that non-responders resemble responders).

**Do not report when:** the assumption is explicitly labelled `stated_assumption`
and the paper explains why it is reasonable.

## RSN-03 — Alternative explanation not excluded

**Question:** Is there a second explanation for the same pattern that the design
cannot rule out (selection, confounding, regression to the mean, attrition)?

**Report when:** the paper presents one explanation as established while the
design leaves a plausible alternative unaddressed.

**Do not report when:** the alternative is measured, matched, randomised or
discussed as a limitation that changes the claim's strength.

## RSN-04 — Correlation treated as causation

**Question:** Does the design support a causal contrast (randomisation, temporal
order, counterfactual, intervention), or only an association?

**Report when:** the sentence uses a causal verb (`causes`, `drives`, `leads to`,
导致, 驱动) and the design is cross-sectional, observational without temporal
order, or otherwise unable to support that contrast.

**Do not report when:** the design is randomised controlled, the exposure is
manipulated, or the sentence is explicitly associational.

**Example anchor:** "Because relapse fell in the intervention group, the
intervention drives the observed difference" in a cross-sectional survey.

## RSN-05 — Overgeneralisation

**Question:** Does the conclusion extend from the analysed sample, setting or time
window to a wider population without a sampling argument?

**Report when:** a clinic sample is used to recommend national policy or a
single-centre result is stated as a general effect.

**Do not report when:** the paper explicitly limits the claim to the sampled
setting, or the wider claim is supported by a representative sampling frame.

## RSN-06 — Circular reasoning

**Question:** Is the conclusion used as its own premise, or is the outcome used to
define the exposure that is then said to predict the outcome?

**Report when:** the definition and the conclusion form a closed loop.

**Do not report when:** the same variable is measured twice for a legitimate
reliability or validation purpose, and the paper says so.

## RSN-07 — Counter-evidence ignored

**Question:** Does the paper cite a result that contradicts its claim, or omit a
reported result in its own tables that points the other way?

**Report when:** an input source contains the contrary result and the paper
neither reconciles nor limits the claim.

**Do not report when:** the contrary result is reconciled in the discussion, or
the cited source is not in the input and cannot be checked. In the latter case the
status is `to_recheck`, not `confirmed`.
