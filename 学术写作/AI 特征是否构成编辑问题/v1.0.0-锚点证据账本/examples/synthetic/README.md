# 合成示例

这是合成示例，不是 C01–C03，也不是 P01。`make_example.py` 运行时生成
`synthetic_case.docx`（最小 OOXML Word），含 8 个候选锚点（黄标）与 1 个段内
序数分组（C01-8，附 Word 批注）。`input.json` 给出候选分组映射与输出契约。

```bash
python3 examples/synthetic/make_example.py --out /tmp/anchor-example-input
python3 scripts/ledger.py --input /tmp/anchor-example-input \
  --work /tmp/anchor-example-work --output /tmp/anchor-example-out
```

提交包内不放二进制 `.docx`；示例在运行时构建。
