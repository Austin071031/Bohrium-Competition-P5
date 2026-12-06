# 本地对照（CONTRAST.md）

对照是**本地自建**，不是平台白板；不做准确率声明，不做"预计得分"。

## 复跑命令

```bash
# 任意输入目录（夹具或合成骨架）：
python3 scripts/run.py --input <input_dir> --work /tmp/w --output /tmp/o
python3 scripts/contrast.py --input <input_dir> --result /tmp/o/result.json --out /tmp/contrast.json
# 计数也已内联进 result.json 的 证据记录.contrast（评审只读 result.json 即可）：
python3 scripts/recheck.py --result /tmp/o/result.json --input <input_dir>
```

## 三种策略

| 策略 | 定义 |
| --- | --- |
| B0 父版策略 | 标题词面重叠×2 + 摘要重叠×1；重叠 ≥0.6 keep、≥0.3 pending、其余 exclude；仅精确键去重（DOI/标题键） |
| B1 本版确定性网格 | METHODS.md §1–§9 全流程（三值网格+画像+分层+稳定性），即 `judgment_source=script_fallback` 的关键词路径 |
| B2 判读入环 | 同一网格，但判据状态由评测 Agent 读摘要给出并逐条过引文闸门；未判读的记录等于 B1 |

`contrast.b2_model` 只统计**有判读的那些记录**上 B2 与 B1 的判定差异：

```json
{"records_with_judgment": 1,
 "flips_vs_keyword": {"same": 0, "changed": 1,
                      "pairs": [{"doc_id": "f1-001", "keyword": "pending", "model": "keep"}]},
 "decisions_model": {...}, "decisions_keyword": {...},
 "note": "B2 = quote-gated Agent judgment, B1 = deterministic keyword grid on the same records; counts only, no accuracy claim."}
```

没有判读时 `records_with_judgment=0`、`changed=0`，B2 与 B1 相同——这条本身就
是回退等价性的一个可复算信号（`selftest.py` 对 8 个夹具断言它）。

## 一张表（本地合成骨架 synth-quality-001，9 条合成记录）

| 计数 | B0 | B1 | 说明 |
| --- | --- | --- | --- |
| 标题陷阱进入 top-k | 1（第 4 位） | 0 | b0_top10=[q-c1-pre,q-c1,q-conf,q-trap,…]，q-trap 靠标题词面排第 4；B1 判 title_trap 移出 top-5 |
| 判定翻转（keep→pending / keep→exclude） | — | 1 / 1 | `decision_flips` |
| top-k jaccard | — | 0.556 | b0 top10 vs b1 topk（k=5） |
| 重复合并（merged / companion） | 0 / 0 | 1 / 1 | B1 识别预印本/正式版与同一研究多篇报道 |
| 引文覆盖（已验证引文记录占比） | 0.0 | 1.0 | B1 每条 match/mismatch 都带校验过的原文引文 |
| 人工复核条目 | 9 | 5 | B1 把人工需要看的条目压到待定+脆弱集合 |

## 数字怎么来

`contrast.py` 只读同一批输入，分别跑 B0（纯词面重叠）与 B1（全流程），输出
可复算计数；B2 的计数由 `run.py` 从判读路径与关键词路径的判定映射算出，随
`result.json` 一起落地。没有任何预期答案参与；标注标准存在时才在对应字段声明
一致率，本模块不做该声明。