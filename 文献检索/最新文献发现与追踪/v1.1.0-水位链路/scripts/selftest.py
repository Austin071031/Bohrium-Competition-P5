#!/usr/bin/env python3
"""Self-test and guard harness for the literature-tracking skill.

Builds ten synthetic fixtures in a scratch directory, runs the real one-command
entry point (``scripts/run.py``) against each of them, runs the independent
replay tool (``scripts/recheck.py``) over every produced artifact, and checks
the tracking-stage fallback path with the tracking module removed.

    python3 /skills/weekly-skill/scripts/selftest.py

Every fixture here is illustrative and synthetic. None of them is an official
case, and no official answer is embedded anywhere in this file.

Prints ``PASS n/n`` when every assertion holds; exits 1 otherwise.
Standard library only; no network access.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
PARENT_RUN = PKG.parent / "v1.0.0-探针" / "scripts" / "run.py"


class Harness:
    def __init__(self) -> None:
        self.checks = 0
        self.failures: list[str] = []
        self.fixtures = 0

    def ok(self, condition: bool, label: str) -> None:
        self.checks += 1
        if not condition:
            self.failures.append(label)

    def equal(self, actual: Any, expected: Any, label: str) -> None:
        self.ok(actual == expected, f"{label}: got {actual!r}, expected {expected!r}")

    def report(self) -> int:
        if self.failures:
            print(f"FAIL ({len(self.failures)} of {self.checks} assertions)")
            for line in self.failures:
                print(f"  - {line}")
            return 1
        print(f"PASS {self.checks}/{self.checks}")
        return 0


# --------------------------------------------------------------------------- #
# fixture materialisation
# --------------------------------------------------------------------------- #
def build_fixture(
    root: Path,
    name: str,
    case: dict[str, Any] | None,
    files: dict[str, Any],
    task: str = "# Tracking fixture\n\nIllustrative synthetic fixture. Not an official case.\n",
) -> dict[str, Path]:
    base = root / name
    input_dir = base / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    (base / "work").mkdir(parents=True, exist_ok=True)
    (base / "output").mkdir(parents=True, exist_ok=True)
    if case is not None:
        (input_dir / "case.json").write_text(
            json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    (input_dir / "task.md").write_text(task, encoding="utf-8")
    for filename, payload in files.items():
        path = input_dir / filename
        if isinstance(payload, str):
            path.write_text(payload, encoding="utf-8")
        else:
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"base": base, "input": input_dir, "work": base / "work", "output": base / "output"}


def run_script(script: Path, dirs: dict[str, Path]) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["INPUT_DIR"] = str(dirs["input"])
    env["WORK_DIR"] = str(dirs["work"])
    env["OUTPUT_DIR"] = str(dirs["output"])
    env.pop("PLAYGROUND_TOKEN", None)
    return subprocess.run(
        [sys.executable, "-B", str(script)],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        cwd=str(PKG),
    )


def run_skill(dirs: dict[str, Path]) -> tuple[int, dict[str, Any]]:
    proc = run_script(HERE / "run.py", dirs)
    path = dirs["output"] / "result.json"
    payload = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return proc.returncode, payload


def run_recheck(dirs: dict[str, Path]) -> tuple[int, str]:
    proc = run_script(HERE / "recheck.py", dirs)
    return proc.returncode, (proc.stdout or "").strip()


def tokens(entries: Any) -> set[tuple[str, str | None]]:
    out = set()
    for entry in entries or []:
        if isinstance(entry, dict):
            out.add((str(entry.get("title")), entry.get("dedup_key")))
    return out


def kinds(payload: dict[str, Any]) -> list[str]:
    return [a.get("kind") for a in (payload.get("检索结果") or {}).get("alerts") or []]


# --------------------------------------------------------------------------- #
# fixture data
# --------------------------------------------------------------------------- #
G1_CASE = {
    "case_id": "FIX-G1",
    "output_contract": ["检索结果", "证据记录", "状态说明"],
    "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
}
G1_SNAPSHOT = {
    "records": [
        {
            "title": "Attention Is All You Need",
            "doi": "10.5555/ATTN.2024",
            "authors": [{"family": "Vaswani"}],
            "date": "2024-01-05",
            "journal": "NeurIPS",
        },
        {
            "title": "Scaling Laws for Retrieval",
            "arxiv": "2401.00001",
            "authors": [{"family": "Chen"}],
            "date": "2024-01-10",
            "version": "v1",
        },
        {
            "title": "Old Baseline Work",
            "doi": "10.5555/OLD.2020",
            "authors": [{"family": "Kim"}],
            "date": "2020-05-01",
            "journal": "JMLR",
        },
    ]
}
G1_CURRENT = {
    "records": [
        {
            "title": "attention is all you need!!!",
            "doi": "https://doi.org/10.5555/ATTN.2024",
            "authors": [{"family": "Vaswani"}],
            "date": "2024-01-05",
            "journal": "NeurIPS",
        },
        {
            "title": "Scaling Laws for Retrieval",
            "arxiv": "2401.00001",
            "doi": "10.5555/SCALE.2024",
            "authors": [{"family": "Chen"}],
            "date": "2024-02-01",
            "version": "v2",
            "journal": "J. Retrieval",
        },
        {
            "title": "Old Baseline Work",
            "doi": "10.5555/OLD.2020",
            "authors": [{"family": "Kim"}],
            "date": "2020-05-01",
            "journal": "JMLR",
        },
        {
            "title": "New Increment Paper",
            "doi": "10.5555/NEW.2024",
            "authors": [{"family": "Zhao"}],
            "date": "2024-02-10",
            "journal": "J. Increments",
        },
        {
            "title": "New  Increment Paper.",
            "doi": "doi:10.5555/new.2024",
            "authors": [{"family": "Zhao"}],
            "date": "2024-02-10",
            "journal": "J. Increments",
        },
    ]
}
G1_EXPECTED_NEW = 1
G1_EXPECTED_UPDATES = 1
G1_EXPECTED_SEEN = 2


def fixture_g1(root: Path) -> dict[str, Path]:
    return build_fixture(root, "G1", G1_CASE, {"snapshot.json": G1_SNAPSHOT, "current.json": G1_CURRENT})


def fixture_f1(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F1",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    snapshot = {
        "records": [
            {
                "title": "A Stable Reference Work",
                "doi": "10.5555/STABLE.2024",
                "authors": [{"family": "Lee"}],
                "date": "2024-01-01",
                "journal": "Journal A",
            }
        ]
    }
    current = {
        "records": snapshot["records"]
        + [
            {
                "title": "A Withdrawn Trial of Method X",
                "doi": "10.5555/WITHDRAWN.2024",
                "authors": [{"family": "Novak"}],
                "date": "2024-01-20",
                "journal": "Journal B",
                "retracted": True,
            }
        ]
    }
    return build_fixture(root, "F1", case, {"snapshot.json": snapshot, "current.json": current})


def fixture_f2(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F2",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    snapshot = {
        "records": [
            {
                "title": "Retractable Claim Study",
                "doi": "10.5555/RETRACT.2024",
                "authors": [{"family": "Okafor"}],
                "date": "2024-02-02",
                "journal": "Journal C",
            }
        ]
    }
    current = {
        "records": [
            {
                "title": "Retractable Claim Study",
                "doi": "10.5555/RETRACT.2024",
                "authors": [{"family": "Okafor"}],
                "date": "2024-02-02",
                "journal": "Journal C",
                "version": "retracted",
                "retracted": True,
            }
        ]
    }
    return build_fixture(root, "F2", case, {"snapshot.json": snapshot, "current.json": current})


def fixture_f3(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F3",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    snapshot = {
        "records": [
            {
                "title": "Preprint Study of Retrieval Drift",
                "arxiv": "2402.00002",
                "authors": [{"family": "Ibrahim"}],
                "date": "2024-02-01",
                "version": "v1",
            }
        ]
    }
    current = {
        "records": [
            {
                "title": "Preprint Study of Retrieval Drift",
                "arxiv": "2402.00002",
                "doi": "10.5555/PUB.2024",
                "authors": [{"family": "Ibrahim"}],
                "date": "2024-02-20",
                "version": "v2",
                "journal": "Nature X",
            }
        ]
    }
    return build_fixture(root, "F3", case, {"snapshot.json": snapshot, "current.json": current})


def fixture_f4(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F4",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "window": {"start": "2024-03-01", "end": "2024-04-01", "timezone": "UTC"},
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    snapshot = {
        "records": [
            {
                "title": "In Window Baseline",
                "doi": "10.5555/INWIN.2024",
                "authors": [{"family": "Silva"}],
                "date": "2024-03-10",
                "journal": "Journal D",
            }
        ]
    }
    current = {
        "records": snapshot["records"]
        + [
            {
                "title": "Late Indexed Older Paper",
                "doi": "10.5555/LATE.2024",
                "authors": [{"family": "Meyer"}],
                "date": "2024-01-15",
                "journal": "Journal E",
            }
        ]
    }
    return build_fixture(root, "F4", case, {"snapshot.json": snapshot, "current.json": current})


def fixture_f6(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F6",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "window": {
            "start": "2024-03-01T00:00:00+08:00",
            "end": "2024-04-01T00:00:00+08:00",
            "timezone": "Asia/Shanghai",
        },
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    snapshot = {"records": []}
    current = {
        "records": [
            {
                "title": "Exactly At Window Start",
                "doi": "10.5555/START.2024",
                "authors": [{"family": "Tan"}],
                "date": "2024-03-01T00:00:00+08:00",
                "journal": "Journal F",
            },
            {
                "title": "Exactly At Window End",
                "doi": "10.5555/END.2024",
                "authors": [{"family": "Tan"}],
                "date": "2024-04-01T00:00:00+08:00",
                "journal": "Journal F",
            },
        ]
    }
    return build_fixture(root, "F6", case, {"snapshot.json": snapshot, "current.json": current})


def fixture_f7(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F7",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    records = [
        {
            "title": "Quiet Window Paper One",
            "doi": "10.5555/QUIET1.2024",
            "authors": [{"family": "Rossi"}],
            "date": "2024-04-02",
            "journal": "Journal G",
        },
        {
            "title": "Quiet Window Paper Two",
            "doi": "10.5555/QUIET2.2024",
            "authors": [{"family": "Rossi"}],
            "date": "2024-04-03",
            "journal": "Journal G",
        },
    ]
    return build_fixture(
        root, "F7", case, {"snapshot.json": {"records": records}, "current.json": {"records": records}}
    )


def fixture_f8(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F8",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "materials": {"previous_snapshot": ["snapshot.json"], "current_import": ["current.json"]},
    }
    snapshot = {
        "records": [
            {
                "title": "Unrelated Anchor Record",
                "doi": "10.5555/ANCHOR.2024",
                "authors": [{"family": "Ali"}],
                "date": "2024-04-01",
                "journal": "Journal H",
            }
        ]
    }
    current = {
        "records": snapshot["records"]
        + [
            {
                "title": "Deep Learning for Widgets",
                "authors": [{"family": "Smith"}],
                "date": "2024-05-01",
                "journal": "Journal I",
            },
            {
                "title": "Deep Learning for Widgets",
                "authors": [{"family": "Jones"}],
                "date": "2024-05-01",
                "journal": "Journal J",
            },
        ]
    }
    return build_fixture(root, "F8", case, {"snapshot.json": snapshot, "current.json": current})


def fixture_f9(root: Path) -> dict[str, Path]:
    case = {
        "case_id": "FIX-F9",
        "output_contract": ["检索结果", "证据记录", "状态说明"],
        "materials": {
            "previous_snapshot": ["snapshot.json"],
            "current_import": ["current.json", "current-extra.json"],
        },
    }
    snapshot = {
        "records": [
            {
                "title": "Tracked Before Redesign",
                "doi": "10.5555/BEFORE.2024",
                "authors": [{"family": "Haddad"}],
                "date": "2024-06-01",
                "journal": "Journal K",
            }
        ]
    }
    current = {
        "records": snapshot["records"]
        + [
            {
                "title": "Survives The Redesign",
                "doi": "10.5555/SURVIVE.2024",
                "authors": [{"family": "Haddad"}],
                "date": "2024-06-11",
                "journal": "Journal K",
            }
        ]
    }
    drifted = {
        "payload": {"envelope": {"note": "source response shape changed after a redesign"}}
    }
    return build_fixture(
        root,
        "F9",
        case,
        {"snapshot.json": snapshot, "current.json": current, "current-extra.json": drifted},
    )


def fixture_no_case(root: Path) -> dict[str, Path]:
    dirs = build_fixture(
        root, "NOCASE", None, {"snapshot.json": G1_SNAPSHOT, "current.json": G1_CURRENT}
    )
    for stray in dirs["input"].glob("case.json"):
        stray.unlink()
    return dirs


# --------------------------------------------------------------------------- #
# assertions
# --------------------------------------------------------------------------- #
def check_g1(h: Harness, dirs: dict[str, Path], label: str = "G1") -> dict[str, Any]:
    code, payload = run_skill(dirs)
    h.equal(code, 0, f"{label} exit code")
    search = payload.get("检索结果") or {}
    counts = search.get("counts") or {}
    h.equal(payload.get("case_id"), "FIX-G1", f"{label} case_id")
    h.equal(counts.get("new"), G1_EXPECTED_NEW, f"{label} counts.new")
    h.equal(counts.get("updates"), G1_EXPECTED_UPDATES, f"{label} counts.updates")
    h.equal(counts.get("already_seen"), G1_EXPECTED_SEEN, f"{label} counts.already_seen")
    h.equal(len(search.get("alerts") or []), 2, f"{label} delivered alerts")
    rc, text = run_recheck(dirs)
    h.equal(rc, 0, f"{label} recheck exit code")
    h.ok(text.startswith("PASS"), f"{label} recheck verdict: {text[:160]}")
    return payload


def main(argv: list[str] | None = None) -> int:
    h = Harness()
    scratch = Path(tempfile.mkdtemp(prefix="lit-selftest-"))
    try:
        # G1 ---------------------------------------------------------------- #
        dirs = fixture_g1(scratch)
        g1 = check_g1(h, dirs)

        # parent parity when the parent version is present next to this one
        if PARENT_RUN.exists():
            parent_dirs = build_fixture(
                scratch, "G1parent", G1_CASE, {"snapshot.json": G1_SNAPSHOT, "current.json": G1_CURRENT}
            )
            pcode = run_script(PARENT_RUN, parent_dirs).returncode
            ppath = parent_dirs["output"] / "result.json"
            pparent = json.loads(ppath.read_text(encoding="utf-8")) if ppath.exists() else {}
            h.equal(pcode, 0, "G1 parent exit code")
            h.equal(pparent.get("status"), g1.get("status"), "G1 status matches parent")
            psearch = pparent.get("检索结果") or {}
            for bucket in ("new", "updates", "already_seen"):
                h.equal(
                    tokens((g1.get("检索结果") or {}).get("increments", {}).get(bucket)),
                    tokens(psearch.get("increments", {}).get(bucket)),
                    f"G1 increments.{bucket} matches parent",
                )

        # F1 first-arrival retraction --------------------------------------- #
        dirs = fixture_f1(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F1 exit code")
        search = payload.get("检索结果") or {}
        exclusions = (search.get("increments") or {}).get("exclusions") or []
        h.ok(
            any(e.get("rule_id") == "CHAIN-EXCLUDE" for e in exclusions),
            f"F1 exclusion carries CHAIN-EXCLUDE: {exclusions}",
        )
        h.ok(
            "10.5555/WITHDRAWN.2024" not in {a.get("doi") for a in search.get("alerts") or []},
            "F1 retracted-on-arrival must not be alerted as a new find",
        )
        h.ok(
            "A Withdrawn Trial of Method X"
            not in {e.get("title") for e in (search.get("increments") or {}).get("new") or []},
            "F1 retracted-on-arrival must not be in increments.new",
        )
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F1 recheck: {text[:160]}")

        # F2 seen-then-retracted -------------------------------------------- #
        dirs = fixture_f2(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F2 exit code")
        search = payload.get("检索结果") or {}
        alert_kinds = kinds(payload)
        h.equal(alert_kinds, ["retraction_notice"], "F2 exactly one retraction notice")
        h.ok(
            "Retractable Claim Study"
            not in {e.get("title") for e in (search.get("increments") or {}).get("new") or []},
            "F2 retraction must not enter the new-find list",
        )
        chains = (payload.get("证据记录") or {}).get("chains") or []
        h.ok(
            any((c.get("chain") or [])[-1:] == ["retracted"] for c in chains),
            f"F2 chain ends in retracted: {[c.get('chain') for c in chains]}",
        )
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F2 recheck: {text[:160]}")

        # F3 preprint to published ------------------------------------------ #
        dirs = fixture_f3(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F3 exit code")
        h.equal(kinds(payload), ["venue_update"], "F3 exactly one venue_update")
        search = payload.get("检索结果") or {}
        h.equal((search.get("counts") or {}).get("current_identities"), 1, "F3 single identity")
        h.equal(len((search.get("increments") or {}).get("new") or []), 0, "F3 no duplicate new record")
        chains = (payload.get("证据记录") or {}).get("chains") or []
        h.ok(
            all(c.get("evidence") and c.get("previous_evidence") for c in chains),
            f"F3 chain keeps both locators: {chains}",
        )
        h.ok(
            all(":" in str(c.get("evidence")) and ":" in str(c.get("previous_evidence")) for c in chains),
            "F3 both locators are file:line",
        )
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F3 recheck: {text[:160]}")

        # F4 delayed import / backfill -------------------------------------- #
        dirs = fixture_f4(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F4 exit code")
        search = payload.get("检索结果") or {}
        h.equal((search.get("counts") or {}).get("backfill"), 1, "F4 counts.backfill")
        h.equal(len((search.get("increments") or {}).get("new") or []), 0, "F4 backfill stays out of new")
        h.ok("backfill" in kinds(payload), f"F4 backfill alert kind: {kinds(payload)}")
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F4 recheck: {text[:160]}")

        # F5 idempotent re-run ---------------------------------------------- #
        dirs = build_fixture(
            scratch, "F5", G1_CASE, {"snapshot.json": G1_SNAPSHOT, "current.json": G1_CURRENT}
        )
        code1, first = run_skill(dirs)
        code2, second = run_skill(dirs)
        h.equal(code1, 0, "F5 first exit code")
        h.equal(code2, 0, "F5 second exit code")
        h.equal(
            json.dumps((first.get("检索结果") or {}).get("increments"), ensure_ascii=False, sort_keys=True),
            json.dumps((second.get("检索结果") or {}).get("increments"), ensure_ascii=False, sort_keys=True),
            "F5 increments identical across re-runs",
        )
        h.equal((second.get("检索结果") or {}).get("alerts"), [], "F5 second run delivers no alerts")
        h.equal(
            len((second.get("检索结果") or {}).get("suppressed_duplicate_delivery") or []),
            len((first.get("检索结果") or {}).get("alerts") or []),
            "F5 every first-run alert is registered as suppressed on the second run",
        )
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F5 recheck: {text[:160]}")

        # F6 window boundary and timezone ----------------------------------- #
        dirs = fixture_f6(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F6 exit code")
        search = payload.get("检索结果") or {}
        h.equal(search.get("window_rule"), "[start, end)", "F6 window_rule present")
        chains = (payload.get("证据记录") or {}).get("chains") or []
        end_chain = [c for c in chains if c.get("title") == "Exactly At Window End"]
        h.equal(len(end_chain), 1, "F6 boundary record present in chains")
        if end_chain:
            h.equal(end_chain[0].get("window_flag"), "after", "F6 boundary record normalised to the next window")
        h.ok(
            "Exactly At Window End"
            not in {e.get("title") for e in (search.get("increments") or {}).get("new") or []},
            "F6 boundary record excluded from this window's new list",
        )
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F6 recheck: {text[:160]}")

        # F7 empty window ---------------------------------------------------- #
        dirs = fixture_f7(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F7 exit code")
        search = payload.get("检索结果") or {}
        h.equal((payload.get("状态说明") or {}).get("empty_window"), True, "F7 empty_window flag")
        h.equal(search.get("alerts"), [], "F7 no alerts")
        h.equal((search.get("counts") or {}).get("new"), 0, "F7 no new records")
        h.ok(payload.get("status") != "failed", "F7 honest non-failed status")
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F7 recheck: {text[:160]}")

        # F8 gray-zone arbitration ------------------------------------------- #
        dirs = fixture_f8(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F8 exit code")
        search = payload.get("检索结果") or {}
        h.equal(len((search.get("increments") or {}).get("new") or []), 2, "F8 both gray-zone records kept")
        h.equal((search.get("counts") or {}).get("current_identities"), 3, "F8 identities not merged")
        queue = search.get("review_queue") or []
        h.ok(
            any(item.get("rule_id") == "IDENTITY-REVIEW" for item in queue),
            f"F8 identity review queued: {queue}",
        )
        h.equal(search.get("human_review_item_count"), len(queue), "F8 review queue count")
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F8 recheck: {text[:160]}")

        # F9 structure drift -------------------------------------------------- #
        dirs = fixture_f9(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "F9 exit code")
        degraded = (payload.get("状态说明") or {}).get("degraded_sources") or []
        h.ok(
            any("current-extra" in str(item.get("path")) for item in degraded),
            f"F9 drifted source recorded: {degraded}",
        )
        h.ok(
            "Survives The Redesign"
            in {e.get("title") for e in ((payload.get("检索结果") or {}).get("increments") or {}).get("new") or []},
            "F9 remaining records still judged",
        )
        rc, text = run_recheck(dirs)
        h.equal(rc, 0, f"F9 recheck: {text[:160]}")

        # missing case.json ---------------------------------------------------- #
        dirs = fixture_no_case(scratch)
        code, payload = run_skill(dirs)
        h.equal(code, 0, "NOCASE exit code")
        h.ok((dirs["output"] / "result.json").exists(), "NOCASE result file still written")
        h.ok(payload.get("status") != "success", f"NOCASE honest status: {payload.get('status')}")

        # fallback: tracking module removed ------------------------------------ #
        fallback_scripts = scratch / "fallback-scripts"
        fallback_scripts.mkdir(exist_ok=True)
        shutil.copy2(HERE / "run.py", fallback_scripts / "run.py")
        dirs = build_fixture(
            scratch, "FALLBACK", G1_CASE, {"snapshot.json": G1_SNAPSHOT, "current.json": G1_CURRENT}
        )
        proc = run_script(fallback_scripts / "run.py", dirs)
        h.equal(proc.returncode, 0, "fallback exit code")
        path = dirs["output"] / "result.json"
        h.ok(path.exists(), "fallback result file written")
        fb = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        h.equal(fb.get("status"), "partial", "fallback keeps status partial")
        h.ok(
            "tracking_failed" in (fb.get("状态说明") or {}),
            "fallback records tracking_failed",
        )
        h.equal(
            tokens(((fb.get("检索结果") or {}).get("increments") or {}).get("new")),
            tokens((g1.get("检索结果") or {}).get("increments", {}).get("new")),
            "fallback keeps the parent increment set",
        )
        h.equal(
            tokens(((fb.get("检索结果") or {}).get("increments") or {}).get("already_seen")),
            tokens((g1.get("检索结果") or {}).get("increments", {}).get("already_seen")),
            "fallback keeps the parent already_seen set",
        )

        # counts identity across every fixture -------------------------------- #
        for name in ("G1", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9"):
            result_path = scratch / name / "output" / "result.json"
            if not result_path.exists():
                continue
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            counts = (payload.get("检索结果") or {}).get("counts") or {}
            total = sum(
                int(counts.get(k) or 0)
                for k in ("new", "updates", "backfill", "already_seen", "exclusions")
            )
            h.equal(total, int(counts.get("current_identities") or 0), f"{name} count identity")
            h.equal(counts.get("identity_total_check"), total, f"{name} identity_total_check")

        return h.report()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
