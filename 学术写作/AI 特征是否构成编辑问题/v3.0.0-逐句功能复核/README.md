# sentence-function-review

语境判别 Skill，挑战 `ai-53cb5f80`。判断单位是候选所在句：先读原句、前后句、批注和作者范围，再决定这句承担什么功能。

## 运行

```bash
python3 scripts/review.py
python3 scripts/review.py --input DIR --work DIR --output DIR
python3 scripts/review.py --stage prepare --input DIR --work DIR --output DIR
python3 scripts/review.py --stage finalize --input DIR --work DIR --output DIR
python3 scripts/selftest.py
```

仅依赖 Python 3.8+ 标准库。`.docx` 按 OOXML 读取。

## 输出

- `/app/output/result.json`：`case_id`、`result.judgments[]`、`evidence`、`status`、`uncertainties`
- `/app/output/sentence_review.json`：逐候选原句、前后句、批注与作者范围
- `/app/work/sentences.txt`：段落转储，供定位回查

## 合成示例

`examples/synthetic/` 是合成示例，不是 C01–C03，也不是 P01。示例在运行时生成 Word，提交包不放二进制文件。
