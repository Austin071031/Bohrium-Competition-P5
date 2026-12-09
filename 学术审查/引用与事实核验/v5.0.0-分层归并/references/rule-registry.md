# Rule registry

Every `rule_id` in a finding must appear in this table. The severity cap is the
maximum level the rule can support; the adjudicator may choose a lower level.
"Can decide" and "cannot decide" bound the rule's claim. The last column records
the manual step the rule replaces, not a performance claim.

| Rule | Can decide | Evidence required | Severity cap | Cannot decide | Saves |
| --- | --- | --- | --- | --- | --- |
| FAC-01 | Whether a reported number or fact agrees with another place in the input | two verbatim locators and the same-unit/口径 check | critical | whether the underlying data are correct when raw data are absent | a manual hunt for the same number in two sections |
| FAC-02 | Whether a factual statement contradicts the input's own table or text | the statement and the conflicting cell/line | major | facts that require an external database | a table-to-text cross-read |
| FAC-03 | Whether a first/only/best/novel claim is matched by a stated search boundary | the novelty sentence and the boundary the paper states | minor | whether the claim is true against the whole literature | a search-boundary check |
| CIT-01 | Whether a cited source in the input supports the sentence that cites it | the citing sentence and the source passage in the input | critical | whether an unavailable source supports the sentence | opening the reference list and the cited passage together |
| CIT-02 | Whether a citation is used to support a stronger claim than the source states | both passages and a strength comparison | major | the source's own quality or retraction status | a strength comparison between two passages |
| CIT-03 | Whether a citation marker has no matching reference entry (orphan) | the citing sentence and the full reference list | minor | whether the intended source exists elsewhere | a marker-to-entry lookup |
| CIT-04 | Whether a reference entry is never cited in the text (uncited) | the reference list and a full-text marker scan | suggestion | whether the entry is a legitimate further-reading item | a two-way citation count |
| CIT-05 | Whether a citation marker is ambiguous between two or more reference entries | the marker, the candidate entries and the year/author signals | minor | which entry the author intended when both are plausible | an ambiguity resolution pass |
| MET-01 | Whether the design can answer the research question as stated | design description, allocation, temporality and endpoint | critical | whether the chosen design is the best in the field | a design-to-question check |
| MET-02 | Whether a control/comparator is adequate for the stated contrast | control description and the contrast it must support | major | whether an unstated control was actually run | a control-description audit |
| STA-01 | Whether a reported statistic is internally consistent with its own df, n or interval | the statistic, df/n, interval and the arithmetic relation | critical | reanalysis of raw data or a different model | arithmetic spot-checks on reported statistics |
| STA-01 (S1/S2/S3/S4/S7/S8/S9/S12) | The same, decided by the script: percent vs k/n, interval centre, estimate inside its own interval, statistic+df to p, p vs interval, table row total, proportion range, percent/proportion scale | the matching `stat_checks.json` entry, whose `status` and numbers the finding must copy | critical | a different model or raw data | the whole arithmetic pass |
| STA-02 | Whether a p value, interval or effect size is interpreted in the direction the number supports | the estimate, interval and the sentence interpreting it | major | the true effect size under unmeasured confounding | a direction/interval reading |
| RSN-01 | Whether a conclusion needs an intermediate step the paper never supplies | result sentence, conclusion sentence and the missing step | critical | whether the missing step is conventional in every discipline | a premise-to-conclusion walk |
| RSN-02 | Whether a load-bearing assumption is undeclared | inference and the assumption it needs | major | whether the assumption is true | an assumption inventory |
| RSN-03 | Whether a plausible alternative explanation is left unexcluded | design and the alternative | major | the size of the alternative explanation | an alternatives checklist |
| RSN-04 | Whether a causal sentence is supported by a causal design | design signals and the causal verb | critical | the true causal effect | a design-versus-verb check |
| RSN-05 | Whether a sample-to-population leap is made | sampling frame and the scope of the conclusion | major | the population effect | a scope check |
| RSN-06 | Whether the argument is circular | definitions and the premise/conclusion pair | critical | whether the circle is intentional in a definitional paper | a premise reuse check |
| RSN-07 | Whether contrary evidence in the input is ignored | the contrary result and the claim | major | whether an unavailable study is contrary | a counter-result search |
| CON-01 | Whether two author claims contradict each other | two `author_claim` anchors, each verbatim | critical | whether a hypothesis or cited view contradicts a result | a two-anchor consistency check |
| LNK-01 | Whether an announced analysis is delivered in methods/results/supplement | promise anchor and a full delivery search | critical | whether an undelivered analysis was done but not reported | a promise-delivery matrix |
| SEC-01 | Whether the abstract is stronger than the strongest body support | abstract sentence, body sentence, strength ladder | critical | whether the abstract is politically rather than scientifically motivated | a strength comparison |
| SEC-02 | Whether a methods metric is replaced or omitted in results | metric names in both sections | major | whether the substitution was pre-specified elsewhere | a metric inventory |
| FIG-01 | Whether a text reference matches its caption/cell | text sentence, caption and cell | major | whether the figure was generated from the same data | a text-to-caption check |
| NUM-01 | Whether the same quantity differs across sections under the same口径 | two locators, unit, denominator and time point, both from the prepared conflict list | major | whether the difference is clinically important | a cross-section number table |
| NUM-02 | Whether the same point estimate is printed with two different 95% intervals **within one stratum** (overalls are only compared with overalls; a subgroup that reuses a pooled estimate is not a conflict) | the estimate, its stratum and both intervals, from `interval_conflicts.json`, each anchor verbatim | major | which interval is correct when the raw data are absent; whether two similarly named subgroups are the same population | an abstract-to-table interval cross-read |
| NRM-01 | Whether a required ethics/consent/conflict/availability statement is absent | a full-document search with zero hits, plus every synonym the scan used | minor | whether approval exists outside the manuscript | a norms checklist |
| NRM-02 | Whether a declared norm is internally inconsistent | the declaration and the conflicting statement | minor | whether the declaration is truthful | a declaration cross-read |
| SRC-01 | Whether a cited source is retracted or withdrawn | the retraction signal and the citing sentence | major | whether the retraction was appealed | a source-status check |
| SRC-02 | Whether a cited source has a correction/erratum that changes the claim | the correction signal and the citing sentence | minor | whether the correction affects this specific use | a correction cross-read |
| SRC-03 | Whether a cited source is a preprint without peer review | the preprint marker on the source | minor | whether the preprint was later published | a publication-status flag |
| SUG-01 | A readability or structure improvement that does not change truth | the sentence and the proposed rewrite | suggestion | any truth, direction or reproducibility issue | a line-edit suggestion |
