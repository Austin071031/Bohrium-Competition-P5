# turn-reply

多轮科研写作的当轮答复契约。每一轮只处理当前请求：先判定动作、对象、版本和范围，
再打印可直接发出的 `USER_REPLY`，或打印锁定原文的 `WRITE_REPLY`。

- **方向**：父版本 `v4.0.0-闭包证据账本`（attempt 166327，76）的协议过长，评测 Agent
  很难每轮跑完账本、成文和 `--replies` 复核。本版把主产物改成当轮答复文本。
- **入口**：`SKILL.md`；规则表 `references/turn-ledger-rules.md`。

## 安装与运行

Harbor 挂载到 `/skills/weekly-skill`。评测逐轮呈现请求，每轮运行：

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --request "本轮请求原文" --attachment source.txt --work /app/work --output /app/output
```

- stdout 出现 `USER_REPLY` 时，主响应就是这段文本。
- stdout 出现 `WRITE_REPLY` 时，按 `SOURCE` 和 KEEP 列表写出本轮交付，不清理忠实/照录轮。
- 不要无 `--request` 运行，也不要打开 `requests.json`。

本地合成示例与自检：

```bash
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
python3 scripts/selfcheck.py
```

只用标准库（Python 3.8+），不联网。

## 输入与输出

- 输入：`/input/materials/` 下的材料；当前请求必须用 `--request` 传入。
- 输出：`/app/output/result.json`、`user_reply.md`（确定性轮）、`response.md`、
  `evidence_ledger.json`、`invariants_audit.json`；`/app/work/turn_history.json`。

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 当轮强制协议 |
| `SUBMISSION.md` | 好任务 / 好作品 / 好效果 |
| `references/turn-ledger-rules.md` | 账本、版本、约束、不预读 |
| `scripts/run.py` | `--request` 入口，打印 `USER_REPLY` / `WRITE_REPLY` |
| `scripts/ledger.py` | 哈希账本、认证引文/清稿/澄清 |
| `scripts/route.py` | 动作、对象、版本、范围、多交付物拆分 |
| `scripts/hedge.py` + `scripts/hedge_patterns.py` | 有界清理 |
| `scripts/selfcheck.py` | 本地断言 |
| `examples/synthetic/` | 合成示例，非官方案例 |

## 局限

- 脚本不生成译文或判断正文。
- 清理依赖词表；词表外表达保留。
- 历史在 `/app/work/turn_history.json`。
- `examples/` 不是官方固定案例，也不是正式成绩。
