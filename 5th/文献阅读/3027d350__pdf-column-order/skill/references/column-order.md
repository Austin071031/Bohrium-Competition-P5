# Column order rules

- Word boxes come from the PDF text layer. Tokens are copied, not rewritten.
- Header band: top 8% of page height. Footer band: bottom 8%.
- A header or footer line is isolated from body text when the same string
  appears on at least two pages. On a one-page PDF the band is still recorded
  in `headers` / `footers` and kept out of body blocks when it sits in the band.
- Column split: largest center-x gap whose midpoint lies between 28% and 72%
  of page width, and whose gap is at least 18 pt.
- Reading order on a two-column page: full-width lines above the body, then
  left column top to bottom, then right column top to bottom, then remaining
  full-width lines.
- A word that crosses the split by more than 8 pt is treated as spanning.
