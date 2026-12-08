# Source status state machine

A citation cannot support a claim if the cited work has been withdrawn, corrected
in a way that changes the number, or has not been peer reviewed. The status is a
property of the cited work, not of the citing sentence.

## States

| State | Signal in the input | Rule | Handling |
| --- | --- | --- | --- |
| `retracted` | retracted, retraction notice, expression of concern, withdrawn, 撤稿, 收回, 关注声明 | SRC-01 | report `source_status`; the affected claim loses that support |
| `corrected` | erratum, corrigendum, correction, 更正, 勘误 | SRC-02 | report only when the correction touches the number or direction used |
| `preprint` | preprint, arXiv, bioRxiv, medRxiv, SSRN, 预印本 | SRC-03 | report as a reliability caveat, not as an error |
| `published` | a journal, volume and pages with no withdrawal signal | none | no finding |
| `unknown` | no signal, or the entry is not in the input | none | do not guess; a missing source is `to_recheck` |

## Rules

1. The status comes only from text in the input. Never assume a work is
   retracted or published from memory or from a DOI.
2. A retracted source makes support `undetermined`, not `unsupported`: the claim
   may still be true, but this source can no longer carry it. Write
   `to_recheck` when no replacement source is available.
3. A preprint is not an error. Report it as `preprint` with severity `minor` or
   as a limits note; do not call the citation unsupported for being a preprint.
4. A correction matters only when it changes the value or the direction the
   citing sentence relies on. A typo correction elsewhere is not a finding.
5. When the source is not in the input, the state is `unknown`; do not report a
   status finding and do not invent one.
