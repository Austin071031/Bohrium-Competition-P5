# Source status

Source status is decided only from signals in the input. A missing signal is
`unknown`; it is never a licence to write "retracted" or "published".

## Input signals

| Signal in the input | Output `publication_status` | Output `version_status` | Evidence to record |
| --- | --- | --- | --- |
| A `Retraction Notice`, `Retracted`, `Expression of Concern` paragraph or a separate retraction/correction file | `published` (or `unknown` if the venue is absent) | `retracted` or `corrected` | The notice's locator and the sentence that names the article. |
| DOI or citation string carries `v1`, `v2`, `arXiv`, `bioRxiv`, `medRxiv`, or the text calls itself a preprint | `preprint` | `as_cited` | The version string or self-description. |
| A formal journal citation (volume, issue, pages) with no preprint marker | `published` | `as_cited` | The reference entry. |
| Both a preprint and a formal version are in the input | `published` | `superseded` | Both locators and the changed result. |
| Year, venue or volume in the reference entry conflicts with the in-text marker | Keep the cited status | `unknown` + `version_conflict` | Both strings; put the conflict in `uncertainties`. |
| An `updates`, `corrections` or `errata` file is supplied | Follow the file | `corrected` | The file locator and affected passage. |
| No status signal | `unknown` | `unknown` | Say so in `limits`; do not guess. |

## State machine

```text
unknown --(formal citation)--> published --(correction notice)--> corrected
unknown --(version suffix/self-label)--> preprint --(formal version in input)--> superseded
published/preprint --(retraction notice)--> retracted
any --(conflicting identifiers)--> version_conflict (keep the prior status)
```

`retracted` is terminal for the verdict unless the retraction itself is
retracted in the input. A retracted source carrying a main conclusion is
`critical`. A corrected source is re-read at the corrected passage; if the
correction changes the number or direction, the verdict is re-judged rather
than mechanically downgraded.

## Required fields

Every finding with a citation source records:

```json
{
  "publication_status": "published|preprint|unknown",
  "year": 2021,
  "venue": "Journal name or blank",
  "doi_or_id": "the identifier exactly as written in the input",
  "access": "in_input|not_in_input",
  "version_status": "as_cited|superseded|corrected|retracted|unknown",
  "locator": "refs.json:ref[12] or sources/lee2021.pdf:p3:L88",
  "snapshot": "text/lee2021.txt:L88-L96 | sha256:...",
  "quote": "verbatim source passage"
}
```

## Prohibitions

- Do not append a DOI suffix, volume or page that is absent from the input.
- Do not write "the source has been retracted" without a retraction signal.
- Do not treat "the reference entry exists" as "the source is real".
- Do not verify identity online. The fixed limit is: source identity was not
  checked against external registries.
- If the source is absent, set `access: not_in_input` and verdict
  `undetermined`; leave `source.quote` empty and put `source_not_in_input` in
  `support_gap`.
