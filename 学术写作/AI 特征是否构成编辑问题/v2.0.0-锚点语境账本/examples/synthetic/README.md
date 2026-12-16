# 合成示例

这是合成示例，不是 C01–C03，也不是 P01。`make_example.py` 运行时生成
`synthetic_case.docx`（最小 OOXML Word），含 8 个候选锚点（黄标）与 1 个段内
序数分组（C01-8，附 Word 批注）。`input.json` 给出候选分组映射与输出契约。

`make_extra.py` 另行生成扩展合成夹具（处方过度外推、社会学项目论证、作者锁定段落、
Word 正文内的作者范围说明），仅由 `scripts/selftest.py` 在临时目录调用，不作为固定案例结果。

```bash
python3 examples/synthetic/make_example.py --out /tmp/anchor-example-input
python3 scripts/ledger.py --input /tmp/anchor-example-input \
  --work /tmp/anchor-example-work --output /tmp/anchor-example-out
```

提交包内不放二进制 `.docx`；示例在运行时构建。`scripts/selftest.py` 会依次跑默认样例与全部
扩展夹具（100 项断言）。
