# curve-data-metrology

Direction A (upstream data truth / metrology) for challenge-c429b75d
「曲线图片的数据恢复与可编辑重绘」.

- Entry: `SKILL.md`. Contest CLI: `digitize.py <image> <meta.json> <output_dir>`.
- `scripts/`: pipeline modules + synthetic fixture generator + selftest + preview.
- `references/`: META_SCHEMA, CONTRACT, METHOD, LIMITS.
- `examples/`: SYNTHETIC fixture description (images generated at run time).
- `SUBMISSION.md`: 好任务 / 好作品 / 好效果.

Quick start:

```bash
python3 scripts/make_examples.py /tmp/fix
python3 digitize.py /tmp/fix/linear2/curve.png /tmp/fix/linear2/meta.json /tmp/out
python3 scripts/selftest.py /tmp/st
```
