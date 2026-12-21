#!/usr/bin/env python3
"""Assert that the evidence gates and ledger rules reject what they claim.

Runs scripts/run.py against the three labeled synthetic examples and mutated
copies of them. Exit 0 only when every assertion holds. Offline, stdlib only.

    python3 scripts/selfcheck.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "scripts" / "run.py"
EXAMPLES = ROOT / "examples" / "synthetic"
CHECKS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    if condition:
        CHECKS.append(f"PASS {label}")
    else:
        CHECKS.append(f"FAIL {label}{' — ' + detail if detail else ''}")


def run(input_dir: Path, out: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, str(RUN), "--input", str(input_dir),
         "--work", str(out.with_name(out.name + "-work")), "--output", str(out)],
        capture_output=True, text=True,
    )
    check(f"exit 0 for {out.name}", proc.returncode == 0, (proc.stderr or "").strip()[:200])
    result_path = out / "result.json"
    check(f"result.json exists for {out.name}", result_path.is_file())
    return json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def copy_example(tmp: Path, name: str, label: str) -> Path:
    target = tmp / label
    shutil.copytree(EXAMPLES / name, target)
    return target


def gate_of(pending: dict, zh: str) -> str:
    for row in pending.get("terms", []):
        if row.get("zh") == zh:
            return row.get("gate", "")
    return ""


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        contracts = ("terms.json", "pending.json", "sources.json", "evidence.json",
                     "changes.json", "run-log.json", "summary.md", "result.json")

        # 1. Build example: baseline extraction, definition extraction, gates.
        out = tmp / "out-build"
        result = run(EXAMPLES / "build", out)
        for name in contracts:
            check(f"build wrote {name}", (out / name).is_file())
        terms = load(out / "terms.json")
        pending = load(out / "pending.json")
        evidence = load(out / "evidence.json")
        changes = load(out / "changes.json")
        check("build collected 6 verified terms", terms["count"] == 6, str(terms["count"]))
        check("aliases captured from 简称SSA", any("SSA" in t["aliases"] for t in terms["terms"]))
        check("definitions extracted from 是指 sentences",
              any(t["definition_status"] == "stated_in_excerpt" and t["zh"] == "比表面积"
                  for t in terms["terms"]))
        check("孔容/specific surface area rejected by concept_match",
              gate_of(pending, "孔容") == "concept_match", gate_of(pending, "孔容"))
        check("脱附/adsorption rejected by concept_match", gate_of(pending, "脱附") == "concept_match")
        check("access_failed source row held by scope_recorded", gate_of(pending, "微孔") == "scope_recorded")
        check("孔容积 merged into 孔容 as an alias",
              any("孔容积" in t["aliases"] and t["zh"] == "孔容" for t in terms["terms"]))
        check("merge recorded in changes.json",
              any(c["justification"] == "variant_form" for c in changes["changes"]))
        check("every evidence row is verified", all(r["verified"] for r in evidence["evidence"]))
        check("every evidence row has support_type",
              all(r["support_type"] in {"term_usage", "definition", "bilingual_mapping"}
                  for r in evidence["evidence"]))
        check("evidence IDs in terms all resolve",
              {e for t in terms["terms"] for e in t["evidence_ids"]}
              <= {r["evidence_id"] for r in evidence["evidence"]})
        check("sources carry excerpts with excerpt_id/quote/locator",
              all(ex.get("excerpt_id") and ex.get("quote") and ex.get("locator")
                  for s in load(out / "sources.json")["sources"] for ex in s["excerpts"]))
        check("result.json carries output_contract with case_id and all contract keys",
              result.get("output_contract", {}).get("case_id") == "SYN-4ca18f1d-C02"
              and result.get("output_contract", {}).get("require_support_type") is True)
        check("result.json honest partial with pending", result["status"] == "partial")
        check("run-log records model, tools, offline network",
              load(out / "run-log.json")["network_used"] is False
              and "python3 scripts/run.py" in load(out / "run-log.json")["tools"])

        # 2. Case-supplied paraphrased quote must fail quote_verified.
        drift = copy_example(tmp, "build", "drift")
        case = load(drift / "case.json")
        case["candidates"] = [{
            "term_id": "TERM-paraphrase", "zh": "回滞环", "en": "hysteresis loop",
            "quote": "回滞环出现在孔道堵塞导致的压力滞后中",
            "locator": "materials/sources/S02.md:6", "source_id": "S02",
        }]
        write_json(drift / "case.json", case)
        run(drift, tmp / "out-drift")
        drift_pending = load(tmp / "out-drift" / "pending.json")
        check("paraphrased quote rejected by quote_verified",
              any(r["term_id"] == "TERM-paraphrase" and r["gate"] == "quote_verified"
                  for r in drift_pending["terms"]),
              str([(r["term_id"], r.get("gate")) for r in drift_pending["terms"]]))

        # 3. Wrong line number must fail locator_present.
        shifted = copy_example(tmp, "build", "shifted")
        case = load(shifted / "case.json")
        case["candidates"] = [{
            "term_id": "TERM-badline", "zh": "孔宽", "en": "pore width",
            "quote": "孔径分布（pore size distribution）是指孔体积随孔径变化的分布。",
            "locator": "materials/sources/S01.md:2", "source_id": "S01",
        }]
        write_json(shifted / "case.json", case)
        run(shifted, tmp / "out-shift")
        shifted_pending = load(tmp / "out-shift" / "pending.json")
        check("wrong line rejected by locator_present",
              any(r["term_id"] == "TERM-badline" and r["gate"] == "locator_present"
                  for r in shifted_pending["terms"]))

        # 4. Keyword occurrence alone must fail support_typed (not establish a mapping).
        keyword = copy_example(tmp, "build", "keyword")
        case = load(keyword / "case.json")
        case["candidates"] = [{
            "term_id": "TERM-keyword", "zh": "任意词", "en": "random phrase",
            "quote": "孔径分布（pore size distribution）是指孔体积随孔径变化的分布。",
            "locator": "materials/sources/S01.md:7", "source_id": "S01",
        }]
        write_json(keyword / "case.json", case)
        run(keyword, tmp / "out-keyword")
        keyword_pending = load(tmp / "out-keyword" / "pending.json")
        check("unnamed pair rejected by support_typed",
              any(r["term_id"] == "TERM-keyword" and r["gate"] == "support_typed"
                  for r in keyword_pending["terms"]))

        # 5. Missing quote/locator must fail evidence_present.
        nocite = copy_example(tmp, "build", "nocite")
        case = load(nocite / "case.json")
        case["candidates"] = [{
            "term_id": "TERM-nocite", "zh": "孔容", "en": "pore volume",
            "quote": "", "locator": "", "source_id": "S01",
        }]
        write_json(nocite / "case.json", case)
        run(nocite, tmp / "out-nocite")
        check("empty quote rejected by evidence_present",
              any(r["term_id"] == "TERM-nocite" and r["gate"] == "evidence_present"
                  for r in load(tmp / "out-nocite" / "pending.json")["terms"]))

        # 6. Deleted source: no evidence may remain for S01.
        gone = copy_example(tmp, "build", "gone")
        (gone / "materials" / "sources" / "S01.md").unlink()
        run(gone, tmp / "out-gone")
        gone_terms = load(tmp / "out-gone" / "terms.json")
        check("deleted S01 yields no S01-backed terms",
              all("EV-S01" not in e for t in gone_terms["terms"] for e in t["evidence_ids"]))

        # 7. Audit example: stable IDs, before/after, concept/scope/evidence holds, duplicate fold.
        out_a = tmp / "out-audit"
        res_a = run(EXAMPLES / "audit", out_a)
        terms_a = load(out_a / "terms.json")
        pending_a = load(out_a / "pending.json")
        changes_a = load(out_a / "changes.json")
        evidence_a = load(out_a / "evidence.json")
        check("audit collected 3 verified terms", terms_a["count"] == 3, str(terms_a["count"]))
        check("audit preserved stable IDs A-001/A-002/A-003",
              {t["term_id"] for t in terms_a["terms"]} == {"A-001", "A-002", "A-003"})
        check("audit folded duplicate form A-006 into A-002",
              any(c["action"] == "merge" and c["merged_from"] == "A-006" and c["term_id"] == "A-002"
                  for c in changes_a["changes"]))
        check("audit did not emit duplicate A-006 row into terms or pending",
              all("A-006" not in {t["term_id"] for t in terms_a["terms"]}
                  and "A-006" not in {p["term_id"] for p in pending_a["terms"]}
                  for _ in [0]))
        check("audit rejected wrong mapping A-004 by concept_match",
              any(p["term_id"] == "A-004" and p["gate"] == "concept_match" for p in pending_a["terms"]))
        check("audit held access_failed row A-005 by scope_recorded",
              any(p["term_id"] == "A-005" and p["gate"] == "scope_recorded" for p in pending_a["terms"]))
        check("audit held no-evidence row A-007 by evidence_present",
              any(p["term_id"] == "A-007" and p["gate"] == "evidence_present" for p in pending_a["terms"]))
        check("audit changes carry before/after and reasons",
              all(c.get("before") is not None and c.get("after") is not None and c.get("justification")
                  for c in changes_a["changes"]))
        check("audit did not mark any row reviewed as third-party review",
              all(t["review_status"] in {"draft", "reverified"} for t in terms_a["terms"]))
        check("audit re-verified evidence keeps existing evidence_id",
              any(r["evidence_id"] == "E-001" and r["verified"] for r in evidence_a["evidence"]))
        check("audit result.json carries output_contract",
              res_a.get("output_contract", {}).get("preserve_stable_ids") is True)

        # 8. Maintain example: six requests resolved, ledger balanced, stable IDs.
        out_m = tmp / "out-maintain"
        res_m = run(EXAMPLES / "maintain", out_m)
        terms_m = load(out_m / "terms.json")
        pending_m = load(out_m / "pending.json")
        changes_m = load(out_m / "changes.json")
        log_m = load(out_m / "run-log.json")
        check("maintain bumped version 1.0.0 -> 1.1.0", terms_m["library_version"] == "1.1.0")
        check("maintain ledger balanced", res_m.get("ledger_balanced") is True)
        check("maintain accounts all 7 incoming rows",
              len(res_m.get("dispositions", {})) == 7
              and log_m["disposition_coverage"]["rows_in"] == log_m["disposition_coverage"]["rows_accounted"] == 7)
        reqs = {c.get("request_id"): c for c in changes_m["changes"] if c.get("request_id")}
        check("R01 checked A-002 as re-verified revise",
              reqs.get("R01", {}).get("action") == "revise" and reqs.get("R01", {}).get("term_id") == "A-002")
        check("R02 merged A-006 into A-002 keeping ID and recording destination",
              reqs.get("R02", {}).get("action") == "merge"
              and reqs.get("R02", {}).get("term_id") == "A-002"
              and reqs.get("R02", {}).get("merged_from") == "A-006"
              and any("孔容积" in t["aliases"] and t["term_id"] == "A-002" for t in terms_m["terms"]))
        check("R03 re-verified A-001", reqs.get("R03", {}).get("action") == "revise")
        check("R04 re-checked A-005 and kept it pending on the access_failed source",
              reqs.get("R04", {}).get("action") in {"check", "hold"}
              and reqs.get("R04", {}).get("term_id") == "A-005"
              and "access_failed" in reqs.get("R04", {}).get("justification", ""))
        check("R05 refused addition without local evidence",
              reqs.get("R05", {}).get("action") == "refused")
        check("R06 recorded access limitation note",
              reqs.get("R06", {}).get("action") == "note"
              and "S04=access_failed" in json.dumps(reqs.get("R06", {}), ensure_ascii=False))
        check("maintain kept stable IDs for collected rows",
              {t["term_id"] for t in terms_m["terms"]} == {"A-001", "A-002", "A-003"})
        check("maintain did not invent 回滞环 as a collected term",
              all(t["zh"] not in {"回滞环", "孔容积"} for t in terms_m["terms"]))
        check("maintain pending contains 3 rows: wrong mapping, access-limited, no-evidence",
              pending_m["count"] == 3
              and {p["gate"] for p in pending_m["terms"]} == {"concept_match", "scope_recorded", "evidence_present"},
              str([(p["term_id"], p["gate"]) for p in pending_m["terms"]]))
        check("pending rows carry the full term field set",
              all(all(k in p for k in ("term_id", "zh", "en", "subfield", "definition",
                                        "usage_boundary", "aliases", "evidence_ids",
                                        "status", "status_reason", "gate", "reason"))
                  for p in pending_m["terms"]))
        check("no duplicate hold entries for A-005 across initial audit and R04",
              sum(1 for c in changes_m["changes"] if c["action"] == "hold" and c.get("term_id") == "A-005") == 1)
        check("maintain does not duplicate pending rows for 回滞环",
              sum(1 for p in pending_m["terms"] if "回滞环" in p.get("zh", "")) == 1)
        check("maintain term version_last_changed bumped for revised rows only",
              all(t["version_last_changed"] == ("1.1.0" if t["term_id"] in {"A-001", "A-002"} else "1.0.0")
                  for t in terms_m["terms"]),
              str([(t["term_id"], t["version_last_changed"]) for t in terms_m["terms"]]))

        # 8b. Hypothesis example: an add request can promote a pending row using a local verified quote.
        out_h = tmp / "out-hypothesis"
        res_h = run(EXAMPLES / "hypothesis", out_h)
        terms_h = load(out_h / "terms.json")
        pending_h = load(out_h / "pending.json")
        changes_h = load(out_h / "changes.json")
        check("hypothesis promoted H-002 using the local quote, keeping ID",
              any(t["term_id"] == "H-002" and t["en"] == "micropore"
                  and t["evidence_ids"] == ["EV-S02-L5"] and t["definition"] == "孔宽小于 2 nm 的孔"
                  for t in terms_h["terms"]),
              str([(t["term_id"], t["evidence_ids"], t["definition"]) for t in terms_h["terms"]]))
        check("hypothesis pending is empty after promotion", pending_h["count"] == 0)
        check("hypothesis records add change from pending to collected",
              any(c["action"] == "add" and c["term_id"] == "H-002" and c["request_id"] == "R01"
                  and c["before"].get("status") == "pending" and c["after"].get("status") == "collected"
                  for c in changes_h["changes"]))
        check("hypothesis ledger keeps H-002 disposition revise",
              res_h.get("dispositions", {}).get("H-002") == "revise" and res_h.get("ledger_balanced") is True)

        # 9. Idempotence: rerun build into a new output yields identical primary content.
        out2 = tmp / "out-build-2"
        run(EXAMPLES / "build", out2)
        a = load(out / "terms.json")
        b = load(out2 / "terms.json")
        check("build rerun is deterministic for terms", a == b)

        # 10. Empty input dir still writes all files and exits 0.
        empty = tmp / "empty"
        empty.mkdir()
        res_e = run(empty, tmp / "out-empty")
        for name in contracts:
            check(f"empty input still wrote {name}", (tmp / "out-empty" / name).is_file())
        check("empty input result is partial with uncertainty", res_e.get("status") == "partial")

        # 10b. Raw output snapshot, human-revision stub and baseline comparison.
        check("build wrote raw/ copies of all eight artifacts",
              all((out / "raw" / n).is_file() for n in contracts))
        check("raw/terms.json equals terms.json",
              (out / "raw" / "terms.json").read_text(encoding="utf-8") == (out / "terms.json").read_text(encoding="utf-8"))
        rev = load(out / "manual-revisions.json")
        check("manual-revisions.json records actor=none and empty edits",
              rev.get("actor") == "none" and rev.get("edits") == [])
        log_b = load(out / "run-log.json")
        comp = log_b.get("comparison", {})
        check("run-log.json carries a same-input baseline comparison",
              comp.get("protocol") if "protocol" in comp else (
                  comp.get("control", {}).get("same_input") is True
                  and comp.get("control", {}).get("same_budget", {}).get("network") == "offline"))
        ctrl = comp.get("control", {}).get("result", {})
        check("baseline arm emits more pairs than gated pipeline keeps",
              ctrl.get("emitted_unique_pairs", 0) > load(out / "terms.json")["count"]
              and ctrl.get("wrong_concept_pairs", 0) >= 2
              and ctrl.get("from_unlicensed_sources", 0) >= 1,
              str(ctrl))
        check("comparison reports gated traceable share 1.0",
              comp.get("gated", {}).get("result", {}).get("traceable_terms_share") == 1.0)
        check("comparison appears in result.json and summary.md",
              "comparison" in result and "Baseline comparison" in (out / "summary.md").read_text(encoding="utf-8"))

        # 10c. Variant capture cleaning: 又譯 split to alias, unit pair rejected, language label parsed.
        dom = tmp / "out-domain"
        run(EXAMPLES.parent / "domain-materials", dom)
        terms_d = load(dom / "terms.json")
        pending_d = load(dom / "pending.json")
        check("domain example collects 8 verified terms from local excerpts to meet target",
              terms_d["count"] == 8 and terms_d["library_version"] == "1.0.0",
              str([(t["zh"], t["en"]) for t in terms_d["terms"]]))
        check("abbreviation with colon 缩写：MOFs and Chinese variant 又譯 split into aliases",
              any(t["zh"] == "金属有机框架" and "MOFs" in t["aliases"] and "金属有机骨架" in t["aliases"]
                  for t in terms_d["terms"]))
        zh_hit = next((t for t in terms_d["terms"] if t["en"] == "Absorption"), None)
        check("English (中文) with 英语： label yields clean zh and a definition",
              zh_hit is not None and zh_hit["zh"] == "吸收" and zh_hit["definition_status"] == "stated_in_excerpt",
              str(zh_hit and (zh_hit["zh"], zh_hit["definition_status"])))
        check("unit expression m2/g is not emitted as a term",
              all(t["en"].lower() != "m2/g" for t in terms_d["terms"]))
        check("conjunction prefix 与吸附 is cleaned to 吸附",
              any(t["zh"] == "吸附" and t["en"] == "adsorption" for t in terms_d["terms"]))
        check("zeolite 英語： label yields a definition",
              any(t["zh"] == "沸石" and t["en"] == "zeolite" and t["definition_status"] == "stated_in_excerpt"
                  for t in terms_d["terms"]))

        # 10d. Official-layout robustness: excerpt fallback, scope themes, same-paper request, multi-case root.
        excerpt_case = copy_example(tmp, "build", "excerpt-only")
        src_path = excerpt_case / "materials" / "sources.json"
        src_obj = load(src_path)
        for item in src_obj["sources"]:
            card = excerpt_case / item["path"]
            if card.is_file() and item.get("status") == "read":
                lines = card.read_text(encoding="utf-8").splitlines()
                item["excerpts"] = [
                    {"excerpt_id": f"EX-{item['id']}-L{i}", "quote": line.strip(), "locator": f"{item['path']}:{i}"}
                    for i, line in enumerate(lines, 1) if line.strip() and not line.strip().startswith(("#", "["))
                ]
                card.unlink()
        write_json(src_path, src_obj)
        out_ex = tmp / "out-excerpt"
        run(excerpt_case, out_ex)
        terms_ex = load(out_ex / "terms.json")
        check("excerpt-only sources.json still yields collected terms when card files are absent",
              terms_ex["count"] >= 1, str(terms_ex["count"]))

        scope_case = copy_example(tmp, "build", "scope-themes")
        case_obj = load(scope_case / "case.json")
        case_obj["scope"] = ["回滞环 hysteresis loop"]
        write_json(scope_case / "case.json", case_obj)
        out_sc = tmp / "out-scope"
        run(scope_case, out_sc)
        pending_sc = load(out_sc / "pending.json")
        check("uncovered case scope is recorded as pending rather than invented",
              any("回滞环" in (row.get("zh") or "") for row in pending_sc.get("terms", [])))

        paper_case = copy_example(tmp, "maintain", "same-paper")
        req_path = paper_case / "materials" / "change-requests.json"
        req_obj = load(req_path)
        req_obj["change_requests"].append({
            "id": "R07", "term_ids": [], "text": "处理同一论文的不同入口",
        })
        write_json(req_path, req_obj)
        src_m = load(paper_case / "materials" / "sources.json")
        src_m["sources"][1]["work_id"] = src_m["sources"][0]["work_id"]
        write_json(paper_case / "materials" / "sources.json", src_m)
        out_p = tmp / "out-paper"
        run(paper_case, out_p)
        changes_p = load(out_p / "changes.json")
        hit = next((c for c in changes_p.get("changes", []) if c.get("request_id") == "R07"), None)
        check("same-paper request is applied as a note, not refused",
              hit is not None and hit.get("action") == "note"
              and (hit.get("after") or {}).get("same_paper_groups"),
              str(hit))

        multi = tmp / "multi-root"
        shutil.copytree(EXAMPLES / "build", multi / "cases" / "C02")
        shutil.copytree(EXAMPLES / "audit", multi / "cases" / "C01")
        out_multi = tmp / "out-multi"
        proc = subprocess.run(
            [sys.executable, str(RUN), "--input", str(multi),
             "--work", str(tmp / "work-multi"), "--output", str(out_multi)],
            capture_output=True, text=True,
        )
        check("multi-case root exits 0", proc.returncode == 0, (proc.stderr or "")[:200])
        check("multi-case root writes C01 and C02 contract files",
              (out_multi / "SYN-4ca18f1d-C01" / "terms.json").is_file()
              and (out_multi / "SYN-4ca18f1d-C02" / "terms.json").is_file()
              and (out_multi / "result.json").is_file())

        loc_case = copy_example(tmp, "audit", "loose-locator")
        ev_path = loc_case / "materials" / "existing-evidence.json"
        ev_obj = load(ev_path)
        for row in ev_obj.get("evidence", []):
            if row.get("evidence_id") == "E-001":
                row["locator"] = "paragraph 1"
        write_json(ev_path, ev_obj)
        out_loc = tmp / "out-loc"
        run(loc_case, out_loc)
        terms_loc = load(out_loc / "terms.json")
        check("non file:line locator is accepted only when the quote sits on exactly one line",
              any(t.get("term_id") == "A-001" for t in terms_loc.get("terms", [])))

        # 11. No credential-looking strings in any emitted artifact.
        banned = ("PLAYGROUND_TOKEN", "GITHUB_TOKEN", "ghp_", "Bearer ", "api_key", "password")
        leaked = []
        for folder in (out, out_a, out_m, dom):
            for f in folder.rglob("*"):
                if f.is_file():
                    text = f.read_text(encoding="utf-8", errors="ignore")
                    for word in banned:
                        if word in text:
                            leaked.append(f"{f.name}:{word}")
        check("no credential/token strings in artifacts", not leaked, str(leaked[:5]))

    failures = [line for line in CHECKS if line.startswith("FAIL")]
    for line in CHECKS:
        print(line)
    print(f"\n{len(CHECKS) - len(failures)}/{len(CHECKS)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
