# curve-svg-render-contract

Direction B (downstream rendering engineering / editability audit) for
challenge-c429b75d 「曲线图片的数据恢复与可编辑重绘」.

- Entry: `SKILL.md`. Contest CLI: `digitize.py <image> <meta.json> <output_dir>`.
- `scripts/`: spec (contract compiler), raster, recover, svgdoc, audit,
  make_examples, selftest, svg_preview.
- `references/`: META_SCHEMA, CONTRACT, RENDER_CONTRACT, AUDIT, LIMITS.
- `examples/`: SYNTHETIC fixture description (images generated at run time).
- `SUBMISSION.md`: 好任务 / 好作品 / 好效果.

Quick start:

```bash
python3 scripts/make_examples.py /tmp/fixB
python3 digitize.py /tmp/fixB/twin_line/curve.png /tmp/fixB/twin_line/meta.json /tmp/outB
python3 scripts/selftest.py /tmp/stB
```
