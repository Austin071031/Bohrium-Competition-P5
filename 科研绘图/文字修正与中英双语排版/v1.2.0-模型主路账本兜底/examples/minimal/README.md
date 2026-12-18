# 合成最小示例（非官方测试案例）

本地合成夹具，非官方 G04 案例。1100×680 英文流程图 + terms.json，检验中英双语全链路（中文主行+英文副行0.86、逐行字体、min_font_size=16 仅建议）。

```bash
python3 run_example.py --outdir /tmp/g04-v120-example
```

预期 output/ 下 figure.png、labels_check.json、result.json；6 标签双语两行，p < 0.05 保持，编辑区外0，all_verified=true。
