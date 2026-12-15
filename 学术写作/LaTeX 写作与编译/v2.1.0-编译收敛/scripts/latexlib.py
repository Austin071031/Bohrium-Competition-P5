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
                      "load the listed package in the preamble (mind load order)", False),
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
    "E-MATH-DELIM": ("error", "\\left has no matching \\right",
                     "add the matching \\right before the math span ends", False),
    "E-MATH-AMP": ("error", "& used outside an alignment environment",
                  "remove the & or wrap the formula in align/alignat", False),
    "E-FLOAT-CAPTION": ("error", "\\caption is outside a float",
                        "move the caption into figure or table", False),
    "W-FLOAT-LABEL": ("warning", "\\label appears before \\caption in a float",
                      "put \\label after \\caption so the number is the float's", False),
    "E-OBLIG-SECTION": ("error", "task-required section is absent",
                        "add the named section; do not invent its scientific content", False),
    "E-OBLIG-CMD": ("error", "task-required command is absent",
                    "add the named command; do not invent its argument", False),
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


FLOAT_ENVS = {"figure", "figure*", "table", "table*", "wrapfigure",
              "sidewaystable", "sidewaysfigure"}
AMP_OK_ENVS = {
    "align", "align*", "eqnarray", "eqnarray*", "alignat", "alignat*",
    "flalign", "flalign*", "tabular", "tabular*", "array", "cases",
    "matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix", "Vmatrix",
    "split", "gathered", "multline", "multline*", "longtable", "tabularx",
    "aligned", "alignedat", "subequations", "xltabular",
}
MATH_ENVS = AMP_OK_ENVS | {"equation", "equation*", "displaymath", "math"}
_SPAN_RE = re.compile(
    r"\\begin\s*\{\s*([^}]+?)\s*\}|\\end\s*\{\s*([^}]+?)\s*\}"
    r"|\\caption\b|\\label\b|\\left\b|\\right\b|\\\[|\\\]|\\\(|\\\)"
    r"|(?<!\\)\$\$|(?<!\\)\$|(?<!\\)&"
)


def math_float_findings(models: dict[str, ProjectModel]) -> list[dict[str, Any]]:
    """Root-cause findings the environment stack does not name.

    An '&' inside equation, a \\left without \\right, a caption outside a float,
    and a label that precedes its caption all fail or number the wrong object.
    Alignment environments and tabular rows are allowed to contain '&'.
    """
    diags: list[dict[str, Any]] = []
    for model in models.values():
        stack: list[dict[str, Any]] = []
        math: str | None = None
        left_open = 0
        left_line = 0

        def in_math() -> bool:
            if math is not None:
                return True
            return any(frame["name"] in MATH_ENVS for frame in stack)

        def close_math(lineno: int) -> None:
            nonlocal math, left_open, left_line
            if left_open:
                diags.append(diag(
                    "E-MATH-DELIM", model.rel, left_line or lineno,
                    "\\left has no matching \\right before this math span ends"))
            math = None
            left_open = 0
            left_line = 0

        for lineno, line, verbatim in iter_effective_lines(model.text):
            if verbatim:
                continue
            for m in _SPAN_RE.finditer(line):
                tok = m.group(0)
                if tok.startswith("\\begin"):
                    name = (m.group(1) or "").strip()
                    stack.append({"name": name, "caption": False})
                    continue
                if tok.startswith("\\end"):
                    name = (m.group(2) or "").strip()
                    if stack and stack[-1]["name"] == name:
                        frame = stack.pop()
                        if frame["name"] in MATH_ENVS and not any(
                                f["name"] in MATH_ENVS for f in stack) and math is None:
                            if left_open:
                                diags.append(diag(
                                    "E-MATH-DELIM", model.rel, left_line or lineno,
                                    "\\left has no matching \\right before \\end{%s}" % name))
                                left_open = 0
                                left_line = 0
                    continue
                if tok == r"\caption":
                    floats = [f for f in stack if f["name"] in FLOAT_ENVS]
                    if not floats:
                        diags.append(diag(
                            "E-FLOAT-CAPTION", model.rel, lineno,
                            "\\caption is not inside figure or table"))
                    else:
                        floats[-1]["caption"] = True
                    continue
                if tok == r"\label":
                    floats = [f for f in stack if f["name"] in FLOAT_ENVS]
                    if floats and not floats[-1]["caption"]:
                        diags.append(diag(
                            "W-FLOAT-LABEL", model.rel, lineno,
                            "\\label precedes \\caption inside %s" % floats[-1]["name"]))
                    continue
                if tok == r"\left":
                    if in_math():
                        if left_open == 0:
                            left_line = lineno
                        left_open += 1
                    continue
                if tok == r"\right":
                    if left_open:
                        left_open -= 1
                    continue
                if tok in (r"\]", r"\)"):
                    kind = "display" if tok == r"\]" else "inline"
                    if math == kind:
                        close_math(lineno)
                    continue
                if tok in (r"\[", r"\(", "$$", "$"):
                    kind = "display" if tok in (r"\[", "$$") else "inline"
                    if math == kind:
                        close_math(lineno)
                    elif math is None:
                        math = kind
                    continue
                if tok == "&":
                    if any(f["name"] in AMP_OK_ENVS for f in stack):
                        continue
                    if in_math() or any(f["name"] in {"equation", "equation*"} for f in stack):
                        diags.append(diag(
                            "E-MATH-AMP", model.rel, lineno,
                            "& is outside an alignment environment"))
        if math is not None and left_open:
            diags.append(diag(
                "E-MATH-DELIM", model.rel, left_line,
                "\\left has no matching \\right before the file ends"))
    return diags


def obligation_findings(task_text: str, models: dict[str, ProjectModel]) -> list[dict[str, Any]]:
    """Item-by-item check of sections and commands the task text itself requires.

    Only lines that say Required sections / 必填章节 or Required commands / 必填命令
    are read. Nothing is added to the manuscript.
    """
    diags: list[dict[str, Any]] = []
    if not task_text.strip():
        return diags
    blob = "\n".join(model.text for model in models.values())
    lines = task_text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        sec = re.search(r"(?:Required sections|必填章节|必须包含的章节)\s*[:：]\s*(.+)", line, re.I)
        if sec:
            for name in re.split(r"[,，、;；]", sec.group(1)):
                name = name.strip().strip(".")
                if not name:
                    continue
                pat = re.compile(r"\\(?:section|subsection|chapter)\*?\s*\{\s*%s\s*\}" % re.escape(name))
                if not pat.search(blob):
                    diags.append(diag(
                        "E-OBLIG-SECTION", "task.md", lineno,
                        "task requires section '%s', which is not in the project" % name, key=name))
        cmd = re.search(r"(?:Required commands|必填命令|必须包含的命令)\s*[:：]\s*(.+)", line, re.I)
        if cmd:
            for name in re.findall(r"\\([A-Za-z]+)", cmd.group(1)):
                if not re.search(r"\\%s\b" % re.escape(name), blob):
                    diags.append(diag(
                        "E-OBLIG-CMD", "task.md", lineno,
                        "task requires \\%s, which is not in the project" % name, key=name))
    return diags
