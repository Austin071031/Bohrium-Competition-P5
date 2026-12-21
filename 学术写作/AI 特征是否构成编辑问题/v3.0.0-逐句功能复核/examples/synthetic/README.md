# 合成示例

这是合成示例，不是 C01–C03，也不是 P01。`make_example.py` 在运行时生成
`synthetic_case.docx`，含 8 个黄色高亮候选、1 条批注和 1 个段内序数分组。
提交包只放文本，不放二进制 Word。

```bash
python3 examples/synthetic/make_example.py --out /tmp/sentence-review-input
python3 scripts/review.py --input /tmp/sentence-review-input \
  --work /tmp/sentence-review-work --output /tmp/sentence-review-out
```
