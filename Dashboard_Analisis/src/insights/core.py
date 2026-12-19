from __future__ import annotations
import re
from dataclasses import dataclass, field
import pandas as pd
from src.components.ui.common import short_name
from src.data import formatting


THRESHOLDS = {
    "min_window_days": 7,
    "trend_flat": 3.0,
    "trend_big": 10.0,
    "week_flat": 5.0,
    "week_big": 15.0,
    "branch_gap_notable": 10.0,
    "branch_gap_large": 25.0,
    "bon_watch": 2.0,
    "bon_risk": 5.0,
    "cancel_watch": 1.0,
    "top1_concentrated": 25.0,
    "top5_concentrated": 65.0,
    "food_cost_high": 40.0,
    "food_cost_min_share": 1.0,
    "slow_menu_per_day": 0.25,
    "inactive_share_watch": 10.0,
    "inactive_count_watch": 5,
    "day_ratio_clear": 1.5,
    "day_ratio_flat": 1.25,
    "late_share_notable": 3.0,
    "late_share_high": 10.0,
    "off_hours_share_watch": 1.0,
    "reject_good": 2.0,
    "reject_high": 5.0,
    "stockin_low": 0.8,
    "stockin_high": 1.2,
    "stockin_very_high": 1.5,
    "food_cost_overall_high": 40.0,
    "attention_watch": 25.0,
    "attention_risk": 50.0,
    "urgent_cover_days": 3.0,
    "min_stock_ok_days": 7.0,
    "mismatch_good": 15.0,
    "mismatch_high": 35.0,
    "mismatch_median_small": 5.0,
    "mismatch_median_big": 10.0,
    "diff_value_small": 1.0,
    "diff_value_big": 3.0,
    "coverage_low": 50.0,
    "coverage_mid": 80.0,
    "skew": 1.5,
    "zero_surplus_share": 30.0,
    "stale_days": 7,
}

LEVEL_ORDER = {"risk": 0, "watch": 1, "info": 2, "good": 3}
WHEN_ORDER = {"today": 0, "week": 1, "month": 2}
WHEN_LABEL = {
    "today": "Hari ini",
    "week": "Minggu ini",
    "month": "Dalam 30 hari",
}


@dataclass
class Finding:
    level: str
    text: str
    tag: str = ""


@dataclass
class Action:
    when: str
    text: str
    tag: str = ""
    page: str = ""


@dataclass
class Insights:
    findings: list = field(default_factory=list)
    actions: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    scope: str = ""
    max_findings: int = 6
    keep_order: bool = False
    max_actions: int = 4
    one_action_per_page: bool = False

    def add(self, level, text, tag=""):
        self.findings.append(Finding(level, text, tag))

    def act(self, when, text, tag="", page=""):
        self.actions.append(Action(when, text, tag, page))

    def note(self, text):
        if text and text not in self.notes:
            self.notes.append(text)

    def has(self, tag):
        return any(f.tag == tag for f in self.findings)

    def prepared(self):
        """Pilih temuan dan rekomendasi yang akan ditampilkan.

        Temuan utama ditampilkan pertama. Temuan lainnya diurutkan berdasarkan
        tingkat kepentingan, kecuali jika urutan asli harus dipertahankan.

        Rekomendasi hanya ditampilkan jika temuan yang menjadi dasarnya ikut
        ditampilkan. Dengan demikian, pembaca tidak menerima rekomendasi tanpa
        penjelasan yang mendukungnya.
        """
        head = [f for f in self.findings if f.tag == "headline"][:1]
        rest = [f for f in self.findings if f not in head]

        if not self.keep_order:
            rest = sorted(
                rest,
                key=lambda f: LEVEL_ORDER.get(f.level, 9),
            )

        findings = (head + rest)[: self.max_findings]

        known = {f.tag for f in self.findings}
        shown = {f.tag for f in findings}

        seen = set()
        pages = set()
        actions = []

        for action in sorted(
            self.actions,
            key=lambda a: WHEN_ORDER.get(a.when, 9),
        ):
            if action.tag in known and action.tag not in shown:
                continue

            if action.text in seen:
                continue

            if self.one_action_per_page and action.page in pages:
                continue

            seen.add(action.text)
            pages.add(action.page)
            actions.append(action)

        return findings, actions[: self.max_actions]

_MD = re.compile(r"([\\*_`\[\]~$<>])")


def escape_markdown(value):
    """Amankan teks dinamis agar nama menu dan bahan tidak dibaca sebagai Markdown."""
    return _MD.sub(r"\\\1", str(value))


def format_currency(value):
    """Format angka menjadi rupiah ringkas."""
    return formatting.rupiah_ringkas(value)


def format_percentage(value, decimals=1):
    """Format angka menjadi persentase."""
    return formatting.pct(value, decimals)


def format_number(value, decimals=0):
    """Format angka dengan jumlah angka desimal tertentu."""
    return formatting.num(value, decimals)


def format_ratio(ratio):
    """Format rasio dalam bentuk berapa kali."""
    return f"{formatting.num(ratio, 1)} kali"


def format_small_percentage(value, decimals=1):
    """Tampilkan persentase sangat kecil tanpa membulatkannya menjadi 0,0%."""
    minimum = 10 ** -decimals

    if 0 < value < minimum / 2:
        return f"kurang dari {formatting.pct(minimum, decimals)}"

    return formatting.pct(value, decimals)


def scope_description(view):
    """Buat keterangan cakupan cabang yang sedang dianalisis."""
    return "seluruh cabang" if view.gabungan else f"cabang {view.branch}"


def join_with_and(items):
    """Gabungkan daftar teks dengan kata 'dan' pada item terakhir."""
    items = [str(i) for i in items if i not in (None, "")]

    if not items:
        return ""

    if len(items) == 1:
        return items[0]

    if len(items) == 2:
        return f"{items[0]} dan {items[1]}"

    return ", ".join(items[:-1]) + f", dan {items[-1]}"


def direction_word(delta):
    """Tentukan arah perubahan berdasarkan nilai selisih."""
    return "naik" if delta >= 0 else "turun"


def to_number(value, default=0.0):
    """Ubah nilai menjadi angka; gunakan nilai default jika tidak valid."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default

    return default if number != number else number


def format_month_label(value):
    """Ubah label YYYY-MM menjadi nama bulan."""
    text = str(value)

    if len(text) == 7 and text[4] == "-":
        return formatting.bulan_label(text)

    return text


def format_date_ranges(dates):
    """Gabungkan tanggal berurutan menjadi rentang yang lebih ringkas.

    Contoh:
    9, 10, 11 November menjadi '9–11 Nov'.
    """
    dates = sorted(pd.Timestamp(d) for d in dates)

    spans = []
    start = None
    prev = None

    for date in dates:
        if start is None:
            start = prev = date
        elif (date - prev).days == 1:
            prev = date
        else:
            spans.append((start, prev))
            start = prev = date

    if start is not None:
        spans.append((start, prev))

    out = []

    for start, end in spans:
        if start == end:
            out.append(formatting.tgl_pendek(start))
        elif start.month == end.month:
            out.append(
                f"{start.day}–{end.day} {formatting.MONTHS_SHORT[start.month - 1]}"
            )
        else:
            out.append(
                f"{formatting.tgl_pendek(start)} – {formatting.tgl_pendek(end)}"
            )

    return out

_MEMO = {}


def cached_result(view, name, build):
    """Simpan hasil olahan agar tidak dihitung ulang dalam analisis yang sama."""
    key = (view.row.get("id"), name)

    if key not in _MEMO:
        if len(_MEMO) > 32:
            _MEMO.pop(next(iter(_MEMO)))

        _MEMO[key] = build()

    return _MEMO[key]


def get_detail_dataframe(view, key, required=()):
    """Ambil tabel detail dari hasil analisis jika kolom wajib tersedia."""
    detail = view.result.get("detail")

    if (
        not isinstance(detail, dict)
        or not isinstance(detail.get(key), list)
        or not detail[key]
    ):
        return None

    frame = pd.DataFrame(detail[key])

    if not set(required).issubset(frame.columns):
        return None

    if "branchName" in frame.columns:
        frame["branchName"] = frame["branchName"].map(short_name)

    return frame


def get_date_bounds(view):
    """Ambil tanggal awal dan akhir sesuai filter periode yang dipilih."""
    start, end = view.date_range or (
        view.row["periodStart"],
        view.row["periodEnd"],
    )

    return (
        pd.Timestamp(start).normalize(),
        pd.Timestamp(end).normalize(),
    )


def get_analysis_days(view):
    """Ambil jumlah hari dalam periode analisis."""
    return int(view.meta["periodeAnalisis"]["jumlahHari"])


def current_wita_time():
    """Ambil waktu saat ini berdasarkan zona waktu WITA."""
    return pd.Timestamp.now(tz="Asia/Makassar")


def convert_to_wita(value):
    """Konversi waktu ke zona waktu WITA."""
    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")

    return timestamp.tz_convert("Asia/Makassar")


def effective_end_date(view, end):
    """Tentukan tanggal akhir data yang sudah lengkap.

    Jika periode analisis mencakup tanggal pembuatan hasil analisis,
    tanggal tersebut tidak digunakan karena datanya mungkin belum lengkap.
    """
    created = (
        convert_to_wita(view.row["createdAt"])
        .normalize()
        .tz_localize(None)
    )

    return (
        end - pd.Timedelta(days=1)
        if end >= created
        else end
    )


def build_scope_caption(view, period_filtered=True):
    """Buat keterangan cabang dan periode yang digunakan pada halaman."""
    if view is None:
        return ""

    if period_filtered:
        return (
            f"Cabang: {view.scope_label}. "
            f"Periode: {view.period_text}."
        )

    start = pd.Timestamp(view.row["periodStart"])
    end = pd.Timestamp(view.row["periodEnd"])

    return (
        f"Cabang: {view.scope_label}. "
        f"Periode analisis: {formatting.tgl(start)} – {formatting.tgl(end)} "
        f"({get_analysis_days(view)} hari); "
        "filter periode tidak berlaku di halaman ini."
    )