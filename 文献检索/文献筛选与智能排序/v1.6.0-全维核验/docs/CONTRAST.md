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

## 两种策略

| 策略 | 定义 |
| --- | --- |
| B0 父版策略 | 标题词面重叠×2 + 摘要重叠×1；重叠 ≥0.6 keep、≥0.3 pending、其余 exclude；仅精确键去重（DOI/标题键） |
| B1 本版策略 | METHODS.md §1–§9 全流程（三值网格+画像+分层+稳定性） |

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
可复算计数。没有任何预期答案参与；标注标准存在时才在对应字段声明一致率，
本模块不做该声明。