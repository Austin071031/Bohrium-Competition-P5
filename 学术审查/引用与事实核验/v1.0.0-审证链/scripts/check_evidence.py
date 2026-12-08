#!/usr/bin/env python3
"""Fail-closed evidence checker for citation-fact-audit.

Reads /app/work/findings/batch_*.json and validates the things a script can
validate mechanically: required fields, enum values, rule IDs, locator bounds,
verbatim quotes, snapshots, identifiers, uniqueness and change-record sums.
It never edits artifacts and never decides whether a scientific claim is true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CASE_CATEGORY = {
    "fact": "A", "citation_support": "B", "method": "C",
    "statistics": "D", "argument": "E", "norms": "F",
}
KNOWN_TYPES = {
    # fact
    "fact_mismatch", "number_inconsistency", "object_inconsistency",
    "source_status", "novelty_overclaim",
    # citation support
    "citation_overreach", "citation_chain", "quote_drift",
    "orphan_citation", "uncited_reference", "citation_ambiguity",
    # method
    "method_design", "missing_control", "reproducibility_gap",
    "method_indicator_mismatch",
    # statistics
    "statistical_inconsistency", "p_ci_mismatch", "multiplicity_undisclosed",
    "precision_unit", "missing_data",
    # argument
    "conclusion_jump", "circular_reasoning", "overgeneralization",
    "confounded_inference", "ignored_counterevidence",
    # norms
    "authorship", "duplicate_publication", "data_availability",
    "missing_data_availability", "ethics", "conflict_of_interest",
    "image_reuse",
}
CRITICAL_TYPES = {
    "fact_mismatch", "number_inconsistency", "source_status",
    "citation_overreach", "citation_chain", "statistical_inconsistency",
    "conclusion_jump", "duplicate_publication",
}
SUGGESTION_TYPES = {
    "authorship", "data_availability", "missing_data_availability",
    "conflict_of_interest", "reproducibility_gap", "precision_unit",
}
VERDICTS = {"supported", "partially_supported", "unsupported", "undetermined"}
SEVERITIES = {"critical", "major", "minor", "suggestion"}
CONFIDENCE = {"high", "medium", "low"}
ACCESS = {"in_input", "not_in_input"}
TYPE_CATEGORY = {
    "fact_mismatch": "fact", "number_inconsistency": "fact",
    "object_inconsistency": "fact", "source_status": "fact",
    "novelty_overclaim": "fact",
    "citation_overreach": "citation_support", "citation_chain": "citation_support",
    "quote_drift": "citation_support", "orphan_citation": "citation_support",
    "uncited_reference": "citation_support", "citation_ambiguity": "citation_support",
    "method_design": "method", "missing_control": "method",
    "reproducibility_gap": "method", "method_indicator_mismatch": "method",
    "statistical_inconsistency": "statistics", "p_ci_mismatch": "statistics",
    "multiplicity_undisclosed": "statistics", "precision_unit": "statistics",
    "missing_data": "statistics",
    "conclusion_jump": "argument", "circular_reasoning": "argument",
    "overgeneralization": "argument", "confounded_inference": "argument",
    "ignored_counterevidence": "argument",
    "authorship": "norms", "duplicate_publication": "norms",
    "data_availability": "norms", "missing_data_availability": "norms",
    "ethics": "norms", "conflict_of_interest": "norms", "image_reuse": "norms",
}
REQUIRED_FINDING = [
    "claim_locator", "claim_quote", "verdict", "severity", "revision",
    "basis", "recheck",
]
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;\]\)]+", re.I)
ARXIV_RE = re.compile(r"\barXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
LOCATOR_RE = re.compile(
    r"^(?P<file>.+?)(?::p(?P<page>\d+)(?:¶(?P<para>\d+))?)?:L(?P<start>\d+)(?:-L(?P<end>\d+))?$"
)
SNAPSHOT_RE = re.compile(r"^(text/.+?\.txt):L(\d+)-L(\d+)\s*\|\s*sha256:([0-9a-fA-F]{64})$")
TABLE_RE = re.compile(r'^(?:表|Table)\s*(\d+):r(\d+):c["“](.+?)["”]$')
FIGURE_RE = re.compile(r"^(?:图|Figure)\s*(\d+):caption$", re.I)


def load_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def nspace(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = value.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    value = re.sub(r"[‐‑‒–—−]", "-", value)
    return nspace(value)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Checker:
    def __init__(self, work: Path, input_dir: Path, output: Path):
        self.work = work
        self.input_dir = input_dir
        self.output = output
        self.errors: List[str] = []
        self.inventory = load_json(work / "input_inventory.json", {}) or {}
        self.queue = load_json(work / "queue.json", {}) or {}
        self.claims = load_json(work / "claims.json", {"claims": []}) or {"claims": []}
        self.refs = load_json(work / "refs.json", {"references": []}) or {"references": []}
        self.materials = self.inventory.get("materials", [])
        self.by_path: Dict[str, Dict[str, Any]] = {}
        self.by_text: Dict[str, Dict[str, Any]] = {}
        self.by_base: Dict[str, Dict[str, Any]] = {}
        for material in self.materials:
            self.by_path[material["path"]] = material
            self.by_text[material["text_file"]] = material
            self.by_base[Path(material["path"]).name] = material
        self.texts: Dict[str, str] = {}
        self.lines: Dict[str, List[Dict[str, Any]]] = {}
        for material in self.materials:
            text_file = work / material["text_file"]
            if text_file.exists():
                body = text_file.read_text(encoding="utf-8", errors="replace")
                self.texts[material["path"]] = body
                self.lines[material["path"]] = [
                    {"line": i, "page": 1, "text": line}
                    for i, line in enumerate(body.split("\n"), 1)
                ]
            lines_json = work / ("text/%s.lines.json" % material["doc_id"])
            if lines_json.exists():
                loaded = load_json(lines_json, [])
                if isinstance(loaded, list) and loaded:
                    self.lines[material["path"]] = loaded
        self.all_input = "\n".join(self.texts.values())
        self.all_norm = norm(self.all_input)
        self.ref_count = len(self.refs.get("references", []))
        self.case_id = self.inventory.get("case_id", "")
        self.rules = self.load_rules()

    def error(self, code: str, detail: str) -> None:
        self.errors.append("%s: %s" % (code, detail))

    def load_rules(self) -> set[str]:
        path = Path(__file__).resolve().parent.parent / "references" / "rule-registry.md"
        if not path.exists():
            return set()
        found = set()
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"^\|\s*([A-F][1-6])\s*\|", line)
            if match:
                found.add(match.group(1))
        return found

    def resolve_file(self, name: str) -> Optional[Dict[str, Any]]:
        clean = name.strip().replace("\\", "/")
        if clean.startswith("text/"):
            return self.by_text.get(clean)
        if clean in self.by_path:
            return self.by_path[clean]
        base = Path(clean).name
        return self.by_base.get(base)

    def locate(self, locator: str) -> Tuple[Optional[Dict[str, Any]], Optional[int], Optional[int], str]:
        locator = (locator or "").strip()
        ref = re.match(r"^(?:refs\.json:)?ref\[(\d+)\]$", locator)
        if ref:
            return None, int(ref.group(1)), None, "ref"
        table = TABLE_RE.match(locator)
        if table:
            label = "Table %s" % table.group(1)
            if label.lower() not in self.all_input.lower() and ("表%s" % table.group(1)) not in self.all_input:
                return None, None, None, "table_missing"
            return None, None, None, "table"
        figure = FIGURE_RE.match(locator)
        if figure:
            label_en = "Figure %s" % figure.group(1)
            label_zh = "图%s" % figure.group(1)
            if label_en.lower() not in self.all_input.lower() and label_zh not in self.all_input:
                return None, None, None, "figure_missing"
            return None, None, None, "figure"
        match = LOCATOR_RE.match(locator)
        if not match:
            return None, None, None, "unparseable"
        material = self.resolve_file(match.group("file"))
        if not material:
            return None, None, None, "file_missing"
        start = int(match.group("start"))
        end = int(match.group("end") or start)
        if start < 1 or end < start:
            return material, start, end, "range_invalid"
        rows = self.lines.get(material["path"], [])
        if end > len(rows):
            return material, start, end, "range_out_of_bounds"
        page = match.group("page")
        if page:
            pages = {row["page"] for row in rows[start - 1:end]}
            if int(page) not in pages:
                return material, start, end, "page_mismatch"
        return material, start, end, "ok"

    def range_text(self, material: Dict[str, Any], start: int, end: int) -> str:
        rows = self.lines.get(material["path"], [])
        return "\n".join(row["text"] for row in rows[start - 1:end])

    def check_locator_quote(self, locator: str, quote: str, label: str) -> bool:
        material, start, end, status = self.locate(locator)
        if status == "ref":
            self.error("ref_used_as_evidence", "%s uses %s as evidence location" % (label, locator))
            return False
        if status in {"table", "figure"}:
            if not nspace(quote):
                self.error("empty_quote", "%s has empty quote" % label)
                return False
            return True
        if status != "ok" or material is None or start is None or end is None:
            self.error("locator_unresolved", "%s: %s (%s)" % (label, locator, status))
            return False
        span = self.range_text(material, start, end)
        if norm(quote) not in norm(span):
            self.error("quote_unverified", "%s: quote not found in %s" % (label, locator))
            return False
        return True

    def check_identifier_string(self, value: str, label: str) -> None:
        if not value:
            return
        for pattern in (DOI_RE, ARXIV_RE, URL_RE):
            for match in pattern.finditer(value):
                token = match.group(0).rstrip(".,;)")
                if norm(token).lower() not in self.all_norm.lower():
                    self.error("identifier_not_in_input", "%s: %s" % (label, token))

    def check_source(self, finding: Dict[str, Any], label: str) -> None:
        source = finding.get("source")
        if not isinstance(source, dict):
            self.error("source_missing", "%s has no source object" % label)
            return
        access = source.get("access")
        if access not in ACCESS:
            self.error("source_access_enum", "%s: %r" % (label, access))
            return
        work = str(source.get("work") or "")
        if not work:
            self.error("source_work_empty", label)
        doi_or_id = str(source.get("doi_or_id") or "")
        if doi_or_id:
            self.check_identifier_string(doi_or_id, label + ".doi_or_id")
        source_locator = str(source.get("locator") or "")
        source_quote = str(source.get("quote") or "")
        if access == "not_in_input":
            if source_quote:
                self.error("source_quote_without_source", "%s: quote supplied but access=not_in_input" % label)
            gap = str(finding.get("support_gap") or "")
            if "source_not_in_input" not in gap:
                self.error("missing_source_gap", "%s: support_gap must say source_not_in_input" % label)
            return
        if not source_locator:
            self.error("source_locator_empty", "%s: in_input source needs locator" % label)
            return
        if not source_quote:
            self.error("source_quote_empty", "%s: in_input source needs verbatim quote" % label)
            return
        material, start, end, status = self.locate(source_locator)
        if status in {"ref", "table", "figure"}:
            self.error("source_locator_not_evidence", "%s: %s" % (label, source_locator))
            return
        if status != "ok" or material is None or start is None or end is None:
            self.error("source_locator_unresolved", "%s: %s (%s)" % (label, source_locator, status))
            return
        if norm(source_quote) not in norm(self.range_text(material, start, end)):
            self.error("source_quote_unverified", "%s: quote not found at source locator" % label)
        snapshot = str(source.get("snapshot") or "")
        snap = SNAPSHOT_RE.match(snapshot)
        if not snap:
            self.error("snapshot_unparseable", "%s: %s" % (label, snapshot or "empty"))
            return
        snap_path = self.work / snap.group(1)
        if not snap_path.is_file():
            self.error("snapshot_file_missing", "%s: %s" % (label, snap.group(1)))
            return
        snap_start, snap_end = int(snap.group(2)), int(snap.group(3))
        snap_lines = snap_path.read_text(encoding="utf-8", errors="replace").split("\n")
        if snap_start < 1 or snap_end < snap_start or snap_end > len(snap_lines):
            self.error("snapshot_range", "%s: %d-%d of %d lines" % (label, snap_start, snap_end, len(snap_lines)))
            return
        snap_text = "\n".join(snap_lines[snap_start - 1:snap_end])
        if norm(source_quote) not in norm(snap_text):
            self.error("snapshot_quote_unverified", "%s: quote not in snapshot range" % label)
        expected = snap.group(4).lower()
        candidate_hashes = {str(material.get("sha256", "")).lower()}
        candidate_hashes.add(sha256_bytes(snap_path.read_bytes()).lower())
        if expected not in candidate_hashes:
            self.error("snapshot_hash_mismatch", "%s: sha256 not the input file or snapshot file" % label)

    def check_finding(self, finding: Dict[str, Any], batch_id: str, index: int) -> None:
        label = "%s[%d]" % (batch_id, index)
        if not isinstance(finding, dict):
            self.error("finding_not_object", label)
            return
        for field in REQUIRED_FINDING:
            if not str(finding.get(field) or "").strip():
                self.error("required_field_empty", "%s.%s" % (label, field))
        finding_id = str(finding.get("finding_id") or "")
        if not finding_id:
            self.error("finding_id_empty", label)
        else:
            label = finding_id
        if finding.get("case_id") and finding.get("case_id") != self.case_id:
            self.error("case_id_mismatch", "%s: %s != %s" % (label, finding.get("case_id"), self.case_id))
        verdict = finding.get("verdict")
        if verdict not in VERDICTS:
            self.error("verdict_enum", "%s: %r" % (label, verdict))
        severity = finding.get("severity")
        if severity not in SEVERITIES:
            self.error("severity_enum", "%s: %r" % (label, severity))
        confidence = finding.get("confidence")
        if confidence not in CONFIDENCE:
            self.error("confidence_enum", "%s: %r" % (label, confidence))
        category = finding.get("category")
        if category not in CASE_CATEGORY:
            self.error("category_enum", "%s: %r" % (label, category))
        finding_type = finding.get("type")
        if finding_type not in KNOWN_TYPES:
            self.error("type_unknown", "%s: %r" % (label, finding_type))
        elif category in CASE_CATEGORY and TYPE_CATEGORY.get(finding_type) != category:
            self.error("type_category_mismatch", "%s: %s vs %s" % (label, finding_type, category))
        rule_id = str(finding.get("rule_id") or "")
        if rule_id not in self.rules:
            self.error("rule_unknown", "%s: %s" % (label, rule_id))
        elif category in CASE_CATEGORY and not rule_id.startswith(CASE_CATEGORY[category]):
            self.error("rule_category_mismatch", "%s: %s vs %s" % (label, rule_id, category))
        if severity == "suggestion" and finding_type not in SUGGESTION_TYPES:
            self.error("severity_type_combo", "%s: suggestion not allowed for %s" % (label, finding_type))
        if severity == "critical" and finding_type not in CRITICAL_TYPES:
            self.error("severity_type_combo", "%s: critical not allowed for %s" % (label, finding_type))
        if verdict in {"partially_supported", "unsupported", "undetermined"} and not str(finding.get("support_gap") or "").strip():
            self.error("support_gap_empty", "%s: %s needs support_gap" % (label, verdict))
        counter = finding.get("counter_evidence_checked")
        if not isinstance(counter, bool):
            self.error("counter_evidence_not_bool", label)
        elif severity in {"critical", "major"} and not counter:
            self.error("counter_evidence_missing", "%s: major/critical requires counter_evidence_checked=true" % label)
        locator = str(finding.get("claim_locator") or "")
        quote = str(finding.get("claim_quote") or "")
        if locator and quote:
            self.check_locator_quote(locator, quote, label + ".claim")
        self.check_source(finding, label)
        # Scan free text for ungrounded identifiers.
        for field in ("revision", "basis", "support_gap", "recheck"):
            self.check_identifier_string(str(finding.get(field) or ""), label + "." + field)

    def check_clean(self, item: Dict[str, Any], batch_id: str, index: int) -> None:
        label = "%s.clean[%d]" % (batch_id, index)
        if not str(item.get("claim_id") or "").strip():
            self.error("clean_claim_id_empty", label)
        locator = str(item.get("claim_locator") or "")
        if not locator:
            self.error("clean_locator_empty", label)
        elif not str(item.get("basis") or "").strip():
            self.error("clean_basis_empty", label)
        else:
            material, start, end, status = self.locate(locator)
            if status not in {"ok", "table", "figure"}:
                self.error("clean_locator_unresolved", "%s: %s (%s)" % (label, locator, status))

    def check_batch(self, path: Path) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        data = load_json(path, None)
        if not isinstance(data, dict):
            self.error("batch_unreadable", path.name)
            return 0, [], []
        batch_id = str(data.get("batch_id") or path.stem)
        if data.get("case_id") and data.get("case_id") != self.case_id:
            self.error("case_id_mismatch", "%s: %s != %s" % (batch_id, data.get("case_id"), self.case_id))
        findings = data.get("findings") or []
        clean = data.get("checked_clean") or []
        if not isinstance(findings, list):
            self.error("batch_findings_not_list", batch_id)
            findings = []
        if not isinstance(clean, list):
            self.error("batch_clean_not_list", batch_id)
            clean = []
        for index, finding in enumerate(findings):
            self.check_finding(finding, batch_id, index)
        for index, item in enumerate(clean):
            self.check_clean(item, batch_id, index)
        return len(findings) + len(clean), findings, clean

    def check_changes(self) -> None:
        result_path = self.output / "result.json"
        if not result_path.exists():
            return
        result = load_json(result_path, None)
        if not isinstance(result, dict):
            self.error("result_unreadable", str(result_path))
            return
        if result.get("case_id") != self.case_id:
            self.error("case_id_mismatch", "result.json: %s != %s" % (result.get("case_id"), self.case_id))
        findings = result.get("findings") or []
        changes = result.get("changes") or []
        coverage = result.get("coverage") or {}
        if not isinstance(findings, list) or not isinstance(changes, list):
            self.error("changes_shape", "findings/changes must be lists")
            return
        total_adjudicated = 0
        total_findings = 0
        for change in changes:
            if not isinstance(change, dict):
                self.error("change_not_object", str(change))
                continue
            total_adjudicated += int(change.get("adjudicated") or 0)
            total_findings += int(change.get("findings") or 0)
        if total_adjudicated != int(coverage.get("adjudicated") or 0):
            self.error("changes_adjudicated_mismatch",
                       "%d != %d" % (total_adjudicated, int(coverage.get("adjudicated") or 0)))
        if total_findings != len(findings):
            self.error("changes_findings_mismatch", "%d != %d" % (total_findings, len(findings)))
        report = self.output / "audit_report.md"
        if report.exists():
            rows = [line for line in report.read_text(encoding="utf-8").splitlines()
                    if re.match(r"^\|\s*F-[0-9]+\s*\|", line)]
            if len(rows) != len(findings):
                self.error("audit_report_rows", "%d != %d" % (len(rows), len(findings)))

    def run(self) -> int:
        batch_paths = sorted((self.work / "findings").glob("batch_*.json")) if (self.work / "findings").exists() else []
        if not batch_paths:
            self.error("no_findings_batches", "no /app/work/findings/batch_*.json")
        total = 0
        all_findings: List[Dict[str, Any]] = []
        all_clean: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        seen_pairs: set[Tuple[str, str]] = set()
        seen_batches: set[str] = set()
        for path in batch_paths:
            count, findings, clean = self.check_batch(path)
            total += count
            all_findings.extend(findings)
            all_clean.extend(clean)
            batch_id = str((load_json(path, {}) or {}).get("batch_id") or path.stem)
            if batch_id in seen_batches:
                self.error("batch_id_duplicate", batch_id)
            seen_batches.add(batch_id)
            for finding in findings:
                if not isinstance(finding, dict):
                    continue
                finding_id = str(finding.get("finding_id") or "")
                if finding_id in seen_ids:
                    self.error("finding_id_duplicate", finding_id)
                seen_ids.add(finding_id)
                pair = (str(finding.get("claim_locator") or ""),
                        str((finding.get("source") or {}).get("work") or ""))
                if pair in seen_pairs:
                    self.error("finding_pair_duplicate", "%s / %s" % pair)
                seen_pairs.add(pair)
        if total == 0:
            self.error("empty_adjudication", "batches contain no findings or checked_clean")
        self.check_changes()
        if self.errors:
            for error in self.errors:
                print("FAIL " + error)
            print("checked %d finding(s), %d clean item(s), %d batch(es): %d failure(s)"
                  % (len(all_findings), len(all_clean), len(batch_paths), len(self.errors)))
            return 1
        print("OK: %d finding(s), %d clean item(s), %d batch(es), case_id=%s"
              % (len(all_findings), len(all_clean), len(batch_paths), self.case_id))
        return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Fail-closed evidence checker")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--strict", action="store_true", help="treat every reported condition as fatal")
    args = parser.parse_args(argv)
    checker = Checker(Path(args.work), Path(args.input), Path(args.output))
    return checker.run()


if __name__ == "__main__":
    sys.exit(main())
