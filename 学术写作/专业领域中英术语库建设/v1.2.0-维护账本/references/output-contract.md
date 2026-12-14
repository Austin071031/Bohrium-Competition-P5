# 输出契约（维护账本 v1.2.0）

八件产物写在 `--output`（Harbor 上 `/app/output`）。字段名与方向 A 相同的那几件（`terms.json`、`pending.json`、`sources.json`、`evidence.json`）结构一致，便于两版产物直接对比；本文件只写差异与本版特有的记账字段。

## terms.json

与 A 版同结构，额外两条：

```json
{"schema": "terms/v1", "library_version": "1.1.0", "count": 6,
 "terms": [{"id": "M-001", "...": "...",
            "disposition": "retain",
            "version_added": "1.0.0",
            "version_last_changed": "1.0.0"}]}
```

`disposition` 是该条目在本版本里的处置，与 `changes.json` 里对应记录一致。`version_added` 与 `version_last_changed` 用来回答"这条是哪个版本进来的、最后何时改过"。

## changes.json

```json
{"schema": "changes/v1", "library_version": "1.1.0", "count": 9,
 "rows_in": 7, "rows_accounted": 7,
 "changes": [{"id": "CH-003", "action": "merge", "term_id": "M-002",
              "merged_from": "M-007", "request_id": "R02",
              "before": {"zh": "孔容积", "en": "pore volume", "aliases": []},
              "after":  {"zh": "孔容", "en": "pore volume", "aliases": ["孔容积"]},
              "justification": "requested"},
             {"id": "CH-006", "action": "refused", "term_id": "",
              "request_id": "R05", "before": null, "after": null,
              "reason": "No local evidence for 回滞环; recorded as pending R05."}]}
```

`action` ∈ `retain` / `merge` / `revise` / `hold` / `add` / `refused` / `note`。
`rows_in` 与 `rows_accounted` 必须相等；不相等时进程以非零码退出并在 `run-log.json` 记 `unbalanced`。

## run-log.json

```json
{"schema": "run-log/v1", "case_id": "...", "task_type": "maintain",
 "library_version_from": "1.0.0", "library_version_to": "1.1.0",
 "disposition_coverage": {"rows_in": 7, "rows_accounted": 7},
 "requests": {"total": 6, "applied": 3, "partial": 1, "refused": 2},
 "unbalanced": [], "started_at": "...", "duration_ms": 12}
```

## result.json

```json
{"case_id": "...", "status": "complete|partial", "outcome": "partial",
 "task_type": "maintain", "library_version": "1.1.0",
 "terms_count": 6, "pending_count": 2,
 "ledger_balanced": true,
 "request_outcomes": {"applied": 3, "partial": 1, "refused": 2},
 "output_contract": {"files_written": ["..."], "case_id": "..."},
 "artifacts": {"terms.json": "/app/output/terms.json"},
 "uncertainties": [], "notes": ["example fixture is synthetic"]}
```

`ledger_balanced` 为 `false` 时 `status` 只能是 `partial`，且 `uncertainties` 必须写明哪一行没有处置。
