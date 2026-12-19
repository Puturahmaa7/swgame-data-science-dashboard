from __future__ import annotations
import math
from datetime import date, datetime
from typing import Any, Optional
import pandas as pd

MONTHS_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
]

MONTHS_FULL = [
    "Januari", "Februari", "Maret", "April",
    "Mei", "Juni", "Juli", "Agustus",
    "September", "Oktober", "November", "Desember",
]

DASH = "—"


def _is_null(value: Any) -> bool:
    if value is None:
        return True

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _format_id_number(value: float, decimals: int) -> str:
    formatted = f"{abs(value):,.{decimals}f}"
    formatted = (
        formatted
        .replace(",", "§")
        .replace(".", ",")
        .replace("§", ".")
    )

    is_negative = (
        value < 0
        and float(
            formatted.replace(".", "").replace(",", ".")
        ) != 0
    )

    return ("-" if is_negative else "") + formatted


def num(value: Any, decimals: int = 0) -> str:
    if _is_null(value):
        return DASH

    return _format_id_number(float(value), decimals)


def rupiah(value: Any, null_text: str = DASH) -> str:
    if _is_null(value):
        return null_text

    number = float(value)

    return (
        ("-" if number < 0 else "")
        + "Rp"
        + _format_id_number(abs(number), 0)
    )


def rupiah_ringkas(value: Any, null_text: str = DASH) -> str:
    if _is_null(value):
        return null_text

    number = float(value)
    absolute_value = abs(number)
    sign = "-" if number < 0 else ""

    if absolute_value >= 1_000_000_000:
        return (
            f"{sign}Rp"
            f"{_format_id_number(absolute_value / 1e9, 2)} miliar"
        )

    if absolute_value >= 1_000_000:
        return (
            f"{sign}Rp"
            f"{_format_id_number(absolute_value / 1e6, 2)} juta"
        )

    if absolute_value >= 1_000:
        return (
            f"{sign}Rp"
            f"{_format_id_number(absolute_value / 1e3, 0)} ribu"
        )

    return f"{sign}Rp{_format_id_number(absolute_value, 0)}"


def pct(value: Any, decimals: int = 1) -> str:
    if _is_null(value):
        return DASH

    return _format_id_number(float(value), decimals) + "%"


def signed_pct(value: Any, decimals: int = 1) -> str:
    if _is_null(value):
        return DASH

    number = float(value)
    sign = "+" if number > 0 else ""

    return sign + _format_id_number(number, decimals) + "%"


def to_ts(value: Any) -> Optional[pd.Timestamp]:
    if _is_null(value):
        return None

    return pd.Timestamp(value)


def tgl(value: Any) -> str:
    timestamp = to_ts(value)

    if timestamp is None:
        return DASH

    return (
        f"{timestamp.day} "
        f"{MONTHS_SHORT[timestamp.month - 1]} "
        f"{timestamp.year}"
    )


def tgl_pendek(value: Any) -> str:
    timestamp = to_ts(value)

    if timestamp is None:
        return DASH

    return (
        f"{timestamp.day} "
        f"{MONTHS_SHORT[timestamp.month - 1]}"
    )


def bulan_label(year_month: str) -> str:
    year, month = year_month.split("-")

    return f"{MONTHS_SHORT[int(month) - 1]} {year}"


def waktu_wita(value: Any) -> str:
    timestamp = to_ts(value)

    if timestamp is None:
        return DASH

    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")

    timestamp = timestamp.tz_convert("Asia/Makassar")

    return (
        f"{timestamp.day} "
        f"{MONTHS_SHORT[timestamp.month - 1]} "
        f"{timestamp.year}, "
        f"{timestamp.hour:02d}.{timestamp.minute:02d} WITA"
    )


def jam_label(hour: int) -> str:
    return f"{int(hour):02d}.00"


def durasi(seconds: Any) -> str:
    if _is_null(seconds):
        return DASH

    total_seconds = int(round(float(seconds)))

    if total_seconds < 60:
        return f"{total_seconds} dtk"

    return (
        f"{total_seconds // 60} mnt "
        f"{total_seconds % 60} dtk"
    )


def delta_pct(old: Any, new: Any) -> Optional[float]:
    if _is_null(old) or _is_null(new):
        return None

    if float(old) == 0:
        return None

    return (
        (float(new) - float(old))
        / abs(float(old))
        * 100
    )


def safe_div(numerator: Any, denominator: Any) -> Optional[float]:
    if (
        _is_null(numerator)
        or _is_null(denominator)
        or float(denominator) == 0
    ):
        return None

    return float(numerator) / float(denominator)


def clean_json(obj: Any) -> Any:
    import numpy as np

    if isinstance(obj, dict):
        return {
            str(key): clean_json(value)
            for key, value in obj.items()
        }

    if isinstance(obj, (list, tuple)):
        return [
            clean_json(value)
            for value in obj
        ]

    if isinstance(obj, np.integer):
        return int(obj)

    if isinstance(obj, (np.floating, float)):
        number = float(obj)

        if math.isnan(number) or math.isinf(number):
            return None

        return number

    if isinstance(obj, np.bool_):
        return bool(obj)

    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return pd.Timestamp(obj).strftime("%Y-%m-%d")

    if obj is pd.NaT:
        return None

    return obj