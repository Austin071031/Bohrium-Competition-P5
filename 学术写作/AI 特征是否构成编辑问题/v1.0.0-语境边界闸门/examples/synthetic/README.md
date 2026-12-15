# 合成示例

这是合成示例，不是 C01–C03，也不是 P01。`make_example.py` 运行时生成
`synthetic_case.docx`（最小 OOXML Word），含 8 个候选锚点（黄标）与 1 个段内
序数分组（C01-8，附 Word 批注）。

```bash
python3 examples/synthetic/make_example.py --out /tmp/context-example-input
python3 scripts/gate.py --input /tmp/context-example-input \
  --work /tmp/context-example-work --output /tmp/context-example-out
```

提交包内不放二进制 `.docx`；示例在运行时构建。
