"""Figure studio for the render-fidelity gate.

Two layout policies are supported:

* ``tight``  - keep the relative typography and scale the whole tight bbox into
  the requested page (the default for this direction);
* ``shrink`` - reduce only the overflowing text, then fit only if still needed.

The studio also exports the finished figure and produces the reference render
that the gate compares the real file against.  It never invents crops or
content.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import sys
import textwrap
from pathlib import Path

import specmap


PROBE_DPI = 96.0
SKILL_NAME = "render-fidelity-gate"
VERSION = "1.0.0"


def configure(work: str | Path) -> None:
    work = Path(work)
    cfg = work / ".mplconfig"
    cfg.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cfg))
    os.environ.setdefault("MPLBACKEND", "Agg")
    try:
        import matplotlib
        matplotlib.use("Agg", force=True)
    except Exception:
        pass


def load_figure(script: str | Path, work: str | Path):
    configure(work)
    import matplotlib
    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure
    import importlib.util

    p = Path(script).resolve()
    info = {"script": str(p), "error": None, "method": None, "fallbacks": []}
    plt.close("all")
    sys.path.insert(0, str(p.parent))
    cwd = os.getcwd()
    try:
        os.chdir(p.parent)
        name = "gate_plot_" + re.sub(r"[^a-zA-Z0-9]", "_", p.stem) + "_" + str(abs(hash(str(p))) % 10**8)
        spec = importlib.util.spec_from_file_location(name, p)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot import plot script")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        fn = getattr(mod, "make_figure", None)
        fig = fn() if callable(fn) else None
        if callable(fn):
            info["method"] = "make_figure()"
        if fig is None:
            for v in vars(mod).values():
                if isinstance(v, Figure):
                    fig = v
                    info["method"] = "module-level Figure fallback"
                    info["fallbacks"].append("make_figure() absent/None; used a module-level Figure")
                    break
        if fig is None and plt.get_fignums():
            fig = plt.gcf()
            info["method"] = "pyplot current figure fallback"
            info["fallbacks"].append("used the current pyplot figure")
        if isinstance(fig, (list, tuple)):
            figs = [x for x in fig if isinstance(x, Figure)]
            if figs:
                fig = figs[0]
                info["fallbacks"].append("make_figure() returned several figures; used the first")
        if fig is not None and not (hasattr(fig, "savefig") and hasattr(fig, "get_size_inches")):
            info["error"] = f"make_figure() returned {type(fig).__name__}, not a Figure"
            fig = None
        if fig is None and info["error"] is None:
            info["error"] = "make_figure() was not found and no module-level/pyplot Figure exists"
        return fig, info
    except Exception as exc:
        info["error"] = f"{type(exc).__name__}: {exc}"
        return None, info
    finally:
        os.chdir(cwd)


# ---------------------------------------------------------------------------
# fonts
# ---------------------------------------------------------------------------

_PREFERRED = [
    "Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Serif CJK SC", "Source Han Sans SC",
    "Source Han Serif SC", "WenQuanYi Zen Hei", "WenQuanYi Micro Hei",
    "Droid Sans Fallback", "Arial Unicode MS", "Heiti SC", "PingFang SC",
    "Hiragino Sans GB", "Songti SC", "Noto Sans", "Noto Serif", "DejaVu Sans",
    "DejaVu Serif", "DejaVu Sans Mono", "STIXGeneral", "STIX Two Text",
    "Cambria Math", "Noto Sans Math", "Noto Sans Symbols", "Noto Sans Symbols2",
    "Segoe UI Symbol", "Symbola", "Liberation Sans", "Liberation Serif",
    "Liberation Mono", "Carlito", "Caladea",
]

_ALIASES = {
    "arial": ["Arial", "Liberation Sans", "Nimbus Sans", "DejaVu Sans"],
    "helvetica": ["Helvetica", "Liberation Sans", "Nimbus Sans", "DejaVu Sans"],
    "times new roman": ["Times New Roman", "Liberation Serif", "Nimbus Roman", "DejaVu Serif"],
    "times": ["Times", "Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "courier new": ["Courier New", "Liberation Mono", "Nimbus Mono PS", "DejaVu Sans Mono"],
    "courier": ["Courier", "Liberation Mono", "Nimbus Mono PS", "DejaVu Sans Mono"],
    "calibri": ["Calibri", "Carlito", "DejaVu Sans"],
    "cambria": ["Cambria", "Caladea", "DejaVu Serif"],
    "simsun": ["SimSun", "Songti SC", "Noto Serif CJK SC", "DejaVu Serif"],
    "simhei": ["SimHei", "Heiti SC", "Noto Sans CJK SC", "DejaVu Sans"],
    "microsoft yahei": ["Microsoft YaHei", "Noto Sans CJK SC", "DejaVu Sans"],
}

_CACHE: dict = {}


def _fontman():
    import matplotlib.font_manager as fm
    return fm


def installed_set() -> set[str]:
    if "_set" not in _CACHE:
        fm = _fontman()
        _CACHE["_names"] = sorted({f.name for f in fm.fontManager.ttflist})
        _CACHE["_set"] = {n.lower() for n in _CACHE["_names"]}
    return _CACHE["_set"]


def installed(name: str) -> bool:
    if name.lower() in ("sans-serif", "serif", "monospace", "cursive", "fantasy"):
        return True
    return name.lower() in installed_set()


def _resolve(name: str) -> str | None:
    if installed(name):
        return name
    for c in _ALIASES.get(name.strip().lower(), []):
        if installed(c):
            return c
    for c in ("DejaVu Sans", "Arial Unicode MS", "Liberation Sans"):
        if installed(c):
            return c
    return None


def _path(name: str) -> str | None:
    try:
        fm = _fontman()
        return fm.findfont(fm.FontProperties(family=name), fallback_to_default=False)
    except Exception:
        return None


def _covers(path: str, ch: str) -> bool:
    key = (path, ch)
    if key in _CACHE:
        return _CACHE[key]
    ok = False
    try:
        from matplotlib.ft2font import FT2Font
        f = _CACHE.get(("f", path))
        if f is None:
            f = FT2Font(path)
            _CACHE[("f", path)] = f
        ok = f.get_char_index(ord(ch)) != 0
    except Exception:
        ok = False
    _CACHE[key] = ok
    return ok


def _chars(text: str) -> list[str]:
    text = re.sub(r"\$[^$]*\$", "", text)
    out = []
    for ch in text:
        if ch in "\n\r\t " or ch in "\u200b\u200c\u200d\ufeff\ufe0f":
            continue
        if ch.isprintable() and not ch.isspace():
            out.append(ch)
    return out


def _find_cover(ch: str, primary_path: str | None, exclude: list[str]) -> str | None:
    candidates = [f for f in _PREFERRED if installed(f) and f not in exclude]
    candidates += [f for f in _CACHE.get("_names", []) if installed(f) and f not in exclude and f not in candidates]
    for fam in candidates:
        p = _path(fam)
        if p and p != primary_path and _covers(p, ch):
            return fam
    return None


def _texts(fig):
    import matplotlib.text as mtext
    return [t for t in fig.findobj(mtext.Text) if t.get_visible() and t.get_text().strip()]


def resolve_fonts(spec, fig) -> dict:
    requested = spec.font_family
    primary = _resolve(requested) if requested else None
    primary_path = _path(primary) if primary else None
    info = {
        "requested": requested, "primary": primary, "substitution": None,
        "fallback_families": [], "missing_chars": [], "text_count": 0,
        "notes": [],
    }
    if requested and primary and primary.lower() != requested.lower():
        info["substitution"] = {"requested": requested, "used": primary}
        info["notes"].append(f"requested font {requested!r} unavailable; substituted {primary!r}")
    texts = _texts(fig)
    info["text_count"] = len(texts)
    fallbacks: list[str] = []
    for t in texts:
        props = t.get_fontproperties()
        base = [primary] if primary else list(props.get_family() or [])
        p = primary_path if primary else None
        if not primary:
            try:
                fm = _fontman()
                p = fm.findfont(props, fallback_to_default=True)
            except Exception:
                p = None
        for ch in _chars(t.get_text()):
            if p and _covers(p, ch):
                continue
            if any(_covers(_path(f) or "", ch) for f in fallbacks):
                continue
            fam = _find_cover(ch, p, exclude=base + fallbacks)
            if fam:
                if fam not in fallbacks:
                    fallbacks.append(fam)
            elif ch not in info["missing_chars"]:
                info["missing_chars"].append(ch)
    info["fallback_families"] = fallbacks
    # apply families, preserving weight/style/size
    for t in texts:
        props = t.get_fontproperties().copy()
        cur = list(props.get_family() or [])
        if requested and primary:
            new = [primary] + [f for f in fallbacks if f != primary] + [f for f in cur if f not in [primary] + fallbacks]
            try:
                if props.get_file() is not None:
                    props.set_file(None)
                props.set_family(new)
                t.set_fontproperties(props)
            except Exception:
                pass
        elif fallbacks:
            try:
                props.set_family(cur + [f for f in fallbacks if f not in cur])
                t.set_fontproperties(props)
            except Exception:
                pass
    if requested and primary:
        try:
            import matplotlib
            matplotlib.rcParams["font.family"] = [primary] + [f for f in fallbacks if f != primary]
        except Exception:
            pass
    elif fallbacks:
        try:
            import matplotlib
            cur = list(matplotlib.rcParams.get("font.family", ["sans-serif"]))
            matplotlib.rcParams["font.family"] = cur + [f for f in fallbacks if f not in cur]
        except Exception:
            pass
    return info


# ---------------------------------------------------------------------------
# layout
# ---------------------------------------------------------------------------

def measure_overflow(fig) -> list[dict]:
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    fb = fig.bbox
    out = []
    for t in _texts(fig):
        try:
            if t.get_clip_box() is not None or t.get_clip_path() is not None:
                continue
            bb = t.get_window_extent(renderer)
        except Exception:
            continue
        o = {
            "left": max(0.0, fb.x0 - bb.x0), "right": max(0.0, bb.x1 - fb.x1),
            "bottom": max(0.0, fb.y0 - bb.y0), "top": max(0.0, bb.y1 - fb.y1),
        }
        if max(o.values()) > 0.6:
            out.append({
                "text": t.get_text()[:90],
                "fontsize": float(t.get_fontsize()),
                "overflow_px": {k: round(v, 2) for k, v in o.items() if v > 0},
            })
    return out


def _amount(items: list[dict]) -> float:
    return sum(sum(x["overflow_px"].values()) for x in items)


def _try_constrained(fig) -> tuple[bool, list[dict]]:
    before = measure_overflow(fig)
    if not before or not fig.axes:
        return False, before
    prev_engine = fig.get_layout_engine()
    prev_pos = [ax.get_position(original=True).frozen() for ax in fig.axes]
    try:
        fig.set_layout_engine("constrained")
        fig.canvas.draw()
        after = measure_overflow(fig)
        if len(after) < len(before) or _amount(after) < _amount(before) - 0.5:
            return True, after
        fig.set_layout_engine(prev_engine)
        for ax, pos in zip(fig.axes, prev_pos):
            ax.set_position(pos, which="both")
        fig.canvas.draw()
        return False, after
    except Exception:
        try:
            fig.set_layout_engine(prev_engine)
            for ax, pos in zip(fig.axes, prev_pos):
                ax.set_position(pos, which="both")
            fig.canvas.draw()
        except Exception:
            pass
        return False, measure_overflow(fig)


def _wrap(t) -> bool:
    s = t.get_text()
    if len(s) < 18 or " " not in s or "\n" in s or "$" in s:
        return False
    rot = int(round(float(t.get_rotation()))) % 360
    if rot not in (0, 90, 270):
        return False
    try:
        bb = t.get_window_extent(t.figure.canvas.get_renderer())
        fb = t.figure.bbox
        if rot in (0, 180):
            avail = fb.width * 0.96
            if bb.width <= avail:
                return False
            width = max(8, int(len(s) * avail / max(bb.width, 1.0)))
        else:
            avail = fb.height * 0.96
            if bb.height <= avail:
                return False
            width = max(8, int(len(s) * avail / max(bb.height, 1.0)))
        wrapped = textwrap.wrap(s, width=width, break_long_words=False, break_on_hyphens=False)
        if len(wrapped) < 2:
            return False
        t.set_text("\n".join(wrapped))
        return True
    except Exception:
        return False


def _wrap_all(fig) -> int:
    n = 0
    for t in _texts(fig):
        try:
            if _wrap(t):
                n += 1
        except Exception:
            pass
    if n:
        fig.canvas.draw()
    return n


def _clamp(t) -> bool:
    if t.axes is not None:
        return False
    try:
        fig = t.figure
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        fb = fig.bbox
        bb = t.get_window_extent(r)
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


def _clamp_all(fig) -> int:
    n = 0
    for t in _texts(fig):
        try:
            if _clamp(t):
                n += 1
        except Exception:
            pass
    if n:
        fig.canvas.draw()
    return n


def _shrink_loop(fig) -> int:
    n = 0
    for _ in range(24):
        cur = measure_overflow(fig)
        if not cur:
            break
        changed = False
        for t in _texts(fig):
            try:
                r = fig.canvas.get_renderer()
                fb = fig.bbox
                bb = t.get_window_extent(r)
                if bb.x0 < fb.x0 - 0.6 or bb.y0 < fb.y0 - 0.6 or bb.x1 > fb.x1 + 0.6 or bb.y1 > fb.y1 + 0.6:
                    if t.get_clip_box() is not None or t.get_clip_path() is not None:
                        continue
                    sz = float(t.get_fontsize())
                    if sz > 5.05:
                        t.set_fontsize(max(5.0, sz * 0.93))
                        n += 1
                        changed = True
            except Exception:
                pass
        if not changed:
            break
        fig.canvas.draw()
    return n


def layout(fig, mode: str) -> dict:
    info = {"mode": mode, "methods": [], "fit": None, "wrapped": 0,
            "clamped": 0, "shrunk": 0, "overflow_before": measure_overflow(fig),
            "overflow_after": []}
    if not info["overflow_before"]:
        return info
    ok, after = _try_constrained(fig)
    if ok:
        info["methods"].append("constrained_layout")
        info["overflow_before"] = after
    info["wrapped"] = _wrap_all(fig)
    if info["wrapped"]:
        info["methods"].append(f"wrap_x{info['wrapped']}")
    if mode == "shrink":
        info["shrunk"] = _shrink_loop(fig)
        if info["shrunk"]:
            info["methods"].append(f"shrink_x{info['shrunk']}")
    info["clamped"] = _clamp_all(fig)
    if info["clamped"]:
        info["methods"].append(f"clamp_x{info['clamped']}")
    info["overflow_after"] = measure_overflow(fig)
    if info["overflow_after"]:
        info["fit"] = "tight"
        info["methods"].append("tight_bbox_scale_pending")
    return info


def enforce_linewidth(fig, minimum: float | None) -> dict:
    from matplotlib.collections import Collection
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    info = {"required": minimum, "changed": 0, "min_applied": None}
    widths: list[float] = []
    for a in fig.findobj(Line2D):
        try:
            if not a.get_visible():
                continue
            lw = float(a.get_linewidth())
            mew = float(a.get_markeredgewidth() or 0)
            if lw > 0:
                widths.append(lw)
                if minimum and lw < minimum - 1e-9:
                    a.set_linewidth(minimum)
                    info["changed"] += 1
            if mew > 0:
                widths.append(mew)
                if minimum and mew < minimum - 1e-9:
                    a.set_markeredgewidth(minimum)
                    info["changed"] += 1
        except Exception:
            pass
    for a in fig.findobj(Patch):
        try:
            if not a.get_visible():
                continue
            lw = float(a.get_linewidth())
            if lw > 0:
                widths.append(lw)
                if minimum and lw < minimum - 1e-9:
                    a.set_linewidth(minimum)
                    info["changed"] += 1
        except Exception:
            pass
    for a in fig.findobj(Collection):
        try:
            if not a.get_visible():
                continue
            lws = [float(x) for x in list(a.get_linewidths() or [])]
            if not lws:
                continue
            widths.extend(x for x in lws if x > 0)
            if minimum and any(0 < x < minimum - 1e-9 for x in lws):
                a.set_linewidths([minimum if 0 < x < minimum - 1e-9 else x for x in lws])
                info["changed"] += 1
        except Exception:
            pass
    applied = []
    for a in fig.findobj(Line2D):
        try:
            if a.get_visible() and float(a.get_linewidth()) > 0:
                applied.append(float(a.get_linewidth()))
            if a.get_visible() and float(a.get_markeredgewidth() or 0) > 0:
                applied.append(float(a.get_markeredgewidth()))
        except Exception:
            pass
    for a in fig.findobj(Patch):
        try:
            if a.get_visible() and float(a.get_linewidth()) > 0:
                applied.append(float(a.get_linewidth()))
        except Exception:
            pass
    for a in fig.findobj(Collection):
        try:
            if a.get_visible():
                applied.extend(float(x) for x in list(a.get_linewidths() or []) if float(x) > 0)
        except Exception:
            pass
    info["min_applied"] = min(applied) if applied else None
    return info


def scale_linewidths(fig, factor: float) -> int:
    if not factor or abs(factor - 1.0) < 1e-6:
        return 0
    from matplotlib.collections import Collection
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    n = 0
    for a in fig.findobj(Line2D):
        try:
            if a.get_visible() and float(a.get_linewidth()) > 0:
                a.set_linewidth(float(a.get_linewidth()) * factor)
                n += 1
            if a.get_visible() and float(a.get_markeredgewidth() or 0) > 0:
                a.set_markeredgewidth(float(a.get_markeredgewidth()) * factor)
                n += 1
        except Exception:
            pass
    for a in fig.findobj(Patch):
        try:
            if a.get_visible() and float(a.get_linewidth()) > 0:
                a.set_linewidth(float(a.get_linewidth()) * factor)
                n += 1
        except Exception:
            pass
    for a in fig.findobj(Collection):
        try:
            if a.get_visible():
                lws = [float(x) for x in list(a.get_linewidths() or [])]
                if lws:
                    a.set_linewidths([x * factor if x > 0 else x for x in lws])
                    n += 1
        except Exception:
            pass
    return n


def _colors_and_alpha(fig) -> tuple[bool, int]:
    has_color = False
    partial = 0
    try:
        import matplotlib.colors as mc
        from matplotlib.collections import Collection
        import matplotlib.lines as ml
        import matplotlib.patches as mp
        import matplotlib.text as mt

        def look(c):
            nonlocal has_color, partial
            try:
                rgba = mc.to_rgba(c)
            except Exception:
                return
            if 0.0 < rgba[3] < 0.999:
                partial += 1
            if rgba[3] > 0 and not (abs(rgba[0] - rgba[1]) < 1e-4 and abs(rgba[1] - rgba[2]) < 1e-4):
                has_color = True

        for a in fig.findobj(ml.Line2D):
            if a.get_visible():
                look(a.get_color())
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
        for a in fig.findobj(mp.Patch):
            if a.get_visible():
                look(a.get_facecolor())
                look(a.get_edgecolor())
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
        for a in fig.findobj(Collection):
            if a.get_visible():
                for c in list(a.get_facecolors() or []):
                    look(c)
                for c in list(a.get_edgecolors() or []):
                    look(c)
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
        for a in fig.findobj(mt.Text):
            if a.get_visible():
                look(a.get_color())
                al = a.get_alpha()
                if al is not None and 0.0 < float(al) < 0.999:
                    partial += 1
        from matplotlib.image import AxesImage, FigureImage
        for a in list(fig.findobj(AxesImage)) + list(fig.findobj(FigureImage)):
            if not a.get_visible():
                continue
            arr = a.get_array()
            if arr is not None:
                try:
                    import numpy as np
                    aa = np.asarray(arr)
                    if aa.ndim >= 3 and aa.shape[-1] >= 3:
                        if not np.all(aa[..., 0] == aa[..., 1]) or not np.all(aa[..., 1] == aa[..., 2]):
                            has_color = True
                    elif aa.ndim == 2:
                        has_color = True
                except Exception:
                    has_color = True
            al = a.get_alpha()
            if al is not None and 0.0 < float(al) < 0.999:
                partial += 1
    except Exception:
        pass
    return has_color, partial


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------

def derive_plan(spec, fig, out_dir: str | Path) -> dict:
    fig_w = fig_h = None
    if fig is not None:
        try:
            fig_w, fig_h = [float(x) for x in fig.get_size_inches()]
        except Exception:
            pass
    w, h = spec.width_mm, spec.height_mm
    note = None
    if (w is not None and h is not None and fig_w and fig_h and
            spec.width_unit == "mm" and spec.height_unit == "mm" and
            not spec.width_explicit and not spec.height_explicit and
            spec.width_raw is not None and spec.height_raw is not None and
            abs(fig_w - spec.width_raw) / max(abs(fig_w), 1e-9) < 0.03 and
            abs(fig_h - spec.height_raw) / max(abs(fig_h), 1e-9) < 0.03):
        w, h = spec.width_raw * specmap.MM, spec.height_raw * specmap.MM
        note = "unitless width/height matched the current figsize in inches; reinterpreted as inches"
        spec.width_mm, spec.height_mm = w, h
        spec.width_unit = spec.height_unit = "in"
        spec.width_explicit = spec.height_explicit = True
        drop = {f"{spec.width_source}: no unit; interpreted as mm",
                f"{spec.height_source}: no unit; interpreted as mm"}
        spec.assumptions[:] = [a for a in spec.assumptions if a not in drop]
        spec.assumptions.append(note)
    if w is None and h is None and fig_w and fig_h:
        w, h = fig_w * specmap.MM, fig_h * specmap.MM
        note = note or "no physical size given; kept the figure's current size"
        spec.assumptions.append(note)
    elif w is None and h is not None and fig_w and fig_h:
        w = h * fig_w / fig_h
    elif h is None and w is not None and fig_w and fig_h:
        h = w * fig_h / fig_w

    fmt = spec.fmt or "TIFF"
    raw_name = (spec.file_name or f"figure.{ {'TIFF':'tiff','PDF':'pdf','EPS':'eps'}[fmt] }").replace("\\", "/")
    from pathlib import PurePosixPath
    p = PurePosixPath(raw_name)
    name_note = None
    if p.is_absolute() or ".." in p.parts:
        p = PurePosixPath(p.name)
        name_note = f"unsafe file_name reduced to {p.name!r}"
    file_name = str(p) or f"figure.{fmt.lower()}"
    dpi = spec.dpi if spec.dpi else 300.0
    width_in = w / specmap.MM if w else None
    height_in = h / specmap.MM if h else None
    expected_px = None
    if fmt == "TIFF" and width_in and height_in:
        expected_px = [int(round(width_in * dpi)), int(round(height_in * dpi))]
    page_pt = [width_in * specmap.PT, height_in * specmap.PT] if width_in and height_in else None
    render_w = render_h = None
    if fmt == "TIFF" and expected_px:
        render_w, render_h = expected_px[0] / dpi, expected_px[1] / dpi
    else:
        render_w, render_h = width_in, height_in
    transparent = bool(spec.transparent) if spec.transparent is not None else False
    background = spec.background if spec.background and spec.background != "transparent" else None
    color_mode = spec.color_mode
    if fmt == "TIFF":
        if color_mode in (None, "RGB", "RGBA"):
            color_mode = "RGBA" if transparent else ("RGB" if color_mode != "RGBA" else "RGBA")
    elif color_mode in (None, "RGBA"):
        color_mode = "RGB"
    return {
        "format": fmt, "file_name": file_name, "file_name_note": name_note,
        "out_dir": str(out_dir),
        "output_path": str(Path(out_dir) / Path(file_name)),
        "width_mm": w, "height_mm": h, "width_in": width_in, "height_in": height_in,
        "render_width_in": render_w, "render_height_in": render_h,
        "dpi": dpi, "expected_px": expected_px, "page_pt": page_pt,
        "transparent": transparent, "background": background,
        "color_mode": color_mode, "compression": spec.compression,
        "min_linewidth_pt": spec.min_linewidth_pt,
        "max_file_size_bytes": spec.max_file_size_bytes,
        "max_file_size_value": spec.max_file_size_value,
        "max_file_size_unit": spec.max_file_size_unit,
        "require_vector": spec.require_vector, "font_family": spec.font_family,
        "font_embed": spec.font_embed, "font_type": spec.font_type,
        "text_required_any": False, "fit_w_in": render_w, "fit_h_in": render_h,
    }


# ---------------------------------------------------------------------------
# preparation and fit
# ---------------------------------------------------------------------------

def _add_background(fig, color: str, target_aspect: float | None) -> str | None:
    try:
        from matplotlib.patches import Rectangle
        fig.canvas.draw()
        tb = fig.get_tightbbox(fig.canvas.get_renderer())
        if tb is None:
            return None
        x0, y0, x1, y1 = float(tb.x0), float(tb.y0), float(tb.x1), float(tb.y1)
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
        x0 -= 0.005
        y0 -= 0.005
        x1 += 0.005
        y1 += 0.005
        fw, fh = [float(x) for x in fig.get_size_inches()]
        rect = Rectangle((x0 / fw, y0 / fh), (x1 - x0) / fw, (y1 - y0) / fh,
                         transform=fig.transFigure, facecolor=color, edgecolor="none",
                         linewidth=0, zorder=-1000, clip_on=False)
        fig.add_artist(rect)
        fig.canvas.draw()
        return "added opaque rectangle over the tight bbox"
    except Exception as exc:
        return f"background rectangle failed: {type(exc).__name__}: {exc}"


def _fit_scale(fig, fit_w: float, fit_h: float, transparent: bool) -> float:
    fig.canvas.draw()
    tb = fig.get_tightbbox(fig.canvas.get_renderer())
    if tb is None:
        return 1.0
    w, h = float(tb.x1 - tb.x0), float(tb.y1 - tb.y0)
    if w <= 0 or h <= 0:
        return 1.0
    return min(fit_w / w, fit_h / h)


def prepare(fig, spec, plan, fonts, mode: str, work) -> dict:
    import matplotlib

    info = {"layout": None, "lines": None, "size_set": False, "fit_scale": 1.0,
            "background": None}
    if plan.get("render_width_in") and plan.get("render_height_in"):
        try:
            fig.set_size_inches(plan["render_width_in"], plan["render_height_in"], forward=True)
            info["size_set"] = True
        except Exception:
            pass
    try:
        fig.set_dpi(100)
    except Exception:
        pass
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
                fig.patch.set_facecolor("white")
                info["background"] = "white"
    except Exception:
        pass
    if fonts.get("primary"):
        try:
            matplotlib.rcParams["font.family"] = [fonts["primary"]] + [
                f for f in fonts.get("fallback_families", []) if f != fonts["primary"]]
        except Exception:
            pass
    info["lines"] = enforce_linewidth(fig, plan.get("min_linewidth_pt"))
    info["layout"] = layout(fig, mode)
    if info["layout"].get("fit") == "tight":
        target_w = plan.get("fit_w_in") or plan.get("width_in")
        target_h = plan.get("fit_h_in") or plan.get("height_in")
        if target_w and target_h:
            if not plan.get("transparent"):
                aspect = target_w / target_h
                info["background"] = _add_background(
                    fig, plan.get("background") or "white", aspect)
            scale = _fit_scale(fig, target_w, target_h, bool(plan.get("transparent")))
            if scale and scale > 0:
                # preserve effective line widths under the later whole-content scale
                info["linewidth_compensated"] = scale_linewidths(fig, 1.0 / scale)
                scale2 = _fit_scale(fig, target_w, target_h, bool(plan.get("transparent")))
                if scale2 and scale2 > 0:
                    scale = scale2
                info["fit_scale"] = scale
    return info


def _colors_layout(fig):
    return _colors_and_alpha(fig)


# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------

def _tiff_modes(mode: str, requested: str | None) -> list[str]:
    if requested:
        m = {
            "LZW": ["tiff_lzw"], "DEFLATE": ["tiff_adobe_deflate", "tiff_deflate"],
            "ZIP": ["tiff_adobe_deflate", "tiff_deflate"],
            "FLATE": ["tiff_adobe_deflate", "tiff_deflate"],
            "ADOBE_DEFLATE": ["tiff_adobe_deflate", "tiff_deflate"],
            "PACKBITS": ["packbits"], "JPEG": ["tiff_jpeg", "jpeg"],
            "JPEG2000": ["jpeg2000"], "GROUP4": ["group4"], "CCITT": ["group4"],
            "NONE": ["raw"], "RAW": ["raw"], "UNCOMPRESSED": ["raw"],
        }.get(requested)
        return m or [requested.lower()]
    if mode == "1":
        return ["group4", "packbits", "tiff_lzw"]
    return ["tiff_adobe_deflate", "tiff_lzw", "packbits"]


def _flatten(img, color="white"):
    from PIL import Image
    from PIL import ImageColor
    if img.mode in ("RGBA", "LA", "PA") or ("transparency" in img.info and img.mode == "P"):
        rgba = img.convert("RGBA")
        try:
            rgb = ImageColor.getrgb(color)
        except Exception:
            rgb = (255, 255, 255)
        bg = Image.new("RGBA", rgba.size, tuple(rgb) + (255,))
        return Image.alpha_composite(bg, rgba).convert("RGB")
    if img.mode not in ("RGB", "CMYK", "L", "1"):
        return img.convert("RGB")
    return img


def _apply_tiff(img, plan, color="white"):
    transparent = bool(plan.get("transparent"))
    mode = plan.get("color_mode")
    if mode == "RGBA":
        return img.convert("RGBA")
    if mode == "CMYK":
        return _flatten(img, color).convert("CMYK")
    if mode == "GRAYSCALE":
        return _flatten(img, color).convert("LA" if transparent else "L")
    if mode == "BITMAP":
        return _flatten(img, color).convert("1")
    return img.convert("RGBA") if transparent else _flatten(img, color)


def _fit_raster(img, target_px, transparent: bool, color="white"):
    from PIL import Image
    from PIL import ImageColor
    tw, th = int(target_px[0]), int(target_px[1])
    iw, ih = img.size
    if not (iw and ih and tw and th):
        return img
    s = min(tw / iw, th / ih)
    nw, nh = max(1, int(round(iw * s))), max(1, int(round(ih * s)))
    resized = img.resize((nw, nh), Image.LANCZOS)
    if transparent:
        canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        resized = resized.convert("RGBA")
    else:
        try:
            rgb = ImageColor.getrgb(color)
        except Exception:
            rgb = (255, 255, 255)
        canvas = Image.new("RGB", (tw, th), rgb)
        resized = resized.convert("RGB")
    canvas.paste(resized, ((tw - nw) // 2, (th - nh) // 2))
    return canvas


def _save_tiff(img, path: Path, dpi: float, comps: list[str]):
    last = None
    for comp in comps:
        try:
            try:
                img.save(path, format="TIFF", dpi=(dpi, dpi), compression=comp, optimize=True)
            except TypeError:
                img.save(path, format="TIFF", dpi=(dpi, dpi), compression=comp)
            return comp, None
        except Exception as exc:
            last = exc
    return None, last


def export_tiff(fig, spec, plan, work: str | Path) -> dict:
    from PIL import Image
    work = Path(work)
    temp = work / "gate_raw.tiff"
    out = Path(plan["output_path"])
    out.parent.mkdir(parents=True, exist_ok=True)
    res = {"path": str(out), "raw": str(temp), "fit": None, "compression": None,
           "color_mode": None, "error": None}
    try:
        fig.savefig(temp, format="tiff", dpi=plan["dpi"],
                    transparent=bool(plan.get("transparent")),
                    facecolor=("none" if plan.get("transparent") else "auto"),
                    bbox_inches=("tight" if plan.get("_fit") == "tight" else None),
                    pad_inches=0.0 if plan.get("_fit") == "tight" else None)
        img = Image.open(temp)
        img.load()
        if plan.get("_fit") == "tight" and plan.get("expected_px"):
            img = _fit_raster(img, plan["expected_px"], bool(plan.get("transparent")),
                              plan.get("background") or "white")
            res["fit"] = "tight_bbox_scale"
        img = _apply_tiff(img, plan, plan.get("background") or "white")
        res["color_mode"] = img.mode
        comps = _tiff_modes(img.mode, plan.get("compression"))
        best = None
        for comp in comps:
            trial = work / f"gate_trial_{comp}.tiff"
            used, err = _save_tiff(img, trial, plan["dpi"], [comp])
            if used is None:
                continue
            size = trial.stat().st_size
            if best is None or size < best[0]:
                best = (size, used, trial)
            if plan.get("compression"):
                best = (size, used, trial)
                break
            if plan.get("max_file_size_bytes") and size <= plan["max_file_size_bytes"]:
                best = (size, used, trial)
                break
        if best is None:
            res["error"] = "could not write a TIFF with a permitted compression"
            return res
        shutil.copyfile(best[2], out)
        res["compression"] = best[1]
        res["bytes"] = out.stat().st_size
        return res
    except Exception as exc:
        res["error"] = f"{type(exc).__name__}: {exc}"
        return res


def _gs() -> str | None:
    return shutil.which("gs")


def _run(cmd: list[str]):
    import subprocess
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as exc:
        return 127, f"{type(exc).__name__}: {exc}"


def _gs_pdf(src: Path, dst: Path, width_pt: float, height_pt: float, color: str | None,
            fit: bool) -> tuple[bool, str]:
    gs = _gs()
    if not gs:
        return False, "ghostscript unavailable"
    cmd = [gs, "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite",
           "-dCompatibilityLevel=1.7", "-dEmbedAllFonts=true", "-dSubsetFonts=true",
           "-dDetectDuplicateImages=true", "-dDownsampleColorImages=false",
           "-dDownsampleGrayImages=false", "-dDownsampleMonoImages=false",
           "-dAutoFilterColorImages=false", "-dAutoFilterGrayImages=false",
           "-dColorImageFilter=/FlateEncode", "-dGrayImageFilter=/FlateEncode",
           f"-sOutputFile={dst}"]
    if fit:
        cmd += ["-dFIXEDMEDIA", f"-dDEVICEWIDTHPOINTS={width_pt}",
                f"-dDEVICEHEIGHTPOINTS={height_pt}", "-dPDFFitPage"]
    if color == "CMYK":
        cmd += ["-sColorConversionStrategy=CMYK", "-dProcessColorModel=/DeviceCMYK"]
    elif color == "GRAYSCALE":
        cmd += ["-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray"]
    cmd.append(str(src))
    rc, out = _run(cmd)
    return rc == 0 and dst.exists(), out


def _eps_recolor(src: Path, dst: Path, mode: str) -> tuple[bool, str]:
    try:
        text = src.read_text(encoding="latin-1", errors="replace")
        def repl(m):
            r, g, b = [float(x) for x in m.groups()]
            if mode == "GRAYSCALE":
                return f"{0.299 * r + 0.587 * g + 0.114 * b:.6f} setgray"
            k = 1.0 - max(r, g, b)
            if k >= 0.999999:
                c = mm = y = 0.0
                k = 1.0
            else:
                inv = 1.0 - k
                c = (1.0 - r - k) / inv if inv > 1e-12 else 0.0
                mm = (1.0 - g - k) / inv if inv > 1e-12 else 0.0
                y = (1.0 - b - k) / inv if inv > 1e-12 else 0.0
            return (f"{min(1.0, max(0.0, c)):.6f} {min(1.0, max(0.0, mm)):.6f} "
                    f"{min(1.0, max(0.0, y)):.6f} {min(1.0, max(0.0, k)):.6f} setcmykcolor")
        new = re.sub(r"(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+setrgbcolor", repl, text)
        tmp = dst.with_suffix(dst.suffix + ".tmp")
        tmp.write_text(new, encoding="latin-1", errors="replace")
        tmp.replace(dst)
        return True, "vector RGB operators converted"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def _eps_wrap_fit(src: Path, dst: Path, target_w: float, target_h: float,
                  transparent: bool, background: str) -> tuple[bool, str]:
    try:
        text = src.read_text(encoding="latin-1", errors="replace")
        m = re.search(r"%%HiResBoundingBox:\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", text)
        if not m:
            m = re.search(r"%%BoundingBox:\s*(-?\d+)\s+(-?\d+)\s*(-?\d+)\s*(-?\d+)", text)
        if not m:
            return False, "no bounding box"
        x0, y0, x1, y1 = [float(v) for v in m.groups()]
        w, h = x1 - x0, y1 - y0
        idx = text.find("%%EndProlog")
        if idx < 0:
            idx = text.find("%%EndSetup")
        if idx < 0:
            return False, "no EndProlog"
        end = text.find("\n", idx)
        end = len(text) if end < 0 else end
        head, rest = text[:end + 1], text[end + 1:]
        bb = re.compile(r"(?m)^%%BoundingBox:.*$")
        hb = re.compile(r"(?m)^%%HiResBoundingBox:.*$")
        head = bb.sub(f"%%BoundingBox: 0 0 {int(math.ceil(target_w))} {int(math.ceil(target_h))}", head)
        if hb.search(head):
            head = hb.sub(f"%%HiResBoundingBox: 0 0 {target_w:.6f} {target_h:.6f}", head)
        else:
            head += f"%%HiResBoundingBox: 0 0 {target_w:.6f} {target_h:.6f}\n"
        shows = list(re.finditer(r"(?m)^\s*showpage\s*$", rest))
        if not shows:
            return False, "no showpage"
        content, tail = rest[:shows[-1].start()], rest[shows[-1].end():]
        s = min(target_w / w, target_h / h)
        tx = ((target_w - s * w) / 2.0 - s * x0) / s
        ty = ((target_h - s * h) / 2.0 - s * y0) / s
        bg = ""
        if not transparent:
            try:
                import matplotlib.colors as mc
                r, g, b = mc.to_rgb(background or "white")
                bg = f"{r:.6f} {g:.6f} {b:.6f} setrgbcolor\n"
            except Exception:
                bg = "1 setgray\n"
            bg += (f"newpath 0 0 moveto {target_w:.6f} 0 lineto {target_w:.6f} {target_h:.6f} "
                   f"lineto 0 {target_h:.6f} lineto closepath fill\n")
        out = head
        out += f"% gate-transparent: {'true' if transparent else 'false'}\n"
        out += f"% gate-fit-scale: {s:.9f}\n"
        out += bg + "gsave\n" + f"{s:.9f} {s:.9f} scale\n" + f"{tx:.9f} {ty:.9f} translate\n"
        out += content + "\ngrestore\nshowpage\n" + tail
        dst.write_text(out, encoding="latin-1", errors="replace")
        return True, f"wrapped EPS (scale {s:.6f})"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def _pdf_fit_pypdf(src: Path, dst: Path, target_w: float, target_h: float,
                  compress: bool) -> tuple[bool, str]:
    """Scale/centre the whole raw PDF page into the target page.

    This is a content-stream transformation, not a rasterisation: fonts and
    vector operators stay vector.  It removes the dependency on Ghostscript
    for an ordinary RGB page-fit.
    """
    try:
        from pypdf import PdfReader, PdfWriter, Transformation
        from pypdf.generic import RectangleObject
        reader = PdfReader(str(src))
        page = reader.pages[0]
        rw, rh = float(page.mediabox.width), float(page.mediabox.height)
        if rw <= 0 or rh <= 0:
            return False, "raw PDF has an empty page box"
        s = min(target_w / rw, target_h / rh)
        tx = (target_w - s * rw) / 2.0
        ty = (target_h - s * rh) / 2.0
        writer = PdfWriter()
        outpage = writer.add_page(page)
        outpage.add_transformation(Transformation().scale(s, s).translate(tx, ty))
        box = RectangleObject([0, 0, target_w, target_h])
        for attr in ("mediabox", "cropbox", "trimbox", "artbox", "bleedbox"):
            try:
                setattr(outpage, attr, box)
            except Exception:
                pass
        if compress:
            outpage.compress_content_streams()
        try:
            if reader.metadata:
                writer.add_metadata({str(k): str(v) for k, v in reader.metadata.items()})
        except Exception:
            pass
        with open(dst, "wb") as fh:
            writer.write(fh)
        return True, f"pypdf content transform scale={s:.9f} translate=({tx:.6f},{ty:.6f})"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def export_vector(fig, spec, plan, work: str | Path) -> dict:
    work = Path(work)
    fmt = plan["format"]
    ext = "pdf" if fmt == "PDF" else "eps"
    temp = work / f"gate_raw.{ext}"
    out = Path(plan["output_path"])
    out.parent.mkdir(parents=True, exist_ok=True)
    res = {"path": str(out), "raw": str(temp), "fit": None, "color_conversion": None,
           "error": None, "attempts": []}
    try:
        import matplotlib
        if spec.font_type and ("42" in str(spec.font_type).lower() or "truetype" in str(spec.font_type).lower()):
            matplotlib.rcParams["pdf.fonttype"] = 42
            matplotlib.rcParams["ps.fonttype"] = 42
        elif spec.font_type and ("3" in str(spec.font_type) or "type3" in str(spec.font_type).lower()):
            matplotlib.rcParams["pdf.fonttype"] = 3
            matplotlib.rcParams["ps.fonttype"] = 3
        else:
            matplotlib.rcParams["pdf.fonttype"] = 42
            matplotlib.rcParams["ps.fonttype"] = 3
        matplotlib.rcParams["pdf.use14corefonts"] = False
        matplotlib.rcParams["ps.useafm"] = False
        if fmt == "PDF":
            c = plan.get("compression")
            matplotlib.rcParams["pdf.compression"] = 0 if c in ("NONE", "RAW", "UNCOMPRESSED") else 9
        fig.savefig(temp, format=ext, dpi=plan["dpi"],
                    transparent=bool(plan.get("transparent")),
                    facecolor=("none" if plan.get("transparent") else "auto"),
                    bbox_inches=("tight" if plan.get("_fit") == "tight" else None),
                    pad_inches=0.0 if plan.get("_fit") == "tight" else None,
                    metadata=({"Title": spec.case_id, "Creator": SKILL_NAME} if fmt == "PDF" else None))
        if not temp.exists():
            res["error"] = "no vector output"
            return res
        need_color = plan.get("color_mode") in ("CMYK", "GRAYSCALE")
        need_fit = bool(plan.get("_fit") == "tight" and plan.get("page_pt"))
        if fmt == "PDF":
            stage = temp
            if need_fit:
                comp = plan.get("compression")
                compress = comp not in ("NONE", "RAW", "UNCOMPRESSED")
                fitted = work / "gate_fit.pdf"
                ok, msg = _pdf_fit_pypdf(temp, fitted, float(plan["page_pt"][0]),
                                         float(plan["page_pt"][1]), compress)
                res["attempts"].append({"pypdf_fit": ok, "msg": msg[-400:]})
                if ok:
                    stage = fitted
                    res["fit"] = "tight_bbox_scale"
                else:
                    if _gs():
                        ok, msg = _gs_pdf(temp, fitted, float(plan["page_pt"][0]),
                                          float(plan["page_pt"][1]), None, True)
                        res["attempts"].append({"ghostscript_fit": ok, "msg": msg[-400:]})
                        if ok:
                            stage = fitted
                            res["fit"] = "tight_bbox_scale"
                    if stage == temp:
                        shutil.copyfile(temp, out)
                        res["error"] = "PDF page fit failed (pypdf and ghostscript unavailable or refused)"
                        return res
            if need_color:
                if not _gs():
                    shutil.copyfile(stage, out)
                    res["error"] = "colour conversion needs ghostscript"
                    return res
                ok, msg = _gs_pdf(stage, out, width_pt=0, height_pt=0,
                                  color=plan.get("color_mode"), fit=False)
                res["attempts"].append({"ghostscript_color": ok, "msg": msg[-400:]})
                if not ok:
                    shutil.copyfile(stage, out)
                    res["error"] = "ghostscript colour conversion failed"
                    return res
                res["color_conversion"] = plan.get("color_mode")
            else:
                shutil.copyfile(stage, out)
        else:  # EPS
            if need_fit:
                ok, msg = _eps_wrap_fit(temp, out, float(plan["page_pt"][0]),
                                        float(plan["page_pt"][1]), bool(plan.get("transparent")),
                                        plan.get("background") or "white")
                res["attempts"].append({"eps_wrap_fit": ok, "msg": msg[-400:]})
                if not ok:
                    shutil.copyfile(temp, out)
                    res["error"] = "EPS fit wrapper failed"
                    return res
                res["fit"] = "tight_bbox_scale"
            else:
                shutil.copyfile(temp, out)
            if need_color:
                okc, msgc = _eps_recolor(out, out, plan.get("color_mode"))
                res["attempts"].append({"eps_recolor": okc, "msg": msgc[-300:]})
                if okc:
                    res["color_conversion"] = plan.get("color_mode")
                else:
                    res["error"] = "EPS colour substitution failed"
        res["bytes"] = out.stat().st_size
        return res
    except Exception as exc:
        res["error"] = f"{type(exc).__name__}: {exc}"
        return res


def reference_render(fig, plan, work: str | Path) -> dict:
    """Render the same prepared figure at the export dpi for the gate.

    Using the export dpi is important: the page layout must be the one that is
    actually recorded in the file, not a re-layout of the figure at a smaller
    probe size.  The comparison downsamples both sides to a common grid.
    """
    from PIL import Image
    work = Path(work)
    out = work / "reference.png"
    ref_dpi = float(plan.get("dpi") or PROBE_DPI)
    info = {"path": str(out), "dpi": ref_dpi, "fit": None, "target_px": None}
    try:
        try:
            fig.set_dpi(ref_dpi)
        except Exception:
            pass
        fig.savefig(out, format="png", dpi=ref_dpi,
                    transparent=bool(plan.get("transparent")),
                    facecolor=("none" if plan.get("transparent") else "auto"),
                    bbox_inches=("tight" if plan.get("_fit") == "tight" else None),
                    pad_inches=0.0 if plan.get("_fit") == "tight" else None)
        img = Image.open(out)
        img.load()
        tw = plan.get("fit_w_in") or plan.get("width_in") or 0
        th = plan.get("fit_h_in") or plan.get("height_in") or 0
        target = [max(1, int(round(tw * ref_dpi))),
                  max(1, int(round(th * ref_dpi)))]
        info["target_px"] = target
        if plan.get("_fit") == "tight" or img.size != tuple(target):
            img = _fit_raster(img, target, bool(plan.get("transparent")),
                              plan.get("background") or "white")
            img.save(out)
            info["fit"] = "tight_bbox_scale" if plan.get("_fit") == "tight" else "size_normalised"
        return info
    except Exception as exc:
        info["error"] = f"{type(exc).__name__}: {exc}"
        return info


def source_images(fig) -> list[dict]:
    """Raster arrays embedded in the figure, with their native effective ppi."""
    out = []
    try:
        from matplotlib.image import AxesImage, FigureImage
        fig.canvas.draw()
        r = fig.canvas.get_renderer()
        dpi = float(fig.dpi)
        for im in list(fig.findobj(AxesImage)) + list(fig.findobj(FigureImage)):
            try:
                if not im.get_visible():
                    continue
                arr = im.get_array()
                shape = tuple(int(x) for x in getattr(arr, "shape", ()))
                if len(shape) < 2:
                    continue
                hpx, wpx = shape[0], shape[1]
                bb = im.get_window_extent(r)
                wins, hins = max(bb.width / dpi, 1e-9), max(bb.height / dpi, 1e-9)
                out.append({"class": type(im).__name__, "array_shape": list(shape),
                            "pixel": [wpx, hpx],
                            "displayed_in": [round(wins, 4), round(hins, 4)],
                            "native_dpi": round(min(wpx / wins, hpx / hins), 2)})
            except Exception:
                pass
    except Exception:
        pass
    return out
