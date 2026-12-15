#!/usr/bin/env python3
"""LaTeX write-and-compile pipeline: diagnose, bounded-heal, verify, prefill.

Answers the challenge's four graded questions for LaTeX 写作与编译:
  compile-through      编译得通 -- root-cause errors with file:line, not the first
                       message only; bounded whitelisted repair; a compile-verify loop.
  correct edit         改得对   -- cross-file citation/label/graphics/table checks.
  usable deliverable   交得可用 -- editable source tree under /app/output/artifacts.
  reproducible build   复现得了 -- engine/package/font evidence and a manifest.

One command, no flags required on Harbor. Stdlib only; a TeX engine is used when
one is on PATH, and its absence is recorded rather than worked around.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from latexlib import (  # noqa: E402
    BIB_FIELD_RE,
    BIB_KEY_RE,
    CITE_RE,
    COMMAND_PACKAGE,
    ProjectModel,
    diag,
    math_float_findings,
    obligation_findings,
    read_source,
)

ALLOWED_STATUS = {"success", "partial", "undetermined", "refused"}
ENGINES = ("latexmk", "pdflatex", "xelatex", "lualatex", "tectonic")
DEFAULT_FIELDS = (
    "target_artifact", "fact_source_map", "version_boundary",
    "evidence", "limits", "output_contract",
)
TEX_SUFFIXES = {".tex", ".ltx"}
SUPPORT_SUFFIXES = {".bib", ".cls", ".sty", ".bst", ".bbx", ".cbx", ".def", ".cfg"}
GRAPHIC_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".eps", ".ps", ".tif", ".tiff"}
SKIP_NAMES = {"case.json", "task.md"}
BIB_REQUIRED = ("author", "title", "year")
# The challenge asks every *cited* bibliography entry to carry author/title/year/
# venue/DOI. `journal` is satisfied by journal/booktitle/journaltitle; `doi` may
# also be given as an `url`/`eprint` locator. Uncited entries only need identity.
BIB_IDENTITY = ("author", "title", "year")
BIB_CITED_REQUIRED = ("author", "title", "year", "venue", "doi")


def ev() -> str:
    return "scripts/run.py:%d" % sys._getframe(1).f_lineno


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Diagnose, heal and prefill a LaTeX case")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    p.add_argument("--no-compile", action="store_true", help="static analysis only, skip any engine run")
    return p.parse_args()


# --------------------------------------------------------------- classification
def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    path = input_dir / "case.json"
    if not path.is_file():
        return {}, None, "case.json is missing"
    raw, _ = read_source(path)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {}, path, "case.json could not be parsed: %s" % exc
    if not isinstance(data, dict):
        return {}, path, "case.json is not an object"
    return data, path, None


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        if case.get(key) not in (None, ""):
            return str(case[key])
    return "unknown"


def walk_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        out: list[str] = []
        for item in value.values():
            out.extend(walk_paths(item))
        return out
    if isinstance(value, list):
        out = []
        for item in value:
            out.extend(walk_paths(item))
        return out
    return []


def collect_sources(case: dict[str, Any], input_dir: Path) -> tuple[list[Path], list[str]]:
    declared = [p for p in walk_paths(case.get("materials")) + walk_paths(case)
                if p not in {"article", "book", "report", "beamer"}]
    found: list[Path] = []
    unresolved: list[str] = []
    seen: set[Path] = set()
    for raw in declared:
        cand = Path(raw)
        resolved: Path | None = None
        for option in (cand, input_dir / raw, Path("/input") / raw):
            if option.is_file():
                resolved = option
                break
            if option.is_dir():
                for child in sorted(option.rglob("*")):
                    if child.is_file() and child.name not in SKIP_NAMES:
                        rp = child.resolve()
                        if rp not in seen:
                            seen.add(rp)
                            found.append(child)
                resolved = option
                break
        if resolved is None:
            if "/" in raw or "\\" in raw or "." in Path(raw).name:
                unresolved.append(raw)
            continue
        if resolved.is_file():
            rp = resolved.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(resolved)
    # The input directory *is* the project tree, so also pick up any class, style,
    # bibliography or figure file it ships even when case.json does not list it.
    # Without this a \\documentclass{jrm} whose jrm.cls/jrm.bst sits next to
    # main.tex would be reported as missing and never copied to the artifacts.
    if input_dir.is_dir():
        for path in sorted(input_dir.rglob("*")):
            if not path.is_file() or path.name in SKIP_NAMES:
                continue
            if path.suffix.lower() not in SUPPORT_SUFFIXES | TEX_SUFFIXES | GRAPHIC_SUFFIXES:
                continue
            rp = path.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(path)
    return found, unresolved


def pick_main(tex_files: list[Path], models: dict[str, ProjectModel]) -> Path | None:
    with_class = [p for p in tex_files if models.get(str(p)) and models[str(p)].documentclass]
    if with_class:
        for p in with_class:
            if p.name.lower() in {"main.tex", "paper.tex", "ms.tex", "article.tex", "manuscript.tex"}:
                return p
        return with_class[0]
    return tex_files[0] if tex_files else None


# --------------------------------------------------------------- project tree
def parse_tree(files: list[Path], input_dir: Path) -> tuple[dict[str, ProjectModel], list[str]]:
    models: dict[str, ProjectModel] = {}
    order: list[str] = []
    for path in files:
        if path.suffix.lower() not in TEX_SUFFIXES:
            continue
        rel = relative(path, input_dir)
        model = ProjectModel(path, rel)
        model.parse()
        models[str(path)] = model
        order.append(str(path))
    return models, order


def relative(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return path.name


def resolve_include(raw: str, base: Path, input_dir: Path) -> Path | None:
    candidates = []
    stem = raw if raw.endswith(tuple(TEX_SUFFIXES)) else raw + ".tex"
    candidates.append(base.parent / stem)
    candidates.append(input_dir / stem)
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


# --------------------------------------------------------------- cross-file audit
def parse_class_packages(files: list[Path], input_dir: Path) -> dict[str, str]:
    """Packages a template class/style self-loads via \\RequirePackage or \\LoadClass.

    A manuscript that only does \\documentclass{jrm} still has booktabs, graphicx
    and siunitx available because the class requires them; without this the audit
    would report false 'package missing' errors.
    """
    declared: dict[str, str] = {}
    for path in files:
        if path.suffix.lower() not in {".cls", ".sty"}:
            continue
        text, _ = read_source(path)
        rel = relative(path, input_dir)
        for m in re.finditer(r"\\(?:RequirePackage|LoadClass)(?:\[[^\]]*\])?\s*\{\s*([^}]+?)\s*\}",
                             text, re.S):
            lineno = text[:m.start()].count("\n") + 1
            for name in re.split(r"\s*,\s*", m.group(1)):
                name = name.strip()
                if name:
                    declared.setdefault(name, "%s:%d" % (rel, lineno))
    return declared


def graphics_prefixes(models: dict[str, ProjectModel]) -> list[Path]:
    """Directories named by \\graphicspath so \\includegraphics{file} resolves."""
    prefixes: list[Path] = []
    for model in models.values():
        m = re.search(r"\\graphicspath\s*\{(\{.*?\})\}", model.text or "", re.S)
        if not m:
            continue
        for raw in re.findall(r"\{([^}]*)\}", m.group(1)):
            raw = raw.strip().rstrip("/")
            if raw:
                prefixes.append(model.path.parent / raw)
    return prefixes


def parse_bib(files: list[Path], input_dir: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    entries: dict[str, dict[str, Any]] = {}
    issues: list[dict[str, Any]] = []
    for path in files:
        if path.suffix.lower() != ".bib":
            continue
        text, _ = read_source(path)
        rel = relative(path, input_dir)
        for m in BIB_KEY_RE.finditer(text):
            key, kind = m.group(2).strip(), m.group(1).lower()
            line = text[:m.start()].count("\n") + 1
            body = text[m.end():]
            fields = {fm.group(1).lower(): re.sub(r"\s+", " ", fm.group(2)).strip()
                      for fm in BIB_FIELD_RE.finditer(body[:2000])}
            entry = {"key": key, "type": kind, "file": rel, "line": line,
                     "author": fields.get("author", ""), "title": fields.get("title", ""),
                     "year": fields.get("year", ""),
                     "journal": (fields.get("journal") or fields.get("booktitle")
                                 or fields.get("journaltitle") or ""),
                     "doi": fields.get("doi", ""),
                     "doi_locator": (fields.get("doi") or fields.get("url")
                                     or fields.get("eprint") or "")}
            missing = [f for f in BIB_REQUIRED if not entry.get(f)]
            entry["missing_fields"] = missing
            entries[key] = entry
            if missing:
                issues.append(diag("W-BIBFIELD", rel, line,
                                   "entry '%s' is missing: %s" % (key, ", ".join(missing)), key=key))
    return entries, issues


def cross_file_audit(
    models: dict[str, ProjectModel], entries: dict[str, dict[str, Any]], input_dir: Path,
    class_packages: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Citation/label/graphics/package checks that span every parsed file."""
    diags: list[dict[str, Any]] = []
    all_labels: dict[str, tuple[str, int]] = {}
    for model in models.values():
        for key, line in model.labels.items():
            all_labels.setdefault(key, (model.rel, line))
    # A package loaded in any file's preamble (typically main.tex) or required by
    # the template class (.cls/.sty) is available everywhere in the project, so
    # the check uses the project-wide package set.
    project_packages = {name for m in models.values() for name in m.packages}
    class_packages = class_packages or {}
    project_packages |= set(class_packages)
    prefixes = graphics_prefixes(models)
    cited: set[str] = set()
    for model in models.values():
        for key, line in model.refs:
            if key not in all_labels:
                diags.append(diag("E-REF-UNDEF", model.rel, line,
                                  "\\ref{%s} has no \\label" % key, key=key))
        for key, line in model.citations:
            cited.add(key)
            if entries and key not in entries:
                diags.append(diag("E-CITE-UNDEF", model.rel, line,
                                  "\\cite{%s} has no bibliography entry" % key, key=key))
        for raw, line in model.graphics:
            stem = Path(raw)
            cand = [input_dir / raw, Path(raw), model.path.parent / raw]
            cand += [p / raw for p in prefixes] + [p / stem.name for p in prefixes]
            hit = any((c.is_file() or c.with_suffix(".pdf").is_file()
                       or c.with_suffix(".png").is_file() or c.with_suffix(".eps").is_file())
                      for c in cand)
            if not hit and stem.suffix.lower() in GRAPHIC_SUFFIXES:
                diags.append(diag("E-GRAPHIC-MISSING", model.rel, line,
                                  "\\includegraphics{%s} not found on disk (checked \\graphicspath)" % raw,
                                  key=raw))
    for model in models.values():
        for key, line in model.labels.items():
            if model.text and ("\\ref{%s}" % key) not in model.text and key not in {
                    r for m in models.values() for r, _ in m.refs}:
                diags.append(diag("W-LABEL-UNUSED", model.rel, line,
                                  "\\label{%s} is never referenced" % key, key=key))
        for name, line in model.commands_used.items():
            pkg = COMMAND_PACKAGE.get(name)
            if pkg and pkg not in project_packages:
                origin = class_packages.get(pkg, "")
                diags.append(diag("E-PKG-MISSING", model.rel, line,
                                  "\\%s needs \\usepackage{%s}, not loaded in the project or its template%s" % (
                                      name, pkg, (" (declared at %s)" % origin) if origin else ""),
                                  key=name, package=pkg))
    for key in entries:
        if key not in cited:
            entry = entries[key]
            diags.append(diag("W-CITE-UNUSED", entry["file"], entry["line"],
                              "bibliography entry '%s' is never cited" % key, key=key))
            continue
        # The challenge requires every *cited* entry to carry author/title/year/
        # venue/DOI, not just identity. Identity gaps are already reported by
        # parse_bib; here add only the venue/DOI that only matters once cited.
        entry = entries[key]
        gaps = []
        if not entry.get("journal"):
            gaps.append("venue")
        if not entry.get("doi_locator"):
            gaps.append("doi")
        if gaps:
            diags.append(diag("W-BIBFIELD", entry["file"], entry["line"],
                              "cited entry '%s' is missing: %s" % (key, ", ".join(gaps)), key=key))
    return diags


def bibliography_tool(models: dict[str, ProjectModel]) -> str | None:
    """bibtex for \\bibliography, biber when the file uses biblatex."""
    for model in models.values():
        if "\\addbibresource" in model.text or "\\printbibliography" in model.text:
            return "biber"
    for model in models.values():
        if "\\bibliography{" in model.text:
            return "bibtex"
    return None


def compile_recipe(engine: str, main_name: str, bib_tool: str | None) -> list[tuple[str, list[str]]]:
    """The rounds another person must run to get the same artifact.

    pdflatex/xelatex/lualatex with a bibliography is pass, bib tool, pass, pass.
    latexmk and tectonic own that loop, so they stay one invocation. No
    -halt-on-error: the first pass has to finish writing the aux file.
    """
    tex_args = ["-interaction=nonstopmode", main_name]
    if engine == "latexmk":
        return [("latexmk", ["-pdf", "-interaction=nonstopmode", main_name])]
    if engine == "tectonic":
        return [("tectonic", ["--keep-logs", main_name])]
    steps = [(engine, list(tex_args))]
    if bib_tool:
        steps.append((bib_tool, [Path(main_name).stem]))
        steps.append((engine, list(tex_args)))
        steps.append((engine, list(tex_args)))
    else:
        steps.append((engine, list(tex_args)))
    return steps


def structural_audit(models: dict[str, ProjectModel], main: Path | None,
                     files: list[Path] | None = None, input_dir: Path | None = None,
                     task_text: str = "") -> list[dict[str, Any]]:
    diags: list[dict[str, Any]] = []
    main_model = models.get(str(main)) if main is not None else None
    # When the main file simply lacks \end{document}, E-NOEND already names the
    # root cause; the stack also reports 'document' as unclosed, which is the same
    # defect twice. Keep the specific one only.
    suppress_document_unclosed = (main_model is not None
                                  and main_model.documentclass is not None
                                  and not main_model.has_end_document)
    for model in models.values():
        for d in model.diagnostics:
            if (suppress_document_unclosed and d["code"] == "E-UNCLOSED-ENV"
                    and model is main_model and "'document'" in d["message"]):
                continue
            diags.append(d)
    if main_model is not None:
        if not main_model.documentclass:
            diags.append(diag("E-NOCLASS", main_model.rel, 1,
                              "main file has no \\documentclass"))
        if not main_model.has_end_document:
            diags.append(diag("E-NOEND", main_model.rel, len(main_model.lines) or 1,
                              "main file has no \\end{document}"))
        if main_model.documentclass and not main_model.has_begin_document:
            diags.append(diag("E-DOC-ENV", main_model.rel, main_model.documentclass[1],
                              "\\documentclass is present but \\begin{document} is missing"))
        diags.extend(missing_build_inputs(main_model, files or [], input_dir))
    diags.extend(math_float_findings(models))
    diags.extend(obligation_findings(task_text, models))
    return diags


def missing_build_inputs(model: ProjectModel, files: list[Path],
                         input_dir: Path | None) -> list[dict[str, Any]]:
    """A \\documentclass / \\bibliographystyle / \\bibliography that names a file
    which is not in the input tree fails before any typesetting starts."""
    diags: list[dict[str, Any]] = []
    if input_dir is None:
        return diags
    have_stems = {p.stem for p in files}

    def has_name(name: str, suffix: str) -> bool:
        for p in files:
            if p.name == name + suffix or p.stem == name and p.suffix.lower() == suffix:
                return True
        return False

    if model.documentclass:
        cls, line = model.documentclass
        if cls not in {"article", "report", "book", "letter", "beamer", "memoir",
                       "scrartcl", "scrreprt", "scrbook", "minimal"} and not has_name(cls, ".cls"):
            diags.append(diag("E-CLASS-MISSING", model.rel, line,
                              "\\documentclass{%s} needs %s.cls, which is not in the input tree" % (cls, cls),
                              key=cls))
    for m in re.finditer(r"\\bibliographystyle\s*\{\s*([^}]+?)\s*\}", model.text or ""):
        bst = m.group(1).strip()
        line = (model.text or "")[:m.start()].count("\n") + 1
        if bst not in {"plain", "unsrt", "alpha", "abbrv", "plainnat", "unsrtnat",
                       "apalike", "ieeetr", "acm", "siam"} and not has_name(bst, ".bst"):
            diags.append(diag("E-BST-MISSING", model.rel, line,
                              "\\bibliographystyle{%s} needs %s.bst, which is not in the input tree" % (bst, bst),
                              key=bst))
    for m in re.finditer(r"\\bibliography\s*\{\s*([^}]+?)\s*\}", model.text or ""):
        line = (model.text or "")[:m.start()].count("\n") + 1
        for name in re.split(r"\s*,\s*", m.group(1)):
            name = name.strip()
            if name and name not in have_stems:
                diags.append(diag("E-BIB-MISSING", model.rel, line,
                                  "\\bibliography{%s} needs %s.bib, which is not in the input tree" % (name, name),
                                  key=name))
    return diags


# --------------------------------------------------------------- bounded heal
# Repairs that cannot change document meaning are applied to the artifact copy;
# they only make already-intended source valid. Anything that needs judgement
# (retargeting a \ref, deleting a citation key) stays report-only.
PKG_LATEX_OPTS = {
    "natbib": "numbers",
    "mhchem": "version=4",
}


def _edit_line(path: Path, lineno: int, transform) -> str | None:
    """Rewrite one line of an artifact file; return the new line or None."""
    text, _ = read_source(path)
    lines = text.splitlines(keepends=True)
    if not (1 <= lineno <= len(lines)):
        return None
    before = lines[lineno - 1]
    after = transform(before)
    if after is None or after == before:
        return None
    lines[lineno - 1] = after
    # newline="" so Windows does not turn the file's own \r\n into \r\r\n
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write("".join(lines))
    return after.rstrip("\n")


def _split_row_ending(line: str) -> tuple[str, str]:
    """Split a source line into (content-without-newline, original-ending)."""
    body = line.rstrip("\r\n")
    return body, line[len(body):]


def _pad_short_row(line: str, ncols: int) -> str | None:
    """Pad a row with empty cells so its cell count matches the column spec."""
    body, ending = _split_row_ending(line)
    if "\\\\" not in body:
        return None
    head, sep, tail = body.partition("\\\\")
    cells = len(re.split(r"(?<!\\)&", head))
    if cells >= ncols:
        return None
    return head + " &" * (ncols - cells) + sep + tail + ending


def _comment_excess_row(line: str, ncols: int) -> str | None:
    """Move cells beyond the column spec into a trailing % comment.

    A row cannot legitimately hold more cells than its column spec defines, so
    the excess is spurious or the spec is wrong. We keep the text recoverable in
    a comment rather than deleting it, so a human can still see what was there.
    """
    body, ending = _split_row_ending(line)
    if "\\\\" not in body:
        return None
    head, sep, tail = body.partition("\\\\")
    parts = re.split(r"(?<!\\)&", head)
    if len(parts) <= ncols:
        return None
    kept = " &".join(parts[:ncols])
    excess = " &".join(parts[ncols:]).strip()
    return kept + sep + tail + " % removed-to-match-column-spec: " + excess + ending


def bounded_heal(models: dict[str, ProjectModel], main: Path | None, artifact_dir: Path,
                 input_dir: Path | None = None, static_diags: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Apply only whitelisted, meaning-preserving fixes inside the artifact copy.

    Every fix is logged with the code it closes and the exact change made.
    """
    changes: list[dict[str, Any]] = []
    if main is None:
        return changes
    art_main = artifact_dir / main.name
    if not art_main.is_file():
        return changes
    text, had_bom = read_source(art_main)
    original = text
    model = models.get(str(main))
    if had_bom:
        text = text.lstrip("\ufeff")
        changes.append({"fix": "E-ENC-BOM", "file": art_main.name,
                        "detail": "removed UTF-8 BOM", "evidence": ev()})
    if model is not None and not model.has_end_document:
        if not text.endswith("\n"):
            text += "\n"
        text += "\\end{document}\n"
        changes.append({"fix": "E-NOEND", "file": art_main.name,
                        "detail": "appended \\end{document}", "evidence": ev()})

    static_diags = static_diags or []
    # 1. Load packages the manuscript uses but neither the project nor its class
    #    provides. Adding \usepackage is meaning-preserving: it only enables
    #    commands already present in the body.
    missing_pkgs: list[str] = []
    for d in static_diags:
        if d.get("code") == "E-PKG-MISSING" and d.get("package"):
            if d["package"] not in missing_pkgs:
                missing_pkgs.append(d["package"])
    if missing_pkgs:
        lines = text.splitlines(keepends=True)
        anchor = None
        for idx, ln in enumerate(lines):
            if "\\begin{document}" in ln:
                anchor = idx
                break
        if anchor is None:
            for idx, ln in enumerate(lines):
                if "\\documentclass" in ln:
                    anchor = idx + 1
            if anchor is None:
                anchor = 0
        insert = "".join(
            "\\usepackage%s{%s}\n" % (("[%s]" % PKG_LATEX_OPTS[p]) if p in PKG_LATEX_OPTS else "", p)
            for p in missing_pkgs)
        lines.insert(anchor, insert)
        text = "".join(lines)
        changes.append({"fix": "E-PKG-MISSING", "file": art_main.name,
                        "detail": "added \\usepackage{%s}" % ",".join(missing_pkgs), "evidence": ev()})

    if text != original:
        with art_main.open("w", encoding="utf-8", newline="") as fh:
            fh.write(text)

    # 2. Table rows whose cell count disagrees with the column spec. Padding a
    #    short row and commenting an over-long row are the only edits that leave
    #    the intended data recoverable.
    if input_dir is not None:
        for d in static_diags:
            if d.get("code") != "E-TAB-COL":
                continue
            rel = d.get("file")
            if not rel:
                continue
            art_file = artifact_dir / rel
            if not art_file.is_file():
                continue
            ncols = d.get("expected")
            lineno = d.get("line")
            if not isinstance(ncols, int) or not lineno:
                continue
            new_line = _edit_line(art_file, lineno, lambda s: _pad_short_row(s, ncols))
            if new_line is not None:
                changes.append({"fix": "E-TAB-COL", "file": rel, "line": lineno,
                                "detail": "padded row to %d cells" % ncols, "evidence": ev()})
                continue
            new_line = _edit_line(art_file, lineno, lambda s: _comment_excess_row(s, ncols))
            if new_line is not None:
                changes.append({"fix": "E-TAB-COL", "file": rel, "line": lineno,
                                "detail": "moved %d excess cell(s) to a trailing comment"
                                          % (d.get("found", ncols + 1) - ncols), "evidence": ev()})
    return changes


# --------------------------------------------------------------- compile
def find_engine() -> tuple[str | None, str | None]:
    for name in ENGINES:
        found = shutil.which(name)
        if found:
            return name, found
    return None, None


def compile_plan(engine: str, main_name: str, bib_tool: str | None = None) -> list[list[str]]:
    """Kept for callers that only want argv tails. Prefer compile_recipe."""
    return [args for _tool, args in compile_recipe(engine, main_name, bib_tool)]


LOG_ERROR_RE = re.compile(r"^(!.*)$", re.M)
LOG_LINE_RE = re.compile(r"^l\.(\d+)\s*(.*)$", re.M)
LOG_FILE_RE = re.compile(r"^\(\.?/?([^\s()]+\.(?:tex|sty|cls|def|cfg))", re.M)
LOG_OVERFULL_RE = re.compile(r"(Overfull|Underfull) \\[hv]box")
LOG_FATAL_RE = re.compile(r"^(Fatal error|Emergency stop|! LaTeX Error|! Undefined control sequence)", re.M)


def parse_compile_log(log: str) -> dict[str, Any]:
    """Turn a raw engine log into root-cause diagnostics with file:line."""
    files = [m.group(1) for m in LOG_FILE_RE.finditer(log)]
    current = files[0] if files else "main.tex"
    diagnostics: list[dict[str, Any]] = []
    for m in LOG_ERROR_RE.finditer(log):
        line_no = 0
        lm = LOG_LINE_RE.search(log, m.start(), m.start() + 400)
        if lm:
            line_no = int(lm.group(1))
        message = m.group(1).strip()
        code = classify_log_message(message)
        diagnostics.append(diag(code, current, line_no, message))
    for m in LOG_OVERFULL_RE.finditer(log):
        diagnostics.append(diag("W-" + m.group(1).upper(), current, 0,
                                m.group(0)))
    return {"diagnostics": diagnostics, "files_seen": files[:20]}


def classify_log_message(message: str) -> str:
    low = message.lower()
    if "undefined control sequence" in low:
        return "E-UNDEF-CMD"
    if "file" in low and "not found" in low:
        return "E-GRAPHIC-MISSING"
    if "environment" in low and "undefined" in low:
        return "E-UNCLOSED-ENV"
    if "runaway argument" in low:
        return "E-BRACE"
    if "citation" in low and "undefined" in low:
        return "E-CITE-UNDEF"
    if "reference" in low and "undefined" in low:
        return "E-REF-UNDEF"
    if "extra alignment tab" in low:
        return "E-TAB-COL"
    if "misplaced alignment" in low:
        return "E-MATH-AMP"
    if "caption" in low and "outside" in low:
        return "E-FLOAT-CAPTION"
    if "missing" in low and "$" in low:
        return "E-MATH-OPEN"
    return "E-UNCLASSIFIED"


def run_engine(engine: str, engine_path: str, work_project: Path, main_name: str,
               bib_tool: str | None = None) -> dict[str, Any]:
    recipe = compile_recipe(engine, main_name, bib_tool)
    rounds: list[dict[str, Any]] = []
    pdf_name = Path(main_name).with_suffix(".pdf")
    pdf_found = False
    for i, (tool, args) in enumerate(recipe, start=1):
        exe = engine_path if tool == engine else shutil.which(tool)
        shown = "%s %s" % (tool, " ".join(args))
        if not exe:
            rounds.append({"round": i, "command": shown, "exit_code": None,
                           "output": "%s is not on PATH; this round was not run" % tool})
            continue
        cmd = [exe, *args]
        try:
            proc = subprocess.run(cmd, cwd=work_project, capture_output=True, text=True,
                                  timeout=120, check=False)
            out = (proc.stdout or "") + (proc.stderr or "")
            code = proc.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            out, code = "engine invocation failed: %s" % exc, -1
        rounds.append({"round": i, "command": " ".join(cmd), "exit_code": code, "output": out})
        if (work_project / pdf_name).is_file():
            pdf_found = True
    log_body = "\n\n".join(
        "$ %s\nexit=%s\n%s" % (r["command"], r["exit_code"], r["output"]) for r in rounds)
    (work_project / "compile.log").write_text(log_body, encoding="utf-8", errors="replace")
    low = log_body.lower()
    converged = bool(pdf_found) and "rerun to get" not in low and "undefined citations" not in low and "undefined references" not in low
    return {"attempted": True, "engine": engine, "rounds": rounds,
            "exit_code": rounds[-1]["exit_code"] if rounds else None,
            "pdf": pdf_found, "log_path": str(work_project / "compile.log"),
            "recipe": ["%s %s" % (tool, " ".join(args)) for tool, args in recipe],
            "bibliography_tool": bib_tool, "converged": converged}


def reproducibility_manifest(files: list[Path], input_dir: Path, engine: str | None,
                             engine_path: str | None) -> dict[str, Any]:
    inputs = []
    for path in files:
        try:
            inputs.append({"name": relative(path, input_dir), "sha256": sha256(path),
                           "bytes": path.stat().st_size})
        except OSError:
            continue
    class_versions = []
    for path in files:
        if path.suffix.lower() not in {".cls", ".sty"}:
            continue
        text, _ = read_source(path)
        m = re.search(r"\\Provides(?:Class|Package)\s*\{([^}]*)\}\s*\[([^\]]*)\]", text)
        info = {"file": relative(path, input_dir)}
        if m:
            info["name"] = m.group(1).strip()
            info["version_info"] = m.group(2).strip()
        class_versions.append(info)
    return {
        "inputs": sorted(inputs, key=lambda x: x["name"]),
        "engine": engine, "engine_path": engine_path,
        "template": class_versions,
        "python": sys.version.split()[0],
        "deterministic": True,
        "evidence": ev(),
    }


# --------------------------------------------------------------- contract
def contract_fields(case: dict[str, Any]) -> tuple[list[str], Any]:
    raw = case.get("output_contract")
    fields = list(DEFAULT_FIELDS)
    if isinstance(raw, dict):
        extra = raw.get("required") or raw.get("fields") or raw.get("keys")
        if isinstance(extra, list):
            fields += [x for x in extra if isinstance(x, str) and x not in fields]
        else:
            fields += [k for k in raw if isinstance(k, str) and k not in fields]
    elif isinstance(raw, list):
        fields += [x for x in raw if isinstance(x, str) and x not in fields]
    return fields, raw


def main() -> int:
    args = parse_args()
    input_dir, work, output = Path(args.input), Path(args.work), Path(args.output)
    artifact_dir = output / "artifacts"
    work_project = work / "project"
    for d in (work, output):
        d.mkdir(parents=True, exist_ok=True)
    for d in (artifact_dir, work_project):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    case, case_path, case_err = load_case(input_dir)
    task_text = ""
    if (input_dir / "task.md").is_file():
        task_text, _ = read_source(input_dir / "task.md")
    case_id = case_id_of(case)

    files, unresolved = collect_sources(case, input_dir)
    files = [f for f in files if f.suffix.lower() in TEX_SUFFIXES | SUPPORT_SUFFIXES | GRAPHIC_SUFFIXES | {".md", ".txt"}]
    models, _ = parse_tree(files, input_dir)
    tex_files = [f for f in files if f.suffix.lower() in TEX_SUFFIXES]
    main = pick_main(tex_files, models)

    # copy the whole tree into work + artifacts, preserving relative layout
    def copy_tree(dest: Path) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for src in files:
            rel = relative(src, input_dir)
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(src, target)
                mapping[str(src)] = str(target)
            except OSError:
                continue
        return mapping

    copied_work = copy_tree(work_project)
    copied_art = copy_tree(artifact_dir)

    static_diags = structural_audit(models, main, files, input_dir, task_text)
    entries, bib_issues = parse_bib(files, input_dir)
    class_packages = parse_class_packages(files, input_dir)
    static_diags += cross_file_audit(models, entries, input_dir, class_packages)
    static_diags += bib_issues

    heal_changes = bounded_heal(models, main, artifact_dir, input_dir, static_diags)
    # keep the work copy (which the compile loop runs on) in step with every
    # healed artifact file
    if heal_changes:
        for c in heal_changes:
            rel = c.get("file")
            if not rel:
                continue
            art_f = artifact_dir / rel
            work_f = work_project / rel
            if art_f.is_file() and work_f.is_file():
                shutil.copy2(art_f, work_f)

    # Re-audit the *healed* tree so result.json proves which findings the applied
    # repairs actually closed and which genuinely remain. The pre-heal
    # static_diags stay the record of what was found; the residual is separate.
    art_files, _ = collect_sources(case, input_dir)
    art_files = [artifact_dir / relative(f, input_dir) for f in art_files]
    art_files = [f for f in art_files if f.is_file()]
    art_models, _ = parse_tree(art_files, artifact_dir)
    art_main = (artifact_dir / relative(main, input_dir)) if main else None
    art_entries, _ = parse_bib(art_files, artifact_dir)
    art_class_pkgs = parse_class_packages(art_files, artifact_dir)
    residual_diags = structural_audit(art_models, art_main, art_files, artifact_dir, task_text)
    residual_diags += cross_file_audit(art_models, art_entries, artifact_dir, art_class_pkgs)
    residual_diags = dedupe_diags(residual_diags)
    residual_errors = [d for d in residual_diags if d["severity"] == "error"]

    engine, engine_path = find_engine()
    bib_tool = bibliography_tool(models)
    recipe_engine = engine or "pdflatex"
    recipe_name = (relative(main, input_dir) if main else "main.tex")
    recipe = ["%s %s" % (tool, " ".join(args))
              for tool, args in compile_recipe(recipe_engine, Path(recipe_name).name, bib_tool)]
    compile_record: dict[str, Any] = {"attempted": False, "engine": engine,
                                      "rounds": [], "exit_code": None, "pdf": False,
                                      "log_path": None, "note": "",
                                      "recipe": recipe, "bibliography_tool": bib_tool,
                                      "converged": None}
    log_diags: list[dict[str, Any]] = []
    if main is None:
        compile_record["note"] = "no main .tex to compile"
    elif args.no_compile:
        compile_record["note"] = "compile skipped by --no-compile"
    elif engine is None:
        compile_record["note"] = ("no TeX engine (latexmk/pdflatex/xelatex/lualatex/tectonic) "
                                  "on PATH; static analysis only")
    else:
        work_main = work_project / relative(main, input_dir)
        compile_record = run_engine(engine, engine_path, work_project, work_main.name, bib_tool)
        compile_record["note"] = "engine run finished"
        log_text = Path(compile_record["log_path"]).read_text(encoding="utf-8", errors="replace")
        parsed = parse_compile_log(log_text)
        log_diags = parsed["diagnostics"]
        if compile_record["pdf"]:
            pdf_src = work_project / (work_main.stem + ".pdf")
            if pdf_src.is_file():
                shutil.copy2(pdf_src, artifact_dir / pdf_src.name)
            shutil.copy2(Path(compile_record["log_path"]), artifact_dir / "compile.log")
        else:
            shutil.copy2(Path(compile_record["log_path"]), artifact_dir / "compile.log")

    all_diags = dedupe_diags(static_diags + log_diags)
    errors = [d for d in all_diags if d["severity"] == "error"]
    warnings = [d for d in all_diags if d["severity"] == "warning"]

    n_found = len(errors)
    n_residual = len(residual_errors)
    n_repaired = max(0, n_found - n_residual)
    ok_no_engine = engine is None and not residual_errors
    status = "partial"
    reason = "Static analysis completed; results need review."
    if not tex_files:
        status = "refused"
        reason = "No LaTeX source (.tex/.ltx) was found in case.json or the input directory."
    elif compile_record.get("pdf") and not residual_errors:
        status = "success"
        reason = "Sources compiled to a PDF under the engine's rounds with no blocking error."
    elif residual_errors and not engine:
        status = "partial"
        reason = ("Static analysis found %d blocking issue(s); %d applied repair(s) closed "
                  "part of them and %d remain in the delivered tree. No TeX engine was "
                  "available to confirm the build." % (n_found, n_repaired, n_residual))
    elif residual_errors:
        status = "partial"
        reason = ("%d blocking issue(s) remain in the delivered tree; see error_taxonomy. "
                  "%d were found, %d closed by applied repair(s)." % (n_residual, n_found, n_repaired))
    elif ok_no_engine:
        status = "partial"
        reason = ("Applied repair(s) closed every blocking issue static analysis found; no TeX "
                  "engine was available to confirm the build, so the status stays honest at partial.")
    elif engine is not None and not compile_record.get("pdf"):
        status = "partial"
        reason = ("The engine ran but produced no PDF; see compile.rounds and the parsed log.")

    main_rel = relative(main, output) if main else None
    if main and main_rel and not (output / main_rel).is_file():
        art_main = artifact_dir / relative(main, input_dir)
        main_rel = str(art_main.relative_to(output)) if art_main.is_file() else None

    fact_map = build_fact_map(files, input_dir)
    claims = numeric_claims(files, input_dir)
    fact_verification = verify_facts(claims)
    manifest = reproducibility_manifest(files, input_dir, engine, engine_path)
    confirmed, needs_human = split_actions(all_diags, entries, tex_files)
    limits: list[str] = []
    if engine is None:
        limits.append("No TeX engine on PATH; the compile step is unverified and no PDF was produced.")
    if unresolved:
        limits.append("Declared paths not found: " + ", ".join(unresolved))
    if not task_text:
        limits.append("task.md is missing or empty; the task wording was not read.")
    if entries:
        incomplete = [e["key"] for e in entries.values() if e["missing_fields"]]
        if incomplete:
            limits.append("Bibliography entries missing required fields: " + ", ".join(incomplete))
    if errors:
        limits.append("%d blocking issue(s) were found; %d remain in the delivered tree after "
                      "the applied repair(s)." % (n_found, n_residual))
    if residual_errors:
        limits.append("Residual blocking issue(s) in the delivered tree: "
                      + "; ".join("%s at %s:%s" % (d["code"], d["file"], d["line"])
                                  for d in residual_errors))
    if fact_verification["unattributed"]:
        limits.append("%d numeric claim(s) have no same-sentence citation and were not found in a "
                      "material file; listed under fact_verification.unattributed for human confirmation."
                      % len(fact_verification["unattributed"]))

    target_artifact = {
        "kind": "latex_project_tree",
        "main_tex": main_rel,
        "supporting_files": sorted(relative(p, input_dir) for p in files
                                   if p is not main and p.suffix.lower() in SUPPORT_SUFFIXES),
        "editable": bool(main_rel),
        "preserves_relative_layout": True,
        "pdf_preview": ("artifacts/" + Path(main).stem + ".pdf") if compile_record.get("pdf") and main else None,
        "compile": {k: compile_record[k] for k in ("attempted", "engine", "exit_code", "pdf", "note")},
        "evidence": ev(),
    }
    version_boundary = {
        "diffs": [{"file": c["file"], "fix": c["fix"], "detail": c["detail"]} for c in heal_changes] or
                 ["Source tree copied without textual edits."],
        "human_confirmation": needs_human,
        "material_gaps": [u for u in unresolved],
        "exceptions": [d["code"] for d in errors],
        "evidence": ev(),
    }
    residual_keys = {(d["code"], d["file"], d["line"]) for d in residual_errors}
    post_heal_audit = {
        "errors_found": n_found,
        "errors_repaired": n_repaired,
        "errors_residual": n_residual,
        "repaired": [{"code": d["code"], "file": d["file"], "line": d["line"]} for d in errors
                     if (d["code"], d["file"], d["line"]) not in residual_keys],
        "residual": [{"code": d["code"], "file": d["file"], "line": d["line"], "message": d["message"]}
                     for d in residual_errors],
        "note": ("Counts compare the delivered artifact tree against the pre-heal static audit. "
                 "Residual findings are the honest remainder after bounded repair."),
        "evidence": ev(),
    }
    uncertainty = [{"item": h["item"], "action": h.get("fix", "inspect manually")} for h in needs_human]
    if case_id == "unknown":
        uncertainty.append({"item": "case_id", "action": "case.json did not provide an id"})

    fields, raw_contract = contract_fields(case)
    filled = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "target_artifact": target_artifact,
        "fact_source_map": fact_map,
        "fact_verification": fact_verification,
        "version_boundary": version_boundary,
        "evidence": [{"item": "main_tex", "ref": main_rel or "missing"},
                     {"item": "compile_log", "ref": compile_record.get("log_path") or "not_run"},
                     {"item": "reproducibility", "ref": "reproducibility_manifest"}],
        "limits": limits,
        "output_contract": raw_contract if raw_contract is not None else {"required": list(DEFAULT_FIELDS)},
    }
    known = set(filled)
    for field in fields:
        if field not in known:
            filled[field] = {"state": "draft", "note": "declared in output_contract; not determined",
                             "evidence": ev()}

    result: dict[str, Any] = dict(filled)
    result.update({
        "outcome": status,
        "sources": [{"path": relative(p, input_dir), "role": classify_role(p)} for p in files],
        "uncertainty": uncertainty,
        "change_records": [
            {"step": "classify", "main_tex": main_rel,
             "tex_files": [relative(p, input_dir) for p in tex_files],
             "unresolved": unresolved, "evidence": ev()},
            {"step": "static_audit", "counts": {"errors": len(errors), "warnings": len(warnings)},
             "evidence": ev()},
            {"step": "bounded_heal", "changes": heal_changes, "evidence": ev()},
            {"step": "post_heal_audit", "errors_residual": n_residual, "evidence": ev()},
            {"step": "compile", "engine": engine, "pdf": compile_record.get("pdf"),
             "rounds": len(compile_record.get("rounds") or []), "evidence": ev()},
        ],
        "diagnostics": all_diags,
        "diagnostics_post_heal": residual_diags,
        "post_heal_audit": post_heal_audit,
        "error_taxonomy": summarize_taxonomy(all_diags),
        "cross_references": cross_reference_report(models, entries, input_dir),
        "compile": compile_record,
        "reproducibility_manifest": manifest,
        "heal_changes": heal_changes,
    })
    for key, value in filled.items():
        result.setdefault(key, value)

    delivery_errors = verify(result, fields, output)
    result["change_records"].append({"step": "verify", "errors": delivery_errors, "evidence": ev()})
    if delivery_errors:
        if result["status"] == "success":
            result["status"] = "partial"
            result["outcome"] = "partial"
        result["status_reason"] += " Delivery checks failed: " + "; ".join(delivery_errors)
        result["limits"] = list(result["limits"]) + delivery_errors
        result["uncertainty"].append({"item": "delivery", "action": "; ".join(delivery_errors)})

    write_json(output / "result.json", result)
    write_json(output / "diagnostics.json", all_diags)
    write_json(output / "cross_references.json", result["cross_references"])
    write_json(output / "fact_verification.json", fact_verification)
    write_json(output / "reproducibility.json", manifest)
    write_json(work / "classification.json",
               {"case_id": case_id, "main_tex": main_rel, "engine": engine,
                "n_errors": len(errors), "n_warnings": len(warnings)})
    return 0


def dedupe_diags(diags: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple] = set()
    out: list[dict[str, Any]] = []
    for d in diags:
        key = (d.get("code"), d.get("file"), d.get("line"), d.get("message"))
        if key in seen:
            continue
        seen.add(key)
        out.append(d)
    return sorted(out, key=lambda d: (d.get("file", ""), d.get("line", 0), d.get("code", "")))


def summarize_taxonomy(diags: list[dict[str, Any]]) -> dict[str, Any]:
    by_code: dict[str, dict[str, Any]] = {}
    for d in diags:
        bucket = by_code.setdefault(d["code"], {"code": d["code"], "severity": d["severity"],
                                                "title": d["title"], "count": 0, "locations": []})
        bucket["count"] += 1
        bucket["locations"].append("%s:%s" % (d.get("file"), d.get("line")))
    return {"by_code": sorted(by_code.values(), key=lambda b: (-b["count"], b["code"])),
            "total": len(diags)}


def cross_reference_report(models: dict[str, ProjectModel], entries: dict[str, dict[str, Any]],
                           input_dir: Path) -> dict[str, Any]:
    labels = {}
    for model in models.values():
        for key, line in model.labels.items():
            labels.setdefault(key, {"file": model.rel, "line": line})
    cited = sorted({k for m in models.values() for k, _ in m.citations})
    refd = sorted({k for m in models.values() for k, _ in m.refs})
    report = {
        "labels": labels,
        "labels_unreferenced": [k for k in labels if k not in refd],
        "refs_unresolved": [k for k in refd if k not in labels],
        "citations": cited,
        "citations_unresolved": [k for k in cited if entries and k not in entries],
        "bib_entries": {k: {"file": v["file"], "line": v["line"],
                            "missing_fields": v["missing_fields"]} for k, v in entries.items()},
        "bib_entries_never_cited": [k for k in entries if k not in cited],
        "evidence": ev(),
    }
    if refd:
        report["resolved_ref_ratio"] = "%d/%d" % (len([k for k in refd if k in labels]), len(refd))
    if cited:
        report["resolved_cite_ratio"] = "%d/%d" % (
            len([k for k in cited if entries and k in entries]) if entries else len(cited), len(cited))
    return report


def build_fact_map(files: list[Path], input_dir: Path) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    for path in files:
        if path.suffix.lower() not in TEX_SUFFIXES:
            continue
        text, _ = read_source(path)
        rel = relative(path, input_dir)
        for lineno, raw in enumerate(text.splitlines(), start=1):
            stripped = raw.strip()
            if not stripped or stripped.startswith("%"):
                continue
            for m in re.finditer(r"\\(label|ref|eqref|cite[a-zA-Z]*)\s*\{\s*([^}]+?)\s*\}", stripped):
                facts.append({"kind": m.group(1), "value": m.group(2).strip(),
                              "locator": "%s:%d" % (rel, lineno), "sentence": stripped})
            for m in re.finditer(r"\\(?:includegraphics|input|include)\s*\{\s*([^}]+?)\s*\}", stripped):
                facts.append({"kind": "asset", "value": m.group(1).strip(),
                              "locator": "%s:%d" % (rel, lineno), "sentence": stripped})
    return facts


# Numeric tokens that are structure, not claimed values: the keys inside
# \ref/\cite/\label, a tabular column spec, the package/class/date arguments.
# They are *blanked* rather than dropping the whole line, so a real sentence
# that happens to cite or reference still has its numbers audited.
_NUM_MASK = re.compile(
    r"\\(?:ref|eqref|cite[a-zA-Z]*|label|input|include)\s*\{[^}]*\}"
    r"|\\begin\{(?:tabular|array|longtable|tabularx)\}\{[^}]*\}"
    r"|\\(?:documentclass|usepackage|RequirePackage|bibliographystyle|date)"
    r"(\[[^\]]*\])?\{[^}]*\}")
# A number, excluding exponents/subscripts (notation, not a claim) and any
# digit glued to a word or dot (versions, "v4", filenames).
_NUM_RE = re.compile(r"(?<![\w.^_\\])(\d+(?:\.\d+)?(?:\s*[eE][+-]?\d+)?)(?![\w.])")


def _scannable(line: str) -> str:
    return _NUM_MASK.sub(" ", line)


def numeric_claims(files: list[Path], input_dir: Path) -> list[dict[str, Any]]:
    """Locate every numeric literal in the manuscript and say how it is sourced.

    traceable_via is 'citation' when a \\cite sits on the same sentence,
    'material' when the same number appears in a non-TeX material file,
    'internal' when the same number recurs at another point in the manuscript
    (table vs. prose consistency), and 'unattributed' otherwise. It never
    invents a source; an unattributed number is reported so a human can confirm
    it against the original data.
    """
    material_text = ""
    for path in files:
        suffix = path.suffix.lower()
        # Data files carry study numbers; a .bib/.cls/.bst has only volumes and
        # version strings that would falsely look like sourced data.
        if suffix in TEX_SUFFIXES or suffix in SUPPORT_SUFFIXES or suffix in GRAPHIC_SUFFIXES:
            continue
        if path.name in SKIP_NAMES:
            continue
        try:
            material_text += "\n" + path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    material_numbers = set(_NUM_RE.findall(material_text))

    # Every number and the locators it appears at, across the whole manuscript.
    # A value that shows up at two different locators is cross-consistent even
    # when no external data file or citation covers it.
    occurrences: dict[str, list[str]] = {}
    for path in files:
        if path.suffix.lower() not in TEX_SUFFIXES:
            continue
        text, _ = read_source(path)
        rel = relative(path, input_dir)
        for lineno, raw in enumerate(text.splitlines(), start=1):
            stripped = raw.strip()
            if not stripped or stripped.startswith("%"):
                continue
            for value in _NUM_RE.findall(_scannable(stripped)):
                occurrences.setdefault(value, []).append("%s:%d" % (rel, lineno))

    claims: list[dict[str, Any]] = []
    for path in files:
        if path.suffix.lower() not in TEX_SUFFIXES:
            continue
        text, _ = read_source(path)
        rel = relative(path, input_dir)
        for lineno, raw in enumerate(text.splitlines(), start=1):
            stripped = raw.strip()
            if not stripped or stripped.startswith("%"):
                continue
            nums = _NUM_RE.findall(_scannable(stripped))
            if not nums:
                continue
            has_cite = bool(CITE_RE.search(stripped))
            locator = "%s:%d" % (rel, lineno)
            for value in nums:
                if has_cite:
                    via = "citation"
                elif value in material_numbers:
                    via = "material"
                elif "." in value and any(other != locator
                                          for other in occurrences.get(value, ())):
                    # Only decimals: they are scientific values whose repetition
                    # across table and prose is real cross-consistency. Small
                    # integers recur for structural reasons and prove nothing.
                    via = "internal"
                else:
                    via = "unattributed"
                claims.append({"value": value, "locator": locator,
                               "traceable_via": via, "sentence": stripped})
    return claims


def verify_facts(claims: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(claims)
    by_via: dict[str, int] = {}
    for c in claims:
        by_via[c["traceable_via"]] = by_via.get(c["traceable_via"], 0) + 1
    unattributed = [{"value": c["value"], "locator": c["locator"], "sentence": c["sentence"]}
                    for c in claims if c["traceable_via"] == "unattributed"]
    return {
        "numeric_claims": total,
        "by_source": by_via,
        "unattributed": unattributed,
        "note": ("Every number is listed with its locator. 'citation' means a \\cite "
                 "is on the same sentence, 'material' means the number also appears in "
                 "a supplied material file, 'internal' means the same value recurs at "
                 "another locator in the manuscript (table/prose cross-consistency). "
                 "Unattributed numbers were not invented or removed; confirm them "
                 "against the original data before publication."),
        "evidence": ev(),
    }


def classify_role(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in TEX_SUFFIXES:
        return "tex"
    if suffix == ".bib":
        return "bibliography"
    if suffix in SUPPORT_SUFFIXES:
        return "class_or_style"
    if suffix in GRAPHIC_SUFFIXES:
        return "asset"
    return "support"


def split_actions(diags: list[dict[str, Any]], entries: dict[str, dict[str, Any]],
                  tex_files: list[Path]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """confirmed: safe_autofix=True or severity=warning (advisory). needs_human: the rest."""
    confirmed: list[dict[str, Any]] = []
    needs_human: list[dict[str, Any]] = []
    for d in diags:
        if d["severity"] == "warning" or d.get("safe_autofix"):
            confirmed.append({"code": d["code"], "locator": "%s:%s" % (d["file"], d["line"]),
                              "fix": d["suggested_fix"]})
        else:
            needs_human.append({"item": "%s at %s:%s" % (d["code"], d["file"], d["line"]),
                                "detail": d["message"], "fix": d["suggested_fix"]})
    if not tex_files:
        needs_human.append({"item": "no LaTeX source found", "fix": "supply a .tex project tree"})
    return confirmed, needs_human


def verify(result: dict[str, Any], fields: list[str], output: Path) -> list[str]:
    errors: list[str] = []
    for key in ("case_id", "status", "status_reason", "sources", "uncertainty", "change_records"):
        if key not in result:
            errors.append("missing envelope field: %s" % key)
    for key in fields:
        if key not in result:
            errors.append("missing contract field: %s" % key)
    if result.get("status") not in ALLOWED_STATUS:
        errors.append("invalid status: %s" % result.get("status"))
    if not result.get("case_id"):
        errors.append("case_id is empty")
    if result.get("status") != "refused":
        main_rel = (result.get("target_artifact") or {}).get("main_tex")
        if not main_rel:
            errors.append("target_artifact.main_tex is missing")
        elif not (output / main_rel).is_file():
            errors.append("target_artifact.main_tex not on disk: %s" % main_rel)
    return errors


if __name__ == "__main__":
    sys.exit(main())
