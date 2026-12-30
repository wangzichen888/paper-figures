"""Shared CSV and parameter contracts for built-in builders (used by both static check and build)."""
from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import numpy as np

from .recipes.curves import validate_roc_curve

_COMMON_TOP_PARAMS: frozenset[str] = frozenset({
    "width_mm",
    "height_mm",
    "theme",
    "title",
    "subtitle",
    "xlabel",
    "ylabel",
    "note",
    "left",
    "right",
    "top",
    "bottom",
})

_COMMON_SUB_PARAMS: frozenset[str] = frozenset({
    "title",
    "xlabel",
    "ylabel",
})

_BUILDER_SPECIFIC_PARAMS: dict[str, frozenset[str]] = {
    "builtin:interval": frozenset({
        "sort_by",
        "baseline",
        "baseline_label",
        "center",
        "use_series_colors",
        "value_format",
        "highlight",
        "show_caps",
        "align_values",
        "value_col_label",
        "wrap_labels",
        "n",
        "n_unit",
        "ci_note",
        "note_style",
        "note_loc",
    }),
    "builtin:distribution": frozenset({
        "allow_empty",
        "drop_nonfinite",
        "seed",
    }),
    "builtin:trend": frozenset({
        "label",
        "no_band",
        "step",
        "allow_gaps",
        "highlight_peak",
        "peak_label_fmt",
        "show_sparse_markers",
        "discrete_xticks",
        "legend_loc",
        "log_x",
        "log_y",
    }),
    "builtin:multi_trend": frozenset({
        "crossing_note",
        "crossing_xy",
        "legend_loc",
        "direct_labels",
        "log_x",
        "log_y",
    }),
    "builtin:matrix": frozenset({
        "mode",
        "show_row_totals",
    }),
    "builtin:flow": frozenset({
        "boxes",
        "arrows",
        "xlim",
        "ylim",
    }),
    "builtin:bar_grouped": frozenset({
        "highlight",
        "value_fmt",
        "show_values",
        "horizontal",
        "significance_brackets",
        "legend_loc",
        "legend_ncol",
        "ylim",
        "rotate_xticks",
    }),
    "builtin:stacked_bar": frozenset({
        "normalize",
        "label_threshold",
        "fmt",
        "bar_width",
        "rotate_xticks",
    }),
    "builtin:scatter_reg": frozenset({
        "x_col",
        "y_col",
        "regression",
        "show_stats",
        "pareto",
        "highlight_label",
        "legend_loc",
    }),
    "builtin:heatmap": frozenset({
        "diverging",
        "center",
        "cmap",
        "vmin",
        "vmax",
        "fmt",
        "mask_upper",
        "colorbar",
        "colorbar_label",
        "rotate_xticks",
    }),
    "builtin:radar": frozenset({
        "vmin",
        "vmax",
        "highlight",
        "legend_loc",
    }),
    "builtin:cdf_roc": frozenset({
        "mode",
        "show_youden",
        "quantiles",
        "highlight",
        "legend_loc",
    }),
    "builtin:composite": frozenset({
        "panels",
        "nrows",
        "ncols",
        "wspace",
        "hspace",
    }),
}

_BOOL_PARAMS: frozenset[str] = frozenset({
    "use_series_colors",
    "show_caps",
    "align_values",
    "wrap_labels",
    "allow_empty",
    "drop_nonfinite",
    "no_band",
    "step",
    "allow_gaps",
    "highlight_peak",
    "show_sparse_markers",
    "discrete_xticks",
    "direct_labels",
    "show_row_totals",
    "show_values",
    "horizontal",
    "normalize",
    "regression",
    "show_stats",
    "diverging",
    "mask_upper",
    "colorbar",
    "rotate_xticks",
    "show_youden",
    "log_x",
    "log_y",
})

_NUMERIC_PARAMS: frozenset[str] = frozenset({
    "width_mm",
    "height_mm",
    "left",
    "right",
    "top",
    "bottom",
    "wspace",
    "hspace",
    "baseline",
    "center",
    "vmin",
    "vmax",
    "label_threshold",
    "bar_width",
})

_INT_PARAMS: frozenset[str] = frozenset({
    "n",
    "seed",
    "legend_ncol",
    "nrows",
    "ncols",
})

_COMPOSITE_PANEL_KEYS: frozenset[str] = frozenset({
    "builder",
    "data",
    "label",
    "title",
    "params",
})


def parse_strict_bool(value: Any, context: str) -> bool:
    """Strictly require a YAML/Python boolean (never accept truthy strings like 'false')."""
    if isinstance(value, bool):
        return value
    raise ValueError(f"{context} must be a boolean (true/false), got {type(value).__name__} ({value!r})")


def _parse_strict_float(value: Any, context: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{context} must be a finite number, got {type(value).__name__} ({value!r})")
    fv = float(value)
    if not math.isfinite(fv):
        raise ValueError(f"{context} must be finite, got {value!r}")
    return fv


def _parse_strict_int(value: Any, context: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{context} must be an integer, got {type(value).__name__} ({value!r})")
    return value


def allowed_params_for(builder: str, *, is_subpanel: bool = False) -> frozenset[str]:
    base = _COMMON_SUB_PARAMS if is_subpanel else _COMMON_TOP_PARAMS
    return base | _BUILDER_SPECIFIC_PARAMS.get(builder, frozenset())


def validate_builtin_params(
    builder: str,
    params: dict[str, Any],
    context: str,
    *,
    is_subpanel: bool = False,
) -> None:
    """Validate parameter names and basic types for a built-in builder."""
    if builder not in _BUILDER_SPECIFIC_PARAMS:
        return
    if not isinstance(params, dict):
        raise ValueError(f"{context}.params must be a mapping, got {type(params).__name__}")

    allowed = allowed_params_for(builder, is_subpanel=is_subpanel)
    unknown = sorted(k for k in params if k not in allowed)
    if unknown:
        if is_subpanel and "subtitle" in unknown:
            raise ValueError(
                f"{context}.params: 'subtitle' is not supported on composite sub-panels "
                f"(use panel 'title' or top-level 'title'); unknown keys: {unknown}"
            )
        if any(k in {"log_x", "log_y"} for k in unknown):
            log_keys = [k for k in unknown if k in {"log_x", "log_y"}]
            raise ValueError(
                f"{context}.params: {log_keys} not supported by {builder!r} "
                f"(supported only on 'builtin:trend' and 'builtin:multi_trend')"
            )
        raise ValueError(
            f"{context}.params: unknown parameter(s) {unknown} for {builder!r}; "
            f"allowed: {sorted(allowed)}"
        )

    for key, val in params.items():
        if val is None:
            continue
        kctx = f"{context}.params.{key}"
        if key in _BOOL_PARAMS:
            parse_strict_bool(val, kctx)
        elif key in _NUMERIC_PARAMS:
            _parse_strict_float(val, kctx)
        elif key in _INT_PARAMS:
            iv = _parse_strict_int(val, kctx)
            if key in {"nrows", "ncols", "legend_ncol"} and iv < 1:
                raise ValueError(f"{kctx} must be >= 1, got {iv}")
        elif key in {"xlim", "ylim", "crossing_xy"}:
            if not isinstance(val, (list, tuple)) or len(val) != 2:
                raise ValueError(f"{kctx} must be a 2-element sequence, got {val!r}")
            _parse_strict_float(val[0], f"{kctx}[0]")
            _parse_strict_float(val[1], f"{kctx}[1]")
        elif key == "pareto":
            if str(val) not in {"min_x_max_y", "max_x_max_y", "min_x_min_y", "max_x_min_y"}:
                raise ValueError(
                    f"{kctx} must be one of ['max_x_max_y', 'max_x_min_y', 'min_x_max_y', 'min_x_min_y'], got {val!r}"
                )
        elif key == "mode":
            if builder == "builtin:cdf_roc" and str(val).strip().lower() not in {"roc", "ecdf"}:
                raise ValueError(f"{kctx} must be 'roc' or 'ecdf', got {val!r}")
            if builder == "builtin:matrix" and str(val).strip().lower() not in {"counts", "row_pct", "col_pct", "both"}:
                raise ValueError(f"{kctx} must be one of counts/row_pct/col_pct/both, got {val!r}")

    if builder == "builtin:composite":
        panels = params.get("panels")
        if isinstance(panels, list) and panels:
            nrows = int(params.get("nrows", 1 if len(panels) <= 2 else 2))
            ncols = int(params.get("ncols", (len(panels) + nrows - 1) // nrows))
            if nrows * ncols < len(panels):
                raise ValueError(
                    f"{context}: composite grid {nrows}x{ncols} (capacity {nrows * ncols}) "
                    f"cannot fit {len(panels)} panel(s)"
                )
            for pi, pdef in enumerate(panels):
                if not isinstance(pdef, dict):
                    raise ValueError(f"{context}.panels[{pi}] must be a mapping")
                extra_pkeys = sorted(k for k in pdef if k not in _COMPOSITE_PANEL_KEYS)
                if extra_pkeys:
                    raise ValueError(
                        f"{context}.panels[{pi}]: unknown panel key(s) {extra_pkeys}; "
                        f"allowed: {sorted(_COMPOSITE_PANEL_KEYS)}"
                    )
                sub_params = pdef.get("params")
                if sub_params is not None:
                    if not isinstance(sub_params, dict):
                        raise ValueError(
                            f"{context}.panels[{pi}].params must be a mapping, got {type(sub_params).__name__}"
                        )
                    sub_b = str(pdef.get("builder", "")).strip()
                    validate_builtin_params(
                        sub_b, sub_params, f"{context}.panels[{pi}]", is_subpanel=True
                    )


def read_csv_strict(
    data_path: Path | None,
    spec_id: str,
    builder_name: str = "",
) -> tuple[list[str], list[dict[str, str]]]:
    """Read a tabular CSV strictly: rejects duplicate/blank headers and ragged rows."""
    if data_path is None or not data_path.exists():
        raise ValueError(f"{spec_id}: builder '{builder_name}' requires a valid CSV data file")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        raw_rows = list(csv.reader(handle))
    if not raw_rows:
        raise ValueError(f"{spec_id}: data file {data_path.name} is empty")
    headers = [h.strip() for h in raw_rows[0]]
    if not headers or any(not h for h in headers):
        raise ValueError(f"{spec_id}: data file {data_path.name} has blank column header(s): {headers!r}")
    seen: dict[str, int] = {}
    dups: list[str] = []
    for idx, h in enumerate(headers):
        if h in seen:
            dups.append(h)
        else:
            seen[h] = idx
    if dups:
        raise ValueError(
            f"{spec_id}: data file {data_path.name} has duplicate column header(s): {sorted(set(dups))}"
        )
    data_rows = raw_rows[1:]
    if not data_rows:
        raise ValueError(f"{spec_id}: data file {data_path.name} has no data rows")

    rows: list[dict[str, str]] = []
    for line_no, raw in enumerate(data_rows, start=2):
        if len(raw) != len(headers):
            raise ValueError(
                f"{spec_id}: {data_path.name} row {line_no} has {len(raw)} column(s), expected {len(headers)}"
            )
        rows.append(dict(zip(headers, raw)))
    return headers, rows


def read_matrix_csv_strict(
    data_path: Path | None,
    spec_id: str,
    *,
    require_square_match: bool = False,
) -> tuple[list[str], list[str], np.ndarray]:
    """Read a matrix CSV strictly with duplicate/shape/finite validation."""
    if data_path is None or not data_path.exists():
        raise ValueError(f"{spec_id}: matrix builder requires a valid CSV data file")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        raw_rows = list(csv.reader(handle))
    if len(raw_rows) < 2:
        raise ValueError(f"{spec_id}: matrix CSV {data_path.name} needs a header row and at least one data row")

    headers = [h.strip() for h in raw_rows[0]]
    if len(headers) < 2:
        raise ValueError(f"{spec_id}: matrix CSV must have a label column plus at least one value column")
    col_labels = headers[1:]
    if any(not c for c in col_labels):
        raise ValueError(f"{spec_id}: matrix CSV contains blank column label(s): {col_labels!r}")
    if len(set(col_labels)) != len(col_labels):
        raise ValueError(f"{spec_id}: matrix CSV contains duplicate column label(s): {col_labels!r}")

    row_labels: list[str] = []
    raw_matrix: list[list[float]] = []
    for line_no, raw_row in enumerate(raw_rows[1:], start=2):
        if len(raw_row) != len(headers):
            raise ValueError(
                f"{spec_id}: matrix CSV {data_path.name} row {line_no} has {len(raw_row)} column(s), expected {len(headers)}"
            )
        r_label = raw_row[0].strip()
        if not r_label:
            raise ValueError(f"{spec_id}: matrix CSV {data_path.name} row {line_no} has blank row label")
        row_labels.append(r_label)
        vals: list[float] = []
        for ci, cell in enumerate(raw_row[1:], start=2):
            try:
                fv = float(cell)
            except ValueError as exc:
                raise ValueError(
                    f"{spec_id}: matrix CSV {data_path.name} row {line_no} col {ci} is not numeric: {cell!r}"
                ) from exc
            if not math.isfinite(fv):
                raise ValueError(
                    f"{spec_id}: matrix CSV {data_path.name} row {line_no} col {ci} is non-finite: {cell!r}"
                )
            vals.append(fv)
        raw_matrix.append(vals)

    if len(set(row_labels)) != len(row_labels):
        raise ValueError(f"{spec_id}: matrix CSV contains duplicate row label(s): {row_labels!r}")

    if require_square_match:
        if set(row_labels) != set(col_labels):
            missing_cols = sorted(set(row_labels) - set(col_labels))
            extra_cols = sorted(set(col_labels) - set(row_labels))
            raise ValueError(
                f"{spec_id}: matrix row and column labels do not match "
                f"(missing_cols={missing_cols}, extra_cols={extra_cols})"
            )
        col_index = {c: idx for idx, c in enumerate(col_labels)}
        aligned = [[raw_matrix[ri][col_index[lbl]] for lbl in row_labels] for ri in range(len(row_labels))]
        return row_labels, row_labels, np.asarray(aligned, dtype=float)
    return row_labels, col_labels, np.asarray(raw_matrix, dtype=float)


def _float_cell(row: dict[str, str], col: str, context: str, line_no: int) -> float:
    raw = row[col]
    try:
        fv = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{context} row {line_no} column {col!r}: expected float, got {raw!r}") from exc
    if not math.isfinite(fv):
        raise ValueError(f"{context} row {line_no} column {col!r}: non-finite value {raw!r}")
    return fv


def validate_builtin_csv(
    builder: str,
    data_path: Path | None,
    params: dict[str, Any],
    context: str,
) -> None:
    """Validate CSV schema, required columns, duplicates, and domain invariants for a built-in builder."""
    if builder in {"builtin:flow", "builtin:composite"}:
        return
    if builder == "builtin:matrix":
        read_matrix_csv_strict(data_path, context, require_square_match=True)
        return
    if builder == "builtin:heatmap":
        read_matrix_csv_strict(data_path, context, require_square_match=False)
        return

    headers, rows = read_csv_strict(data_path, context, builder)
    fname = data_path.name if data_path else "<data>"
    fctx = f"{context} ({fname})"

    if builder == "builtin:interval":
        req = {"label", "estimate", "low", "high"}
        missing = sorted(req - set(headers))
        if missing:
            raise ValueError(f"{fctx}: missing required column(s) {missing}; found {headers}")
        for line_no, r in enumerate(rows, start=2):
            est = _float_cell(r, "estimate", fctx, line_no)
            lo = _float_cell(r, "low", fctx, line_no)
            hi = _float_cell(r, "high", fctx, line_no)
            if lo > hi:
                raise ValueError(f"{fctx} row {line_no}: low ({lo}) > high ({hi})")
            if est < lo or est > hi:
                raise ValueError(f"{fctx} row {line_no}: estimate ({est}) outside [{lo}, {hi}]")

    elif builder == "builtin:distribution":
        req = {"group", "value"}
        missing = sorted(req - set(headers))
        if missing:
            raise ValueError(f"{fctx}: missing required column(s) {missing}; found {headers}")
        drop_nf = bool(params.get("drop_nonfinite", False))
        allow_empty = bool(params.get("allow_empty", False))
        groups: dict[str, int] = {}
        for line_no, r in enumerate(rows, start=2):
            g = r["group"]
            groups.setdefault(g, 0)
            raw = (r.get("value") or "").strip()
            if not raw:
                continue
            try:
                fv = float(raw)
            except ValueError as exc:
                raise ValueError(f"{fctx} row {line_no} column 'value': expected float, got {raw!r}") from exc
            if not math.isfinite(fv) and not drop_nf:
                raise ValueError(f"{fctx} row {line_no} column 'value': non-finite value {raw!r}")
            if math.isfinite(fv):
                groups[g] += 1
        if not allow_empty:
            empty_g = [g for g, cnt in groups.items() if cnt == 0]
            if empty_g:
                raise ValueError(f"{fctx}: empty distribution group(s) {empty_g} (set allow_empty: true to permit)")

    elif builder == "builtin:trend":
        req = {"x", "y"}
        missing = sorted(req - set(headers))
        if missing:
            raise ValueError(f"{fctx}: missing required column(s) {missing}; found {headers}")
        has_low = "low" in headers
        has_high = "high" in headers
        if has_low != has_high:
            raise ValueError(f"{fctx}: 'low' and 'high' columns must both be present or both omitted")
        log_x = bool(params.get("log_x", False))
        log_y = bool(params.get("log_y", False))
        allow_gaps = bool(params.get("allow_gaps", False))
        no_band = bool(params.get("no_band", False))
        for line_no, r in enumerate(rows, start=2):
            xv = _float_cell(r, "x", fctx, line_no)
            if log_x and xv <= 0:
                raise ValueError(f"{fctx} row {line_no}: log_x requires x > 0, got {xv}")
            raw_y = r["y"]
            try:
                yv = float(raw_y)
            except ValueError as exc:
                raise ValueError(f"{fctx} row {line_no} column 'y': expected float, got {raw_y!r}") from exc
            if math.isinf(yv) or (math.isnan(yv) and not allow_gaps):
                raise ValueError(f"{fctx} row {line_no} column 'y': invalid value {raw_y!r}")
            if log_y and not math.isnan(yv) and yv <= 0:
                raise ValueError(f"{fctx} row {line_no}: log_y requires y > 0, got {yv}")
            if has_low and has_high and not no_band:
                lv = float(r["low"])
                hv = float(r["high"])
                if not allow_gaps and not (math.isfinite(lv) and math.isfinite(hv)):
                    raise ValueError(f"{fctx} row {line_no}: non-finite band values")
                if math.isfinite(lv) and math.isfinite(hv) and lv > hv:
                    raise ValueError(f"{fctx} row {line_no}: low ({lv}) > high ({hv})")
                if log_y and ((math.isfinite(lv) and lv <= 0) or (math.isfinite(hv) and hv <= 0)):
                    raise ValueError(f"{fctx} row {line_no}: log_y requires band low/high > 0, got [{lv}, {hv}]")

    elif builder == "builtin:multi_trend":
        if len(headers) < 2:
            raise ValueError(f"{fctx}: requires x column plus at least one series column; found {headers}")
        x_col = headers[0]
        log_x = bool(params.get("log_x", False))
        log_y = bool(params.get("log_y", False))
        for line_no, r in enumerate(rows, start=2):
            xv = _float_cell(r, x_col, fctx, line_no)
            if log_x and xv <= 0:
                raise ValueError(f"{fctx} row {line_no}: log_x requires {x_col} > 0, got {xv}")
            for col in headers[1:]:
                yv = _float_cell(r, col, fctx, line_no)
                if log_y and yv <= 0:
                    raise ValueError(f"{fctx} row {line_no}: log_y requires {col} > 0, got {yv}")

    elif builder == "builtin:bar_grouped":
        if {"category", "series", "value"}.issubset(headers):
            has_low = "low" in headers
            has_high = "high" in headers
            if has_low != has_high:
                raise ValueError(f"{fctx}: 'low' and 'high' error columns must both be present or both omitted")
            seen_pairs: dict[tuple[str, str], int] = {}
            cats: list[str] = []
            sers: list[str] = []
            for line_no, r in enumerate(rows, start=2):
                key = (r["category"], r["series"])
                if key in seen_pairs:
                    raise ValueError(
                        f"{fctx}: duplicate (category={key[0]!r}, series={key[1]!r}) at rows {seen_pairs[key]} and {line_no}"
                    )
                seen_pairs[key] = line_no
                if key[0] not in cats:
                    cats.append(key[0])
                if key[1] not in sers:
                    sers.append(key[1])
                v = _float_cell(r, "value", fctx, line_no)
                if "err" in headers:
                    ev = _float_cell(r, "err", fctx, line_no)
                    if ev < 0:
                        raise ValueError(f"{fctx} row {line_no}: err must be >= 0, got {ev}")
                elif has_low and has_high:
                    lv = _float_cell(r, "low", fctx, line_no)
                    hv = _float_cell(r, "high", fctx, line_no)
                    if lv > v or hv < v:
                        raise ValueError(f"{fctx} row {line_no}: value ({v}) must lie within [low={lv}, high={hv}]")
            missing_pairs = [(c, s) for c in cats for s in sers if (c, s) not in seen_pairs]
            if missing_pairs:
                raise ValueError(f"{fctx}: missing (category, series) combination(s): {missing_pairs[:5]}")
        else:
            if len(headers) < 2:
                raise ValueError(f"{fctx}: requires category column plus >= 1 series column; found {headers}")
            cat_col = headers[0]
            seen_cats: dict[str, int] = {}
            for line_no, r in enumerate(rows, start=2):
                c = r[cat_col]
                if c in seen_cats:
                    raise ValueError(
                        f"{fctx}: duplicate category {c!r} at rows {seen_cats[c]} and {line_no}"
                    )
                seen_cats[c] = line_no
                for col in headers[1:]:
                    _float_cell(r, col, fctx, line_no)

    elif builder == "builtin:stacked_bar":
        if len(headers) < 2:
            raise ValueError(f"{fctx}: requires category column plus >= 1 component column; found {headers}")
        cat_col = headers[0]
        normalize = bool(params.get("normalize", True))
        seen_cats = {}
        for line_no, r in enumerate(rows, start=2):
            c = r[cat_col]
            if c in seen_cats:
                raise ValueError(f"{fctx}: duplicate category {c!r} at rows {seen_cats[c]} and {line_no}")
            seen_cats[c] = line_no
            row_sum = 0.0
            for col in headers[1:]:
                v = _float_cell(r, col, fctx, line_no)
                if v < 0:
                    raise ValueError(f"{fctx} row {line_no} column {col!r}: stacked bar values must be >= 0, got {v}")
                row_sum += v
            if normalize and row_sum <= 0:
                raise ValueError(f"{fctx} row {line_no}: category {c!r} total must be > 0 when normalize=true")

    elif builder == "builtin:scatter_reg":
        if len(headers) < 2:
            raise ValueError(f"{fctx}: requires at least 2 numeric columns; found {headers}")
        x_col = str(params.get("x_col", "x" if "x" in headers else headers[0]))
        y_col = str(params.get("y_col", "y" if "y" in headers else headers[1]))
        if x_col not in headers:
            raise ValueError(f"{fctx}: x_col {x_col!r} not found in {headers}")
        if y_col not in headers:
            raise ValueError(f"{fctx}: y_col {y_col!r} not found in {headers}")
        if len(rows) < 2:
            raise ValueError(f"{fctx}: scatter_reg requires at least 2 rows, got {len(rows)}")
        for line_no, r in enumerate(rows, start=2):
            _float_cell(r, x_col, fctx, line_no)
            _float_cell(r, y_col, fctx, line_no)

    elif builder == "builtin:radar":
        if len(headers) < 2:
            raise ValueError(f"{fctx}: requires metric column plus >= 1 series column; found {headers}")
        if len(rows) < 3:
            raise ValueError(f"{fctx}: radar chart requires at least 3 metrics, got {len(rows)}")
        m_col = headers[0]
        seen_m: dict[str, int] = {}
        for line_no, r in enumerate(rows, start=2):
            m = r[m_col]
            if m in seen_m:
                raise ValueError(f"{fctx}: duplicate metric {m!r} at rows {seen_m[m]} and {line_no}")
            seen_m[m] = line_no
            for col in headers[1:]:
                _float_cell(r, col, fctx, line_no)

    elif builder == "builtin:cdf_roc":
        mode = str(params.get("mode", "roc")).strip().lower()
        if mode == "roc":
            curves: dict[str, tuple[list[float], list[float]]] = {}
            if {"fpr", "tpr", "model"}.issubset(headers):
                for line_no, r in enumerate(rows, start=2):
                    m = r["model"]
                    curves.setdefault(m, ([], []))
                    curves[m][0].append(_float_cell(r, "fpr", fctx, line_no))
                    curves[m][1].append(_float_cell(r, "tpr", fctx, line_no))
            elif "fpr" in headers and len(headers) >= 2:
                fpr_vals = [_float_cell(r, "fpr", fctx, i) for i, r in enumerate(rows, start=2)]
                for col in headers[1:]:
                    if col == "fpr":
                        continue
                    curves[col] = (fpr_vals, [_float_cell(r, col, fctx, i) for i, r in enumerate(rows, start=2)])
            else:
                raise ValueError(
                    f"{fctx}: ROC CSV needs 'fpr,tpr,model' or 'fpr,<model1>,...' columns; found {headers}"
                )
            for cname, (fp, tp) in curves.items():
                validate_roc_curve(f"{context}:{cname}", fp, tp)
        elif mode == "ecdf":
            if {"value", "group"}.issubset(headers):
                for line_no, r in enumerate(rows, start=2):
                    _float_cell(r, "value", fctx, line_no)
            else:
                val_col = "value" if "value" in headers else headers[0]
                for line_no, r in enumerate(rows, start=2):
                    _float_cell(r, val_col, fctx, line_no)
        else:
            raise ValueError(f"{fctx}: mode must be 'roc' or 'ecdf', got {mode!r}")
