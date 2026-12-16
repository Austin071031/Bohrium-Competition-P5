#!/usr/bin/env python3
"""Static LaTeX analyzer + error taxonomy for the compile-diagnostics pipeline.

Pure stdlib, deterministic, no TeX engine required. Parses a LaTeX project tree
(main file + \\input/\\include), builds a structural model (environments, braces,
math, packages, labels, refs, citations, tables, graphics), and reports errors
with a file:line root cause plus a bounded, whitelisted fix hint.

Compile-log parsing lives here too, so the same error codes are used whether the
evidence came from a real engine run or from static analysis.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# ------------------------------------------------------------------ taxonomy
# Each code: (severity, title, suggested bounded fix, safe_to_autofix)
# "safe_to_autofix" is True only for edits that cannot change document meaning.
ERROR_CATALOG: dict[str, dict[str, Any]] = {
    "E-NOCLASS": ("error", "no \\documentclass in the main file",
                  "add \\documentclass at the top of the main file", False),
    "E-NOEND": ("error", "missing \\end{document}",
                "append \\end{document} at end of file", True),
    "E-UNCLOSED-ENV": ("error", "environment opened but never closed",
                       "add the matching \\end{...} before \\end{document}", False),
    "E-ORPHAN-END": ("error", "\\end{...} without a matching \\begin{...}",
                     "remove the stray \\end or restore the \\begin", False),
    "E-ENV-MISMATCH": ("error", "\\begin{A} closed by \\end{B}",
                       "match the environment name in \\begin/\\end", False),
    "E-BRACE": ("error", "unbalanced braces",
                "balance the { } pair flagged on this line", False),
    "E-MATH-OPEN": ("error", "math delimiter opened but never closed",
                    "close the $ / \\[ / \\( delimiter", False),
    "E-MATH-UNMATCH": ("error", "$$ used for display math",
                       "use \\[ \\] or the equation environment for display math", False),
    "E-UNDEF-CMD": ("error", "undefined control sequence",
                    "add the \\usepackage that provides the command, or fix the typo", False),
    "E-PKG-MISSING": ("error", "command used without its package",
                      "load the listed package in the preamble (mind load order)", True),
    "E-PKG-FILE-MISSING": ("error", "package file not found by the engine",
                            "install the missing .sty/.cls in the TeX distribution or the tree", False),
    "E-PKG-ORDER": ("warning", "known package load-order conflict",
                    "load the package earlier (xcolor before tikz, amsmath before amssymb, hyperref before cleveref)", True),
    "E-BST-ERROR": ("error", "BibTeX style or database error",
                    "fix the .bst/.bib line named by the BibTeX log", False),
    "E-FONT-MISSING": ("warning", "font not found or not loadable",
                       "install the font or switch the engine/font package", False),
    "E-ENV-MISSING": ("error", "\\item used outside a list environment",
                      "wrap the items in a list environment or remove the stray \\item", False),
    "W-TEMPLATE-META": ("warning", "template metadata command is absent",
                        "author the missing metadata; do not invent author or title text", False),
    "W-TEMPLATE-BSTYLE": ("warning", "\\bibliography without \\bibliographystyle",
                          "add \\bibliographystyle matching the template .bst before \\bibliography", True),
    "E-CITE-UNDEF": ("error", "\\cite key has no bibliography entry",
                     "add the entry to the .bib file or correct the key", False),
    "E-REF-UNDEF": ("error", "\\ref/\\eqref key has no \\label",
                    "add the \\label or correct the reference key", False),
    "E-LABEL-DUP": ("error", "duplicate \\label key",
                    "rename one of the labels so keys are unique", False),
    "E-GRAPHIC-MISSING": ("error", "\\includegraphics file not found",
                          "add the image file or correct the path/extension", False),
    "E-CLASS-MISSING": ("error", "\\documentclass names a class absent from the tree",
                        "add the .cls file or load an available class", False),
    "E-BST-MISSING": ("error", "\\bibliographystyle names a .bst absent from the tree",
                      "add the .bst file or use a standard style", False),
    "E-BIB-MISSING": ("error", "\\bibliography names a .bib absent from the tree",
                      "add the .bib file or correct the file name", False),
    "E-TAB-COL": ("error", "table row cell count does not match the column spec",
                  "add or remove & so every row matches the column specification", False),
    "E-DOC-ENV": ("error", "\\\\documentclass not followed by \\\\begin{document}",
                  "add \\begin{document} after the preamble", False),
    "W-LABEL-UNUSED": ("warning", "\\label never referenced",
                       "remove the label or add a \\ref", False),
    "W-CITE-UNUSED": ("warning", "bibliography entry never cited",
                      "cite the entry or remove it", False),
    "W-BIBFIELD": ("warning", "bibliography entry missing a required field",
                   "complete the listed fields in the .bib entry", False),
    "W-DUP-PKG": ("warning", "package loaded more than once",
                  "keep a single \\usepackage for that package", False),
    "W-OVERFULL": ("warning", "overfull box: content wider than the text block",
                   "rephrase, resize the figure, or use a width-aware column type", False),
    "W-UNDERFULL": ("warning", "underfull box: poor line breaking",
                    "rephrase or adjust spacing; usually cosmetic", False),
    "W-ENC": ("warning", "byte-order mark or non-UTF8 byte present",
              "re-save the file as UTF-8 without a BOM", True),
    "W-LONGLINE": ("warning", "line exceeds 500 characters",
                   "wrap the line; very long lines hide the real error column", False),
}

# Commands that require a package, used to detect "command used without its package".
COMMAND_PACKAGE: dict[str, str] = {
    "toprule": "booktabs", "midrule": "booktabs", "bottomrule": "booktabs",
    "cmidrule": "booktabs", "addlinespace": "booktabs",
    "SI": "siunitx", "si": "siunitx", "num": "siunitx", "qty": "siunitx",
    "ang": "siunitx", "SIrange": "siunitx", "SIlist": "siunitx",
    "cref": "cleveref", "Cref": "cleveref", "crefrange": "cleveref",
    "cpageref": "cleveref",
    "citep": "natbib", "citet": "natbib", "citealp": "natbib", "citealt": "natbib",
    "citeauthor": "natbib", "citeyear": "natbib", "citeyearpar": "natbib",
    "citetext": "natbib", "Citep": "natbib", "Citet": "natbib",
    "bm": "bm", "boldsymbol": "amsmath",
    "multirow": "multirow",
    "includegraphics": "graphicx",
    "ding": "pifont", "textcolor": "xcolor", "colorbox": "xcolor",
    "hl": "soul", "ul": "soul", "st": "soul",
    "nicefrac": "nicefrac",
    "ac": "acronym", "gls": "glossaries",
    "url": "url", "href": "hyperref",
    "lstinline": "listings", "lstinputlisting": "listings",
    "tikzpicture": "tikz", "draw": "tikz",
    "ce": "mhchem", "chemfig": "chemfig",
    "cancel": "cancel", "xspace": "xspace",
    "fcolorbox": "xcolor", "mathbb": "amssymb", "mathfrak": "amssymb",
    "mathscr": "mathrsfs", "mathds": "dsfont", "diagbox": "diagbox",
    "makecell": "makecell", "thead": "makecell",
}

VERBATIM_ENVS = {"verbatim", "verbatim*", "lstlisting", "minted", "comment"}
MATH_INLINE = {"$", "\\(", "\\)"}
IGNORE_ENVS_FOR_STACK = set()

ENV_RE = re.compile(r"\\(begin|end)\s*\{\s*([^}]+?)\s*\}")
INPUT_RE = re.compile(r"\\(?:input|include)\s*\{\s*([^}]+?)\s*\}")
PKG_RE = re.compile(r"\\usepackage(?:\[[^\]]*\])?\s*\{\s*([^}]+?)\s*\}")
CLS_RE = re.compile(r"\\documentclass(?:\[[^\]]*\])?\s*\{\s*([^}]+?)\s*\}")
LABEL_RE = re.compile(r"\\label\s*\{\s*([^}]+?)\s*\}")
REF_RE = re.compile(r"\\(?:eq|page|auto|c)?ref\*?\s*\{\s*([^}]+?)\s*\}")
CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]){0,2}\s*\{\s*([^}]+?)\s*\}")
BIBITEM_RE = re.compile(r"\\bibitem(?:\[[^\]]*\])?\s*\{\s*([^}]+?)\s*\}")
GRAPHIC_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\s*\{\s*([^}]+?)\s*\}")
TABULAR_RE = re.compile(r"\\begin\s*\{\s*(tabular\*?|array|longtable|tabularx)\s*\}\s*(\{[^{}]*\}|\[[^\]]*\])?")
BIB_KEY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", re.IGNORECASE)
BIB_FIELD_RE = re.compile(r"(\w+)\s*=\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", re.S)
COMMENT_STRIP_RE = re.compile(r"(?<!\\)%.*")

# Commands known to be undefined if the base classes are absent.
BASE_COMMANDS = {
    "documentclass", "begin", "end", "usepackage", "section", "subsection",
    "subsubsection", "paragraph", "chapter", "part", "title", "author", "date",
    "maketitle", "label", "ref", "eqref", "pageref", "cite", "citep", "citet",
    "bibitem", "bibliography", "bibliographystyle", "includegraphics", "caption",
    "item", "itemize", "enumerate", "description", "textbf", "textit", "emph",
    "text", "mathrm", "frac", "sqrt", "sum", "int", "alpha", "beta", "gamma",
    "delta", "epsilon", "theta", "lambda", "mu", "sigma", "phi", "omega",
    "partial", "nabla", "infty", "cdot", "times", "pm", "leq", "geq", "neq",
    "approx", "left", "right", "quad", "qquad", "hspace", "vspace", "noindent",
    "centering", "hline", "cline", "toprule", "midrule", "bottomrule",
    "input", "include", "usepackage", "textwidth", "linewidth", "columnwidth",
    "and", "footnote", "marginpar", "tableofcontents", "newpage", "clearpage",
    "bibliography", "hfill", "vfill", "smallskip", "bigskip", "medskip",
    "textbf", "textsf", "texttt", "textrm", "textsc", "underline", "scalebox",
    "resizebox", "multicolumn", "multirow", "rule", "parbox", "mbox", "hbox",
    "mathrm", "mathbf", "mathcal", "mathbb", "mathsf", "mathtt", "operatorname",
}


def catalog_entry(code: str) -> dict[str, Any]:
    severity, title, fix, safe = ERROR_CATALOG.get(
        code, ("error", "unclassified", "inspect manually", False)
    )
    return {"code": code, "severity": severity, "title": title,
            "suggested_fix": fix, "safe_autofix": safe}


def diag(code: str, file: str, line: int, message: str, **extra: Any) -> dict[str, Any]:
    out = catalog_entry(code)
    out.update({"file": file, "line": line, "message": message})
    out.update(extra)
    return out


# ------------------------------------------------------------------ parsing
def read_source(path: Path) -> tuple[str, bool]:
    """Return (text, had_bom). Non-UTF8 falls back to latin-1 so parsing never stops."""
    raw = path.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc), had_bom
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), had_bom


def strip_comment(line: str) -> str:
    return COMMENT_STRIP_RE.sub("", line)


def iter_effective_lines(text: str):
    """Yield (lineno, line_without_comment, in_verbatim)."""
    in_verbatim: str | None = None
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = strip_comment(raw)
        begins = ENV_RE.search(raw)
        if in_verbatim is None and begins and begins.group(1) == "begin":
            if begins.group(2).strip() in VERBATIM_ENVS:
                in_verbatim = begins.group(2).strip()
                yield lineno, raw, True
                continue
        elif in_verbatim is not None:
            if begins and begins.group(1) == "end" and begins.group(2).strip() == in_verbatim:
                in_verbatim = None
            yield lineno, raw, True
            continue
        yield lineno, stripped, False


def balance_depth(line: str, depth: int) -> tuple[int, int | None]:
    """Update running brace depth over one effective line.

    Returns (new_depth, negative_line_marker). Braces legitimately span lines
    (a multi-line \\caption argument), so balance is tracked across the whole
    file, not per line.
    """
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return depth, 1
        i += 1
    return depth, None


class ProjectModel:
    """Structural model of one parsed LaTeX source file."""

    def __init__(self, path: Path, rel: str) -> None:
        self.path = path
        self.rel = rel
        self.text = ""
        self.had_bom = False
        self.lines: list[str] = []
        self.packages: dict[str, int] = {}
        self.documentclass: tuple[str, int] | None = None
        self.labels: dict[str, int] = {}
        self.dup_labels: list[tuple[str, int]] = []
        self.refs: list[tuple[str, int]] = []
        self.citations: list[tuple[str, int]] = []
        self.graphics: list[tuple[str, int]] = []
        self.commands_used: dict[str, int] = {}
        self.environments: dict[str, int] = {}
        self.inputs: list[tuple[str, int]] = []
        self.tables: list[dict[str, Any]] = []
        self.diagnostics: list[dict[str, Any]] = []
        self.has_begin_document = False
        self.has_end_document = False
        self.max_line_len = 0

    def parse(self) -> None:
        text, had_bom = read_source(self.path)
        self.text = text
        self.had_bom = had_bom
        self.lines = text.splitlines()
        if had_bom:
            self.diagnostics.append(diag("W-ENC", self.rel, 1, "file begins with a UTF-8 BOM"))
        stack: list[tuple[str, int]] = []
        math_state: str | None = None
        math_open_line = 0
        in_table: dict[str, Any] | None = None
        brace_depth = 0
        brace_open_line = 0
        for lineno, line, verbatim in iter_effective_lines(text):
            self.max_line_len = max(self.max_line_len, len(line))
            if len(line) > 500:
                self.diagnostics.append(diag("W-LONGLINE", self.rel, lineno, "%d characters" % len(line)))
            if verbatim:
                continue
            cls = CLS_RE.search(line)
            if cls:
                self.documentclass = (cls.group(1).strip(), lineno)
            pkg = PKG_RE.search(line)
            if pkg:
                for name in re.split(r"\s*,\s*", pkg.group(1)):
                    name = name.strip()
                    if not name:
                        continue
                    if name in self.packages:
                        self.diagnostics.append(diag("W-DUP-PKG", self.rel, lineno,
                                                     "package '%s' already loaded at line %d" % (name, self.packages[name])))
                    else:
                        self.packages[name] = lineno
            for m in INPUT_RE.finditer(line):
                self.inputs.append((m.group(1).strip(), lineno))
            for m in LABEL_RE.finditer(line):
                key = m.group(1).strip()
                if key in self.labels:
                    self.dup_labels.append((key, lineno))
                    self.diagnostics.append(diag("E-LABEL-DUP", self.rel, lineno,
                                                 "\\label{%s} already defined at line %d" % (key, self.labels[key])))
                else:
                    self.labels[key] = lineno
            for m in REF_RE.finditer(line):
                for key in re.split(r"\s*,\s*", m.group(1)):
                    if key.strip():
                        self.refs.append((key.strip(), lineno))
            for m in CITE_RE.finditer(line):
                for key in re.split(r"\s*,\s*", m.group(1)):
                    if key.strip():
                        self.citations.append((key.strip(), lineno))
            for m in GRAPHIC_RE.finditer(line):
                self.graphics.append((m.group(1).strip(), lineno))
            # Brace balance is tracked across lines; only a depth that goes
            # negative (an unmatched '}') or stays positive at EOF is an error.
            brace_depth, neg = balance_depth(line, brace_depth)
            if neg:
                self.diagnostics.append(diag("E-BRACE", self.rel, lineno,
                                             "unmatched '}' on this line"))
                brace_depth = 0
            elif brace_depth > 0 and brace_open_line == 0:
                brace_open_line = lineno
            elif brace_depth == 0:
                brace_open_line = 0
            if "\\begin{document}" in line:
                self.has_begin_document = True
            if "\\end{document}" in line:
                self.has_end_document = True
            for m in ENV_RE.finditer(line):
                kind, name = m.group(1), m.group(2).strip()
                if kind == "begin":
                    self.environments[name] = self.environments.get(name, 0) + 1
                    if name not in VERBATIM_ENVS:
                        stack.append((name, lineno))
                    if name in {"tabular", "tabular*", "array", "longtable", "tabularx"}:
                        spec = ""
                        tm = TABULAR_RE.search(line)
                        if tm and tm.group(2):
                            spec = tm.group(2).strip("{}[]")
                        in_table = {"env": name, "spec": spec, "line": lineno,
                                    "colspec": spec, "rows": []}
                else:
                    if stack and stack[-1][0] == name:
                        stack.pop()
                    elif stack and any(n == name for n, _ in stack):
                        # close to the matching one, report the ones skipped
                        while stack and stack[-1][0] != name:
                            bad, badline = stack.pop()
                            self.diagnostics.append(diag(
                                "E-ENV-MISMATCH", self.rel, lineno,
                                "\\end{%s} closed while \\begin{%s} (line %d) is still open" % (name, bad, badline)))
                        if stack:
                            stack.pop()
                    else:
                        self.diagnostics.append(diag("E-ORPHAN-END", self.rel, lineno,
                                                     "\\end{%s} has no matching \\begin" % name))
                    if in_table and name == in_table["env"]:
                        self.tables.append(in_table)
                        in_table = None
            if in_table is not None and "\\" not in line[:2]:
                body = line.split("\\\\")[0]
                if "&" in body or body.strip():
                    cells = len(re.split(r"(?<!\\)&", body))
                    in_table["rows"].append((lineno, cells, line.strip()))
            # math delimiter tracking (rough but deterministic)
            math_state, math_open_line = self._track_math(line, lineno, math_state, math_open_line)
            for m in re.finditer(r"\\([a-zA-Z@]+)", line):
                name = m.group(1)
                self.commands_used.setdefault(name, lineno)
        for name, lineno in stack:
            self.diagnostics.append(diag("E-UNCLOSED-ENV", self.rel, lineno,
                                         "environment '%s' opened here is never closed" % name))
        if brace_depth > 0:
            self.diagnostics.append(diag("E-BRACE", self.rel, brace_open_line or 1,
                                         "%d brace(s) opened but never closed" % brace_depth))
        if math_state is not None:
            self.diagnostics.append(diag("E-MATH-OPEN", self.rel, math_open_line,
                                         "math delimiter '%s' opened here is never closed" % math_state))
        self._audit_tables()

    @staticmethod
    def _track_math(line: str, lineno: int, state: str | None, open_line: int):
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "\\":
                two = line[i:i + 2]
                if two == "\\[":
                    state, open_line = ("\\[", lineno) if state is None else (state, open_line)
                elif two == "\\]":
                    state, open_line = (None, 0) if state == "\\[" else (state, open_line)
                elif two == "\\(":
                    state, open_line = ("\\(", lineno) if state is None else (state, open_line)
                elif two == "\\)":
                    state, open_line = (None, 0) if state == "\\(" else (state, open_line)
                i += 2
                continue
            if ch == "$":
                if line[i:i + 2] == "$$":
                    if state == "$$":
                        state, open_line = None, 0
                    elif state is None:
                        state, open_line = "$$", lineno
                    i += 2
                    continue
                if state == "$":
                    state, open_line = None, 0
                elif state is None:
                    state, open_line = "$", lineno
                i += 1
                continue
            i += 1
        return state, open_line

    def _audit_tables(self) -> None:
        for table in self.tables:
            spec = table.get("colspec") or ""
            ncols = len(re.findall(r"[lcrpXm]", re.sub(r"\{[^}]*\}", "", spec)))
            if ncols == 0:
                continue
            for lineno, cells, text in table["rows"]:
                if cells != ncols:
                    self.diagnostics.append(diag(
                        "E-TAB-COL", self.rel, lineno,
                        "row has %d cells but the column spec defines %d" % (cells, ncols),
                        expected=ncols, found=cells))


# ------------------------------------------------------- package order / template
# (must_load_before, must_follow) pairs where wrong order silently breaks or
# changes behaviour. The audit reports; bounded_heal reorders only when the two
# lines are single simple \usepackage lines in the same preamble.
PKG_ORDER_RULES = [
    ("xcolor", "tikz"), ("amsmath", "amssymb"), ("amsmath", "mathtools"),
    ("hyperref", "cleveref"), ("hyperref", "autoref"), ("graphicx", "tikz"),
    ("natbib", "bibentry"), ("booktabs", "longtable"),
]
PKG_ORDER_ENV = {"tikz": "tikzpicture", "cleveref": "cref", "hyperref": "href"}


def package_order_findings(models: dict[str, ProjectModel]) -> list[dict[str, Any]]:
    diags: list[dict[str, Any]] = []
    for model in models.values():
        for before, after in PKG_ORDER_RULES:
            if before in model.packages and after in model.packages:
                if model.packages[before] > model.packages[after]:
                    diags.append(diag(
                        "E-PKG-ORDER", model.rel, model.packages[after],
                        "%s (loaded at line %d) must be loaded before %s (line %d)" % (
                            before, model.packages[before], after, model.packages[after]),
                        before=before, after=after))
    return diags


def template_metadata_findings(main: "ProjectModel | None") -> list[dict[str, Any]]:
    """Template mandatory metadata and bibliography style presence on the main file."""
    diags: list[dict[str, Any]] = []
    if main is None:
        return diags
    text = main.text or ""
    for cmd in ("\\title", "\\author"):
        if main.has_begin_document and cmd not in text:
            diags.append(diag(
                "W-TEMPLATE-META", main.rel, 1,
                "preamble has no %s; the template metadata block is incomplete" % cmd,
                key=cmd))
    if "\\bibliography{" in text and "\\bibliographystyle{" not in text:
        line = next((i for i, l in enumerate(text.splitlines(), 1)
                     if "\\bibliography{" in l), 1)
        diags.append(diag(
            "W-TEMPLATE-BSTYLE", main.rel, line,
            "\\bibliography is used without \\bibliographystyle; BibTeX falls back to plain",
            key="bibliographystyle"))
    return diags
