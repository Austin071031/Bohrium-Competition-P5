# 输出契约（term-evidence-gate v2.0.0）

八个 UTF-8 JSON 文件（另加人读 `summary.md`）全部写在 `--output`（Harbor 为 `/app/output`），两空格缩进，键名稳定。JSON 为规范形态；不提供二进制格式。

## 1. terms.json

```json
{
  "schema": "terms/v2", "case_id": "SYN-4ca18f1d-C02",
  "library_version": "1.0.0", "count": 6,
  "terms": [{
    "term_id": "TERM-6be6b4a8", "id": "TERM-6be6b4a8",
    "zh": "比表面积", "en": "specific surface area",
    "subfield": "气体吸附与孔结构表征（合成）",
    "definition": "单位质量固体所拥有的总表面积",
    "definition_status": "stated_in_excerpt",
    "usage_boundary": "Confirmed only in the local excerpt at ...; no broader usage claim.",
    "aliases": ["SSA"], "evidence_ids": ["EV-S01-L5"],
    "status": "collected", "status_reason": "all evidence gates passed; ...",
    "review_status": "draft", "origin": "source_card",
    "version_added": "1.0.0", "version_last_changed": "1.0.0"
  }]
}
```

- `status` 本文件只允许 `collected`（整理者收录）。
- `definition_status` ∈ `stated_in_excerpt` / `existing_library` / `not_stated_in_excerpt`。
- `review_status` ∈ `draft` / `reverified`（人工复核/第三方评审不由此代替）。
- 既有行保留 `term_id`；审计通过的行 `review_status = reverified`。

## 2. pending.json

```json
{
  "schema": "pending/v2", "case_id": "...", "library_version": "...", "count": 3,
  "terms": [{
    "term_id": "A-005", "id": "A-005", "zh": "微孔", "en": "micropore",
    "subfield": "...", "definition": "", "usage_boundary": "", "aliases": [],
    "evidence_ids": ["E-005"], "status": "pending",
    "status_reason": "source S04 status is 'access_failed', read_scope=''",
    "gate": "scope_recorded", "reason": "source S04 status is 'access_failed', read_scope=''",
    "source_id": "S04", "request_id": "R04"
  }]
}
```

- `gate` ∈ 七道闸门名之一或 `requested_addition`。
- 字段与 `terms.json` 对齐；待补证行的 `status_reason` 与 `reason` 同义（前者面向术语表契约，后者面向闸门审计）。

## 3. sources.json

```json
{
  "schema": "sources/v2", "case_id": "...", "count": 4,
  "sources": [{
    "source_id": "S01", "id": "S01",
    "work_id": "SYN-WORK-01", "literature_id": "SYN-WORK-01",
    "language": "zh", "link": "synthetic://S01",
    "title": "合成来源卡：物理吸附基础", "path": "materials/sources/S01.md",
    "declared_status": "read", "status": "read",
    "read_scope": "whole card, 6 lines", "kind": "source_card",
    "sha256": "…", "line_count": 7, "same_paper_entries": [],
    "excerpts": [{"excerpt_id": "EX-S01-L5", "quote": "…", "locator": "materials/sources/S01.md:5"}]
  }]
}
```

- `status` ∈ `read` / `missing` / `unread` / `access_failed`。
- 同 `work_id` 的多入口在 `same_paper_entries` 互相列出，不重复计为独立文献。
- `excerpts` 只放实际引用的原文短引文与定位，不放编者转述。

## 4. evidence.json

```json
{
  "schema": "evidence/v2", "case_id": "...", "count": 3,
  "evidence": [{
    "evidence_id": "E-001", "term_id": "A-001", "term_ids": ["A-001"],
    "source_id": "S01", "excerpt_id": "EX-S01-L5",
    "quote": "比表面积（specific surface area）是指单位质量固体所拥有的总表面积。",
    "locator": "materials/source-cards/S01.md:5",
    "read_scope": "whole card, 6 lines",
    "support_type": "definition",
    "concept_note": "Definition sentence attested in the excerpt; not an academic review.",
    "verified": true
  }]
}
```

- `support_type` ∈ `definition` / `bilingual_mapping` / `term_usage`。
- `verified: true` 只出现在通过 G3/G4/G5 的证据行上；未通过者只留在 `pending.json` 的 `reason` 中。
- 既有证据保留原 `evidence_id`；新抽取证据为 `EV-<source>-L<line>`。

## 5. changes.json

```json
{
  "schema": "changes/v2", "case_id": "...",
  "library_version_from": "1.0.0", "library_version_to": "1.1.0", "count": 9,
  "changes": [{
    "id": "CH-001", "action": "merge", "term_id": "A-002", "merged_from": "A-006",
    "request_id": "R02", "before": {"term_id": "A-006", "zh": "孔容积", "en": "pore volume"},
    "after": {"term_id": "A-002", "zh": "孔容", "en": "pore volume", "aliases": ["孔容积"]},
    "justification": "requested_merge", "evidence_ids": ["E-002"],
    "locator": "scripts/run.py:apply_requests"
  }]
}
```

- `action` ∈ `verify` / `merge` / `revise` / `hold` / `add` / `refused` / `note` / `check`。
- 每个变更都有唯一 `id`、`before` 与 `after`（新增为 `before: null`）、理由；合并记 `merged_from` 与去向 `term_id`；请求动作挂 `request_id`。
- 建新表可为空数组文件；`merge` 在 build 中为自动去重，在 audit 为重复词形折叠，在 maintain 为请求合并或自动折叠。

## 6. run-log.json

```json
{
  "schema": "run-log/v2", "case_id": "...", "mode": "maintain",
  "domain": "...", "subfield": "...",
  "library_version_from": "1.0.0", "library_version_to": "1.1.0",
  "started_at": "2026-12-16T10:00:05+08:00", "ended_at": "…",
  "duration_ms": 24, "model": "…", "tools": ["python3 scripts/run.py"],
  "network_used": false, "network_policy": "offline_materials_only",
  "conditions": {"network": "offline", "python": "3.8.9"},
  "inputs": {"path": "/input", "case_file": "case.json", "files": ["…"]},
  "candidates": 10, "gates_blocked": {"pair_complete": 0, "…": 0},
  "request_outcomes": {"applied": 5, "partial": 0, "refused": 1},
  "dispositions": {"A-001": "revise", "A-002": "revise", "A-003": "retain", "…": "hold"},
  "disposition_coverage": {"rows_in": 7, "rows_accounted": 7, "unbalanced": []},
  "human_revision": {"actor": "none", "note": "no manual edits in this automated run"},
  "commands": ["python3 scripts/run.py"],
  "incomplete": ["…"],
  "limitations": ["…"]
}
```

- `gates_blocked` 记每道闸门拦下的候选数，不是放行数。
- `disposition_coverage` 仅在 audit/maintain 模式下有意义；`rows_accounted == rows_in` 即账本平衡。
- 人读 `summary.md` 包含：范围（模式/领域/子领域/版本/数量目标/离线声明）、收录、待补证、请求结果、处置统计、未完成与限制、不确定性。

## 7. result.json

```json
{
  "case_id": "SYN-4ca18f1d-C03",
  "status": "partial", "outcome": "partial", "mode": "maintain",
  "domain": "...", "subfield": "...", "library_version": "1.1.0",
  "target_term_count": 7, "terms_count": 3, "pending_count": 3, "quantity_gap": 4,
  "request_outcomes": {"applied": 5, "partial": 0, "refused": 1},
  "ledger_balanced": true,
  "dispositions": {"A-001": "revise", "…": "…"},
  "output_contract": {
    "terms_file": "terms.json", "…": "…", "case_id": "SYN-4ca18f1d-C03",
    "library_version": "1.1.0",
    "files_written": ["terms.json", "pending.json", "sources.json", "evidence.json",
                       "changes.json", "run-log.json", "summary.md", "result.json"]
  },
  "artifacts": {"terms.json": "/app/output/terms.json", "…": "…"},
  "uncertainties": ["…"], "incomplete": ["…"],
  "notes": ["Synthetic fixtures are labeled synthetic and are not official fixed cases.",
            "No token, credential or account field is written into any artifact."]
}
```

- `output_contract` 的键原样来自案例文件；缺失时补 `*_file` 默认键名，另加 `case_id`、`library_version`、`files_written`。
- `status = complete` 仅当八件齐备、证据全部 `verified`、无未读来源且 `incomplete` 为空；否则 `partial`。存在任何 pending 或未完成时 `outcome = partial`，全清时为 `success`，绝不伪称完成。
- `ledger_balanced` 在 maintain 模式为布尔，其他模式为 `null`。

## 原始输出与人工修订（v2.1.0）

- 自动产物写出后，原样复制到 `raw/`（八件契约产物），作为未改动原始输出。
- 若后续有人工修订，在 `manual-revisions.json` 中按 `actor: "human"` 追记条目；自动运行写 `actor: "none"`。
- `run-log.json` 与 `result.json` 均含 `comparison` 块：同输入、同运行时、离线预算下，朴素配对抽取（无闸门）与证据闸门管线的对照结果，以及闸门拦截数量与耗时。
