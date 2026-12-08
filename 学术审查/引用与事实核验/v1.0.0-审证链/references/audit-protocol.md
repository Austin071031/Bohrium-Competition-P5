# Audit protocol

The protocol is a checklist, not a substitute for reading. Traverse the
manuscript in this order: abstract, methods, results, discussion, references.
Within each section, read every sentence that carries a citation, a number, a
causal verb, a novelty claim, or a norm statement. Record both problems and
checked-clean sentences.

## A. Factual consistency

| Rule | Check | Evidence needed |
| --- | --- | --- |
| A1 | A number in the prose is traceable to a table, figure, appendix or supplementary file. | Both locations and the two values. |
| A2 | Sample size and denominators agree across abstract, methods, results, tables and figures. | At least two locators with exact numbers. |
| A3 | Percentages have a stated base and mutually exclusive parts do not exceed 100%. | The percentage, its denominator and the sentence that defines the base. |
| A4 | Species, dose, instrument, time, site and version identifiers remain consistent. | Two occurrences with the identifier. |
| A5 | Publication status (preprint, published, corrected, retracted) is stated when it changes the claim. | A status signal in the input; otherwise `unknown`. |
| A6 | First/only/best claims state a search boundary and comparison set. | The claim plus the boundary sentence, or its absence. |

## B. Citation support

| Rule | Check | Evidence needed |
| --- | --- | --- |
| B1 | Every citation marker binds to one reference entry; report orphan, ambiguous and uncited entries. | Marker, reference entry and binding status. |
| B2 | Four-value verdict: supported, partially supported, unsupported, undetermined. | Claim quote and source passage quote, or `source_not_in_input`. |
| B3 | Overreach type: population, causal, magnitude, certainty, condition or version. | The exact noun/verb/number that exceeds the source. |
| B4 | A sentence with several citations is judged clause by clause. | Clause-level source mapping. |
| B5 | A review is not treated as the original study; citation chains are flagged. | The review passage and the original claim. |
| B6 | The paraphrase is compared with the source sentence, not merely with its title. | Both verbatim passages. |

## C. Method design

| Rule | Check | Evidence needed |
| --- | --- | --- |
| C1 | The design supports the causal verb used in the claim (control, assignment, temporality). | Design sentence plus claim sentence. |
| C2 | Randomisation, blinding, sample-size rationale and test assumptions are reported where needed. | Methods locator; missing item named. |
| C3 | Software, version, parameters and code are sufficient for reproduction. | Methods or availability statement. |
| C4 | The reported metric matches the metric defined in the methods. | Definition and result locator. |

## D. Statistical reporting

| Rule | Check | Evidence needed |
| --- | --- | --- |
| D1 | p values, confidence intervals and effect direction are mutually consistent. | The full statistical sentence. |
| D2 | Multiplicity and subgroup analyses are declared. | Analysis plan or a count of tests. |
| D3 | Significant digits, precision and unit conversions are consistent. | Two occurrences of the same quantity. |
| D4 | Missing data handling and changes in n are explained. | n at each stage plus a missing-data sentence. |
| D5 | Effect size and significance language match (for example, non-significant is not "no effect"). | Estimate, interval and wording. |

## E. Argument chain

| Rule | Check | Evidence needed |
| --- | --- | --- |
| E1 | The conclusion adds no step absent from the results. | Result sentence and conclusion sentence. |
| E2 | The argument does not assume the conclusion. | The circular premise. |
| E3 | Sample-to-population generalisation is bounded. | Sample description and population claim. |
| E4 | A comparative inference has an actual comparison group. | Design and inference. |
| E5 | Contradicting results or cited literature are not silently omitted. | The omitted result or source passage. |

## F. Academic norms

| Rule | Check | Evidence needed |
| --- | --- | --- |
| F1 | Authorship and contribution statements are present and non-contradictory. | Statement locator or its absence. |
| F2 | No undisclosed duplicate publication or text reuse is visible in the input. | Two locators with overlapping text. |
| F3 | Data and code availability are stated at the level needed to reproduce the result. | Statement locator or its absence. |
| F4 | Ethics approval and informed consent are reported for human/animal work. | Statement locator or its absence. |
| F5 | Conflicts of interest and funding are disclosed. | Statement locator or its absence. |
| F6 | Image reuse or duplication is judged only when the input permits comparison; otherwise `undetermined`. | Figure identifiers and a visible comparison. |

## Queue construction

`prepare_case.py` builds a three-tier queue. Tier 1 is stratified: explicit
task requirements first, then one seed for each of A-F, then one item from
abstract, methods, results and discussion, then every remaining cited sentence,
then every remaining numeric sentence. Tier 2 holds unselected method,
statistics and norms material. Tier 3 holds the remainder. The first tier is
capped at 40 items and split into batches of eight. Never adjudicate a batch
without reading the queued lines; never re-read the whole paper for each batch.

## Adjudication discipline

- A clean sentence is evidence too. Write it to `checked_clean` with a locator
  and one sentence of basis.
- Before a major or critical finding, search the whole extracted text for a
  passage that already supplies the missing step (appendix, methods, table
  footnote, next sentence). Record the result in `counter_evidence_checked`.
- When the source text is absent, the verdict is `undetermined`, not
  `unsupported`. Absence of the source is not evidence against the claim.
- A citation entry proves only that an entry exists. It does not prove support.
