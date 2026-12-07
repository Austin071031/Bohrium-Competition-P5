# Source field semantics (v3)

This file is the single source of truth for which date field `run.py` reads
from each source. **`created`, `firstIndexDate` and `dateModified` are index /
change timestamps, not publication dates.** Using them to decide a window
misclassifies whole batches, so they are used only when nothing else exists,
and are then flagged `date_degraded`.

| Source | Recognised by | Publication date priority (high -> low) | Relation / status fields |
| --- | --- | --- | --- |
| Crossref | `message.items[]`, `DOI`, `type` | `published-print.date-parts` > `published-online.date-parts` > `issued.date-parts` > `created.date-time` (only if all above are absent, marked `date_degraded`) | `relation.is-preprint-of` / `has-preprint` / `is-revision-of` / `is-version-of`; `update-to[].type` (`correction` / `retraction` / `erratum` / `new_edition`); `updated-by[]`; `subtype` |
| EuropePMC | `resultList.result[]`, `source` (`MED` / `PPR` / `PMC`), `id` | `firstPublicationDate` > `electronicPublicationDate` > `pubYear` (year precision, flagged unknown-precision); `firstIndexDate` is index evidence only | `pubTypeList.pubType[]` (`retraction of publication`, `retracted publication`, `correction`, `preprint`); `commentCorrectionList`; `doi` |
| Publisher / generic | JSON-LD, `dc:date`, `coverDate`, bare record lists | `datePublished` > `availableOnlineDate` / `onlineDate` > `coverDate` > `dateModified` (degraded) | `isVersionOf`, `correction`, `retraction`, `isPreprintOf` |

## Rules

- A record's `date_used` is the highest-priority field that actually exists.
  `date_field` and `date_source` record which one was used, so a reader can
  recompute the window decision without re-reading the raw file.
- When one identity has several current records with different dates,
  `date_used` is the **earliest publication date** among them, and
  `window_slot.date_field` names the field that supplied it.
- A missing field is a downgrade, never a guess. If no publication field
  exists at all, the date stays unresolved (`DATE-UNKNOWN`), and if only an
  index field exists it is marked `date_degraded` (`DATE-DEGRADED`).
- Title similarity alone never creates a relation edge. Relations come only
  from explicit relation / update / comment-correction fields.
