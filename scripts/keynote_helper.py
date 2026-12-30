#!/usr/bin/env python3
"""Zero-dependency CLI helper to control Apple Keynote 14.x on macOS via AppleScript."""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union


EXPORT_FORMAT_MAP = {
    "png": ("slide images", "PNG"),
    "jpeg": ("slide images", "JPEG"),
    "jpg": ("slide images", "JPEG"),
    "tiff": ("slide images", "TIFF"),
    "pdf": ("PDF", None),
    "pptx": ("Microsoft PowerPoint", None),
    "html": ("HTML", None),
    "movie": ("QuickTime movie", None),
    "keynote09": ("Keynote 09", None),
}

VALID_ALIGNMENTS = {"auto align", "center", "justify", "left", "right"}
VALID_VALIGNMENTS = {"bottom", "center", "top"}
VALID_CHART_TYPES = {
    "pie_2d", "vertical_bar_2d", "stacked_vertical_bar_2d",
    "horizontal_bar_2d", "stacked_horizontal_bar_2d",
    "pie_3d", "vertical_bar_3d", "stacked_vertical_bar_3d",
    "horizontal_bar_3d", "stacked_horizontal_bar_3d",
    "area_2d", "stacked_area_2d", "line_2d", "line_3d",
    "area_3d", "stacked_area_3d", "scatterplot_2d",
}
VALID_TRANSITIONS = {
    "no transition effect", "magic move", "shimmer", "sparkle", "swing",
    "object cube", "object flip", "object pop", "object push", "object revolve",
    "object zoom", "perspective", "clothesline", "confetti", "dissolve", "drop",
    "droplet", "fade through color", "grid", "iris", "move in", "push", "reveal",
    "switch", "wipe", "blinds", "color planes", "cube", "doorway", "fall", "flip",
    "flop", "mosaic", "page flip", "pivot", "reflection", "revolving door",
    "scale", "swap", "swoosh", "twirl", "twist", "fade and move",
}
PRORES_CODECS = {
    "AppleProRes422", "AppleProRes4444", "AppleProRes422LT",
    "AppleProRes422HQ", "AppleProRes422Proxy",
}

RS_CHAR = "\x1e"  # ASCII Record Separator
US_CHAR = "\x1f"  # ASCII Unit Separator


class JsonArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that emits structured JSON errors on stderr."""

    def error(self, message: str) -> None:  # type: ignore[override]
        print(json.dumps({"status": "error", "error": message}, indent=2), file=sys.stderr)
        sys.exit(2)


def as_quote(value: Any) -> str:
    """Safely encode a Python string into an AppleScript string expression."""
    s = str(value)
    parts: List[str] = []
    buf: List[str] = []
    for ch in s:
        if ch == "\\":
            buf.append("\\\\")
        elif ch == '"':
            buf.append('\\"')
        elif ch == "\n":
            parts.append('"' + "".join(buf) + '"')
            parts.append("linefeed")
            buf = []
        elif ch == "\r":
            continue
        elif ch == "\t":
            parts.append('"' + "".join(buf) + '"')
            parts.append("tab")
            buf = []
        else:
            buf.append(ch)
    if buf or not parts:
        parts.append('"' + "".join(buf) + '"')
    non_empty = [p for p in parts if p != '""']
    return " & ".join(non_empty) if non_empty else '""'


def hex_to_as_rgb(color: Any) -> str:
    """Convert '#RRGGBB', '#RGB', or 8-bit [r, g, b] (0..255) to AppleScript 16-bit RGB list."""
    if isinstance(color, (list, tuple)):
        if len(color) != 3:
            raise ValueError(f"Invalid RGB color list: {color!r} (expected 3 integers in 0..255)")
        vals: List[int] = []
        for ch in color:
            if isinstance(ch, bool) or not isinstance(ch, int):
                raise ValueError(f"Invalid RGB channel {ch!r}: expected integer in 0..255")
            if ch < 0 or ch > 255:
                raise ValueError(f"RGB channel {ch} out of range (expected 0..255)")
            vals.append(ch * 257)
        return f"{{{vals[0]}, {vals[1]}, {vals[2]}}}"
    if not isinstance(color, str):
        raise ValueError(f"Invalid color value: {color!r} (expected #RRGGBB or [r, g, b])")
    s = color.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        raise ValueError(f"Invalid hex color value: {color!r} (expected ASCII #RGB or #RRGGBB)")
    r = int(s[0:2], 16) * 257
    g = int(s[2:4], 16) * 257
    b = int(s[4:6], 16) * 257
    return f"{{{r}, {g}, {b}}}"


def validate_alignment(value: Any, kind: str = "horizontal") -> str:
    align = str(value).strip().lower()
    valid = VALID_ALIGNMENTS if kind == "horizontal" else VALID_VALIGNMENTS
    if align not in valid:
        raise ValueError(f"Invalid {kind} alignment {value!r}. Choose from: {', '.join(sorted(valid))}")
    return align


def as_finite_float(
    val: Any,
    label: str,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    exclusive_min: bool = False,
) -> float:
    """Validate that val is a finite int/float (excluding bool) within optional bounds."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{label} must be a number, got {type(val).__name__}: {val!r}")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"{label} must be finite, got {val!r}")
    if min_val is not None and (fval <= min_val if exclusive_min else fval < min_val):
        op = ">" if exclusive_min else ">="
        raise ValueError(f"{label} must be {op} {min_val}, got {fval}")
    if max_val is not None and fval > max_val:
        raise ValueError(f"{label} must be <= {max_val}, got {fval}")
    return fval


def validate_chart_data(data: Any) -> List[List[Union[int, float]]]:
    """Strictly validate chart data as a non-empty 2D list of finite numbers."""
    if not isinstance(data, list) or not data:
        raise ValueError("Chart 'data' must be a non-empty 2D list of finite numbers")
    validated: List[List[Union[int, float]]] = []
    expected_cols: Optional[int] = None
    for r_idx, row in enumerate(data):
        if not isinstance(row, list) or not row:
            raise ValueError(f"Chart data row {r_idx} must be a non-empty list of finite numbers")
        if expected_cols is None:
            expected_cols = len(row)
        elif len(row) != expected_cols:
            raise ValueError(
                f"Chart data row {r_idx} has {len(row)} values; expected {expected_cols}"
            )
        out_row: List[Union[int, float]] = []
        for c_idx, val in enumerate(row):
            as_finite_float(val, f"Chart data[{r_idx}][{c_idx}]")
            out_row.append(val)
        validated.append(out_row)
    return validated


def as_value(val: Any) -> str:
    """Convert a JSON cell value into an AppleScript literal."""
    if val is None:
        return "missing value"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        if not math.isfinite(val):
            raise ValueError(f"Numeric value must be finite, got {val!r}")
        return str(val)
    return as_quote(val)


def as_list(items: List[Any]) -> str:
    return "{" + ", ".join(as_value(x) for x in items) + "}"


def abs_path(path: str) -> str:
    return os.path.abspath(os.path.expanduser(path))


def run_applescript(script: str, timeout: int = 120, strip: bool = True) -> str:
    """Execute an AppleScript string via a UTF-8 temp file and return stdout."""
    fd, script_path = tempfile.mkstemp(suffix=".applescript")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tf:
            tf.write(script)
        proc = subprocess.run(
            ["osascript", script_path],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if proc.returncode != 0:
            stderr = proc.stderr.strip() or proc.stdout.strip()
            raise RuntimeError(f"osascript failed (code {proc.returncode}): {stderr}")
        return proc.stdout.strip() if strip else proc.stdout.rstrip("\n")
    finally:
        try:
            os.unlink(script_path)
        except OSError:
            pass


def emit_theme_lookup(theme_name: str, out_var: str = "chosenTheme") -> List[str]:
    q = as_quote(theme_name)
    return [
        f"set {out_var} to missing value",
        "repeat with t in themes",
        f"  if (name of t as text) is {q} then",
        f"    set {out_var} to t",
        "    exit repeat",
        "  end if",
        "end repeat",
        f"if {out_var} is missing value then",
        "  repeat with t in themes",
        f"    if (name of t as text) contains {q} then",
        f"      set {out_var} to t",
        "      exit repeat",
        "    end if",
        "  end repeat",
        "end if",
        f"if {out_var} is missing value then",
        f'  error "Keynote theme not found: " & {q}',
        "end if",
    ]


def emit_layout_lookup(layout_name: str, doc_var: str, out_var: str) -> List[str]:
    q = as_quote(layout_name)
    return [
        f"set {out_var} to missing value",
        f"repeat with sl in slide layouts of {doc_var}",
        f"  if name of sl is {q} then",
        f"    set {out_var} to sl",
        "    exit repeat",
        "  end if",
        "end repeat",
        f"if {out_var} is missing value then",
        f"  repeat with sl in slide layouts of {doc_var}",
        f"    if (name of sl as text) contains {q} then",
        f"      set {out_var} to sl",
        "      exit repeat",
        "    end if",
        "  end repeat",
        "end if",
    ]


def wrap_doc_guard(open_lines: List[str], body_lines: List[str], close_on_error: bool = True, doc_var: str = "docRef") -> List[str]:
    """Wrap Keynote document work so errors close any document we opened/created."""
    lines = ['tell application "Keynote"', f"  set {doc_var} to missing value"]
    lines.extend([f"  {l}" for l in open_lines])
    if close_on_error:
        lines.append("  try")
        lines.extend([f"    {l}" for l in body_lines])
        lines.append("  on error errMsg number errNum")
        lines.append(f"    if {doc_var} is not missing value then")
        lines.append("      try")
        lines.append(f"        close {doc_var} saving no")
        lines.append("      end try")
        lines.append("    end if")
        lines.append("    error errMsg number errNum")
        lines.append("  end try")
    else:
        lines.extend([f"  {l}" for l in body_lines])
    lines.append("end tell")
    return lines


def emit_transition_lines(transition: Dict[str, Any], slide_var: str) -> List[str]:
    effect = str(transition.get("effect", "no transition effect")).strip().lower()
    if effect not in VALID_TRANSITIONS:
        raise ValueError(f"Unknown transition effect: {effect!r}")
    parts = [f"transition effect:{effect}"]
    if "duration" in transition:
        dur = as_finite_float(transition["duration"], "transition.duration", min_val=0.0)
        parts.append(f"transition duration:{dur}")
    if "delay" in transition:
        delay = as_finite_float(transition["delay"], "transition.delay", min_val=0.0)
        parts.append(f"transition delay:{delay}")
    if "automatic" in transition:
        parts.append(f"automatic transition:{'true' if transition['automatic'] else 'false'}")
    return [f"set transition properties of {slide_var} to {{{', '.join(parts)}}}"]


def emit_rich_text_style(target_expr: str, style: Dict[str, Any]) -> List[str]:
    lines: List[str] = []
    if style.get("font"):
        lines.append(f"set font of {target_expr} to {as_quote(style['font'])}")
    if style.get("size") is not None:
        sz = as_finite_float(style["size"], "size", min_val=0.0, exclusive_min=True)
        lines.append(f"set size of {target_expr} to {sz}")
    if style.get("color"):
        lines.append(f"set color of {target_expr} to {hex_to_as_rgb(style['color'])}")
    return lines


def emit_element_lines(elem: Dict[str, Any], slide_var: str, idx: int) -> List[str]:
    """Emit AppleScript inside `tell <slide_var>` (required by Keynote 14.x; avoids post-hoc string replacement)."""
    etype = str(elem.get("type", "")).strip().lower()
    var = f"el{idx}"
    inner: List[str] = []

    if etype == "text":
        text = elem.get("text", "")
        props = [f"object text:{as_quote(text)}"]
        if elem.get("width") is not None:
            props.append(f"width:{int(as_finite_float(elem['width'], 'text.width', min_val=1))}")
        if elem.get("opacity") is not None:
            props.append(f"opacity:{int(as_finite_float(elem['opacity'], 'text.opacity', min_val=0, max_val=100))}")
        if elem.get("rotation") is not None:
            props.append(f"rotation:{int(as_finite_float(elem['rotation'], 'text.rotation', min_val=0, max_val=359))}")
        inner.append(f"set {var} to make new text item with properties {{{', '.join(props)}}}")
        inner.extend(emit_rich_text_style(f"object text of {var}", elem))
        if elem.get("width") is not None:
            inner.append(f"set width of {var} to {int(as_finite_float(elem['width'], 'text.width', min_val=1))}")
        if elem.get("x") is not None and elem.get("y") is not None:
            # Set position AFTER font/size so Keynote 14.x does not shift y around the text box midpoint.
            x_val = int(as_finite_float(elem["x"], "text.x"))
            y_val = int(as_finite_float(elem["y"], "text.y"))
            inner.append(f"set position of {var} to {{{x_val}, {y_val}}}")

    elif etype == "shape":
        props = []
        if elem.get("text") is not None:
            props.append(f"object text:{as_quote(elem['text'])}")
        if elem.get("x") is not None and elem.get("y") is not None:
            props.append(f"position:{{{int(elem['x'])}, {int(elem['y'])}}}")
        if elem.get("width") is not None:
            props.append(f"width:{int(elem['width'])}")
        if elem.get("height") is not None:
            props.append(f"height:{int(elem['height'])}")
        if elem.get("opacity") is not None:
            props.append(f"opacity:{int(elem['opacity'])}")
        if elem.get("rotation") is not None:
            props.append(f"rotation:{int(elem['rotation'])}")
        prop_clause = f" with properties {{{', '.join(props)}}}" if props else ""
        inner.append(f"set {var} to make new shape{prop_clause}")
        if elem.get("text"):
            inner.extend(emit_rich_text_style(f"object text of {var}", elem))

    elif etype == "card":
        # Keynote 14.x requires >=2 rows/cols on initial `make new table`; create 2x2, zero headers, then trim to 1x1.
        w = int(elem.get("width", 400))
        h = int(elem.get("height", 120))
        x = int(elem.get("x", 0))
        y = int(elem.get("y", 0))
        align = validate_alignment(elem.get("alignment", "center"), "horizontal")
        valign = validate_alignment(elem.get("vertical_alignment", "center"), "vertical")
        inner.append(f"set {var} to make new table with properties {{row count:2, column count:2}}")
        inner.append(f"set header row count of {var} to 0")
        inner.append(f"set header column count of {var} to 0")
        inner.append(f"set footer row count of {var} to 0")
        inner.append(f"delete row 2 of {var}")
        inner.append(f"delete column 2 of {var}")
        inner.append(f"set position of {var} to {{{x}, {y}}}")
        inner.append(f"set width of column 1 of {var} to {w}")
        inner.append(f"set height of row 1 of {var} to {h}")
        cvar = f"cell 1 of {var}"
        if elem.get("background_color"):
            inner.append(f"set background color of {cvar} to {hex_to_as_rgb(elem['background_color'])}")
        if elem.get("text") is not None:
            inner.append(f"set value of {cvar} to {as_quote(elem['text'])}")
        if elem.get("font"):
            inner.append(f"set font name of {cvar} to {as_quote(elem['font'])}")
        if elem.get("size") is not None:
            sz = as_finite_float(elem["size"], "card.size", min_val=0.0, exclusive_min=True)
            inner.append(f"set font size of {cvar} to {sz}")
        if elem.get("color"):
            inner.append(f"set text color of {cvar} to {hex_to_as_rgb(elem['color'])}")
        inner.append(f"set alignment of {cvar} to {align}")
        inner.append(f"set vertical alignment of {cvar} to {valign}")
        wrap = elem.get("text_wrap", True)
        inner.append(f"set text wrap of {cvar} to {'true' if wrap else 'false'}")

    elif etype == "image":
        img_path = abs_path(elem["path"])
        if not os.path.exists(img_path):
            raise FileNotFoundError(f"Image file not found: {img_path}")
        props = [f"file:(POSIX file {as_quote(img_path)})"]
        if elem.get("x") is not None and elem.get("y") is not None:
            props.append(f"position:{{{int(elem['x'])}, {int(elem['y'])}}}")
        if elem.get("width") is not None:
            props.append(f"width:{int(elem['width'])}")
        if elem.get("height") is not None:
            props.append(f"height:{int(elem['height'])}")
        if elem.get("opacity") is not None:
            props.append(f"opacity:{int(elem['opacity'])}")
        if elem.get("rotation") is not None:
            props.append(f"rotation:{int(elem['rotation'])}")
        if elem.get("description"):
            props.append(f"description:{as_quote(elem['description'])}")
        inner.append(f"set {var} to make new image with properties {{{', '.join(props)}}}")

    elif etype == "line":
        start = elem.get("start", [100, 100])
        end = elem.get("end", [500, 100])
        props = [
            f"start point:{{{int(start[0])}, {int(start[1])}}}",
            f"end point:{{{int(end[0])}, {int(end[1])}}}",
        ]
        if elem.get("rotation") is not None:
            props.append(f"rotation:{int(elem['rotation'])}")
        inner.append(f"set {var} to make new line with properties {{{', '.join(props)}}}")

    elif etype == "table":
        headers = elem.get("headers") or []
        rows = elem.get("rows") or []
        all_rows = ([headers] if headers else []) + rows
        if not all_rows:
            raise ValueError("Table element must define headers or rows")
        row_count = len(all_rows)
        col_count = max(len(r) for r in all_rows)
        init_rows = max(2, row_count)
        init_cols = max(2, col_count)
        header_rows = int(elem.get("header_rows", 1 if headers else 0))
        header_cols = int(elem.get("header_columns", 0))
        footer_rows = int(elem.get("footer_rows", 0))
        align = validate_alignment(elem.get("alignment", "left"), "horizontal")
        valign = validate_alignment(elem.get("vertical_alignment", "center"), "vertical")

        inner.append(f"set {var} to make new table with properties {{row count:{init_rows}, column count:{init_cols}}}")
        inner.append(f"set header row count of {var} to {header_rows}")
        inner.append(f"set header column count of {var} to {header_cols}")
        inner.append(f"set footer row count of {var} to {footer_rows}")
        if row_count < init_rows:
            inner.append(f"delete row {init_rows} of {var}")
        if col_count < init_cols:
            inner.append(f"delete column {init_cols} of {var}")
        if elem.get("name"):
            inner.append(f"set name of {var} to {as_quote(elem['name'])}")
        if elem.get("x") is not None and elem.get("y") is not None:
            inner.append(f"set position of {var} to {{{int(elem['x'])}, {int(elem['y'])}}}")
        if elem.get("width") is not None:
            inner.append(f"set width of {var} to {int(elem['width'])}")
        if elem.get("height") is not None:
            inner.append(f"set height of {var} to {int(elem['height'])}")

        base_range = f"cell range of {var}"
        if elem.get("font"):
            inner.append(f"set font name of {base_range} to {as_quote(elem['font'])}")
        if elem.get("font_size") is not None:
            fsz = as_finite_float(elem["font_size"], "table.font_size", min_val=0.0, exclusive_min=True)
            inner.append(f"set font size of {base_range} to {fsz}")
        if elem.get("body_bg"):
            inner.append(f"set background color of {base_range} to {hex_to_as_rgb(elem['body_bg'])}")
        if elem.get("body_text_color"):
            inner.append(f"set text color of {base_range} to {hex_to_as_rgb(elem['body_text_color'])}")
        inner.append(f"set alignment of {base_range} to {align}")
        inner.append(f"set vertical alignment of {base_range} to {valign}")
        wrap = elem.get("text_wrap", True)
        inner.append(f"set text wrap of {base_range} to {'true' if wrap else 'false'}")

        for r_idx, row_vals in enumerate(all_rows, start=1):
            is_header = r_idx <= header_rows
            if is_header:
                if elem.get("header_bg"):
                    inner.append(f"set background color of row {r_idx} of {var} to {hex_to_as_rgb(elem['header_bg'])}")
                if elem.get("header_text_color"):
                    inner.append(f"set text color of row {r_idx} of {var} to {hex_to_as_rgb(elem['header_text_color'])}")
                if elem.get("header_font"):
                    inner.append(f"set font name of row {r_idx} of {var} to {as_quote(elem['header_font'])}")
                if elem.get("header_font_size") is not None:
                    hfsz = as_finite_float(elem["header_font_size"], "table.header_font_size", min_val=0.0, exclusive_min=True)
                    inner.append(f"set font size of row {r_idx} of {var} to {hfsz}")
            elif elem.get("alt_row_bg") and ((r_idx - header_rows) % 2 == 0):
                inner.append(f"set background color of row {r_idx} of {var} to {hex_to_as_rgb(elem['alt_row_bg'])}")
            for c_idx in range(1, col_count + 1):
                val = row_vals[c_idx - 1] if (c_idx - 1) < len(row_vals) else None
                if val is not None:
                    inner.append(f"set value of cell {c_idx} of row {r_idx} of {var} to {as_value(val)}")

        if elem.get("col_widths"):
            for c_idx, cw in enumerate(elem["col_widths"], start=1):
                if c_idx <= col_count:
                    inner.append(f"set width of column {c_idx} of {var} to {int(cw)}")
        if elem.get("row_heights"):
            for r_idx, rh in enumerate(elem["row_heights"], start=1):
                if r_idx <= row_count:
                    inner.append(f"set height of row {r_idx} of {var} to {int(rh)}")

    elif etype == "chart":
        ctype = str(elem.get("chart_type", "vertical_bar_2d")).strip().lower()
        if ctype not in VALID_CHART_TYPES:
            raise ValueError(f"Unknown chart_type: {ctype!r}")
        group_raw = str(elem.get("group_by", "column")).strip().lower()
        group_map = {
            "row": "chart row",
            "chart row": "chart row",
            "column": "chart column",
            "chart column": "chart column",
        }
        if group_raw not in group_map:
            raise ValueError(
                f"Invalid chart group_by {elem.get('group_by')!r}. Choose from: row, column, chart row, chart column"
            )
        group_by = group_map[group_raw]
        row_names = elem.get("row_names") or []
        col_names = elem.get("column_names") or []
        if not isinstance(row_names, list) or not isinstance(col_names, list):
            raise ValueError("Chart 'row_names' and 'column_names' must be lists")
        clean_data = validate_chart_data(elem.get("data"))
        data_as = "{" + ", ".join("{" + ", ".join(str(x) for x in row) + "}" for row in clean_data) + "}"
        inner.append(
            f"add chart row names {as_list(row_names)} column names {as_list(col_names)} "
            f"data {data_as} type {ctype} group by {group_by}"
        )
        inner.append("set chObj to last chart")
        if elem.get("x") is not None and elem.get("y") is not None:
            inner.append(f"set position of chObj to {{{int(elem['x'])}, {int(elem['y'])}}}")
        if elem.get("width") is not None:
            inner.append(f"set width of chObj to {int(elem['width'])}")
        if elem.get("height") is not None:
            inner.append(f"set height of chObj to {int(elem['height'])}")

    else:
        raise ValueError(f"Unsupported element type: {etype!r}")

    return [f"tell {slide_var}"] + [f"  {line}" for line in inner] + ["end tell"]


def emit_export_lines(doc_var: str, fmt: str, out_path: str, options: Optional[Dict[str, Any]] = None) -> List[str]:
    options = options or {}
    fmt_key = fmt.lower()
    if fmt_key not in EXPORT_FORMAT_MAP:
        raise ValueError(f"Unsupported export format {fmt!r}. Choose from: {', '.join(sorted(EXPORT_FORMAT_MAP))}")
    as_fmt, img_fmt = EXPORT_FORMAT_MAP[fmt_key]
    target = abs_path(out_path)

    if as_fmt == "QuickTime movie":
        ext = os.path.splitext(target)[1].lower()
        movie_format = options.get("movie_format")
        movie_codec = options.get("movie_codec")
        if ext == ".mov" and not (movie_format == "native size" and movie_codec in PRORES_CODECS):
            raise ValueError(
                "Keynote 14.4 rejects '.mov' for H.264/HEVC preset movie exports (error 6). "
                "Use a '.m4v' output path, or pass --movie-format 'native size' with a ProRes codec."
            )

    if as_fmt in ("slide images", "HTML"):
        os.makedirs(target, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)

    prop_parts: List[str] = []
    if img_fmt:
        prop_parts.append(f"image format:{img_fmt}")
        if img_fmt == "JPEG" and options.get("compression") is not None:
            comp = as_finite_float(options["compression"], "JPEG compression", min_val=0.0, max_val=1.0)
            prop_parts.append(f"compression factor:{comp}")
    if as_fmt == "PDF":
        if options.get("pdf_quality"):
            prop_parts.append(f"PDF image quality:{options['pdf_quality']}")
        if options.get("export_style"):
            prop_parts.append(f"export style:{options['export_style']}")
    if as_fmt == "QuickTime movie":
        if options.get("movie_format"):
            prop_parts.append(f"movie format:{options['movie_format']}")
        if options.get("movie_codec"):
            prop_parts.append(f"movie codec:{options['movie_codec']}")
        if options.get("movie_framerate"):
            prop_parts.append(f"movie framerate:{options['movie_framerate']}")
    if options.get("skipped_slides") is not None:
        prop_parts.append(f"skipped slides:{'true' if options['skipped_slides'] else 'false'}")
    if options.get("all_stages") is not None:
        prop_parts.append(f"all stages:{'true' if options['all_stages'] else 'false'}")
    if options.get("slide_numbers") is not None:
        prop_parts.append(f"slide numbers:{'true' if options['slide_numbers'] else 'false'}")

    prop_clause = f" with properties {{{', '.join(prop_parts)}}}" if prop_parts else ""
    return [f"export {doc_var} to (POSIX file {as_quote(target)}) as {as_fmt}{prop_clause}"]


def emit_slide_populate(slide_spec: Dict[str, Any], slide_var: str, slide_idx: int, doc_var: str = "docRef") -> List[str]:
    lines: List[str] = []
    if slide_spec.get("layout") and slide_spec.get("_apply_layout"):
        lyt_var = f"upLyt{slide_idx}"
        lines.extend(emit_layout_lookup(slide_spec["layout"], doc_var, lyt_var))
        lines.append(f"if {lyt_var} is not missing value then set base layout of {slide_var} to {lyt_var}")
    if "title_showing" in slide_spec:
        lines.append(f"set title showing of {slide_var} to {'true' if slide_spec['title_showing'] else 'false'}")
    if "body_showing" in slide_spec:
        lines.append(f"set body showing of {slide_var} to {'true' if slide_spec['body_showing'] else 'false'}")
    if slide_spec.get("title") is not None:
        lines.append(f"set title showing of {slide_var} to true")
        lines.append(f"set object text of default title item of {slide_var} to {as_quote(slide_spec['title'])}")
        if slide_spec.get("title_style"):
            lines.extend(emit_rich_text_style(f"object text of default title item of {slide_var}", slide_spec["title_style"]))
    if slide_spec.get("body") is not None:
        lines.append(f"set body showing of {slide_var} to true")
        lines.append(f"set object text of default body item of {slide_var} to {as_quote(slide_spec['body'])}")
        if slide_spec.get("body_style"):
            lines.extend(emit_rich_text_style(f"object text of default body item of {slide_var}", slide_spec["body_style"]))
    if slide_spec.get("presenter_notes") is not None:
        lines.append(f"set presenter notes of {slide_var} to {as_quote(slide_spec['presenter_notes'])}")
    if "skipped" in slide_spec:
        lines.append(f"set skipped of {slide_var} to {'true' if slide_spec['skipped'] else 'false'}")
    if slide_spec.get("transition"):
        lines.extend(emit_transition_lines(slide_spec["transition"], slide_var))
    for el_idx, elem in enumerate(slide_spec.get("elements") or [], start=1):
        lines.extend(emit_element_lines(elem, slide_var, slide_idx * 1000 + el_idx))
    return lines


def cmd_status(_args: argparse.Namespace) -> None:
    out = run_applescript(
        'tell application "Keynote"\n'
        '  return version & "|" & (count of documents)\n'
        "end tell"
    )
    ver, doc_count = out.split("|", 1)
    print(json.dumps({"app": "Keynote", "version": ver, "open_documents": int(doc_count)}, indent=2))


def cmd_themes(_args: argparse.Namespace) -> None:
    out = run_applescript(
        'tell application "Keynote"\n'
        "  set outList to {}\n"
        "  repeat with t in themes\n"
        "    set end of outList to (name of t as text)\n"
        "  end repeat\n"
        "  set AppleScript's text item delimiters to linefeed\n"
        "  return outList as text\n"
        "end tell"
    )
    themes = [line for line in out.splitlines() if line.strip()]
    print(json.dumps({"count": len(themes), "themes": themes}, indent=2))


def _doc_preamble(file_path: Optional[str], active: bool) -> Tuple[List[str], bool]:
    if active or not file_path:
        return ["set docRef to front document"], False
    p = abs_path(file_path)
    if not os.path.exists(p):
        raise FileNotFoundError(f"Keynote file not found: {p}")
    return [f"set docRef to open (POSIX file {as_quote(p)})"], True


def cmd_layouts(args: argparse.Namespace) -> None:
    preamble, opened = _doc_preamble(args.file, args.active)
    body = [
        "set outList to {}",
        "repeat with sl in slide layouts of docRef",
        "  set end of outList to (name of sl as text)",
        "end repeat",
        "set AppleScript's text item delimiters to linefeed",
        "set res to outList as text",
    ]
    if opened and not args.keep_open:
        body.append("close docRef saving no")
    body.append("return res")
    script = "\n".join(wrap_doc_guard(preamble, body, close_on_error=opened))
    out = run_applescript(script)
    layouts = [l for l in out.splitlines() if l.strip()]
    print(json.dumps({"count": len(layouts), "layouts": layouts}, indent=2))


def cmd_inspect(args: argparse.Namespace) -> None:
    preamble, opened = _doc_preamble(args.file, args.active)
    body = [
        "set usSep to character id 31",
        "set rsSep to character id 30",
        "set docName to name of docRef as text",
        "set docTheme to name of document theme of docRef as text",
        "set docW to width of docRef",
        "set docH to height of docRef",
        "set slideLines to {}",
        "set sIdx to 0",
        "repeat with s in slides of docRef",
        "  set sIdx to sIdx + 1",
        "  set sn to slide number of s",
        "  set ln to name of base layout of s as text",
        "  set sk to skipped of s",
        "  set tc to count of text items of s",
        "  set sc to count of shapes of s",
        "  set ic to count of images of s",
        "  set tbc to count of tables of s",
        "  set chc to count of charts of s",
        "  set nt to (presenter notes of s as text)",
        '  set ttl to ""',
        "  try",
        "    if title showing of s then set ttl to (object text of default title item of s as text)",
        "  end try",
        "  set end of slideLines to ((sIdx as text) & usSep & (sn as text) & usSep & ln & usSep & (sk as text) & usSep & (tc as text) & usSep & (sc as text) & usSep & (ic as text) & usSep & (tbc as text) & usSep & (chc as text) & usSep & ((length of nt) as text) & usSep & ttl)",
        "end repeat",
        "set AppleScript's text item delimiters to rsSep",
        'set res to docName & rsSep & docTheme & rsSep & docW & "x" & docH & rsSep & (slideLines as text)',
    ]
    if opened and not args.keep_open:
        body.append("close docRef saving no")
    body.append("return res")
    script = "\n".join(wrap_doc_guard(preamble, body, close_on_error=opened))
    out = run_applescript(script, strip=False)
    records = out.split(RS_CHAR)
    name, theme, dims = records[0], records[1], records[2]
    w_s, h_s = dims.split("x", 1)
    slides = []
    for rec in records[3:]:
        if not rec:
            continue
        parts = rec.split(US_CHAR)
        if len(parts) < 11:
            continue
        slides.append({
            "slide_index": int(parts[0]),
            "slide_number": int(parts[1]),
            "layout": parts[2],
            "skipped": parts[3] == "true",
            "text_items": int(parts[4]),
            "shapes": int(parts[5]),
            "images": int(parts[6]),
            "tables": int(parts[7]),
            "charts": int(parts[8]),
            "notes_length": int(parts[9]),
            "default_title": parts[10],
        })
    print(json.dumps({
        "name": name,
        "theme": theme,
        "width": int(w_s),
        "height": int(h_s),
        "slide_count": len(slides),
        "slides": slides,
    }, indent=2))


def cmd_build(args: argparse.Namespace) -> None:
    spec_path = abs_path(args.spec)
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    theme = spec.get("theme", "Basic White")
    width = spec.get("width", 1920)
    height = spec.get("height", 1080)
    slides = spec.get("slides") or []
    if not slides:
        raise ValueError("Deck spec must contain at least one slide in 'slides'")

    doc_props = [f"width:{int(width)}", f"height:{int(height)}"]
    if spec.get("slide_numbers") is not None:
        doc_props.append(f"slide numbers showing:{'true' if spec['slide_numbers'] else 'false'}")
    if spec.get("auto_loop") is not None:
        doc_props.append(f"auto loop:{'true' if spec['auto_loop'] else 'false'}")
    if spec.get("auto_play") is not None:
        doc_props.append(f"auto play:{'true' if spec['auto_play'] else 'false'}")
    if spec.get("auto_restart") is not None:
        doc_props.append(f"auto restart:{'true' if spec['auto_restart'] else 'false'}")
    if spec.get("maximum_idle_duration") is not None:
        doc_props.append(f"maximum idle duration:{int(spec['maximum_idle_duration'])}")

    open_lines = emit_theme_lookup(theme, "chosenTheme") + [
        f"set docRef to make new document with properties {{document theme:chosenTheme, {', '.join(doc_props)}}}"
    ]

    body: List[str] = []
    for idx, slide_spec in enumerate(slides, start=1):
        svar = f"s{idx}"
        if idx == 1:
            body.append(f"set {svar} to slide 1 of docRef")
            if slide_spec.get("layout"):
                body.extend(emit_layout_lookup(slide_spec["layout"], "docRef", f"lyt{idx}"))
                body.append(f"if lyt{idx} is not missing value then set base layout of {svar} to lyt{idx}")
        else:
            if slide_spec.get("layout"):
                body.extend(emit_layout_lookup(slide_spec["layout"], "docRef", f"lyt{idx}"))
                body.append(f"if lyt{idx} is not missing value then")
                body.append(f"  set {svar} to make new slide at end of slides of docRef with properties {{base layout:lyt{idx}}}")
                body.append("else")
                body.append(f"  set {svar} to make new slide at end of slides of docRef")
                body.append("end if")
            else:
                body.append(f"set {svar} to make new slide at end of slides of docRef")
        body.extend(emit_slide_populate(slide_spec, svar, idx))

    body.append("set current slide of docRef to slide 1 of docRef")

    saved_path = None
    if args.out:
        saved_path = abs_path(args.out)
        os.makedirs(os.path.dirname(saved_path) or ".", exist_ok=True)
        body.append(f"save docRef in (POSIX file {as_quote(saved_path)})")

    exports: List[Dict[str, str]] = []
    if args.export_png:
        png_dir = abs_path(args.export_png)
        body.extend(emit_export_lines("docRef", "png", png_dir))
        exports.append({"format": "png", "path": png_dir})
    if args.export_pdf:
        pdf_path = abs_path(args.export_pdf)
        body.extend(emit_export_lines("docRef", "pdf", pdf_path, {"pdf_quality": "Best"}))
        exports.append({"format": "pdf", "path": pdf_path})
    if args.export_pptx:
        pptx_path = abs_path(args.export_pptx)
        body.extend(emit_export_lines("docRef", "pptx", pptx_path))
        exports.append({"format": "pptx", "path": pptx_path})
    if args.export_movie:
        mov_path = abs_path(args.export_movie)
        body.extend(emit_export_lines("docRef", "movie", mov_path, {"movie_format": "format1080p"}))
        exports.append({"format": "movie", "path": mov_path})

    if args.open:
        body.append("activate")
    else:
        body.append("close docRef saving no")

    script = "\n".join(wrap_doc_guard(open_lines, body, close_on_error=True))
    run_applescript(script, timeout=300)

    result: Dict[str, Any] = {
        "status": "ok",
        "theme": theme,
        "width": width,
        "height": height,
        "slide_count": len(slides),
        "saved_keynote": saved_path,
        "exports": exports,
    }
    if args.export_png:
        png_files = sorted(str(p) for p in Path(abs_path(args.export_png)).glob("*.png"))
        result["png_files"] = png_files
    print(json.dumps(result, indent=2))


def cmd_edit(args: argparse.Namespace) -> None:
    in_path = abs_path(args.file)
    if not os.path.exists(in_path):
        raise FileNotFoundError(f"Keynote file not found: {in_path}")
    with open(abs_path(args.spec), "r", encoding="utf-8") as f:
        edits = json.load(f)

    open_lines = [f"set docRef to open (POSIX file {as_quote(in_path)})"]
    body: List[str] = []
    for u_idx, upd in enumerate(edits.get("update_slides") or [], start=1):
        raw_idx = upd.get("slide_index", upd.get("slide_number"))
        if raw_idx is None or isinstance(raw_idx, bool):
            raise ValueError(f"update_slides[{u_idx - 1}] must specify a 1-based 'slide_index' (or 'slide_number')")
        snum = int(raw_idx)
        if snum < 1:
            raise ValueError(f"update_slides[{u_idx - 1}] index must be >= 1, got {snum}")
        svar = f"u{u_idx}"
        body.append(f"set {svar} to slide {snum} of docRef")
        upd_copy = dict(upd)
        if upd_copy.get("layout"):
            upd_copy["_apply_layout"] = True
        body.extend(emit_slide_populate(upd_copy, svar, 900 + u_idx))

    for a_idx, slide_spec in enumerate(edits.get("append_slides") or [], start=1):
        svar = f"a{a_idx}"
        if slide_spec.get("layout"):
            body.extend(emit_layout_lookup(slide_spec["layout"], "docRef", f"alyt{a_idx}"))
            body.append(f"if alyt{a_idx} is not missing value then")
            body.append(f"  set {svar} to make new slide at end of slides of docRef with properties {{base layout:alyt{a_idx}}}")
            body.append("else")
            body.append(f"  set {svar} to make new slide at end of slides of docRef")
            body.append("end if")
        else:
            body.append(f"set {svar} to make new slide at end of slides of docRef")
        body.extend(emit_slide_populate(slide_spec, svar, 1500 + a_idx))

    # Delete highest slide indices first so earlier indices don't shift.
    for dnum in sorted((int(x) for x in (edits.get("delete_slides") or [])), reverse=True):
        body.append(f"delete slide {dnum} of docRef")

    out_path = abs_path(args.out) if args.out else in_path
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    if args.out and out_path != in_path:
        body.append(f"save docRef in (POSIX file {as_quote(out_path)})")
    else:
        body.append("save docRef")

    if args.export_png:
        body.extend(emit_export_lines("docRef", "png", args.export_png))
    if args.open:
        body.append("activate")
    else:
        body.append("close docRef saving no")

    script = "\n".join(wrap_doc_guard(open_lines, body, close_on_error=True))
    run_applescript(script, timeout=300)
    print(json.dumps({"status": "ok", "output": out_path}, indent=2))


def cmd_export(args: argparse.Namespace) -> None:
    preamble, opened = _doc_preamble(args.file, args.active)
    opts = {
        "compression": args.compression,
        "pdf_quality": args.pdf_quality,
        "export_style": args.export_style,
        "movie_format": args.movie_format,
        "movie_codec": args.movie_codec,
        "movie_framerate": args.movie_framerate,
        "skipped_slides": args.skipped_slides,
        "all_stages": args.all_stages,
        "slide_numbers": args.slide_numbers,
    }
    body = emit_export_lines("docRef", args.format, args.out, opts)
    if opened and not args.keep_open:
        body.append("close docRef saving no")
    script = "\n".join(wrap_doc_guard(preamble, body, close_on_error=opened))
    run_applescript(script, timeout=300)
    print(json.dumps({"status": "ok", "format": args.format, "out": abs_path(args.out)}, indent=2))


def cmd_image_slides(args: argparse.Namespace) -> None:
    """Create exactly 1 fitted, centered slide per image (avoids Keynote 14.4 `make image slides` duplication bug)."""
    img_paths = [abs_path(p) for p in args.images]
    for p in img_paths:
        if not os.path.exists(p):
            raise FileNotFoundError(f"Image not found: {p}")
    width = int(args.width)
    height = int(args.height)
    pad = int(args.padding)
    title_reserve = 70 if args.titles else 0
    box_w = max(100, width - 2 * pad)
    box_h = max(100, height - 2 * pad - title_reserve)
    theme = args.theme or "Basic Black"
    is_dark = any(k in theme.lower() for k in ("black", "dark", "slate", "chalkboard", "midnight", "graphite"))
    title_color = args.title_color or ("#F8FAFC" if is_dark else "#0F172A")

    open_lines = emit_theme_lookup(theme, "chosenTheme") + [
        f"set docRef to make new document with properties {{document theme:chosenTheme, width:{width}, height:{height}}}"
    ]
    body = emit_layout_lookup("Blank", "docRef", "blankLyt")
    for idx, p in enumerate(img_paths, start=1):
        svar = f"is{idx}"
        if idx == 1:
            body.append(f"set {svar} to slide 1 of docRef")
            body.append(f"if blankLyt is not missing value then set base layout of {svar} to blankLyt")
        else:
            body.append("if blankLyt is not missing value then")
            body.append(f"  set {svar} to make new slide at end of slides of docRef with properties {{base layout:blankLyt}}")
            body.append("else")
            body.append(f"  set {svar} to make new slide at end of slides of docRef")
            body.append("end if")
        body.append(f"set title showing of {svar} to false")
        body.append(f"set body showing of {svar} to false")
        body.append(f"tell {svar}")
        body.append(f"  set imObj to make new image with properties {{file:(POSIX file {as_quote(p)})}}")
        body.append("  set iw to width of imObj")
        body.append("  set ih to height of imObj")
        body.append(f"  set scaleW to {box_w} / iw")
        body.append(f"  set scaleH to {box_h} / ih")
        body.append("  if scaleW < scaleH then")
        body.append("    set sc to scaleW")
        body.append("  else")
        body.append("    set sc to scaleH")
        body.append("  end if")
        body.append("  set nw to (iw * sc)")
        body.append("  set nh to (ih * sc)")
        body.append("  set width of imObj to nw")
        body.append("  set height of imObj to nh")
        body.append(f"  set position of imObj to {{(({width} - nw) / 2), ({pad} + ({box_h} - nh) / 2)}}")
        if args.titles:
            stem = Path(p).stem
            body.append(
                f"  set tObj to make new text item with properties "
                f"{{object text:{as_quote(stem)}, position:{{{pad}, {height - pad - 48}}}, width:{box_w}, height:48}}"
            )
            body.append('  set font of object text of tObj to "AvenirNext-Medium"')
            body.append("  set size of object text of tObj to 24.0")
            body.append(f"  set color of object text of tObj to {hex_to_as_rgb(title_color)}")
        body.append("end tell")

    body.append("set current slide of docRef to slide 1 of docRef")
    out_path = abs_path(args.out) if args.out else None
    if out_path:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        body.append(f"save docRef in (POSIX file {as_quote(out_path)})")
    if args.open:
        body.append("activate")
    else:
        body.append("close docRef saving no")

    script = "\n".join(wrap_doc_guard(open_lines, body, close_on_error=True))
    run_applescript(script, timeout=180)
    print(json.dumps({
        "status": "ok",
        "theme": theme,
        "width": width,
        "height": height,
        "slides_added": len(img_paths),
        "out": out_path,
    }, indent=2))


def cmd_control(args: argparse.Namespace) -> None:
    action = args.action
    lines = ['tell application "Keynote"']
    if action == "start":
        preamble, _ = _doc_preamble(args.file, args.active)
        lines.extend([f"  {l}" for l in preamble])
        lines.append("  activate")
        if args.from_slide:
            lines.append(f"  start docRef from slide {int(args.from_slide)} of docRef")
        else:
            lines.append("  start docRef")
    elif action == "stop":
        lines.append("  stop slideshow")
    elif action == "next":
        lines.append("  show next")
    elif action == "prev":
        lines.append("  show previous")
    elif action == "status":
        lines.append("  return (playing as text)")
    lines.append("end tell")
    out = run_applescript("\n".join(lines))
    print(json.dumps({"status": "ok", "action": action, "output": out}, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = JsonArgumentParser(description="Control Apple Keynote on macOS via AppleScript.")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("status", help="Show Keynote version and open document count.")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("themes", help="List available Keynote theme names.")
    sp.set_defaults(func=cmd_themes)

    sp = sub.add_parser("layouts", help="List slide layouts in a Keynote document.")
    sp.add_argument("--file")
    sp.add_argument("--active", action="store_true")
    sp.add_argument("--keep-open", action="store_true")
    sp.set_defaults(func=cmd_layouts)

    sp = sub.add_parser("inspect", help="Inspect slides and element counts in a presentation.")
    sp.add_argument("--file")
    sp.add_argument("--active", action="store_true")
    sp.add_argument("--keep-open", action="store_true")
    sp.set_defaults(func=cmd_inspect)

    sp = sub.add_parser("build", help="Build a Keynote presentation from a JSON spec.")
    sp.add_argument("--spec", required=True)
    sp.add_argument("--out")
    sp.add_argument("--export-png")
    sp.add_argument("--export-pdf")
    sp.add_argument("--export-pptx")
    sp.add_argument("--export-movie")
    sp.add_argument("--open", action="store_true")
    sp.set_defaults(func=cmd_build)

    sp = sub.add_parser("edit", help="Edit an existing Keynote presentation using a JSON patch spec.")
    sp.add_argument("--file", required=True)
    sp.add_argument("--spec", required=True)
    sp.add_argument("--out")
    sp.add_argument("--export-png")
    sp.add_argument("--open", action="store_true")
    sp.set_defaults(func=cmd_edit)

    sp = sub.add_parser("export", help="Export a Keynote file to PDF, PPTX, images, HTML, or movie.")
    sp.add_argument("--file")
    sp.add_argument("--active", action="store_true")
    sp.add_argument("--format", required=True, choices=sorted(EXPORT_FORMAT_MAP))
    sp.add_argument("--out", required=True)
    sp.add_argument("--compression", type=float)
    sp.add_argument("--pdf-quality", choices=["Good", "Better", "Best"])
    sp.add_argument("--export-style", choices=["IndividualSlides", "SlideWithNotes", "Handouts"])
    sp.add_argument("--movie-format", choices=["format360p", "format540p", "format720p", "format1080p", "format2160p", "native size"])
    sp.add_argument("--movie-codec", choices=["h264", "AppleProRes422", "AppleProRes4444", "AppleProRes422LT", "AppleProRes422HQ", "AppleProRes422Proxy", "HEVC"])
    sp.add_argument("--movie-framerate", choices=["FPS12", "FPS2398", "FPS24", "FPS25", "FPS2997", "FPS30", "FPS50", "FPS5994", "FPS60"])
    sp.add_argument("--skipped-slides", action=argparse.BooleanOptionalAction, default=None)
    sp.add_argument("--all-stages", action=argparse.BooleanOptionalAction, default=None)
    sp.add_argument("--slide-numbers", action=argparse.BooleanOptionalAction, default=None)
    sp.add_argument("--keep-open", action="store_true")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("image-slides", help="Create 1 fitted slide per image file.")
    sp.add_argument("--images", nargs="+", required=True)
    sp.add_argument("--theme", default="Basic Black")
    sp.add_argument("--width", type=int, default=1920)
    sp.add_argument("--height", type=int, default=1080)
    sp.add_argument("--padding", type=int, default=40)
    sp.add_argument("--titles", action="store_true")
    sp.add_argument("--title-color", help="Hex color for --titles captions (e.g. #FFFFFF).")
    sp.add_argument("--out")
    sp.add_argument("--open", action="store_true")
    sp.set_defaults(func=cmd_image_slides)

    sp = sub.add_parser("control", help="Control slideshow playback.")
    sp.add_argument("action", choices=["start", "stop", "next", "prev", "status"])
    sp.add_argument("--file")
    sp.add_argument("--active", action="store_true")
    sp.add_argument("--from-slide", type=int)
    sp.set_defaults(func=cmd_control)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
