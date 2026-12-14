# Examples (EXAMPLE ONLY, not an official case)

`input/` is a small illustrative LaTeX project: a `jrm`-style case with a main
file, three `\input`ed sections, a `.bib`, and a figure. It contains deliberate
defects so the reports have content:

- a 4-cell row in a 3-column table (`sections/methods.tex`);
- an unterminated `itemize` (`sections/discussion.tex`);
- a `\ref` to a label that was never defined;
- a `\cite` key absent from `refs.bib`;
- an uncited bibliography entry.

Run the skill against it:

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input examples/input --work /tmp/work --output /tmp/out
```

The resulting files under `/tmp/out` are shown (verbatim) in
`examples/output.sample/`. They illustrate the interface only and are not a
formal case result.
