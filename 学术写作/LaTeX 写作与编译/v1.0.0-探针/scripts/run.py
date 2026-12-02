#!/usr/bin/env python3
"""Classify a LaTeX case, copy editable sources, optionally compile, prefill result.json."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"success", "partial", "undetermined", "refused"}
ENVELOPE = (
    "case_id",
    "status",
    "status_reason",
    "sources",
    "uncertainty",
    "change_records",
)
# Contract fields taken from this challenge content: target product,
# fact/source map, version/boundary, plus Harbor case_id / output_contract.
DEFAULT_FIELDS = (
    "target_artifact",
    "fact_source_map",
    "version_boundary",
    "evidence",
    "limits",
    "output_contract",
)
SKIP_NAMES = {"case.json", "task.md"}
TEX_SUFFIXES = {".tex"}
SUPPORT_SUFFIXES = {".bib", ".cls", ".sty", ".bst", ".bbx", ".cbx", ".def"}
ENGINES = ("latexmk", "pdflatex", "xelatex", "lualatex")
NUM_RE = re.compile(
    r"(?<![A-Za-z_])[-+]?(?:\d+\.\d+|\d+)(?:[eE][-+]?\d+)?"
)
CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]){0,2}\s*\{([^}]+)\}")
LABEL_RE = re.compile(r"\\label\s*\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:eq|page|auto|c)?ref\*?\s*\{([^}]+)\}")
BIB_KEY_RE = re.compile(r"@\w+\s*\{\s*([^,\s]+)", re.IGNORECASE)


def evidence() -> str:
    return f"scripts/run.py:{sys._getframe(1).f_lineno}"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if value:
            return str(value)
    return "unknown"


def draft(note: str) -> dict[str, str]:
    return {"state": "draft", "note": note, "evidence": evidence()}


def as_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        found: list[str] = []
        for key in (
            "tex",
            "bib",
            "path",
            "file",
            "main",
            "source",
            "project",
            "documents",
            "files",
            "items",
            "materials",
            "template",
            "artifacts",
        ):
            found.extend(as_paths(value.get(key)))
        return found
    if isinstance(value, list):
        found: list[str] = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def contract_fields(case: dict[str, Any]) -> tuple[list[str], Any]:
    raw = case.get("output_contract")
    fields: list[str] = list(DEFAULT_FIELDS)
    if isinstance(raw, dict):
        extra = raw.get("required") or raw.get("fields") or raw.get("keys")
        if isinstance(extra, list):
            for item in extra:
                if isinstance(item, str) and item not in fields:
                    fields.append(item)
        else:
            for key in raw:
                if isinstance(key, str) and key not in fields:
                    fields.append(key)
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and item not in fields:
                fields.append(item)
    return fields, raw


def resolve_path(raw: str, case_path: Path, input_root: Path) -> Path | None:
    path = Path(raw)
    if path.is_file():
        return path
    candidates = [
        input_root / raw,
        case_path.parent / raw,
        Path("/input") / raw,
        Path(raw).expanduser(),
    ]
    if path.parts and path.parts[0] in {"input", "app"}:
        candidates.append(Path("/") / path)
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def scan_input(input_root: Path) -> list[Path]:
    found: list[Path] = []
    if not input_root.is_dir():
        return found
    for path in sorted(input_root.rglob("*")):
        if not path.is_file() or path.name in SKIP_NAMES:
            continue
        if path.suffix.lower() in TEX_SUFFIXES | SUPPORT_SUFFIXES:
            found.append(path)
    return found


def classify(
    case: dict[str, Any],
    case_path: Path,
    input_root: Path,
    task_path: Path | None,
) -> dict[str, Any]:
    declared = as_paths(case.get("materials")) + as_paths(case)
    # Drop non-path noise such as a bare template name.
    resolved: list[Path] = []
    unresolved: list[str] = []
    seen: set[str] = set()
    for raw in declared:
        if raw in {"article", "book", "report", "beamer"}:
            continue
        path = resolve_path(raw, case_path, input_root)
        if path is None:
            # ignore values that are clearly not file paths
            if "/" not in raw and "\\" not in raw and "." not in Path(raw).name:
                continue
            unresolved.append(raw)
            continue
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            resolved.append(path)

    if not resolved:
        for path in scan_input(input_root):
            key = str(path.resolve())
            if key not in seen:
                seen.add(key)
                resolved.append(path)

    tex_files = [p for p in resolved if p.suffix.lower() in TEX_SUFFIXES]
    support = [p for p in resolved if p.suffix.lower() in SUPPORT_SUFFIXES]
    main = pick_main(tex_files)
    task_text = ""
    if task_path and task_path.is_file():
        task_text = task_path.read_text(encoding="utf-8", errors="replace")
    return {
        "case_id": case_id_of(case),
        "input_root": str(input_root),
        "tex_files": [str(p) for p in tex_files],
        "support_files": [str(p) for p in support],
        "all_files": [str(p) for p in resolved],
        "unresolved": unresolved,
        "main_tex": str(main) if main else None,
        "task_path": str(task_path) if task_path and task_path.is_file() else None,
        "task_chars": len(task_text),
        "evidence": evidence(),
    }


def pick_main(tex_files: list[Path]) -> Path | None:
    if not tex_files:
        return None
    with_class: list[Path] = []
    for path in tex_files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if re.search(r"\\documentclass\b", text):
            with_class.append(path)
    if with_class:
        for path in with_class:
            if path.name.lower() in {"main.tex", "paper.tex", "ms.tex", "article.tex"}:
                return path
        return with_class[0]
    return tex_files[0]


def copy_project(classified: dict[str, Any], dest: Path) -> dict[str, str]:
    dest.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    for raw in classified["all_files"]:
        src = Path(raw)
        if not src.is_file():
            continue
        target = dest / src.name
        # shortcut: flatten to dest; official cases are small project trees.
        # upgrade: preserve relative layout if a case uses subdirectories.
        shutil.copy2(src, target)
        mapping[str(src)] = str(target)
    return mapping


def maybe_close_document(main: Path) -> bool:
    text = main.read_text(encoding="utf-8", errors="replace")
    if re.search(r"\\end\s*\{\s*document\s*\}", text):
        return False
    if not re.search(r"\\documentclass\b", text) and not re.search(r"\\begin\s*\{\s*document\s*\}", text):
        return False
    addition = "" if text.endswith("\n") else "\n"
    main.write_text(text + addition + "\\end{document}\n", encoding="utf-8")
    return True


def find_engine() -> tuple[str | None, str | None]:
    for name in ENGINES:
        path = shutil.which(name)
        if path:
            return name, path
    return None, None


def compile_project(work_project: Path, main: Path) -> dict[str, Any]:
    engine, engine_path = find_engine()
    record: dict[str, Any] = {
        "attempted": False,
        "engine": engine,
        "engine_path": engine_path,
        "exit_code": None,
        "rounds": 0,
        "log_path": None,
        "pdf_path": None,
        "note": "",
        "evidence": evidence(),
    }
    if engine is None:
        record["note"] = "No TeX engine (latexmk/pdflatex/xelatex/lualatex) on PATH."
        return record

    record["attempted"] = True
    log_path = work_project / "compile.log"
    pdf_path = main.with_suffix(".pdf")
    if engine == "latexmk":
        commands = [[engine_path, "-pdf", "-interaction=nonstopmode", main.name]]
    else:
        commands = [[engine_path, "-interaction=nonstopmode", main.name] for _ in range(2)]

    logs: list[str] = []
    exit_code = 0
    for cmd in commands:
        record["rounds"] += 1
        try:
            proc = subprocess.run(
                cmd,
                cwd=work_project,
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            exit_code = 1
            logs.append(f"command {cmd} failed: {exc}")
            break
        exit_code = proc.returncode
        logs.append(f"$ {' '.join(cmd)}\nexit={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        if proc.returncode != 0:
            break
    log_path.write_text("\n\n".join(logs), encoding="utf-8", errors="replace")
    record["exit_code"] = exit_code
    record["log_path"] = str(log_path)
    if pdf_path.is_file() and exit_code == 0:
        record["pdf_path"] = str(pdf_path)
        record["note"] = "Compile produced a PDF."
    elif exit_code == 0:
        record["note"] = "Compile exited 0 but no PDF was found."
    else:
        record["note"] = "Compile failed; see compile.log. PDF was not fabricated."
    return record


def iter_lines(path: Path) -> list[tuple[int, str]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return list(enumerate(text.splitlines(), start=1))


def mask_for_numbers(line: str) -> str:
    masked = line
    for pattern in (CITE_RE, LABEL_RE, REF_RE):
        masked = pattern.sub(lambda m: " " * len(m.group(0)), masked)
    masked = re.sub(r"[\^_]\{[^}]*\}", lambda m: " " * len(m.group(0)), masked)
    masked = re.sub(r"[\^_][-+]?\d+(?:\.\d+)?", lambda m: " " * len(m.group(0)), masked)
    return masked


def fact_map(files: list[Path], input_root: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in files:
        rel = relative_to_input(path, input_root)
        for lineno, line in iter_lines(path):
            locator = f"{rel}:{lineno}"
            if path.suffix.lower() == ".tex":
                for match in CITE_RE.finditer(line):
                    for key in split_keys(match.group(1)):
                        items.append(entry("citation", key, locator, line))
                for match in LABEL_RE.finditer(line):
                    items.append(entry("label", match.group(1).strip(), locator, line))
                for match in REF_RE.finditer(line):
                    for key in split_keys(match.group(1)):
                        items.append(entry("cross_ref", key, locator, line))
                if line.lstrip().startswith("%"):
                    continue
                for match in NUM_RE.finditer(mask_for_numbers(line)):
                    raw = match.group(0)
                    if any(ch.isdigit() for ch in raw):
                        items.append(entry("number", raw, locator, line))
            elif path.suffix.lower() == ".bib":
                for match in BIB_KEY_RE.finditer(line):
                    items.append(entry("bib_key", match.group(1).strip(), locator, line))
    return items


def split_keys(blob: str) -> list[str]:
    return [part.strip() for part in blob.split(",") if part.strip()]


def entry(kind: str, value: str, locator: str, line: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "value": value,
        "locator": locator,
        "excerpt": line.strip(),
        "evidence": evidence(),
    }


def relative_to_input(path: Path, input_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(input_root.resolve()))
    except ValueError:
        return path.name


def prefill(
    case: dict[str, Any],
    classified: dict[str, Any],
    artifact_dir: Path,
    copied: dict[str, str],
    closed_document: bool,
    compile_record: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    fields, raw_contract = contract_fields(case)
    main_src = classified["main_tex"]
    main_out = None
    if main_src and main_src in copied:
        main_out = copied[main_src]
    elif main_src:
        candidate = artifact_dir / Path(main_src).name
        if candidate.is_file():
            main_out = str(candidate)

    supporting = []
    for src, dst in copied.items():
        if main_out and Path(dst).resolve() == Path(main_out).resolve():
            continue
        supporting.append(rel_or_raw(Path(dst), output_dir))

    rel_main = None
    if main_out:
        main_path = Path(main_out)
        rel_main = rel_or_raw(main_path, output_dir)

    pdf_rel = None
    if compile_record.get("pdf_path"):
        pdf_src = Path(compile_record["pdf_path"])
        if pdf_src.is_file():
            pdf_dest = artifact_dir / pdf_src.name
            if pdf_src.resolve() != pdf_dest.resolve():
                shutil.copy2(pdf_src, pdf_dest)
            pdf_rel = str(pdf_dest.relative_to(output_dir))

    input_files = [Path(p) for p in classified["all_files"] if Path(p).is_file()]
    facts = fact_map(input_files, Path(classified["input_root"]))

    limits: list[str] = []
    uncertainty: list[dict[str, str]] = []
    human: list[str] = []
    gaps: list[str] = []
    exceptions: list[str] = []
    diffs: list[str] = []

    if closed_document:
        diffs.append("Appended \\end{document} to the main file; no other source edits.")
    else:
        diffs.append("Sources copied without textual edits.")

    if not classified["tex_files"]:
        gaps.append("No .tex source was found in case.json or the input directory.")
        exceptions.append("missing_tex")
    if classified["unresolved"]:
        gaps.append("Declared paths were not found: " + ", ".join(classified["unresolved"]))
        uncertainty.append(
            {"item": "unresolved_paths", "note": ", ".join(classified["unresolved"])}
        )
    if compile_record.get("engine") is None:
        limits.append("No TeX engine on PATH; compile was not verified and no PDF was written.")
        human.append("Confirm the TeX distribution, template class files, and compile command on the evaluation image.")
    elif compile_record.get("exit_code") not in (0,):
        limits.append("Bounded compile did not succeed; PDF was not fabricated.")
        uncertainty.append({"item": "compile", "note": compile_record.get("note", "compile failed")})
        human.append("Inspect compile.log and confirm packages, fonts, and template files.")
    elif not compile_record.get("pdf_path"):
        limits.append("Compile exited 0 but no PDF preview was found.")

    limits.append("Template adaptation, formula typography, table layout, and bibliography style were not checked.")
    if facts:
        human.append("Numbers, citation keys, and labels were extracted mechanically; confirm they match the intended claims.")

    status = "partial"
    reason = "Editable sources were written, but the skeleton does not complete writing-direction checks."
    if not classified["tex_files"]:
        status = "refused"
        reason = "No LaTeX source files were available to copy or compile."
    elif compile_record.get("pdf_path") and compile_record.get("exit_code") == 0:
        status = "partial"
        reason = "Sources were copied and a compile produced a PDF; direction checks are still outstanding."

    payload: dict[str, Any] = {
        "case_id": classified["case_id"],
        "status": status,
        "status_reason": reason,
        "sources": [
            {"path": p, "role": "tex" if Path(p).suffix.lower() == ".tex" else "support"}
            for p in classified["all_files"]
        ],
        "uncertainty": uncertainty,
        "change_records": [
            {"step": "classify", "result": {k: classified[k] for k in ("tex_files", "support_files", "main_tex", "unresolved")}, "evidence": classified.get("evidence")},
            {"step": "copy", "files": copied, "closed_document": closed_document, "evidence": evidence()},
            {"step": "compile", "result": compile_record, "evidence": compile_record.get("evidence")},
        ],
        "target_artifact": {
            "kind": "latex_source",
            "main_tex": rel_main,
            "supporting_files": supporting,
            "pdf_preview": pdf_rel,
            "editable": bool(rel_main),
            "compile": {
                "attempted": compile_record.get("attempted"),
                "engine": compile_record.get("engine"),
                "exit_code": compile_record.get("exit_code"),
                "rounds": compile_record.get("rounds"),
                "log_path": compile_record.get("log_path"),
                "note": compile_record.get("note"),
            },
            "evidence": evidence(),
        },
        "fact_source_map": facts,
        "version_boundary": {
            "diff": diffs,
            "human_confirmation": human,
            "material_gaps": gaps,
            "exceptions": exceptions,
            "evidence": evidence(),
        },
        "evidence": [
            {"item": "main_tex", "locator": rel_main or "missing", "ref": evidence()},
            {"item": "compile", "locator": compile_record.get("log_path") or "not_run", "ref": evidence()},
        ],
        "limits": limits,
        "output_contract": raw_contract if raw_contract is not None else {"required": list(DEFAULT_FIELDS)},
    }

    known = set(payload.keys())
    for field in fields:
        if field not in known:
            payload[field] = draft(f"Field {field} is present in output_contract but was not determined by this skeleton.")
    return payload


def verify(result: dict[str, Any], fields: list[str]) -> list[str]:
    errors: list[str] = []
    for key in ENVELOPE:
        if key not in result:
            errors.append(f"missing envelope field: {key}")
    for key in fields:
        if key not in result:
            errors.append(f"missing contract field: {key}")
    if result.get("status") not in ALLOWED_STATUS:
        errors.append(f"invalid status: {result.get('status')}")
    if not result.get("case_id"):
        errors.append("case_id is empty")
    artifact = result.get("target_artifact")
    if result.get("status") != "refused":
        if not isinstance(artifact, dict) or not artifact.get("main_tex"):
            errors.append("target_artifact.main_tex is missing")
        else:
            # output-relative path is checked by the caller after write
            pass
    return errors


def empty_payload(case_id: str, reason: str) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "status": "refused",
        "status_reason": reason,
        "sources": [],
        "uncertainty": [{"item": "input", "note": reason}],
        "change_records": [],
        "target_artifact": {
            "kind": "latex_source",
            "main_tex": None,
            "supporting_files": [],
            "pdf_preview": None,
            "editable": False,
            "compile": {"attempted": False, "engine": None, "exit_code": None, "rounds": 0, "log_path": None, "note": reason},
            "evidence": evidence(),
        },
        "fact_source_map": [],
        "version_boundary": {
            "diff": [],
            "human_confirmation": [],
            "material_gaps": [reason],
            "exceptions": ["missing_input"],
            "evidence": evidence(),
        },
        "evidence": [],
        "limits": [reason],
        "output_contract": {"required": list(DEFAULT_FIELDS)},
    }


def rel_or_raw(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Prefill LaTeX writing/compile result.json")
    parser.add_argument("--case", required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    case_path = Path(args.case)
    input_root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    output_dir = output.parent if output.suffix.lower() == ".json" else output
    if output.suffix.lower() != ".json":
        output = output_dir / "result.json"
    work.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_dir = output_dir / "artifacts"
    work_project = work / "project"

    if not case_path.is_file():
        payload = empty_payload("unknown", f"case.json not found: {case_path}")
        write_json(output, payload)
        return 0

    case = load_json(case_path)
    if not isinstance(case, dict):
        raise SystemExit("case.json must be an object")

    task_path = input_root / "task.md"
    classified = classify(case, case_path, input_root, task_path if task_path.is_file() else None)
    write_json(work / "classification.json", classified)

    if work_project.exists():
        shutil.rmtree(work_project)
    if artifact_dir.exists():
        shutil.rmtree(artifact_dir)
    work_copied = copy_project(classified, work_project)
    artifact_copied = copy_project(classified, artifact_dir)

    closed = False
    main_work = None
    if classified["main_tex"]:
        main_name = Path(classified["main_tex"]).name
        main_work = work_project / main_name
        main_art = artifact_dir / main_name
        if main_work.is_file():
            closed = maybe_close_document(main_work)
            if closed and main_art.is_file():
                shutil.copy2(main_work, main_art)

    compile_record: dict[str, Any] = {
        "attempted": False,
        "engine": None,
        "engine_path": None,
        "exit_code": None,
        "rounds": 0,
        "log_path": None,
        "pdf_path": None,
        "note": "No main .tex to compile.",
        "evidence": evidence(),
    }
    if main_work and main_work.is_file():
        compile_record = compile_project(work_project, main_work)
        if compile_record.get("log_path"):
            log_src = Path(compile_record["log_path"])
            if log_src.is_file():
                shutil.copy2(log_src, artifact_dir / log_src.name)

    result = prefill(case, classified, artifact_dir, artifact_copied, closed, compile_record, output_dir)
    fields, _ = contract_fields(case)
    errors = verify(result, fields)
    if result.get("status") != "refused":
        main_rel = (result.get("target_artifact") or {}).get("main_tex")
        if main_rel and not (output_dir / main_rel).is_file():
            errors.append(f"target_artifact.main_tex not on disk: {main_rel}")
    result["change_records"].append({"step": "verify", "errors": errors, "evidence": evidence()})
    if errors:
        result["uncertainty"].append({"item": "delivery", "note": "; ".join(errors)})
        if result["status"] == "success":
            result["status"] = "partial"
        if result["status"] != "refused":
            result["status_reason"] = "Delivery checks failed: " + "; ".join(errors)

    write_json(output, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
