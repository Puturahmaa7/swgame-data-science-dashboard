from __future__ import annotations
import re
from typing import Any
from src.data import formatting

KNOWN_LABELS = {
    "totalRevenue": "Total pendapatan",
    "avgDailyRevenue": "Rata-rata pendapatan per hari",
    "transactionCount": "Jumlah transaksi",
    "avgDailyTransactions": "Transaksi per hari",
    "revenueContributionPct": "Kontribusi pendapatan",
    "avgRevenuePerTransaction": "Rata-rata per transaksi",
    "branchName": "Cabang",
    "businessDate": "Tanggal",
    "status": "Status",
    "month": "Bulan",
    "name": "Nama",
    "category": "Kategori",
    "portionsSold": "Porsi terjual",
    "revenue": "Pendapatan",
    "baseUnit": "Satuan",
    "currentStock": "Stok saat ini",
    "minStock": "Stok minimum",
    "avgDailyUsage": "Pemakaian rata-rata per hari",
    "coverDays": "Cakupan stok (hari)",
    "stockStatus": "Status stok",
    "shortfallValueIdr": "Kekurangan 7 hari (Rp)",
    "negativeShortfallValueIdr": "Kekurangan saldo negatif (Rp)",
    "systemQty": "Stok sistem",
    "physicalQty": "Stok fisik",
    "diff": "Selisih",
    "direction": "Arah selisih",
    "diffValueIdr": "Nilai selisih (Rp)",
    "systemStockCategory": "Kategori stok sistem",
}

WORDS = {
    "avg": "rata-rata",
    "average": "rata-rata",
    "total": "total",
    "revenue": "pendapatan",
    "daily": "harian",
    "transaction": "transaksi",
    "transactions": "transaksi",
    "count": "jumlah",
    "contribution": "kontribusi",
    "pct": "(%)",
    "branch": "cabang",
    "name": "nama",
    "portion": "porsi",
    "portions": "porsi",
    "quantity": "jumlah",
    "qty": "jumlah",
    "price": "harga",
    "cost": "biaya",
    "stock": "stok",
    "ingredient": "bahan",
    "usage": "pemakaian",
    "value": "nilai",
    "date": "tanggal",
    "hour": "jam",
    "category": "kategori",
    "difference": "selisih",
    "system": "sistem",
    "physical": "fisik",
    "unit": "satuan",
    "sold": "terjual",
    "in": "masuk",
    "out": "keluar",
    "idr": "(Rp)",
    "shortage": "kekurangan",
    "peak": "puncak",
    "reject": "reject",
    "per": "per",
    "of": "dari",
    "and": "dan",
}


def label(key: Any) -> str:
    key = str(key)

    if key in KNOWN_LABELS:
        return KNOWN_LABELS[key]

    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key)
    spaced = re.sub(r"[_\-]+", " ", spaced).strip()
    words = [WORDS.get(word.lower(), word.lower()) for word in spaced.split()]
    if len(words) > 1 and words[-1] in ("nilai", "nama", "jumlah"):
        words = [words[-1], *words[:-1]]

    text = " ".join(words)

    return text[:1].upper() + text[1:] if text else key

_COUNT_WORDS = ("count", "jumlah", "qty", "portion", "porsi", "hari", "days", "hour", "jam", "rank")
_MONEY_WORDS = (
    "revenue", "idr", "hpp", "harga", "price", "cost", "nilai",
    "value", "amount", "biaya", "pendapatan", "kekurangan",
)


def kind(key: Any, prefer_money: bool = False) -> str:
    lowered = str(key).lower()

    if lowered.endswith("pct") or "persen" in lowered or "percent" in lowered:
        return "pct"

    if prefer_money and any(word in lowered for word in _MONEY_WORDS):
        return "money"

    if any(word in lowered for word in _COUNT_WORDS):
        return "count"

    if lowered == "total" or any(word in lowered for word in _MONEY_WORDS):
        return "money"

    return "number"


def fmt_value(key: Any, value: Any, hint: Any = None) -> str:
    if value is None:
        return formatting.DASH

    if isinstance(value, bool):
        return "Ya" if value else "Tidak"

    if isinstance(value, (int, float)):
        k = kind(key)
        if k == "number" and hint is not None:
            k = kind(hint, prefer_money=True)

        if k == "pct":
            return formatting.pct(value, 1)
        if k == "money":
            return formatting.rupiah(value)
        if k == "count" and float(value).is_integer():
            return formatting.num(value, 0)
        if isinstance(value, int) or float(value).is_integer():
            return formatting.num(value, 0)
        return formatting.num(value, 1 if k == "count" else 2)

    text = str(value)

    if re.fullmatch(r"\d{4}-\d{2}", text):
        return formatting.bulan_label(text)

    return text