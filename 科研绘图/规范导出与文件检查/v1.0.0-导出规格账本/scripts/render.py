"""Figure loading, measurement-driven layout repair and format-specific export.

The export path is deliberately boring: any requirement that cannot be applied
in a lossless, truthful way is recorded instead of being faked.  Raster files
are rendered at the requested DPI; vector files are never flattened to satisfy
a colour-mode or DPI demand.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unicodedata
import warnings
from pathlib import Path

SKILL_NAME = "export-spec-ledger"


def configure(work_dir: str | Path) -> None:
    """Set Agg + a per-run matplotlib config dir before matplotlib is imported."""
    work = Path(work_dir)
    cfg = work / ".mplconfig"
    cfg.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cfg))
    os.environ.setdefault("MPLBACKEND", "Agg")
    try:
        import matplotlib
        matplotlib.use("Agg", force=True)
    except Exception:
        pass


def load_figure(plot_script: str | Path, work_dir: str | Path) -> tuple[object | None, dict]:
    configure(work_dir)
    import matplotlib
    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure

    script = Path(plot_script).resolve()
    info: dict = {"script": str(script), "method": None, "error": None, "fallback": []}
    plt.close("all")
    sys.path.insert(0, str(script.parent))
    old_cwd = os.getcwd()
    try:
        os.chdir(script.parent)
        modname = "skill_plot_" + re.sub(r"[^a-zA-Z0-9]", "_", script.stem) + "_" + str(abs(hash(str(script))) % 10**8)
        spec = importlib.util.spec_from_file_location(modname, script)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot import plot script {script}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[modname] = mod
        spec.loader.exec_module(mod)
        fn = getattr(mod, "make_figure", None)
        fig = None
        if callable(fn):
            fig = fn()
            info["method"] = "make_figure()"
        else:
            info["fallback"].append("make_figure() not found; searched module globals")
            for v in vars(mod).values():
                if isinstance(v, Figure):
                    fig = v
                    info["method"] = "module-level Figure fallback"
                    break
        if fig is None:
            fig = plt.gcf() if plt.get_fignums() else None
            if fig is not None:
                info["method"] = "pyplot current figure fallback"
                info["fallback"].append("make_figure() returned None; used pyplot current figure")
            elif info.get("error") is None and info.get("method") is None:
                info["error"] = "make_figure() was not found and no module-level/pyplot Figure exists"
        if isinstance(fig, (list, tuple)):
            figs = [x for x in fig if isinstance(x, Figure)]
            if figs:
                fig = figs[0]
                info["fallback"].append("make_figure() returned several figures; used the first")
        if fig is not None and not isinstance(fig, Figure):
            if not (hasattr(fig, "savefig") and hasattr(fig, "get_size_inches")):
                info["error"] = f"make_figure() returned {type(fig).__name__}, not a matplotlib Figure"
                fig = None
        return fig, info
    except Exception as exc:
        info["error"] = f"{type(exc).__name__}: {exc}"
        return None, info
    finally:
        os.chdir(old_cwd)


# --------------------------------------------------------------------------
# fonts
# --------------------------------------------------------------------------

_FONT_CACHE: dict = {}
_FAMILY_CACHE: dict = {}

FONT_ALIASES = {
    "arial": ["Arial", "Liberation Sans", "Nimbus Sans", "DejaVu Sans"],
    "helvetica": ["Helvetica", "Liberation Sans", "Nimbus Sans", "DejaVu Sans"],
    "times new roman": ["Times New Roman", "Liberation Serif", "Nimbus Roman", "DejaVu Serif"],
    "times": ["Times", "Times New Roman", "Liberation Serif", "Nimbus Roman", "DejaVu Serif"],
    "courier": ["Courier", "Liberation Mono", "Nimbus Mono PS", "DejaVu Sans Mono"],
    "courier new": ["Courier New", "Liberation Mono", "Nimbus Mono PS", "DejaVu Sans Mono"],
    "calibri": ["Calibri", "Carlito", "DejaVu Sans"],
    "cambria": ["Cambria", "Caladea", "DejaVu Serif"],
    "segoe ui": ["Segoe UI", "DejaVu Sans"],
    "simsun": ["SimSun", "Songti SC", "Noto Serif CJK SC", "Noto Serif SC", "DejaVu Serif"],
    "simhei": ["SimHei", "Heiti SC", "Noto Sans CJK SC", "Noto Sans SC", "DejaVu Sans"],
    "microsoft yahei": ["Microsoft YaHei", "Noto Sans CJK SC", "WenQuanYi Micro Hei", "DejaVu Sans"],
    "微软雅黑": ["Microsoft YaHei", "Noto Sans CJK SC", "WenQuanYi Micro Hei", "DejaVu Sans"],
    "宋体": ["SimSun", "Songti SC", "Noto Serif CJK SC", "DejaVu Serif"],
    "黑体": ["SimHei", "Heiti SC", "Noto Sans CJK SC", "DejaVu Sans"],
}

PREFERRED_FALLBACKS = [
    "Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Sans CJK TC", "Noto Serif CJK SC",
    "Source Han Sans SC", "Source Han Serif SC", "WenQuanYi Zen Hei",
    "WenQuanYi Micro Hei", "Droid Sans Fallback", "Arial Unicode MS",
    "Heiti SC", "PingFang SC", "Hiragino Sans GB", "Songti SC",
    "Noto Sans", "Noto Serif", "DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono",
    "STIXGeneral", "STIX Two Text", "STIX Two Math", "Cambria Math",
    "Noto Sans Math", "Noto Sans Symbols", "Noto Sans Symbols2", "Segoe UI Symbol",
    "Symbola", "FreeSerif", "FreeSans", "Liberation Sans", "Liberation Serif",
    "Liberation Mono", "Carlito", "Caladea", "Nimbus Sans", "Nimbus Roman",
]


def _fm():
    import matplotlib.font_manager as fm
    return fm


def installed_families() -> set[str]:
    if "_set" not in _FAMILY_CACHE:
        fm = _fm()
        _FAMILY_CACHE["_list"] = sorted({f.name for f in fm.fontManager.ttflist})
        _FAMILY_CACHE["_set"] = {n.lower() for n in _FAMILY_CACHE["_list"]}
    return _FAMILY_CACHE["_set"]


def family_installed(name: str) -> bool:
    if not name:
        return False
    if name.lower() in ("sans-serif", "serif", "monospace", "cursive", "fantasy"):
        return True
    return name.lower() in installed_families()


def resolve_family(name: str, prefer_installed: bool = True) -> str | None:
    """Resolve a requested family to an installed one, trying aliases."""
    if not name:
        return None
    if family_installed(name):
        return name
    key = name.strip().lower()
    for cand in FONT_ALIASES.get(key, []):
        if family_installed(cand):
            return cand
    # try removing a foundry suffix and case-insensitive compare
    for known in _FAMILY_CACHE.get("_list", []) if installed_families() else []:
        if known.lower() == key:
            return known
    # last resort: DejaVu Sans if available, else the matplotlib default
    for cand in ("DejaVu Sans", "Arial Unicode MS", "Liberation Sans"):
        if family_installed(cand):
            return cand
    try:
        fm = _fm()
        path = fm.findfont(fm.FontProperties(family=name))
        return Path(path).stem
    except Exception:
        return None


def family_path(name: str) -> str | None:
    if not name:
        return None
    try:
        fm = _fm()
        return fm.findfont(fm.FontProperties(family=name), fallback_to_default=False)
    except Exception:
        return None


def _font_covers(path: str, ch: str) -> bool:
    key = (path, ch)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    ok = False
    try:
        from matplotlib.ft2font import FT2Font
        font = _FONT_CACHE.get(("font", path))
        if font is None:
            font = FT2Font(path)
            _FONT_CACHE[("font", path)] = font
        ok = font.get_char_index(ord(ch)) != 0
    except Exception:
        ok = False
    _FONT_CACHE[key] = ok
    return ok


def _coverage_chars(text: str) -> list[str]:
    # mathtext commands are not literal glyphs; math coverage is checked by the
    # renderer's own missing-glyph warning when the file is saved.
    text = re.sub(r"\$[^$]*\$", "", text)
    out = []
    for ch in text:
        if ch in "\n\r\t ":
            continue
        if ch in ("\u200b", "\u200c", "\u200d", "\ufeff", "\ufe0f"):
            continue
        cat = unicodedata.category(ch)
        if cat in ("Cc", "Cf", "Zl", "Zp", "Zs"):
            continue
        out.append(ch)
    return out


def _find_fallback_family(ch: str, primary_path: str | None, exclude: list[str]) -> str | None:
    installed = installed_families()
    seen = set()
    candidates = []
    for fam in PREFERRED_FALLBACKS:
        if fam.lower() in installed and fam not in exclude:
            candidates.append(fam)
    for fam in _FAMILY_CACHE.get("_list", []):
        if fam.lower() in installed and fam not in exclude and fam not in candidates:
            candidates.append(fam)
    for fam in candidates:
        lf = fam.lower()
        if lf in seen:
            continue
        seen.add(lf)
        p = family_path(fam)
        if not p or (primary_path and p == primary_path):
            continue
        if _font_covers(p, ch):
            return fam
    return None


def _text_artists(fig):
    import matplotlib.text as mtext
    return [t for t in fig.findobj(mtext.Text) if t.get_visible() and t.get_text().strip()]


def _font_path_for_props(props) -> str | None:
    try:
        fm = _fm()
        return fm.findfont(props, fallback_to_default=True)
    except Exception:
        return None


def resolve_fonts(req, fig) -> dict:
    from matplotlib import font_manager as fm  # noqa: F401
    from matplotlib.font_manager import FontProperties

    requested = req.font_family
    font_plan: dict = {
        "requested": requested,
        "requested_families": list(req.font_families),
        "primary": None,
        "substitution": None,
        "fallback_families": [],
        "fallback_for": {},
        "missing_chars": [],
        "missing_details": [],
        "text_count": 0,
        "notes": [],
    }
    primary = None
    if requested:
        primary = resolve_family(requested)
        if primary and primary.lower() != requested.lower():
            font_plan["substitution"] = {"requested": requested, "used": primary}
            font_plan["notes"].append(f"font {requested!r} unavailable; substituted {primary!r}")
        elif not primary:
            font_plan["notes"].append(f"font {requested!r} could not be resolved; left as-is")
        font_plan["primary"] = primary
    primary_path = family_path(primary) if primary else None

    texts = _text_artists(fig)
    font_plan["text_count"] = len(texts)
    fallbacks: list[str] = []
    fallback_for: dict[str, str] = {}

    for t in texts:
        string = t.get_text()
        props = t.get_fontproperties()
        cur_families = list(props.get_family() or [])
        if not requested:
            # use the current primary font of this artist for coverage
            p = _font_path_for_props(props)
            base_families = cur_families
        else:
            p = primary_path
            base_families = [primary] if primary else cur_families
        for ch in _coverage_chars(string):
            if p and _font_covers(p, ch):
                continue
            # already covered by a known fallback family?
            if any(_font_covers(family_path(f) or "", ch) for f in fallbacks):
                continue
            fam = _find_fallback_family(ch, p, exclude=base_families + fallbacks)
            if fam:
                if fam not in fallbacks:
                    fallbacks.append(fam)
                fallback_for.setdefault(ch, fam)
            else:
                if ch not in font_plan["missing_chars"]:
                    font_plan["missing_chars"].append(ch)
                    font_plan["missing_details"].append(
                        {"char": ch, "codepoint": ord(ch),
                         "reason": "no installed font covers this glyph"})

    font_plan["fallback_families"] = fallbacks
    font_plan["fallback_for"] = fallback_for

    # Apply the family decision to every Text artist.  Weight/style/size are
    # preserved by editing a copy of the current FontProperties.
    applied = 0
    for t in texts:
        props = t.get_fontproperties().copy()
        cur = list(props.get_family() or [])
        if requested and primary:
            new = [primary] + [f for f in fallbacks if f not in (primary,)] + [f for f in cur if f not in ([primary] + fallbacks)]
            try:
                if props.get_file() is not None:
                    props.set_file(None)
                props.set_family(new)
                t.set_fontproperties(props)
                applied += 1
            except Exception:
                pass
        elif fallbacks:
            new = cur + [f for f in fallbacks if f not in cur]
            try:
                props.set_family(new)
                t.set_fontproperties(props)
                applied += 1
            except Exception:
                pass
    font_plan["applied_to_texts"] = applied

    # Global default families too: text created during legends/layout draws
    if requested and primary:
        try:
            import matplotlib
            matplotlib.rcParams["font.family"] = [primary] + [f for f in fallbacks if f != primary]
        except Exception:
            pass
    elif fallbacks:
        try:
            import matplotlib
            current = list(matplotlib.rcParams.get("font.family", ["sans-serif"]))
            matplotlib.rcParams["font.family"] = current + [f for f in fallbacks if f not in current]
        except Exception:
            pass
    return font_plan


# --------------------------------------------------------------------------
# layout measurement / repair
# --------------------------------------------------------------------------

def _figure_bbox(fig):
    fig.canvas.draw()
    return fig.bbox


def measure_text_overflow(fig) -> list[dict]:
    _figure_bbox(fig)
    renderer = fig.canvas.get_renderer()
    fb = fig.bbox
    out = []
    for t in _text_artists(fig):
        # Text has clip_on=True by default but no clip box/path, so only skip
        # artists that are explicitly clipped to an axes/box.
        try:
            if t.get_clip_box() is not None or t.get_clip_path() is not None:
                continue
            bb = t.get_window_extent(renderer)
        except Exception:
            continue
        sides = {
            "left": max(0.0, fb.x0 - bb.x0),
            "right": max(0.0, bb.x1 - fb.x1),
            "bottom": max(0.0, fb.y0 - bb.y0),
            "top": max(0.0, bb.y1 - fb.y1),
        }
        if max(sides.values()) > 0.6:
            out.append({
                "text": t.get_text()[:90],
                "fontsize": float(t.get_fontsize()),
                "bbox": [round(float(bb.x0), 2), round(float(bb.y0), 2),
                         round(float(bb.x1), 2), round(float(bb.y1), 2)],
                "overflow_px": {k: round(v, 2) for k, v in sides.items() if v > 0},
            })
    return out


def _overflow_amount(items: list[dict]) -> float:
    return sum(sum(i["overflow_px"].values()) for i in items)


def _wrap_text_object(t) -> bool:
    s = t.get_text()
    if len(s) < 18 or " " not in s or "\n" in s or "$" in s:
        return False
    rot = int(round(float(t.get_rotation()))) % 360
    if rot not in (0, 90, 270):
        return False
    try:
        bb = t.get_window_extent(t.figure.canvas.get_renderer())
        fb = t.figure.bbox
        before = None
        fig_w, fig_h = fb.width, fb.height
        if rot in (0, 180):
            available = fig_w * 0.96
            if bb.width <= available:
                return False
            ratio = available / max(bb.width, 1.0)
            width = max(8, int(len(s) * ratio))
        else:
            available = fig_h * 0.96
            if bb.height <= available:
                return False
            ratio = available / max(bb.height, 1.0)
            width = max(8, int(len(s) * ratio))
        wrapped = textwrap.wrap(s, width=width, break_long_words=False, break_on_hyphens=False)
        if len(wrapped) < 2:
            return False
        t.set_text("\n".join(wrapped))
        return True
    except Exception:
        return False


def _clamp_figure_text(fig, t) -> bool:
    if t.axes is not None:
        return False
    try:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        fb = fig.bbox
        bb = t.get_window_extent(renderer)
        x, y = t.get_position()
        changed = False
        if bb.x0 < fb.x0:
            x += (fb.x0 - bb.x0) / fb.width
            changed = True
        if bb.x1 > fb.x1:
            x -= (bb.x1 - fb.x1) / fb.width
            changed = True
        if bb.y0 < fb.y0:
            y += (fb.y0 - bb.y0) / fb.height
            changed = True
        if bb.y1 > fb.y1:
            y -= (bb.y1 - fb.y1) / fb.height
            changed = True
        if changed:
            t.set_position((x, y))
        return changed
    except Exception:
        return False


def fit_layout(fig) -> dict:
    import matplotlib

    info = {
        "methods": [],
        "overflow_before": measure_text_overflow(fig),
        "overflow_after": [],
        "fit": None,
        "engine_before": None,
        "shrunk": 0,
        "wrapped": 0,
        "clamped": 0,
    }
    info["engine_before"] = type(fig.get_layout_engine()).__name__ if fig.get_layout_engine() else None
    sig = lambda: (len(measure_text_overflow(fig)), _overflow_amount(measure_text_overflow(fig)))
    if not info["overflow_before"]:
        info["overflow_after"] = []
        return info

    # 1) constrained layout (revert if it does not reduce the overflow)
    if fig.axes:
        prev_engine = fig.get_layout_engine()
        prev_pos = [ax.get_position(original=True).frozen() for ax in fig.axes]
        try:
            fig.set_layout_engine("constrained")
            fig.canvas.draw()
            after = measure_text_overflow(fig)
            if len(after) < len(info["overflow_before"]) or _overflow_amount(after) < _overflow_amount(info["overflow_before"]) - 0.5:
                info["methods"].append("constrained_layout")
                info["overflow_before"] = after
            else:
                fig.set_layout_engine(prev_engine)
                for ax, pos in zip(fig.axes, prev_pos):
                    ax.set_position(pos, which="both")
                fig.canvas.draw()
        except Exception as exc:
            info["methods"].append(f"constrained_layout_failed:{type(exc).__name__}")
            try:
                fig.set_layout_engine(prev_engine)
                for ax, pos in zip(fig.axes, prev_pos):
                    ax.set_position(pos, which="both")
                fig.canvas.draw()
            except Exception:
                pass

    # 2) wrap long horizontal/vertical labels that are wider than the canvas
    cur = measure_text_overflow(fig)
    if cur:
        before_amt = _overflow_amount(cur)
        for t in _text_artists(fig):
            try:
                if _wrap_text_object(t):
                    info["wrapped"] += 1
            except Exception:
                pass
        fig.canvas.draw()
        after = measure_text_overflow(fig)
        if _overflow_amount(after) > before_amt + 1.0:
            # revert wrapping by undoing newlines is not reliable; keep only when it helped
            pass
        else:
            info["methods"].append("wrap_long_labels")

    # 3) shrink overflowing text, bounded to 5 pt, until the overflow clears
    for _ in range(32):
        cur = measure_text_overflow(fig)
        if not cur:
            break
        changed = False
        for t in _text_artists(fig):
            try:
                bb_over = False
                # cheap check: is this text in the overflow set?
                renderer = fig.canvas.get_renderer()
                fb = fig.bbox
                bb = t.get_window_extent(renderer)
                if bb.x0 < fb.x0 - 0.6 or bb.y0 < fb.y0 - 0.6 or bb.x1 > fb.x1 + 0.6 or bb.y1 > fb.y1 + 0.6:
                    if t.get_clip_box() is not None or t.get_clip_path() is not None:
                        continue
                    size = float(t.get_fontsize())
                    if size > 5.05:
                        t.set_fontsize(max(5.0, size * 0.93))
                        info["shrunk"] += 1
                        changed = True
            except Exception:
                pass
        if not changed:
            break
        fig.canvas.draw()
    if info["shrunk"]:
        info["methods"].append(f"shrink_text_x{info['shrunk']}")

    # 4) move figure-level text inside the canvas
    cur = measure_text_overflow(fig)
    if cur:
        for t in _text_artists(fig):
            try:
                if _clamp_figure_text(fig, t):
                    info["clamped"] += 1
            except Exception:
                pass
        if info["clamped"]:
            fig.canvas.draw()
            info["methods"].append(f"clamp_figure_text_x{info['clamped']}")

    # 5) last resort: let the save path use a tight bbox and scale the content
    #    into the requested page.  This preserves all content but changes its
    #    relative size; the preflight records that it was used.
    cur = measure_text_overflow(fig)
    info["overflow_after"] = cur
    if cur:
        info["fit"] = "tight"
        info["methods"].append("tight_bbox_scale_pending")
    return info


# --------------------------------------------------------------------------
# line widths
# --------------------------------------------------------------------------

def enforce_linewidth(fig, minimum_pt: float | None) -> dict:
    from matplotlib.collections import Collection
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    info = {"required_min_pt": minimum_pt, "changed": 0, "min_before": None,
            "min_after": None, "artists": 0}
    widths: list[float] = []
    if minimum_pt:
        for artist in fig.findobj(Line2D):
            try:
                if not artist.get_visible():
                    continue
                lw = float(artist.get_linewidth())
                if lw > 0:
                    widths.append(lw)
                    if lw < minimum_pt - 1e-9:
                        artist.set_linewidth(minimum_pt)
                        info["changed"] += 1
                mew = float(artist.get_markeredgewidth() or 0)
                if mew > 0:
                    widths.append(mew)
                    if mew < minimum_pt - 1e-9:
                        artist.set_markeredgewidth(minimum_pt)
                        info["changed"] += 1
            except Exception:
                pass
        for artist in fig.findobj(Patch):
            try:
                if not artist.get_visible():
                    continue
                lw = float(artist.get_linewidth())
                if lw > 0:
                    widths.append(lw)
                    if lw < minimum_pt - 1e-9:
                        artist.set_linewidth(minimum_pt)
                        info["changed"] += 1
            except Exception:
                pass
        for artist in fig.findobj(Collection):
            try:
                if not artist.get_visible():
                    continue
                lws = artist.get_linewidths()
                if lws is None:
                    continue
                arr = [float(x) for x in list(lws)]
                if not arr:
                    continue
                visible = [x for x in arr if x > 0]
                widths.extend(visible)
                if any(0 < x < minimum_pt - 1e-9 for x in arr):
                    new = [minimum_pt if 0 < x < minimum_pt - 1e-9 else x for x in arr]
                    artist.set_linewidths(new)
                    info["changed"] += 1
            except Exception:
                pass
    else:
        # report the current minimum positive width even when not required
        for artist in fig.findobj(Line2D):
            try:
                if artist.get_visible():
                    lw = float(artist.get_linewidth())
                    if lw > 0:
                        widths.append(lw)
                    mew = float(artist.get_markeredgewidth() or 0)
                    if mew > 0:
                        widths.append(mew)
            except Exception:
                pass
        for artist in fig.findobj(Patch):
            try:
                if artist.get_visible():
                    lw = float(artist.get_linewidth())
                    if lw > 0:
                        widths.append(lw)
            except Exception:
                pass
    if widths:
        info["min_before"] = min(widths)
    # compute after
    widths2 = []
    for artist in fig.findobj(Line2D):
        try:
            if artist.get_visible():
                lw = float(artist.get_linewidth())
                if lw > 0:
                    widths2.append(lw)
                mew = float(artist.get_markeredgewidth() or 0)
                if mew > 0:
                    widths2.append(mew)
        except Exception:
            pass
    for artist in fig.findobj(Patch):
        try:
            if artist.get_visible():
                lw = float(artist.get_linewidth())
                if lw > 0:
                    widths2.append(lw)
        except Exception:
            pass
    for artist in fig.findobj(Collection):
        try:
            if artist.get_visible():
                widths2.extend(float(x) for x in list(artist.get_linewidths() or []) if float(x) > 0)
        except Exception:
            pass
    if widths2:
        info["min_after"] = min(widths2)
    info["artists"] = len(widths2)
    return info


def prepare_figure(fig, req, plan, font_plan, work_dir) -> dict:
    import matplotlib
    import matplotlib.pyplot as plt  # noqa: F401

    info = {"lines": None, "layout": None, "background": None, "size_set": False}
    # the figure size requested by the requirements is authoritative
    if plan.get("render_width_in") and plan.get("render_height_in"):
        try:
            fig.set_size_inches(plan["render_width_in"], plan["render_height_in"], forward=True)
            info["size_set"] = True
        except Exception:
            pass
    # work at a modest dpi while measuring; the final save passes the real dpi
    try:
        fig.set_dpi(100)
    except Exception:
        pass

    # background / transparency
    try:
        if plan.get("transparent"):
            fig.patch.set_alpha(0.0)
            info["background"] = "transparent"
        else:
            fig.patch.set_alpha(1.0)
            if plan.get("background"):
                fig.patch.set_facecolor(plan["background"])
                info["background"] = plan["background"]
            else:
                fc = fig.patch.get_facecolor()
                if fc is None or (len(fc) == 4 and fc[3] < 0.999) or (len(fc) == 3):
                    fig.patch.set_facecolor("white")
                info["background"] = "figure facecolor (opaque)"
    except Exception:
        pass

    # enforce fonts before layout, because glyph metrics affect wrapping
    if font_plan.get("primary"):
        try:
            matplotlib.rcParams["font.family"] = [font_plan["primary"]] + [
                f for f in font_plan.get("fallback_families", []) if f != font_plan["primary"]]
        except Exception:
            pass
    info["lines"] = enforce_linewidth(fig, plan.get("min_linewidth_pt"))
    info["layout"] = fit_layout(fig)
    return info


# --------------------------------------------------------------------------
# export + colour handling
# --------------------------------------------------------------------------

def _tiff_compression(mode: str, requested: str | None) -> list[str]:
    if requested:
        mapping = {
            "LZW": ["tiff_lzw"],
            "DEFLATE": ["tiff_adobe_deflate", "tiff_deflate"],
            "ZIP": ["tiff_adobe_deflate", "tiff_deflate"],
            "FLATE": ["tiff_adobe_deflate", "tiff_deflate"],
            "ADOBE_DEFLATE": ["tiff_adobe_deflate", "tiff_deflate"],
            "PACKBITS": ["packbits"],
            "JPEG": ["tiff_jpeg", "jpeg"],
            "JPEG2000": ["jpeg2000"],
            "GROUP4": ["group4"],
            "CCITT": ["group4"],
            "NONE": ["raw"],
            "RAW": ["raw"],
            "UNCOMPRESSED": ["raw"],
        }
        return mapping.get(requested, [requested.lower()])
    if mode == "1":
        return ["group4", "packbits", "tiff_lzw"]
    return ["tiff_adobe_deflate", "tiff_lzw", "packbits"]


def _flatten(img, background: str = "white"):
    from PIL import Image
    if img.mode in ("RGBA", "LA", "PA"):
        rgba = img.convert("RGBA")
        try:
            from PIL import ImageColor
            col = ImageColor.getrgb(background)
        except Exception:
            col = (255, 255, 255)
        bg = Image.new("RGBA", rgba.size, tuple(col) + (255,))
        return Image.alpha_composite(bg, rgba).convert("RGB")
    if img.mode == "P" and "transparency" in img.info:
        return _flatten(img.convert("RGBA"), background)
    return img.convert("RGB") if img.mode not in ("RGB", "CMYK", "L", "1") else img


def _apply_tiff_color(img, plan, background="white"):
    from PIL import Image
    mode = plan.get("color_mode")
    transparent = bool(plan.get("transparent"))
    if mode == "RGBA":
        return img.convert("RGBA")
    if mode == "CMYK":
        flat = _flatten(img, background)
        return flat.convert("CMYK")
    if mode == "GRAYSCALE":
        flat = _flatten(img, background)
        if transparent:
            return flat.convert("LA")
        return flat.convert("L")
    if mode == "BITMAP":
        flat = _flatten(img, background)
        return flat.convert("1")
    # RGB
    if transparent:
        return img.convert("RGBA")
    return _flatten(img, background)


def _save_tiff_file(img, path: Path, dpi: float, compressions: list[str]) -> tuple[str | None, Exception | None]:
    last_err = None
    for comp in compressions:
        try:
            kwargs = {"format": "TIFF", "dpi": (dpi, dpi), "compression": comp}
            try:
                img.save(path, optimize=True, **kwargs)
            except TypeError:
                img.save(path, **kwargs)
            return comp, None
        except Exception as exc:
            last_err = exc
    return None, last_err


def _fit_raster(img, target_px, transparent: bool, background: str):
    from PIL import Image
    tw, th = int(target_px[0]), int(target_px[1])
    iw, ih = img.size
    if iw <= 0 or ih <= 0 or tw <= 0 or th <= 0:
        return img
    scale = min(tw / iw, th / ih)
    nw, nh = max(1, int(round(iw * scale))), max(1, int(round(ih * scale)))
    resized = img.resize((nw, nh), Image.LANCZOS)
    if transparent:
        canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        resized = resized.convert("RGBA")
    else:
        try:
            from PIL import ImageColor
            col = ImageColor.getrgb(background)
        except Exception:
            col = (255, 255, 255)
        canvas = Image.new("RGB", (tw, th), col)
        resized = resized.convert("RGB")
    canvas.paste(resized, ((tw - nw) // 2, (th - nh) // 2))
    return canvas


def add_tight_background(fig, color: str = "white", pad: float = 0.005,
                         target_aspect: float | None = None) -> str | None:
    """Make the expanded tight-bbox canvas opaque when transparency is false.

    bbox_inches='tight' enlarges the saved canvas beyond the original figure
    patch, so the added margin would otherwise be transparent.  A z-order
    figure-level rectangle covering the current tight bbox keeps that margin
    opaque without changing the content scale.
    """
    try:
        from matplotlib.patches import Rectangle
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        tb = fig.get_tightbbox(renderer)  # inches
        if tb is None:
            return None
        x0, y0, x1, y1 = float(tb.x0), float(tb.y0), float(tb.x1), float(tb.y1)
        # Expand the tight canvas to the target aspect ratio so the final
        # fit does not introduce transparent letterbox margins.
        if target_aspect and (x1 - x0) > 0 and (y1 - y0) > 0:
            w, h = x1 - x0, y1 - y0
            if w / h < target_aspect:
                nw = h * target_aspect
                x0 -= (nw - w) / 2.0
                x1 += (nw - w) / 2.0
            elif w / h > target_aspect:
                nh = w / target_aspect
                y0 -= (nh - h) / 2.0
                y1 += (nh - h) / 2.0
        x0 -= pad
        y0 -= pad
        x1 += pad
        y1 += pad
        fw, fh = [float(x) for x in fig.get_size_inches()]
        rect = Rectangle((x0 / fw, y0 / fh), (x1 - x0) / fw, (y1 - y0) / fh,
                         transform=fig.transFigure, facecolor=color,
                         edgecolor="none", linewidth=0, zorder=-1000, clip_on=False)
        fig.add_artist(rect)
        fig.canvas.draw()
        return "added opaque background rectangle over the tight bbox"
    except Exception as exc:
        return f"background rectangle failed: {type(exc).__name__}: {exc}"


def save_tiff(fig, req, plan, work_dir: str | Path) -> dict:
    from PIL import Image

    work = Path(work_dir)
    temp = work / "raw_figure.tiff"
    result = {"path": plan["output_path"], "raw": str(temp), "fit": None,
              "compression": None, "color_mode": None, "error": None,
              "warnings": [], "attempts": []}
    try:
        if plan.get("_fit") == "tight" and not plan.get("transparent"):
            aspect = None
            if plan.get("expected_px"):
                try:
                    aspect = plan["expected_px"][0] / plan["expected_px"][1]
                except Exception:
                    aspect = None
            result["background_patch"] = add_tight_background(
                fig, plan.get("background") or "white", target_aspect=aspect)
        fig.savefig(temp, format="tiff", dpi=plan["dpi"],
                    transparent=bool(plan.get("transparent")),
                    facecolor=("none" if plan.get("transparent") else "auto"),
                    bbox_inches=("tight" if plan.get("_fit") == "tight" else None))
        img = Image.open(temp)
        img.load()
        fit = plan.get("_fit")
        if fit == "tight" and plan.get("expected_px"):
            img = _fit_raster(img, plan["expected_px"], bool(plan.get("transparent")),
                              plan.get("background") or "white")
            result["fit"] = "tight_bbox_scale"
        else:
            # if the pixel dimensions are not exactly the requested rounded
            # target (rare), do not silently resample unless a fit was needed.
            pass
        tmode = _apply_tiff_color(img, plan, plan.get("background") or "white")
        result["color_mode"] = tmode.mode
        out = Path(plan["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        comps = _tiff_compression(tmode.mode, plan.get("compression"))
        best = None
        for comp in comps:
            trial = work / f"trial_{comp}.tiff"
            used, err = _save_tiff_file(tmode, trial, plan["dpi"], [comp])
            if used is None:
                result["attempts"].append({"compression": comp, "error": str(err)})
                continue
            size = trial.stat().st_size
            result["attempts"].append({"compression": comp, "bytes": size})
            if best is None or size < best[0]:
                best = (size, comp, trial)
            if plan.get("compression"):
                # explicit compression: do not pick a different algorithm
                best = (size, comp, trial)
                break
            if plan.get("max_file_size_bytes") and size <= plan["max_file_size_bytes"]:
                best = (size, comp, trial)
                break
        if best is None:
            result["error"] = "could not write a TIFF with any permitted compression"
            return result
        size, comp, trial = best
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(trial, out)
        result["compression"] = comp
        result["bytes"] = out.stat().st_size
        result["path"] = str(out)
        return result
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result


def _gs() -> str | None:
    return shutil.which("gs")


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as exc:
        return 127, f"{type(exc).__name__}: {exc}"


def _gs_pdf(src: Path, dst: Path, width_pt: float | None = None,
            height_pt: float | None = None, color_mode: str | None = None,
            fit: bool = False, share: bool = False) -> tuple[bool, str]:
    gs = _gs()
    if not gs:
        return False, "ghostscript not available"
    cmd = [gs, "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite",
           "-dCompatibilityLevel=1.7", "-dEmbedAllFonts=true", "-dSubsetFonts=true",
           "-dCompressFonts=true", "-dDetectDuplicateImages=true",
           "-dDownsampleColorImages=false", "-dDownsampleGrayImages=false",
           "-dDownsampleMonoImages=false", "-dAutoFilterColorImages=false",
           "-dAutoFilterGrayImages=false", "-dColorImageFilter=/FlateEncode",
           "-dGrayImageFilter=/FlateEncode", f"-sOutputFile={dst}"]
    if fit and width_pt and height_pt:
        cmd += ["-dFIXEDMEDIA", f"-dDEVICEWIDTHPOINTS={width_pt}",
                f"-dDEVICEHEIGHTPOINTS={height_pt}", "-dPDFFitPage"]
    if color_mode == "CMYK":
        cmd += ["-sColorConversionStrategy=CMYK", "-dProcessColorModel=/DeviceCMYK"]
    elif color_mode == "GRAYSCALE":
        cmd += ["-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray"]
    cmd.append(str(src))
    rc, out = _run(cmd)
    return rc == 0 and dst.exists(), out


def _ps_header_to_eps(src: Path, dst: Path) -> tuple[bool, str]:
    """Ghostscript ps2write output with correct page size -> EPSF header."""
    try:
        text = src.read_text(encoding="latin-1", errors="replace")
        if text.startswith("%!PS-Adobe-3.0"):
            text = text.replace("%!PS-Adobe-3.0", "%!PS-Adobe-3.0 EPSF-3.0", 1)
        elif text.startswith("%!PS-Adobe-"):
            text = re.sub(r"^%!PS-Adobe-[0-9.]+", "%!PS-Adobe-3.0 EPSF-3.0", text, count=1)
        else:
            return False, "ps2write output lacks a DSC header"
        lines = []
        for line in text.splitlines():
            if line.startswith("%%Pages:") or line.startswith("%%Page:"):
                continue
            lines.append(line)
        dst.write_text("\n".join(lines) + "\n", encoding="latin-1", errors="replace")
        return True, ""
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def _gs_eps(src: Path, dst: Path, color_mode: str | None = None,
            width_pt: float | None = None, height_pt: float | None = None,
            fit: bool = False) -> tuple[bool, str]:
    """EPS -> (ps2write) -> EPSF, optionally recolouring and fitting."""
    gs = _gs()
    if not gs:
        return False, "ghostscript not available"
    tmpdir = Path(tempfile.mkdtemp(prefix="gs_eps_"))
    try:
        as_pdf = tmpdir / "in.pdf"
        read = [gs, "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite",
                "-dEPSCrop", "-sOutputFile=" + str(as_pdf)]
        if color_mode == "CMYK":
            read += ["-sColorConversionStrategy=CMYK", "-dProcessColorModel=/DeviceCMYK"]
        elif color_mode == "GRAYSCALE":
            read += ["-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray"]
        read.append(str(src))
        rc, out = _run(read)
        if rc != 0 or not as_pdf.exists():
            return False, f"EPS->PDF failed: {out[-400:]}"
        ps = tmpdir / "out.ps"
        write = [gs, "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=ps2write",
                 "-sOutputFile=" + str(ps)]
        if fit and width_pt and height_pt:
            write += ["-dFIXEDMEDIA", f"-dDEVICEWIDTHPOINTS={width_pt}",
                      f"-dDEVICEHEIGHTPOINTS={height_pt}", "-dPDFFitPage"]
        write.append(str(as_pdf))
        rc, out = _run(write)
        if rc != 0 or not ps.exists():
            return False, f"PDF->PS failed: {out[-400:]}"
        ok, msg = _ps_header_to_eps(ps, dst)
        return ok, msg
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def eps_recolor(src: str | Path, dst: str | Path, mode: str) -> tuple[bool, str]:
    """Convert vector EPS colour operators without changing the page size.

    Ghostscript's eps2write/ps2write round the BoundingBox to integer points and
    restructure fonts; substituting the colour operators keeps the exact page
    box, embedded Type 3 fonts and line widths.  Raster colorimage data is left
    untouched and is reported by the artifact measurement if it remains RGB.
    """
    try:
        text = Path(src).read_text(encoding="latin-1", errors="replace")
        def repl(m):
            try:
                r, g, b = [float(x) for x in m.groups()]
            except Exception:
                return m.group(0)
            if mode == "GRAYSCALE":
                y = 0.299 * r + 0.587 * g + 0.114 * b
                return f"{y:.6f} setgray"
            # simple monotonic RGB -> process CMYK (no ICC); K = 1 - max(R,G,B)
            k = 1.0 - max(r, g, b)
            if k >= 0.999999:
                c = mm = yy = 0.0
                k = 1.0
            else:
                inv = 1.0 - k
                c = (1.0 - r - k) / inv if inv > 1e-12 else 0.0
                mm = (1.0 - g - k) / inv if inv > 1e-12 else 0.0
                yy = (1.0 - b - k) / inv if inv > 1e-12 else 0.0
            c = min(1.0, max(0.0, c)); mm = min(1.0, max(0.0, mm))
            yy = min(1.0, max(0.0, yy)); k = min(1.0, max(0.0, k))
            return f"{c:.6f} {mm:.6f} {yy:.6f} {k:.6f} setcmykcolor"
        new = re.sub(r"(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+setrgbcolor", repl, text)
        if "setcmykcolor" in new or "setgray" in new:
            tmp = Path(dst).with_suffix(Path(dst).suffix + ".tmp")
            tmp.write_text(new, encoding="latin-1", errors="replace")
            tmp.replace(dst)
            return True, f"vector RGB colour operators converted to {mode}; raster colorimage data (if any) unchanged"
        return False, "no setrgbcolor operator found to convert"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def eps_fit_wrapper(src: str | Path, dst: str | Path, target_w: float, target_h: float,
                    transparent: bool, background: str = "white") -> tuple[bool, str]:
    """Scale a tight-bbox Matplotlib EPS into the exact target page as EPS.

    Ghostscript's ps2write rounds the page box to integer points and rebuilds
    fonts; wrapping the original Prolog + body in a PostScript scale keeps the
    original Type 3 fonts, vector operators, colours and page dimensions.
    """
    try:
        text = Path(src).read_text(encoding="latin-1", errors="replace")
        m = re.search(r"%%HiResBoundingBox:\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", text)
        if not m:
            m = re.search(r"%%BoundingBox:\s*(-?\d+)\s+(-?\d+)\s*(-?\d+)\s*(-?\d+)", text)
        if not m:
            return False, "source EPS has no bounding box"
        x0, y0, x1, y1 = [float(v) for v in m.groups()]
        w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0:
            return False, "source EPS bounding box is empty"
        idx = text.find("%%EndProlog")
        if idx < 0:
            idx = text.find("%%EndSetup")
        if idx < 0:
            return False, "source EPS has no EndProlog/EndSetup"
        endline = text.find("\n", idx)
        if endline < 0:
            endline = len(text)
        head = text[:endline + 1]
        rest = text[endline + 1:]
        # replace the DSC page box with the exact target page
        bbp = re.compile(r"(?m)^%%BoundingBox:.*$")
        hbp = re.compile(r"(?m)^%%HiResBoundingBox:.*$")
        head = bbp.sub(f"%%BoundingBox: 0 0 {int(math.ceil(target_w))} {int(math.ceil(target_h))}", head)
        if hbp.search(head):
            head = hbp.sub(f"%%HiResBoundingBox: 0 0 {target_w:.6f} {target_h:.6f}", head)
        else:
            head += f"%%HiResBoundingBox: 0 0 {target_w:.6f} {target_h:.6f}\n"
        # remove the final showpage from the body; everything after it is trailer
        show = list(re.finditer(r"(?m)^\s*showpage\s*$", rest))
        if not show:
            return False, "source EPS has no showpage"
        last = show[-1]
        content = rest[:last.start()]
        tail = rest[last.end():]
        s = min(target_w / w, target_h / h)
        tx_final = (target_w - s * w) / 2.0 - s * x0
        ty_final = (target_h - s * h) / 2.0 - s * y0
        tx_user = tx_final / s
        ty_user = ty_final / s
        bg = ""
        if not transparent:
            try:
                import matplotlib.colors as mcolors
                r, g, b = mcolors.to_rgb(background or "white")
                bg = f"{r:.6f} {g:.6f} {b:.6f} setrgbcolor\n"
            except Exception:
                bg = "1 setgray\n"
            bg += (f"newpath 0 0 moveto {target_w:.6f} 0 lineto "
                   f"{target_w:.6f} {target_h:.6f} lineto 0 {target_h:.6f} lineto "
                   "closepath fill\n")
        out = head
        out += f"% skill-transparent: {'true' if transparent else 'false'}\n"
        out += f"% skill-fit-scale: {s:.9f}\n"
        out += bg
        out += "gsave\n"
        out += f"{s:.9f} {s:.9f} scale\n"
        out += f"{tx_user:.9f} {ty_user:.9f} translate\n"
        out += content
        out += "\ngrestore\nshowpage\n"
        out += tail
        Path(dst).write_text(out, encoding="latin-1", errors="replace")
        return True, f"wrapped EPS into {target_w:.4f} x {target_h:.4f} pt (scale {s:.6f})"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def save_vector(fig, req, plan, work_dir: str | Path) -> dict:
    work = Path(work_dir)
    fmt = plan["format"]
    ext = "pdf" if fmt == "PDF" else "eps"
    temp = work / f"raw_figure.{ext}"
    result = {"path": plan["output_path"], "raw": str(temp), "fit": None,
              "color_conversion": None, "error": None, "warnings": [],
              "fit_requested": plan.get("_fit") == "tight", "attempts": []}
    try:
        # rcParams that make vector output self-contained and compact
        import matplotlib
        if req.font_type:
            ft = str(req.font_type).lower()
            if "3" in ft:
                matplotlib.rcParams["pdf.fonttype"] = 3
                matplotlib.rcParams["ps.fonttype"] = 3
            elif "42" in ft or "truetype" in ft:
                matplotlib.rcParams["pdf.fonttype"] = 42
                matplotlib.rcParams["ps.fonttype"] = 42
            else:
                matplotlib.rcParams["pdf.fonttype"] = 42
                matplotlib.rcParams["ps.fonttype"] = 3
        else:
            matplotlib.rcParams["pdf.fonttype"] = 42
            matplotlib.rcParams["ps.fonttype"] = 3
        matplotlib.rcParams["pdf.use14corefonts"] = False
        matplotlib.rcParams["ps.useafm"] = False
        comp = plan.get("compression")
        if fmt == "PDF":
            if comp in ("NONE", "RAW", "UNCOMPRESSED"):
                matplotlib.rcParams["pdf.compression"] = 0
            elif comp in ("DEFLATE", "FLATE", "ZIP", "ADOBE_DEFLATE"):
                matplotlib.rcParams["pdf.compression"] = 9
            else:
                matplotlib.rcParams["pdf.compression"] = 9
        if result["fit_requested"] and not plan.get("transparent"):
            aspect = None
            if plan.get("page_pt"):
                try:
                    aspect = plan["page_pt"][0] / plan["page_pt"][1]
                except Exception:
                    aspect = None
            result["background_patch"] = add_tight_background(
                fig, plan.get("background") or "white", target_aspect=aspect)
        fig.savefig(
            temp, format=ext, dpi=plan["dpi"],
            transparent=bool(plan.get("transparent")),
            facecolor=("none" if plan.get("transparent") else "auto"),
            bbox_inches=("tight" if result["fit_requested"] else None),
            pad_inches=0.0 if result["fit_requested"] else None,
            metadata=({"Title": req.case_id, "Creator": SKILL_NAME, "Producer": SKILL_NAME}
                      if fmt == "PDF" else None),
        )
        if not temp.exists() or temp.stat().st_size == 0:
            result["error"] = "matplotlib produced no vector output"
            return result

        out = Path(plan["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)

        need_color = plan.get("color_mode") in ("CMYK", "GRAYSCALE") and fmt in ("PDF", "EPS")
        need_fit = bool(plan.get("_fit") == "tight" and plan.get("page_pt"))

        if fmt == "PDF":
            use_gs = need_color or need_fit
            if use_gs:
                if not _gs():
                    result["attempts"].append({"ghostscript": "unavailable",
                                               "needed_for": "color/fit"})
                    shutil.copyfile(temp, out)
                    result["fit"] = "unavailable"
                    result["error"] = "color conversion/page fit requested but ghostscript is unavailable"
                    return result
                ok, msg = _gs_pdf(temp, out,
                                  width_pt=(plan["page_pt"][0] if need_fit else None),
                                  height_pt=(plan["page_pt"][1] if need_fit else None),
                                  color_mode=(plan.get("color_mode") if need_color else None),
                                  fit=need_fit)
                result["attempts"].append({"ghostscript": "pdfwrite", "ok": ok, "msg": msg[-500:]})
                if not ok:
                    shutil.copyfile(temp, out)
                    result["error"] = f"ghostscript conversion failed: {msg[-300:]}"
                    return result
                result["fit"] = "tight_bbox_scale" if need_fit else None
                result["color_conversion"] = plan.get("color_mode") if need_color else None
            else:
                shutil.copyfile(temp, out)
        else:  # EPS
            if need_fit:
                ok, msg = eps_fit_wrapper(
                    temp, out, float(plan["page_pt"][0]), float(plan["page_pt"][1]),
                    bool(plan.get("transparent")), plan.get("background") or "white")
                result["attempts"].append({"eps_fit_wrapper": {"ok": ok, "msg": msg[-500:]}})
                if not ok:
                    # fall back to ghostscript if available
                    if _gs():
                        ok2, msg2 = _gs_eps(temp, out, color_mode=None,
                                           width_pt=plan["page_pt"][0],
                                           height_pt=plan["page_pt"][1], fit=True)
                        result["attempts"].append({"ghostscript": "ps2write-fit", "ok": ok2, "msg": msg2[-500:]})
                        if ok2:
                            result["fit"] = "tight_bbox_scale"
                        else:
                            shutil.copyfile(temp, out)
                            result["error"] = f"EPS fit failed: {msg}; {msg2[-300:]}"
                    else:
                        shutil.copyfile(temp, out)
                        result["fit"] = "unavailable"
                        result["error"] = f"EPS fit failed and ghostscript unavailable: {msg}"
                else:
                    result["fit"] = "tight_bbox_scale"
            else:
                shutil.copyfile(temp, out)
            if need_color and out.exists():
                okc, msgc = eps_recolor(out, out, plan.get("color_mode"))
                result["attempts"].append({"eps_color_substitution": plan.get("color_mode"),
                                           "ok": okc, "msg": msgc[-500:]})
                if okc:
                    result["color_conversion"] = plan.get("color_mode")
                else:
                    result["error"] = ((result.get("error") + "; ") if result.get("error") else "") + \
                        f"EPS colour substitution failed: {msgc[-300:]}"
        result["path"] = str(out)
        result["bytes"] = out.stat().st_size
        return result
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
