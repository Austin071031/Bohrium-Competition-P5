#!/usr/bin/env python3
"""Self-test for citation-fact-audit.

Builds a temporary case, runs the full chain, injects valid and deliberately
invalid findings, and asserts the gates and deterministic outputs. Exit code 0
means all local checks passed.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(args: List[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run([PY] + args, cwd=str(cwd or ROOT),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return proc


def load(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def line_range(locator: str) -> tuple[int, int]:
    import re
    match = re.search(r":L(\d+)(?:-L(\d+))?$", locator)
    if not match:
        raise AssertionError("locator has no line range: " + locator)
    return int(match.group(1)), int(match.group(2) or match.group(1))


def snapshot(text_file: str, locator: str, digest: str) -> str:
    start, end = line_range(locator)
    return "%s:L%d-L%d | sha256:%s" % (text_file, start, end, digest)


def internal_source(work: str, locator: str, quote: str, text_file: str, digest: str) -> Dict[str, Any]:
    return {
        "work": work, "publication_status": "unknown", "year": None, "venue": "",
        "doi_or_id": "", "access": "in_input", "version_status": "unknown",
        "locator": locator,
        "snapshot": snapshot(text_file, locator, digest),
        "quote": quote,
    }


def make_findings(work: Path) -> Dict[str, Any]:
    claims = {item["claim_id"]: item for item in load(work / "claims.json")["claims"]}
    queue = load(work / "queue.json")
    inventory = load(work / "input_inventory.json")
    material = inventory["materials"][0]
    text_file = material["text_file"]
    digest = material["sha256"]
    case_id = inventory["case_id"]
    def find(fragment: str) -> Dict[str, Any]:
        for item in claims.values():
            if fragment in item["quote"]:
                return item
        raise AssertionError("claim fragment not found: " + fragment)

    causal = find("causally improves")
    excerpt = find("observational design cannot identify")
    sample_abstract = find("examined whether remote work")
    sample_results = find("final analysed sample")
    no_control = find("No control group")
    stats_sentence = find("remote group reported 23%")
    conclusion_sentence = find("Because remote workers reported")
    findings = [
        {
            "finding_id": "F-001", "type": "citation_overreach",
            "category": "citation_support", "rule_id": "B2", "claim_id": causal["claim_id"],
            "claim_locator": causal["locator"], "claim_quote": causal["quote"],
            "source": {
                "work": "Lee 2021 appendix excerpt", "publication_status": "unknown",
                "year": 2021, "venue": "Journal of Example Studies",
                "doi_or_id": "10.0000/example.2021.001", "access": "in_input",
                "version_status": "as_cited", "locator": excerpt["locator"],
                "snapshot": snapshot(text_file, excerpt["locator"], digest),
                "quote": excerpt["quote"],
            },
            "verdict": "unsupported",
            "support_gap": "The cited passage says the design cannot identify a causal effect and does not estimate a 23% causal increase.",
            "severity": "critical",
            "revision": "Replace the causal 23% claim with an association statement, or cite a design that identifies the causal effect.",
            "basis": "B2 and B3: the main causal/magnitude claim is contradicted by the cited passage.",
            "counter_evidence_checked": True, "confidence": "high",
            "recheck": "Open paper.md L8 and the appendix at L38; compare the causal verb and the 23% number.",
        },
        {
            "finding_id": "F-002", "type": "number_inconsistency",
            "category": "fact", "rule_id": "A2", "claim_id": sample_abstract["claim_id"],
            "claim_locator": sample_abstract["locator"], "claim_quote": sample_abstract["quote"],
            "source": internal_source("Manuscript (example)", sample_results["locator"],
                                      sample_results["quote"], text_file, digest),
            "verdict": "unsupported",
            "support_gap": "The abstract states 120 participants while the results state a final analysed sample of 96.",
            "severity": "major",
            "revision": "Report 96 as the analysed sample in the abstract, or explain the exclusion of 24 participants.",
            "basis": "A2: sample size and denominator are inconsistent across sections.",
            "counter_evidence_checked": True, "confidence": "high",
            "recheck": "Open paper.md L7 and L29; compare the two sample sizes.",
        },
        {
            "finding_id": "F-003", "type": "missing_control",
            "category": "method", "rule_id": "C1", "claim_id": no_control["claim_id"],
            "claim_locator": no_control["locator"], "claim_quote": no_control["quote"],
            "source": internal_source("Manuscript (example)", no_control["locator"],
                                      no_control["quote"], text_file, digest),
            "verdict": "unsupported",
            "support_gap": "No control group was assigned, so the design does not support a causal effect of remote work.",
            "severity": "major",
            "revision": "Change the causal claim to an association and state that assignment was not controlled.",
            "basis": "C1: the design sentence explicitly reports no control group.",
            "counter_evidence_checked": True, "confidence": "high",
            "recheck": "Open paper.md L17 and compare it with the causal claim at L8.",
        },
        {
            "finding_id": "F-004", "type": "p_ci_mismatch",
            "category": "statistics", "rule_id": "D1", "claim_id": stats_sentence["claim_id"],
            "claim_locator": stats_sentence["locator"], "claim_quote": stats_sentence["quote"],
            "source": internal_source("Manuscript (example)", stats_sentence["locator"],
                                      stats_sentence["quote"], text_file, digest),
            "verdict": "unsupported",
            "support_gap": "The 95% CI crosses zero while p is reported as 0.04; the sentence treats the result as a positive effect.",
            "severity": "major",
            "revision": "Recompute or re-report the interval and p value; do not describe the effect as significant while the interval includes zero.",
            "basis": "D1: the interval and the significance statement are mutually inconsistent.",
            "counter_evidence_checked": True, "confidence": "high",
            "recheck": "Open paper.md L28; compare the interval bounds with the p value.",
        },
        {
            "finding_id": "F-005", "type": "conclusion_jump",
            "category": "argument", "rule_id": "E1", "claim_id": conclusion_sentence["claim_id"],
            "claim_locator": conclusion_sentence["locator"], "claim_quote": conclusion_sentence["quote"],
            "source": internal_source("Manuscript (example)", conclusion_sentence["locator"],
                                      conclusion_sentence["quote"], text_file, digest),
            "verdict": "unsupported",
            "support_gap": "The premise is a between-group association, but the conclusion adds a causal step.",
            "severity": "major",
            "revision": "Conclude that remote work was associated with higher self-reported productivity; remove the causal verb.",
            "basis": "E1: the conclusion adds a causal step absent from the results.",
            "counter_evidence_checked": True, "confidence": "high",
            "recheck": "Open paper.md L33 and compare the premise and conclusion.",
        },
    ]
    # A norms check item has no sentence; attach to the section heading.
    norms_item = next((item for item in queue["items"]
                       if item["category"] == "norms" and item.get("kind") == "check"), None)
    if norms_item:
        findings.append({
            "finding_id": "F-006", "type": "missing_data_availability",
            "category": "norms", "rule_id": "F3", "claim_id": norms_item["item_id"],
            "claim_locator": norms_item["locator"], "claim_quote": norms_item["quote"],
            "source": internal_source("Manuscript (example)", norms_item["locator"],
                                      norms_item["quote"], text_file, digest),
            "verdict": "undetermined",
            "support_gap": "No data or code availability statement is present in the full text.",
            "severity": "suggestion",
            "revision": "Add a data and code availability statement, or state why the data cannot be shared.",
            "basis": "F3: the availability statement is absent from the input.",
            "counter_evidence_checked": True, "confidence": "high",
            "recheck": "Search paper.md for a data or code availability heading; none is present.",
        })
    used = {finding.get("claim_id") for finding in findings}
    clean = []
    for item in queue["items"]:
        if item.get("tier") != 1:
            continue
        if item.get("claim_id") in used:
            continue
        if item.get("kind") == "check" and item.get("item_id") in used:
            continue
        clean.append({
            "claim_id": item.get("claim_id") or item.get("item_id"),
            "claim_locator": item.get("locator"),
            "basis": "Queued item was read against its locator and no reportable issue was found.",
        })
    return {"case_id": case_id, "batch_id": "B01", "findings": findings,
            "checked_clean": clean, "downgraded": [], "uncertainties": []}


def copy_case(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for path in source.iterdir():
        if path.is_file() and path.name not in {"EXAMPLE_OUTPUT.md", "gold_findings.json"}:
            shutil.copy2(path, target / path.name)


def run_chain(case_dir: Path, tmp: Path, inject: bool = True) -> tuple[Path, Path, Path]:
    input_dir = tmp / "input"
    work = tmp / "work"
    output = tmp / "output"
    copy_case(case_dir, input_dir)
    prep = run([str(ROOT / "scripts" / "prepare_case.py"), "--input", str(input_dir), "--work", str(work)])
    assert prep.returncode == 0, prep.stdout + prep.stderr
    for name in ("input_inventory.json", "claims.json", "citations.json", "numbers.json",
                 "requirements.json", "queue.json"):
        assert (work / name).is_file(), name
    if inject:
        batch = make_findings(work)
        write_json(work / "findings" / "batch_01.json", batch)
    return input_dir, work, output


def check(case_dir: Path, tmp: Path, inject: bool = True) -> tuple[Path, Path, Path, subprocess.CompletedProcess[str]]:
    input_dir, work, output = run_chain(case_dir, tmp, inject)
    proc = run([str(ROOT / "scripts" / "check_evidence.py"), "--work", str(work),
                "--input", str(input_dir), "--output", str(output), "--strict"])
    return input_dir, work, output, proc


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run citation-fact-audit self-test")
    parser.add_argument("--case", help="case directory for a gold-standard regression")
    args = parser.parse_args(argv)
    if args.case:
        return regression(Path(args.case))
    tmp_root = Path(tempfile.mkdtemp(prefix="citation-audit-selftest-"))
    try:
        fixture = ROOT / "examples" / "minimal"
        result = check(fixture, tmp_root / "main")
        input_dir, work, output, proc = result
        assert proc.returncode == 0, "valid batch failed gate:\n" + proc.stdout + proc.stderr
        queue = load(work / "queue.json")
        first_batch = queue["items"][:8]
        categories = {item["category"] for item in first_batch}
        assert categories == {"fact", "citation_support", "method", "statistics", "argument", "norms"}, categories
        sections = {item["section"] for item in queue["items"] if item["tier"] == 1}
        assert {"abstract", "methods", "results", "discussion"}.issubset(sections), sections
        assert queue["tier1_count"] >= 8

        # Finalize three times and require byte-identical artifacts.
        hashes = []
        for _ in range(3):
            final = run([str(ROOT / "scripts" / "finalize_result.py"), "--input", str(input_dir),
                         "--work", str(work), "--output", str(output)])
            assert final.returncode == 0, final.stdout + final.stderr
            hashes.append((sha(output / "result.json"), sha(output / "audit_report.md")))
        assert len(set(hashes)) == 1, "finalize is not deterministic: %r" % (hashes,)
        res = load(output / "result.json")
        assert res["case_id"] == "EXAMPLE-minimal-001"
        assert res["status"] == "partial", res["status"]  # one undetermined norms finding
        assert set(res["coverage"]["categories"]) == {"fact", "citation_support", "method",
                                                      "statistics", "argument", "norms"}
        assert "review_report" in res and "basis_and_limits" in res and "status" in res
        assert res["findings"]
        report_rows = [line for line in (output / "audit_report.md").read_text(encoding="utf-8").splitlines()
                       if line.startswith("| F-")]
        assert len(report_rows) == len(res["findings"]), (len(report_rows), len(res["findings"]))
        good_batch = (work / "findings" / "batch_01.json").read_text(encoding="utf-8")
        good_result = (output / "result.json").read_text(encoding="utf-8")

        # 1. Quote drift in the claim must fail.
        bad = json.loads(good_batch)
        bad["findings"][0]["claim_quote"] = bad["findings"][0]["claim_quote"] + " inserted"
        write_json(work / "findings" / "batch_99.json", bad)
        proc = run([str(ROOT / "scripts" / "check_evidence.py"), "--work", str(work),
                    "--input", str(input_dir), "--output", str(output), "--strict"])
        assert proc.returncode == 1 and "quote_unverified" in proc.stdout, proc.stdout
        (work / "findings" / "batch_99.json").unlink()

        # 2. A DOI absent from input must fail.
        bad = json.loads(good_batch)
        bad["findings"][0]["source"]["doi_or_id"] = "10.9999/not-in-input.9999"
        write_json(work / "findings" / "batch_99.json", bad)
        proc = run([str(ROOT / "scripts" / "check_evidence.py"), "--work", str(work),
                    "--input", str(input_dir), "--output", str(output), "--strict"])
        assert proc.returncode == 1 and "identifier_not_in_input" in proc.stdout, proc.stdout
        (work / "findings" / "batch_99.json").unlink()

        # 3. A snapshot range beyond the file must fail.
        bad = json.loads(good_batch)
        bad["findings"][1]["source"]["snapshot"] = "text/paper.md.txt:L9999-L10000 | sha256:" + "0" * 64
        write_json(work / "findings" / "batch_99.json", bad)
        proc = run([str(ROOT / "scripts" / "check_evidence.py"), "--work", str(work),
                    "--input", str(input_dir), "--output", str(output), "--strict"])
        assert proc.returncode == 1 and "snapshot_range" in proc.stdout, proc.stdout
        (work / "findings" / "batch_99.json").unlink()

        # 4. Corrupted change counts in result.json must fail.
        broken = json.loads(good_result)
        broken["coverage"]["adjudicated"] = int(broken["coverage"]["adjudicated"]) + 1
        write_json(output / "result.json", broken)
        proc = run([str(ROOT / "scripts" / "check_evidence.py"), "--work", str(work),
                    "--input", str(input_dir), "--output", str(output), "--strict"])
        assert proc.returncode == 1 and "changes_adjudicated_mismatch" in proc.stdout, proc.stdout
        final = run([str(ROOT / "scripts" / "finalize_result.py"), "--input", str(input_dir),
                     "--work", str(work), "--output", str(output)])
        assert final.returncode == 0

        # 5. Missing manuscript still produces a readable failed result.
        missing = tmp_root / "missing" / "input"
        missing.mkdir(parents=True)
        shutil.copy2(fixture / "case.json", missing / "case.json")
        shutil.copy2(fixture / "task.md", missing / "task.md")
        missing_work = tmp_root / "missing" / "work"
        missing_out = tmp_root / "missing" / "output"
        prep = run([str(ROOT / "scripts" / "prepare_case.py"), "--input", str(missing), "--work", str(missing_work)])
        assert prep.returncode == 0, prep.stdout + prep.stderr
        final = run([str(ROOT / "scripts" / "finalize_result.py"), "--input", str(missing),
                     "--work", str(missing_work), "--output", str(missing_out)])
        assert final.returncode == 0, final.stdout + final.stderr
        failed = load(missing_out / "result.json")
        assert failed["status"] == "failed", failed["status"]

        print("SELFTEST PASS: prepare/check/finalize, 6 findings, 3 negative gates, missing-material path")
        print("  first-batch categories: " + ",".join(sorted(categories)))
        print("  result sha256: " + hashes[0][0])
        print("  report sha256: " + hashes[0][1])
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def regression(case_dir: Path) -> int:
    tmp_root = Path(tempfile.mkdtemp(prefix="citation-audit-regression-"))
    try:
        input_dir, work, output = run_chain(case_dir, tmp_root / "case", inject=False)
        gold_path = case_dir / "gold_findings.json"
        assert gold_path.is_file(), "gold_findings.json is required for --case"
        gold = load(gold_path)
        expected = gold.get("expected", [])
        case_id = load(input_dir / "case.json").get("case_id")
        batch = {"case_id": case_id, "batch_id": "B01",
                 "findings": expected, "checked_clean": gold.get("checked_clean", [])}
        write_json(work / "findings" / "batch_01.json", batch)
        proc = run([str(ROOT / "scripts" / "check_evidence.py"), "--work", str(work),
                    "--input", str(input_dir), "--output", str(output), "--strict"])
        assert proc.returncode == 0, proc.stdout + proc.stderr
        final = run([str(ROOT / "scripts" / "finalize_result.py"), "--input", str(input_dir),
                     "--work", str(work), "--output", str(output)])
        assert final.returncode == 0, final.stdout + final.stderr
        result = load(output / "result.json")
        got = {(item.get("type"), item.get("verdict")) for item in result.get("findings", [])}
        for item in expected:
            assert (item.get("type"), item.get("verdict")) in got, item
        print("REGRESSION PASS: %d expected finding(s)" % len(expected))
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        print("SELFTEST FAIL: %s" % exc)
        sys.exit(1)
