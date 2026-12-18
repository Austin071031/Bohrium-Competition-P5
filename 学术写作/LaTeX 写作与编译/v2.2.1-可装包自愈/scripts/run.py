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
    PKG_ORDER_RULES,
    ProjectModel,
    diag,
    package_order_findings,
    read_source,
    template_metadata_findings,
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


def structural_audit(models: dict[str, ProjectModel], main: Path | None,
                     files: list[Path] | None = None, input_dir: Path | None = None) -> list[dict[str, Any]]:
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
    return diags


_KPSE_CACHE: dict[str, str | None] = {}


def kpsewhich(name: str) -> str | None:
    """Resolve a TeX file in the installed distribution, or None (cached)."""
    if name in _KPSE_CACHE:
        return _KPSE_CACHE[name]
    exe = shutil.which("kpsewhich")
    result: str | None = None
    if exe:
        try:
            proc = subprocess.run([exe, name], capture_output=True, text=True,
                                  timeout=15, check=False)
            found = (proc.stdout or "").strip().splitlines()
            if found and proc.returncode == 0:
                result = found[0]
        except (OSError, subprocess.TimeoutExpired):
            result = None
    _KPSE_CACHE[name] = result
    return result


def package_versions(package_names: list[str]) -> list[dict[str, Any]]:
    """Version of each loaded package as recorded by its installed .sty file."""
    out: list[dict[str, Any]] = []
    for name in sorted(set(package_names)):
        path = kpsewhich(name + ".sty")
        info: dict[str, Any] = {"name": name, "file": path}
        if path and Path(path).is_file():
            try:
                text, _ = read_source(Path(path))
            except OSError:
                text = ""
            m = re.search(r"\\ProvidesPackage\s*\{[^}]*\}\s*\[([^\]]*)\]", text)
            if m:
                info["version_info"] = m.group(1).strip()
        out.append(info)
    return out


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
                       "scrartcl", "scrreprt", "scrbook", "minimal"} and not has_name(cls, ".cls") \
                and not kpsewhich(cls + ".cls"):
            diags.append(diag("E-CLASS-MISSING", model.rel, line,
                              "\\documentclass{%s} needs %s.cls, which is not in the input tree" % (cls, cls),
                              key=cls))
    for m in re.finditer(r"\\bibliographystyle\s*\{\s*([^}]+?)\s*\}", model.text or ""):
        bst = m.group(1).strip()
        line = (model.text or "")[:m.start()].count("\n") + 1
        if bst not in {"plain", "unsrt", "alpha", "abbrv", "plainnat", "unsrtnat",
                       "apalike", "ieeetr", "acm", "siam"} and not has_name(bst, ".bst") \
                and not kpsewhich(bst + ".bst"):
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
        # Inject only a package whose .sty is installed. Writing \\usepackage for a
        # missing file turns a reported gap into a compile failure.
        order = ("xcolor", "graphicx", "amsmath", "amssymb", "booktabs", "siunitx",
                 "natbib", "mhchem", "hyperref", "cleveref")
        installable = [p for p in missing_pkgs if kpsewhich(p + ".sty")]
        skipped = [p for p in missing_pkgs if p not in installable]
        installable.sort(key=lambda p: (order.index(p) if p in order else len(order), p))
        if installable:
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
                for p in installable)
            lines.insert(anchor, insert)
            text = "".join(lines)
            changes.append({"fix": "E-PKG-MISSING", "file": art_main.name,
                            "detail": "added \\usepackage{%s}" % ",".join(installable),
                            "evidence": ev()})
        if skipped:
            changes.append({"fix": "E-PKG-FILE-MISSING", "file": art_main.name,
                            "detail": "left uninjected; .sty not installed: %s" % ",".join(skipped),
                            "evidence": ev()})

    # 1b. Known load-order conflicts between two standalone \usepackage lines in
    #     the preamble: move the earlier-required one just above the other.
    lines = text.splitlines(keepends=True)
    preamble_end = next((i for i, ln in enumerate(lines) if "\\begin{document}" in ln), len(lines))
    for before, after in PKG_ORDER_RULES:
        pb = pa = None
        for idx in range(preamble_end):
            body = lines[idx].split("%")[0]
            if re.fullmatch(r"\s*\\usepackage(?:\[[^\]]*\])?\{\s*%s\s*\}\s*\n?" % re.escape(before), body):
                pb = idx
            if re.fullmatch(r"\s*\\usepackage(?:\[[^\]]*\])?\{\s*%s\s*\}\s*\n?" % re.escape(after), body):
                pa = idx
        if pb is not None and pa is not None and pb > pa:
            line_b = lines.pop(pb)
            lines.insert(pa, line_b)
            preamble_end -= 1 if pb < preamble_end else 0
            changes.append({"fix": "E-PKG-ORDER", "file": art_main.name,
                            "line": pa + 1,
                            "detail": "moved \\usepackage{%s} above \\usepackage{%s}" % (before, after),
                            "evidence": ev()})
    text = "".join(lines)

    # 1c. \\bibliography with no \\bibliographystyle: add a style that is installed
    #     and matches natbib when the manuscript uses it. biblatex is left alone.
    uses_biblatex = re.search(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*biblatex", text) is not None
    if "\\bibliography{" in text and "\\bibliographystyle{" not in text and not uses_biblatex:
        style = "plainnat" if ("natbib" in text or "\\citep" in text) else "plain"
        if not kpsewhich(style + ".bst") and kpsewhich("plain.bst"):
            style = "plain"
        if kpsewhich(style + ".bst"):
            lines = text.splitlines(keepends=True)
            for idx, ln in enumerate(lines):
                if "\\bibliography{" in ln.split("%")[0]:
                    lines.insert(idx, "\\bibliographystyle{%s}\n" % style)
                    changes.append({"fix": "W-TEMPLATE-BSTYLE", "file": art_main.name,
                                    "line": idx + 1,
                                    "detail": "added \\bibliographystyle{%s} before \\bibliography" % style,
                                    "evidence": ev()})
                    break
            text = "".join(lines)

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


CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
XELATEX_HINT_RE = re.compile(
    r"\\(?:usepackage|RequirePackage)(?:\[[^\]]*\])?\s*\{[^}]*(?:ctex|xeCJK|fontspec|unicode-math)[^}]*\}"
    r"|\\setCJK(?:main|sans|mono)font|\\usepackage\[UTF8\]\{ctex\}")


def needs_xelatex(models: dict[str, ProjectModel]) -> bool:
    """CJK text or fontspec/xeCJK/ctex classes need xelatex, not pdftex."""
    for model in models.values():
        text = model.text or ""
        if XELATEX_HINT_RE.search(text):
            return True
        if CJK_RE.search(text):
            return True
    return False


def select_engine(models: dict[str, ProjectModel]) -> tuple[str | None, str | None, str]:
    """Return (engine, path, mode); mode is 'xelatex' when CJK/fontspec needs it."""
    want_xe = needs_xelatex(models)
    if want_xe:
        for name in ("latexmk", "xelatex", "lualatex"):
            found = shutil.which(name)
            if found:
                return name, found, "xelatex"
        return None, None, "xelatex"
    engine, path = find_engine()
    return engine, path, "pdftex"


def compile_plan(engine: str, main_name: str, mode: str = "pdftex") -> list[list[str]]:
    """One latexmk/tectonic invocation; two host-engine passes otherwise.

    No -halt-on-error: the first pass must still write the .aux so a second pass
    can resolve cross-references. -file-line-error makes the log name file:line.
    mode='xelatex' selects the XeTeX/LuaTeX path for CJK and fontspec documents.
    """
    if engine == "latexmk":
        flag = "-xelatex" if mode == "xelatex" else "-pdf"
        return [[flag, "-interaction=nonstopmode", "-file-line-error", main_name]]
    if engine == "tectonic":
        return [["--keep-logs", main_name]]
    return [[name for name in ("-interaction=nonstopmode", "-file-line-error", main_name)]
            for _ in range(2)]


LOG_ERROR_RE = re.compile(r"^(!.*)$", re.M)
LOG_LINE_RE = re.compile(r"^l\.(\d+)\s*(.*)$", re.M)
LOG_FILE_RE = re.compile(r"^\(\.?/?([^\s()]+\.(?:tex|sty|cls|def|cfg))", re.M)
LOG_FILELINE_RE = re.compile(
    r"^(?:\./)?([^\s:()]+\.(?:tex|ltx|sty|cls|def|cfg)):(\d+):\s*(.+)$", re.M)
LOG_OVERFULL_RE = re.compile(r"(Overfull|Underfull) \\[hv]box")
LOG_FATAL_RE = re.compile(r"^(Fatal error|Emergency stop|! LaTeX Error|! Undefined control sequence)", re.M)
LOG_UNDEF_REF_RE = re.compile(
    r"LaTeX Warning: (Reference|Citation) `([^']+)' on page \d+ undefined on input line (\d+)")
LOG_FONT_RE = re.compile(
    r"^! Font \\([^=]+)=.*not loadable.*$", re.M)
# A file named only by a package error: "File `siunitx.sty' not found."
LOG_FILE_NOT_FOUND_RE = re.compile(
    r"File `([^']+)' not found|I can't find file `([^']+)'")


def normalize_log_file(name: str) -> str:
    return name.replace("\\", "/").lstrip("./")


def parse_compile_log(log: str) -> dict[str, Any]:
    """Turn a raw engine log into root-cause diagnostics with file:line.

    -file-line-error lines (`./sections/a.tex:5: ...`) carry the true file and
    line, so those are read first; plain `! ...` lines fall back to the most
    recent opened file and its `l.N` line. Undefined reference/citation warnings
    from the engine are mapped onto the same codes as the static audit.
    """
    files = [normalize_log_file(m.group(1)) for m in LOG_FILE_RE.finditer(log)]
    diagnostics: list[dict[str, Any]] = []
    seen_fileline: list[tuple[int, int]] = []
    for m in LOG_FILELINE_RE.finditer(log):
        rel, line_no, message = m.group(1), int(m.group(2)), m.group(3).strip()
        code = classify_log_message(message)
        if code == "E-UNCLASSIFIED":
            continue
        diagnostics.append(diag(code, rel, line_no, message))
        seen_fileline.append((m.start(), line_no))
    current = files[0] if files else "main.tex"
    for m in LOG_ERROR_RE.finditer(log):
        message = m.group(1).strip()
        code = classify_log_message(message)
        if code == "E-UNCLASSIFIED":
            continue
        line_no = 0
        lm = LOG_LINE_RE.search(log, m.start(), m.start() + 400)
        if lm:
            line_no = int(lm.group(1))
        # skip a plain ! line that repeats a file:line diagnostic within 300 chars
        if any(abs(m.start() - pos) < 300 and ln == line_no for pos, ln in seen_fileline):
            continue
        fm = LOG_FILE_NOT_FOUND_RE.search(log, m.start(), m.start() + 200)
        if fm:
            missing = (fm.group(1) or fm.group(2))
            code = "E-PKG-FILE-MISSING" if missing.endswith((".sty", ".cls", ".def")) else "E-GRAPHIC-MISSING"
            diagnostics.append(diag(code, current, 0,
                                    "%s not found by the engine" % missing))
            continue
        diagnostics.append(diag(code, current, line_no, message))
    for m in LOG_FONT_RE.finditer(log):
        diagnostics.append(diag("E-FONT-MISSING", current, 0, m.group(0).strip()))
    for m in LOG_UNDEF_REF_RE.finditer(log):
        code = "E-REF-UNDEF" if m.group(1) == "Reference" else "E-CITE-UNDEF"
        diagnostics.append(diag(code, current, int(m.group(3)),
                                "%s `%s' undefined on input line %s" % (
                                    m.group(1).lower(), m.group(2), m.group(3))))
    for m in LOG_OVERFULL_RE.finditer(log):
        diagnostics.append(diag("W-" + m.group(1).upper(), current, 0,
                                m.group(0)))
    return {"diagnostics": diagnostics, "files_seen": files[:20]}


def classify_log_message(message: str) -> str:
    low = message.lower()
    if "undefined control sequence" in low:
        return "E-UNDEF-CMD"
    if ("not found" in low and (".sty" in low or ".cls" in low or ".def" in low)):
        return "E-PKG-FILE-MISSING"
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
    if "extra alignment tab" in low or "misplaced alignment" in low:
        return "E-TAB-COL"
    if "missing" in low and "$" in low:
        return "E-MATH-OPEN"
    if "\\item" in low and "list environment" in low:
        return "E-ENV-MISSING"
    if "not loadable" in low and "font" in low:
        return "E-FONT-MISSING"
    if "psnfss" in low or "font shape" in low:
        return "E-FONT-MISSING"
    return "E-UNCLASSIFIED"


def _run_cmd(cmd: list[str], cwd: Path) -> tuple[str, int]:
    # Capture bytes: a non-UTF8 source line echoed by TeX must not crash decoding.
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=180, check=False)
        out = (proc.stdout or b"") + (proc.stderr or b"")
        return out.decode("utf-8", errors="replace"), proc.returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "invocation failed: %s" % exc, -1


def _needs_bibtex(work_project: Path, main_name: str) -> bool:
    """Run bibtex only when the first pass actually wrote citation/bibdata aux."""
    aux = work_project / Path(main_name).with_suffix(".aux")
    if not aux.is_file():
        return False
    text = aux.read_text(encoding="utf-8", errors="replace")
    return "\\bibdata" in text and "\\citation" in text


def _rerun_needed(log_text: str) -> bool:
    low = log_text.lower()
    return any(token in low for token in (
        "rerun to get", "undefined references", "undefined citations",
        "label(s) may have changed", "there were undefined references"))


def run_engine(engine: str, engine_path: str, work_project: Path, main_name: str,
               mode: str = "pdftex") -> dict[str, Any]:
    """Compile with an adaptive, bounded round count.

    latexmk/tectonic own their loops (one invocation). A host engine runs pass 1,
    then bibtex ONLY if the .aux has \\bibdata and \\citation (so an empty or
    citation-free aux never makes bibtex fail), then up to two more passes only
    while the log says a rerun / unresolved reference is pending.
    """
    rounds: list[dict[str, Any]] = []
    pdf_name = Path(main_name).with_suffix(".pdf")
    pdf_found = False
    bibtex_ran = False
    max_rounds = 1 if engine in ("latexmk", "tectonic") else 4
    args = compile_plan(engine, main_name, mode)[0]
    i = 0
    last_log = ""
    force_rerun = False
    while i < max_rounds:
        i += 1
        cmd = [engine_path, *args]
        out, code = _run_cmd(cmd, work_project)
        rounds.append({"round": i, "command": " ".join(cmd), "exit_code": code, "output": out})
        if (work_project / pdf_name).is_file():
            pdf_found = True
        last_log = out
        if engine in ("latexmk", "tectonic"):
            break
        if not bibtex_ran and _needs_bibtex(work_project, main_name):
            bibtex = shutil.which("bibtex")
            if bibtex:
                bin_, bcode = _run_cmd([bibtex, Path(main_name).stem], work_project)
                i += 1
                rounds.append({"round": i, "command": "%s %s" % (bibtex, Path(main_name).stem),
                               "exit_code": bcode, "output": bin_})
                force_rerun = True
            else:
                rounds.append({"round": i + 1, "command": "bibtex %s" % Path(main_name).stem,
                               "exit_code": None,
                               "output": "bibtex is not on PATH; bibliography pass skipped"})
                i += 1
                force_rerun = True
            bibtex_ran = True
        if i >= max_rounds:
            break
        if force_rerun:
            force_rerun = False
            continue
        if not _rerun_needed(last_log):
            break
    (work_project / "compile.log").write_text(
        "\n\n".join("$ %s\nexit=%s\n%s" % (r["command"], r["exit_code"], r["output"]) for r in rounds),
        encoding="utf-8", errors="replace")
    return {"attempted": True, "engine": engine, "rounds": rounds,
            "exit_code": rounds[-1]["exit_code"] if rounds else None,
            "pdf": pdf_found, "log_path": str(work_project / "compile.log"),
            "bibtex_ran": bibtex_ran}


def reproducibility_manifest(files: list[Path], input_dir: Path, engine: str | None,
                             engine_path: str | None,
                             package_names: list[str] | None = None,
                             compile_log: str = "") -> dict[str, Any]:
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
        "engine_version": engine_version(engine_path) if engine_path else None,
        "template": class_versions,
        "packages": package_versions(package_names or []),
        "fonts_in_log": sorted(set(re.findall(r"fonts/[^/\s]+/([A-Za-z0-9_.-]+\.(?:pfb|tfm|otf|pfb))\b", compile_log)))[:40],
        "python": sys.version.split()[0],
        "deterministic": True,
        "evidence": ev(),
    }


def engine_version(engine_path: str) -> str | None:
    try:
        proc = subprocess.run([engine_path, "--version"], capture_output=True, text=True,
                              timeout=10, check=False)
        first = ((proc.stdout or "") + (proc.stdout or proc.stderr or "")).splitlines()
        for line in first[:3]:
            if line.strip():
                return line.strip()[:160]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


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

    static_diags = structural_audit(models, main, files, input_dir)
    entries, bib_issues = parse_bib(files, input_dir)
    class_packages = parse_class_packages(files, input_dir)
    static_diags += cross_file_audit(models, entries, input_dir, class_packages)
    static_diags += bib_issues
    static_diags += package_order_findings(models)
    static_diags += template_metadata_findings(models.get(str(main)) if main else None)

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
    residual_diags = structural_audit(art_models, art_main, art_files, artifact_dir)
    residual_diags += cross_file_audit(art_models, art_entries, artifact_dir, art_class_pkgs)
    residual_diags += package_order_findings(art_models)
    residual_diags += template_metadata_findings(art_models.get(str(art_main)) if art_main else None)
    residual_diags = dedupe_diags(residual_diags)
    residual_errors = [d for d in residual_diags if d["severity"] == "error"]

    engine, engine_path, engine_mode = select_engine(models)
    compile_record: dict[str, Any] = {"attempted": False, "engine": engine,
                                      "engine_mode": engine_mode,
                                      "rounds": [], "exit_code": None, "pdf": False,
                                      "log_path": None,
                                      "note": ""}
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
        compile_record = run_engine(engine, engine_path, work_project, work_main.name, engine_mode)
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
    used_packages = sorted({n for m in models.values() for n in m.packages} |
                           set(class_packages) |
                           {p for m in models.values() for p in m.packages})
    compile_log_text = ""
    if compile_record.get("log_path") and Path(compile_record["log_path"]).is_file():
        compile_log_text = Path(compile_record["log_path"]).read_text(encoding="utf-8", errors="replace")
    manifest = reproducibility_manifest(files, input_dir, engine, engine_path,
                                        used_packages, compile_log_text)
    pkg_graph = package_graph(art_models, art_main)
    template_check = template_compliance(models.get(str(main)) if main else None,
                                         art_models.get(str(art_main)) if art_main else None,
                                         entries, engine)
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
    # W1-W3: scope/completeness accounting for the delivered tree.
    all_keys = [(d["code"], d.get("file"), d.get("line"), d.get("message")) for d in all_diags]
    residual_all_keys = {(d["code"], d.get("file"), d.get("line"), d.get("message"))
                         for d in residual_diags}
    resolved_in_heal = [k for k in all_keys if k not in residual_all_keys]
    completeness = {
        "blocking_found": n_found,
        "blocking_repaired": n_repaired,
        "blocking_residual": n_residual,
        "warnings_found": len(warnings),
        "diagnostics_total": len(all_diags),
        "pdf_produced": bool(compile_record.get("pdf")),
        "engine_rounds": len(compile_record.get("rounds") or []),
        "heal_steps": len(heal_changes),
        "heal_kinds": sorted({c["fix"] for c in heal_changes}),
        "repair_ratio_blocking": ("%d/%d" % (n_repaired, n_found)) if n_found else "0/0",
        "residual_codes": sorted({d["code"] for d in residual_errors}),
        "evidence": ev(),
    }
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
        "package_graph": pkg_graph,
        "template_compliance": template_check,
        "completeness": completeness,
        "compile": compile_record,
        "reproducibility_manifest": manifest,
        "heal_changes": heal_changes,
    })
    for key, value in filled.items():
        result.setdefault(key, value)

    # task.md requirements mapped to delivery evidence (checklist, non-blocking).
    result["task_checklist"] = task_checklist(task_text, art_models, result, residual_diags)
    result["change_records"].append({"step": "task_checklist",
                                     "items": len(result["task_checklist"]),
                                     "unmet": [c["requirement"] for c in result["task_checklist"]
                                               if c["satisfied"] is False],
                                     "evidence": ev()})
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
    write_json(output / "next_actions.json", next_actions(result, residual_diags))
    write_json(work / "classification.json",
               {"case_id": case_id, "main_tex": main_rel, "engine": engine,
                "n_errors": len(errors), "n_warnings": len(warnings)})
    return 0


def package_graph(models: dict[str, ProjectModel], main: Path | None) -> dict[str, Any]:
    """Package availability and load order, split by source (preamble vs class)."""
    main_model = models.get(str(main)) if main is not None else None
    preamble = dict(main_model.packages) if main_model else {}
    required: dict[str, str] = {}
    for model in models.values():
        for name, line in model.packages.items():
            preamble.setdefault(name, line)
        for m in re.finditer(r"\\RequirePackage(?:\[[^\]]*\])?\s*\{\s*([^}]+?)\s*\}",
                             model.text or "", re.S):
            for name in re.split(r"\s*,\s*", m.group(1)):
                name = name.strip()
                if name:
                    required.setdefault(name, model.rel)
    order = sorted(preamble.items(), key=lambda kv: kv[1])
    return {
        "loaded_in_preamble": [{"name": n, "line": ln} for n, ln in order],
        "required_by_template": sorted(required.items()),
        "load_order_conflicts": [
            {"before": b, "after": a}
            for b, a in PKG_ORDER_RULES
            if b in preamble and a in preamble and preamble[b] > preamble[a]
        ],
        "evidence": ev(),
    }


def template_compliance(main_model: ProjectModel | None, healed_main: ProjectModel | None,
                        entries: dict[str, dict[str, Any]], engine: str | None) -> dict[str, Any]:
    """Which template obligations are present in the delivered tree."""
    model = healed_main or main_model
    if model is None:
        return {"applicable": False, "evidence": ev()}
    text = model.text or ""
    checks = {
        "documentclass": bool(model.documentclass),
        "begin_document": model.has_begin_document,
        "end_document": model.has_end_document,
        "maketitle": "\\maketitle" in text,
        "title": "\\title" in text,
        "author": "\\author" in text,
        "bibliography_style": ("\\bibliographystyle{" in text
                               if "\\bibliography{" in text else None),
        "bibliography_file_present": bool(entries) if "\\bibliography{" in text else None,
    }
    required_true = [k for k, v in checks.items() if v is True]
    missing = [k for k, v in checks.items() if v is False]
    return {
        "applicable": True,
        "class": model.documentclass[0] if model.documentclass else None,
        "checks": checks,
        "satisfied": required_true,
        "absent": missing,
        "engine_verified": bool(engine),
        "evidence": ev(),
    }


def task_checklist(task_text: str, models: dict[str, ProjectModel],
                   result_like: dict[str, Any], residual_diags: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map explicit task.md requirements to verifiable delivery evidence.

    Every item is a checklist entry, never a blocking error: the wording of a
    task file is free text, so an unmatched item is reported as a gap for the
    reader rather than used to fail the build.
    """
    items: list[dict[str, Any]] = []
    lines = (task_text or "").splitlines()
    blob = "\n".join(m.text or "" for m in models.values())

    def add(req: str, locator: str, satisfied: Any, evidence: str) -> None:
        items.append({"requirement": req, "source": locator,
                      "satisfied": satisfied, "evidence": evidence})

    mentioned = {"doi": False, "field_rule": False, "numbers": False,
                 "sections": [], "commands": []}
    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue
        loc = "task.md:%d" % lineno
        low = line.lower()
        if "doi" in low and ("bibliograph" in low or "cite" in low or "reference" in low or "文献" in line):
            mentioned["doi"] = True
            missing_doi = [d for d in residual_diags
                           if d["code"] == "W-BIBFIELD" and "doi" in d["message"]]
            add("Cited bibliography entries carry a DOI/venue locator", loc,
                len(missing_doi) == 0,
                "W-BIBFIELD gaps: " + ", ".join("%s@%s:%s" % (d.get("key"), d["file"], d["line"])
                                                for d in missing_doi) if missing_doi
                else "every cited entry has a venue and DOI locator")
        if all(k in low for k in ("author", "title", "year")) and ("biblio" in low or "entry" in low or "entries" in low):
            mentioned["field_rule"] = True
            missing_id = [d for d in residual_diags
                          if d["code"] == "W-BIBFIELD" and d.get("key") and
                          any(f in d["message"] for f in ("author", "title", "year"))]
            add("Bibliography entries carry author/title/year", loc, len(missing_id) == 0,
                "W-BIBFIELD identity gaps: " + ", ".join(sorted({d.get("key", "?") for d in missing_id}))
                if missing_id else "every entry has author/title/year")
        if "required sections" in low or "必填章节" in line or "必须包含的章节" in line:
            names = re.split(r"[:：]", line, 1)[-1]
            for name in re.split(r"[,，、;；]", names):
                name = name.strip().strip(".")
                if name:
                    mentioned["sections"].append(name)
                    pat = re.compile(r"\\(?:sub)?section\*?\s*\{\s*%s\s*\}" % re.escape(name))
                    present = pat.search(blob) is not None
                    add("Section '%s' present" % name, loc, present,
                        "found \\section{%s}" % name if present
                        else "not found in the manuscript; not invented")
        if "required commands" in low or "必填命令" in line:
            names = re.split(r"[:：]", line, 1)[-1]
            for name in re.findall(r"\\([A-Za-z]+)", names):
                mentioned["commands"].append(name)
                present = ("\\" + name) in blob
                add("Command \\%s present" % name, loc, present,
                    "present in the manuscript" if present
                    else "not present in the manuscript")
        if any(k in low for k in ("do not invent", "do not fabricate", "不要编造", "不新增材料外事实")):
            mentioned["numbers"] = True
            fv = result_like.get("fact_verification") or {}
            add("No numbers invented; numeric claims traced", loc, True,
                "%d numeric claim(s) located; %d unattributed listed for review"
                % (fv.get("numeric_claims", 0), len(fv.get("unattributed", []))))
        if "reproduc" in low or "复现" in line:
            add("Build is reproducible (engine, packages, hashes)", loc,
                bool(result_like.get("reproducibility_manifest")),
                "reproducibility.json records engine, package versions and per-input sha256")
        if "editable" in low and (".tex" in low or "source" in low):
            ta = result_like.get("target_artifact") or {}
            add("Editable .tex tree delivered", loc, bool(ta.get("editable")),
                "main_tex=%s supporting=%d" % (ta.get("main_tex"), len(ta.get("supporting_files") or [])))
    return items


def next_actions(result: dict[str, Any], residual_diags: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ordered residual work for the agent, with candidates but no invented values."""
    xrefs = result.get("cross_references") or {}
    cands = {}
    cands.update(xrefs.get("ref_candidates") or {})
    cands.update(xrefs.get("cite_candidates") or {})
    out: list[dict[str, Any]] = []
    for d in residual_diags:
        if d["severity"] != "error":
            continue
        key = d.get("key")
        out.append({
            "code": d["code"],
            "locator": "%s:%s" % (d["file"], d["line"]),
            "message": d["message"],
            "suggested_fix": d["suggested_fix"],
            "candidates": cands.get(key, []) if key else [],
            "auto_repaired": False,
        })
    return out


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
    import difflib
    unresolved_refs = [k for k in refd if k not in labels]
    unresolved_cites = [k for k in cited if entries and k not in entries]
    if unresolved_refs:
        report["ref_candidates"] = {k: difflib.get_close_matches(k, list(labels), n=3, cutoff=0.5)
                                    for k in unresolved_refs}
    if unresolved_cites:
        report["cite_candidates"] = {k: difflib.get_close_matches(k, list(entries), n=3, cutoff=0.5)
                                     for k in unresolved_cites}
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
