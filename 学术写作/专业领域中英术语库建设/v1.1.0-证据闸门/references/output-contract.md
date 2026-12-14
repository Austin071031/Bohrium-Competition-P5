# 输出契约（证据闸门 v1.1.0）

七个契约文件加 `result.json`，全部写在 `--output`（Harbor 上为 `/app/output`）。全部 UTF-8 JSON，两空格缩进，键名如下。CSV 不提供；JSON 是本 skill 的规范形态，题目允许。

## terms.json

```json
{"schema": "terms/v1", "case_id": "...", "count": 5,
 "terms": [{"id": "TERM-1a2b3c4d", "zh": "...", "en": "...", "subfield": "...",
            "definition": "...", "usage_boundary": "...", "aliases": [],
            "evidence_ids": ["EV-S02-14"], "inclusion_status": "collected",
            "review_status": "draft", "origin": "source_card"}]}
```

`inclusion_status` 只有 `collected` 一种值出现在本文件里。被拒的行不在这个文件里。

## pending.json

```json
{"schema": "pending/v1", "count": 2,
 "pending": [{"id": "TERM-...", "zh": "...", "en": "...", "gate": "quote_verified",
              "reason": "quote not found verbatim in sources/S02.md",
              "source_id": "S02", "evidence_ids": []}]}
```

`gate` 取五道闸门名之一，或 `requested_addition`（变更请求要求新增但材料里没有）。

## sources.json

```json
{"schema": "sources/v1", "count": 3,
 "sources": [{"id": "S01", "literature_id": "DOI:10.0000/x", "path": "sources/S01.md",
              "title": "...", "read_scope": "lines 1-40, full card",
              "status": "read", "kind": "source_card", "same_paper_entries": []}]}
```

`status` ∈ `read` / `missing` / `unread` / `access_failed`。

## evidence.json

```json
{"schema": "evidence/v1", "count": 5,
 "evidence": [{"id": "EV-S02-14", "source_id": "S02", "literature_id": "DOI:...",
               "quote": "原文短引文", "locator": "sources/S02.md:14",
               "read_scope": "lines 1-40", "term_ids": ["TERM-1a2b3c4d"],
               "verified": true}]}
```

`verified` 是 G2/G3 的实际结果，`true` 只可能出现在 `terms.json` 引用的证据上。

## changes.json

```json
{"schema": "changes/v1", "count": 1,
 "changes": [{"id": "CH-001", "action": "merge", "term_id": "TERM-...",
              "merged_from": "TERM-...", "before": {}, "after": {},
              "justification": "identical_forms", "locator": "scripts/run.py:210"}]}
```

`action` ∈ `merge` / `hold` / `add` / `note` / `revise`。

## run-log.json

```json
{"schema": "run-log/v1", "case_id": "...", "task_type": "build",
 "started_at": "2026-12-15T00:00:00+08:00", "duration_ms": 42,
 "input": {"path": "/input", "files": ["case.json", "brief.json"]},
 "conditions": {"network": "offline", "python": "3.11.0"},
 "gates": {"pair_complete": 6, "quote_verified": 5, "locator_present": 5,
           "scope_recorded": 5, "concept_match": 5},
 "commands": ["python3 scripts/run.py"],
 "incomplete": ["..."]}
```

`gates` 记每道闸门**拦下**的候选数（不是放行数）。放行数等于 `candidates` 减去这些值。用它解释差额停在哪一层。

## summary.md

人读的四节：任务类型与范围、收录、待补证、未完成与限制。不收米数以外的判断。

## result.json

```json
{"case_id": "...", "status": "complete|partial", "outcome": "partial",
 "task_type": "build", "domain": "...", "quantity_target": 6,
 "terms_count": 5, "pending_count": 2, "quantity_gap": 1,
 "output_contract": {"terms_file": "terms.json", "...": "...", "case_id": "...",
                     "files_written": ["terms.json", "...", "result.json"]},
 "artifacts": {"terms.json": "/app/output/terms.json"},
 "uncertainties": ["..."], "notes": ["synthetic example, not an official case"]}
```

`output_contract` 里的键原样来自案例文件；缺失时用上表的默认键名补齐，并记入 `uncertainties`。`status` 为 `complete` 的条件只有一条：七个文件都写出、每条证据的 `verified` 为 `true`、且没有未读来源。
