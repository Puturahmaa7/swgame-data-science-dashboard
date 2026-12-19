from __future__ import annotations
import math

STATUS_TEXT = {
    "zeroOrNegativeStock": "Habis di sistem",
    "belowMinimumStock": "Di bawah stok minimum",
    "belowSevenDayNeed": "Di bawah kebutuhan 7 hari",
    "aman": "Aman",
}


def to_number(value, default=0.0):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return default if math.isnan(number) else number


def total(by_branch, names, key):
    return sum(to_number((by_branch or {}).get(name, {}).get(key)) for name in names)


def present(view, mapping):
    names = [name for name in view.shown if name in (mapping or {})]
    return names or [name for name in (mapping or {}) if name != "Gabungan"]

BRANCH_ALIASES = {
    "Cabang 1 Bedugul": "Bedugul",
    "Cabang 2 Nangka": "Nangka",
}


def short_name(name):
    return BRANCH_ALIASES.get(name, name)


def normalize(records, column="branchName"):
    return [
        {**r, column: short_name(r.get(column))} if isinstance(r, dict) else r
        for r in (records or [])
    ]


def rows_for(records, names, column="branchName"):
    return [r for r in normalize(records, column) if r.get(column) in names]