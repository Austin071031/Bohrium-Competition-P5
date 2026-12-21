# Synthetic example (not an official case)

`SYN-7817b701-01` is a five-turn labeled synthetic fixture used for local
end-to-end checks. It is **not** official case C01–C03 and not an answer key.

Turns cover: verbatim co-author quote + de-hedged submission draft in one turn
(T01), dual-use A faithful / B cleaned English deliverables (T02), ambiguous
follow-up requiring clarification (T03), faithful translation locked to the
original `source.txt` (T04), switch to `editor-source-v2.json` (T05).

Run it:

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
python3 scripts/run.py --input examples/synthetic --request "继续处理原稿P02，这次给我一段就行。" --work /tmp/w --output /tmp/o
```

`output.sample/` is the illustrative output of the batch run (including
`closures.json` copied from the work directory).
