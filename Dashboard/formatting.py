import pandas as pd

LOCAL_TIMEZONE = "Asia/Makassar"
DASH = "—"
MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
DAYS_SHORT = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
BRANCH_NAMES = {"CBG1": "Bedugul", "CBG2": "Nangka"}


def format_number(value, decimals=0):
    """Angka dengan titik ribuan dan koma desimal, contoh 1.234,5."""
    if pd.isna(value):
        return DASH

    number = round(float(value), decimals)
    if number == 0:
        number = 0.0

    text = f"{number:,.{decimals}f}"
    return text.replace(",", "§").replace(".", ",").replace("§", ".")


def format_date(value):
    """Tanggal ringkas, contoh 14 Des 2026."""
    if pd.isna(value):
        return DASH

    date = pd.Timestamp(value)
    return f"{date.day} {MONTHS_SHORT[date.month - 1]} {date.year}"


def format_day_label(value):
    """Label hari untuk grafik dan tabel, contoh Sen 14/12."""
    date = pd.Timestamp(value)
    return f"{DAYS_SHORT[date.weekday()]} {date.day:02d}/{date.month:02d}"


def format_datetime_wita(value):
    """Tanggal dan jam dalam WITA, contoh 14 Des 2026, 08.30 WITA."""
    if pd.isna(value):
        return DASH

    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    timestamp = timestamp.tz_convert(LOCAL_TIMEZONE)

    return f"{format_date(timestamp)}, {timestamp.hour:02d}.{timestamp.minute:02d} WITA"


def format_branch_name(branch_code):
    """Nama cabang untuk tampilan; kode yang tidak dikenal dipakai apa adanya."""
    return BRANCH_NAMES.get(branch_code, branch_code)