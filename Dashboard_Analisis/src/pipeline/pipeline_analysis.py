from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

PIPELINE_VERSION = "1.1.0"
TZ = "Asia/Makassar"
DEFAULT_WINDOW_MONTHS = int(os.getenv("DEFAULT_WINDOW_MONTHS", "3"))
DEFAULT_SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"
MOVEMENT_TOLERANCE = 1e-9

TABLES = [
    "Branch",
    "Sale",
    "SaleItem",
    "Menu",
    "RecipeItem",
    "Ingredient",
    "StockIn",
    "StockInItem",
    "StockReject",
    "StockMovement",
    "StockOpname",
    "StockOpnameItem",
]

BRANCH_ORDER = ["Cabang 1 Bedugul", "Cabang 2 Nangka"]

BRANCH_SHORT_NAME = {
    "Cabang 1 Bedugul": "Bedugul",
    "Cabang 2 Nangka": "Nangka",
}

DAY_NAMES = [
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Minggu",
]

HOUR_ORDER = list(range(24))

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS "AnalysisRun" (
    "id"          SERIAL PRIMARY KEY,
    "createdAt"   TIMESTAMPTZ NOT NULL DEFAULT now(),
    "periodStart" DATE        NOT NULL,
    "periodEnd"   DATE        NOT NULL,
    "result"      JSONB       NOT NULL
)
"""

CREATE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS "AnalysisRun_createdAt_idx"
    ON "AnalysisRun" ("createdAt" DESC)
"""

ADD_COLUMN_SQL = [
    'ALTER TABLE "AnalysisRun" ADD COLUMN IF NOT EXISTS "label" TEXT',
    'ALTER TABLE "AnalysisRun" ADD COLUMN IF NOT EXISTS "dataVersion" TEXT',
]

INSERT_SQL = """
INSERT INTO "AnalysisRun" ("periodStart", "periodEnd", "result", "label", "dataVersion")
VALUES (:periodStart, :periodEnd, CAST(:result AS JSONB), :label, :dataVersion)
RETURNING "id", "createdAt" AT TIME ZONE 'Asia/Makassar' AS "createdAtWITA"
"""

LIST_SQL = """
SELECT "id",
       "createdAt" AT TIME ZONE 'Asia/Makassar' AS "dibuatWITA",
       "periodStart",
       "periodEnd",
       "label",
       "dataVersion"
FROM "AnalysisRun"
ORDER BY "createdAt" DESC, "id" DESC
LIMIT :limit
"""


class PipelineError(Exception):
    """Kesalahan yang ditampilkan ke pengguna."""


def to_native(value):
    """Ubah tipe numpy/pandas menjadi tipe Python agar bisa diserialkan ke JSON."""

    if isinstance(value, dict):
        return {str(key): to_native(item) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [to_native(item) for item in value]

    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")

    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    if isinstance(value, (int, np.integer)):
        return int(value)

    if isinstance(value, (float, np.floating)):
        return None if math.isnan(value) else float(value)

    if isinstance(value, str) or value is None:
        return value

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return str(value)


def records(df):
    """Ubah DataFrame menjadi list of dictionaries yang kompatibel dengan JSON."""

    return to_native(df.to_dict(orient="records"))


def short_branch(df):
    """Ubah nama cabang panjang menjadi nama singkat."""

    return df.rename(
        index=BRANCH_SHORT_NAME,
        columns=BRANCH_SHORT_NAME,
    )


def map_branch(df, column="branchName"):
    """Ubah nama cabang pada kolom tertentu."""

    df = df.copy()
    df[column] = df[column].map(BRANCH_SHORT_NAME).fillna(df[column])

    return df


def ensure_direction_columns(df):
    """Pastikan kolom kurang dan lebih tersedia."""

    for column in ["kurang", "lebih"]:
        if column not in df.columns:
            df[column] = 0.0

    return df


def rp(value):
    """Format rupiah untuk tampilan konsol."""

    return "Rp" + f"{value:,.0f}".replace(",", ".")


def default_start(end: pd.Timestamp) -> pd.Timestamp:
    """Tentukan awal bulan dari DEFAULT_WINDOW_MONTHS."""

    return (
        end - pd.DateOffset(months=DEFAULT_WINDOW_MONTHS - 1)
    ).replace(day=1)


def latest_business_date(raw) -> pd.Timestamp:
    """Ambil tanggal transaksi terbaru dari tabel Sale."""

    dates = pd.to_datetime(raw["Sale"]["businessDate"]).dropna()

    if dates.empty:
        raise PipelineError(
            "Tabel Sale kosong, tidak ada data untuk dianalisis."
        )

    return dates.max().normalize()


def resolve_period(args, latest):
    """Tentukan periode analisis berdasarkan argumen CLI."""

    if args.month and (args.start or args.end):
        raise PipelineError(
            "Pakai salah satu: --month, atau kombinasi --start/--end."
        )

    try:
        if args.month:
            start = pd.Timestamp(f"{args.month}-01")
            end = start + pd.offsets.MonthEnd(0)
            mode = "manual"

        elif args.start or args.end:
            end = pd.Timestamp(args.end) if args.end else latest
            start = (
                pd.Timestamp(args.start)
                if args.start
                else default_start(end)
            )
            mode = "manual"

        else:
            end = latest
            start = default_start(end)
            mode = "default"

    except ValueError as exc:
        raise PipelineError(
            f"Format tanggal tidak valid ({exc}). "
            "Gunakan YYYY-MM-DD atau YYYY-MM."
        ) from exc

    start = start.normalize()
    end = end.normalize()

    if start > end:
        raise PipelineError(
            f"Tanggal awal ({start:%Y-%m-%d}) lebih besar "
            f"dari tanggal akhir ({end:%Y-%m-%d})."
        )

    return start, end, mode


def load_raw_tables(engine):
    """Baca seluruh tabel sumber dari database."""

    raw = {}

    for table_name in TABLES:
        raw[table_name] = pd.read_sql_query(
            f'SELECT * FROM public."{table_name}" ORDER BY "id"',
            engine,
        )

        print(
            f"      - {table_name:<16} "
            f"{len(raw[table_name]):>7,} baris"
        )

    return raw


def fingerprint(raw):
    """Buat sidik jari data untuk mendeteksi perubahan isi tabel."""

    table_fingerprints = {}

    for table_name, df in raw.items():
        digest = hashlib.sha256(
            df.to_csv(index=False).encode("utf-8")
        ).hexdigest()[:16]

        table_fingerprints[table_name] = {
            "baris": int(len(df)),
            "hash": digest,
        }

    combined_hash = hashlib.sha256(
        "".join(
            item["hash"]
            for item in table_fingerprints.values()
        ).encode("utf-8")
    ).hexdigest()[:16]

    return {
        "versiData": combined_hash,
        "tabel": table_fingerprints,
    }


def clean(raw, start, end):
    """Cleaning data sesuai logika notebook analisis SW Game."""

    end_exclusive = end + pd.Timedelta(days=1)

    def in_period(series):
        return (series >= start) & (series < end_exclusive)

    branch = raw["Branch"][["id", "name"]].copy()
    branch_name_by_id = branch.set_index("id")["name"]

    sales = raw["Sale"][
        ["id", "branchId", "status", "businessDate", "orderedAt", "total"]
    ].copy()

    sales["businessDate"] = pd.to_datetime(sales["businessDate"])
    sales = sales[in_period(sales["businessDate"])].copy()

    sales["orderedAt"] = (
        pd.to_datetime(sales["orderedAt"], utc=True)
        .dt.tz_convert(TZ)
    )

    sales["branchName"] = sales["branchId"].map(branch_name_by_id)
    sales["month"] = sales["businessDate"].dt.strftime("%Y-%m")

    sale_items = raw["SaleItem"][
        ["id", "saleId", "menuId", "qty", "unitPrice", "lineTotal"]
    ].copy()

    sale_items = sale_items[
        sale_items["saleId"].isin(sales["id"])
    ].copy()

    for column in ["qty", "unitPrice"]:
        if sale_items[column].mod(1).eq(0).all():
            sale_items[column] = sale_items[column].astype("int64")

    menu = raw["Menu"][
        ["id", "branchId", "name", "category", "isActive"]
    ].copy()

    menu["branchName"] = menu["branchId"].map(branch_name_by_id)

    recipe = raw["RecipeItem"][
        ["menuId", "ingredientId", "qty"]
    ].copy()

    ingredient = raw["Ingredient"][
        ["id", "branchId", "name", "baseUnit", "currentStock", "minStock"]
    ].copy()

    ingredient["branchName"] = ingredient["branchId"].map(
        branch_name_by_id
    )

    stock_in_all = raw["StockIn"][
        ["id", "branchId", "date"]
    ].copy()

    stock_in_all["date"] = pd.to_datetime(stock_in_all["date"])

    stock_in_item_all = raw["StockInItem"][
        ["id", "stockInId", "ingredientId", "qty", "unitCost"]
    ].copy()

    dated = stock_in_item_all.merge(
        stock_in_all[["id", "date"]].rename(
            columns={"id": "stockInId"}
        ),
        on="stockInId",
    )

    is_after = dated["date"] >= end_exclusive

    cost = dated.loc[
        ~is_after,
        ["ingredientId", "qty", "unitCost"],
    ].dropna().copy()

    cost["totalBiaya"] = cost["qty"] * cost["unitCost"]

    hpp_sum = cost.groupby("ingredientId")[
        ["totalBiaya", "qty"]
    ].sum()

    hpp = hpp_sum["totalBiaya"] / hpp_sum["qty"]

    ingredient["costPerBaseUnit"] = ingredient["id"].map(hpp)

    ingredient["sumberHpp"] = np.where(
        ingredient["costPerBaseUnit"].notna(),
        "Riwayat stok masuk",
        "Belum tersedia (restock tidak tercatat)",
    )

    stock_in = stock_in_all[
        in_period(stock_in_all["date"])
    ].copy()

    stock_in["branchName"] = stock_in["branchId"].map(
        branch_name_by_id
    )

    stock_in_item = stock_in_item_all[
        stock_in_item_all["stockInId"].isin(stock_in["id"])
    ].copy()

    reject = raw["StockReject"][
        ["branchId", "ingredientId", "qty", "date"]
    ].copy()

    reject["date"] = pd.to_datetime(reject["date"])
    reject = reject[in_period(reject["date"])].copy()
    reject["branchName"] = reject["branchId"].map(branch_name_by_id)

    opname = raw["StockOpname"][
        ["id", "branchId", "opnameDate", "analysisSource"]
    ].copy()

    opname["opnameDate"] = pd.to_datetime(opname["opnameDate"])

    is_seed = (
        opname["analysisSource"]
        .astype(str)
        .str.upper()
        .eq("SEED")
    )

    opname = opname[
        in_period(opname["opnameDate"]) & is_seed
    ].copy()

    opname_item = raw["StockOpnameItem"][
        ["id", "opnameId", "ingredientId", "systemQty", "physicalQty", "diff"]
    ].copy()

    opname_item = opname_item[
        opname_item["opnameId"].isin(opname["id"])
    ].copy()

    opname_meta = opname.set_index("id")

    opname_item["branchName"] = (
        opname_item["opnameId"]
        .map(opname_meta["branchId"])
        .map(branch_name_by_id)
    )

    opname_item["month"] = (
        opname_item["opnameId"]
        .map(opname_meta["opnameDate"])
        .dt.strftime("%Y-%m")
    )

    opname_item["systemStockCategory"] = np.where(
        opname_item["systemQty"] <= 0,
        "stok_sistem_nol_atau_negatif",
        "normal",
    )

    menu["hasRecipe"] = menu["id"].isin(recipe["menuId"])
    menu["soldInPeriod"] = menu["id"].isin(sale_items["menuId"])

    return {
        "sales": sales,
        "sale_items": sale_items,
        "menu": menu,
        "recipe": recipe,
        "ingredient": ingredient,
        "stock_in": stock_in,
        "stock_in_item": stock_in_item,
        "reject": reject,
        "opname": opname,
        "opname_item": opname_item,
        "branch_name_by_id": branch_name_by_id,
        "hpp_excluded": int(is_after.sum()),
    }


def compute_usage(cl):
    """Hitung pemakaian bahan teoritis berdasarkan penjualan dan BOM."""

    sale_info = cl["sales"][
        ["id", "branchName", "month"]
    ].rename(columns={"id": "saleId"})

    recipe_info = cl["recipe"][
        ["menuId", "ingredientId", "qty"]
    ].rename(columns={"qty": "recipeQty"})

    usage = cl["sale_items"][
        ["saleId", "menuId", "qty"]
    ].merge(
        sale_info,
        on="saleId",
    )

    usage = usage.merge(
        recipe_info,
        on="menuId",
    )

    usage["usageQty"] = usage["qty"] * usage["recipeQty"]

    return usage


def build_detail(cl, sales, usage, opname_items):
    """Siapkan data detail untuk filter dashboard."""

    sales_detail = sales[
        [
            "id",
            "branchName",
            "businessDate",
            "status",
            "total",
            "hour",
            "dayName",
        ]
    ].copy()

    sale_info = sales[
        ["id", "branchName", "businessDate"]
    ].rename(columns={"id": "saleId"})

    menu_info = cl["menu"][
        ["id", "name", "category"]
    ].rename(columns={"id": "menuId"})

    sale_items_detail = cl["sale_items"].merge(
        sale_info,
        on="saleId",
        how="inner",
    ).merge(
        menu_info,
        on="menuId",
        how="left",
    )

    ingredient_info = cl["ingredient"][
        ["id", "name", "baseUnit"]
    ].rename(columns={
        "id": "ingredientId",
        "name": "ingredientName",
    })

    menu_usage_info = cl["menu"][
        ["id", "name", "category"]
    ].rename(columns={
        "id": "menuId",
        "name": "menuName",
        "category": "menuCategory",
    })

    usage_detail = usage.merge(
        menu_usage_info,
        on="menuId",
        how="left",
    ).merge(
        ingredient_info,
        on="ingredientId",
        how="left",
    )

    stock_in_detail = cl["stock_in_item"].merge(
        cl["stock_in"][
            ["id", "branchName", "date"]
        ].rename(columns={"id": "stockInId"}),
        on="stockInId",
        how="inner",
    ).merge(
        ingredient_info,
        on="ingredientId",
        how="left",
    )

    stock_in_detail["stockInValueIdr"] = (
        stock_in_detail["qty"] * stock_in_detail["unitCost"]
    )

    reject_detail = cl["reject"].merge(
        ingredient_info,
        on="ingredientId",
        how="left",
    )

    cost_map = cl["ingredient"].set_index("id")["costPerBaseUnit"]

    reject_detail["costPerBaseUnit"] = (
        reject_detail["ingredientId"].map(cost_map)
    )

    reject_detail["rejectValueIdr"] = (
        reject_detail["qty"] * reject_detail["costPerBaseUnit"]
    )

    opname_date = cl["opname"].set_index("id")["opnameDate"]

    opname_detail = opname_items.copy()
    opname_detail["opnameDate"] = (
        opname_detail["opnameId"].map(opname_date)
    )

    ingredient_detail = cl["ingredient"][
        [
            "id",
            "branchName",
            "name",
            "baseUnit",
            "currentStock",
            "minStock",
            "costPerBaseUnit",
            "sumberHpp",
        ]
    ].copy()

    menu_detail = cl["menu"][
        [
            "id",
            "branchName",
            "name",
            "category",
            "isActive",
            "hasRecipe",
            "soldInPeriod",
        ]
    ].copy()

    return {
        "sales": records(map_branch(sales_detail)),
        "saleItems": records(map_branch(sale_items_detail)),
        "usage": records(map_branch(usage_detail)),
        "stockIn": records(map_branch(stock_in_detail)),
        "reject": records(map_branch(reject_detail)),
        "opnameItems": records(map_branch(opname_detail)),
        "ingredient": records(map_branch(ingredient_detail)),
        "menu": records(map_branch(menu_detail)),
    }


def validate(cl, raw, usage):
    """Jalankan validasi data sebelum EDA."""

    checks = []

    def add(nama, pelanggaran, wajib=True):
        checks.append({
            "cek": nama,
            "pelanggaran": int(pelanggaran),
            "wajib": wajib,
        })

    sale_items = cl["sale_items"]
    sales = cl["sales"]
    opname_items = cl["opname_item"]

    add(
        "lineTotal = qty × unitPrice",
        (
            sale_items["lineTotal"]
            != sale_items["qty"] * sale_items["unitPrice"]
        ).sum(),
    )

    add(
        "SaleItem dengan qty ≤ 0",
        (sale_items["qty"] <= 0).sum(),
    )

    item_sum = sale_items.groupby("saleId")["lineTotal"].sum()
    sale_total = sales.set_index("id")["total"]

    add(
        "Sale.total ≠ jumlah lineTotal",
        sale_total.sub(
            item_sum.reindex(sale_total.index).fillna(0)
        ).ne(0).sum(),
    )

    add(
        "Sale tanpa item penjualan",
        (~sale_total.index.isin(item_sum.index)).sum(),
    )

    add(
        "diff ≠ physicalQty − systemQty",
        (
            opname_items["diff"]
            != opname_items["physicalQty"] - opname_items["systemQty"]
        ).sum(),
    )

    add(
        "SaleItem.saleId tidak ada di Sale",
        (~sale_items["saleId"].isin(raw["Sale"]["id"])).sum(),
    )

    add(
        "SaleItem.menuId tidak ada di Menu",
        (~sale_items["menuId"].isin(raw["Menu"]["id"])).sum(),
    )

    add(
        "StockInItem.stockInId tidak ada di StockIn",
        (
            ~cl["stock_in_item"]["stockInId"].isin(raw["StockIn"]["id"])
        ).sum(),
    )

    add(
        "StockInItem.ingredientId tidak ada di Ingredient",
        (
            ~cl["stock_in_item"]["ingredientId"].isin(
                raw["Ingredient"]["id"]
            )
        ).sum(),
    )

    add(
        "StockOpnameItem.opnameId tidak ada di StockOpname",
        (
            ~opname_items["opnameId"].isin(raw["StockOpname"]["id"])
        ).sum(),
    )

    add(
        "StockOpnameItem.ingredientId tidak ada di Ingredient",
        (
            ~opname_items["ingredientId"].isin(
                raw["Ingredient"]["id"]
            )
        ).sum(),
    )

    day_local = (
        sales["orderedAt"]
        .dt.tz_localize(None)
        .dt.normalize()
    )

    add(
        "Tanggal orderedAt (WITA) ≠ businessDate",
        (
            day_local
            != sales["businessDate"].dt.normalize()
        ).sum(),
    )

    add(
        "Porsi terjual tanpa resep (jumlah porsi)",
        sale_items.loc[
            ~sale_items["menuId"].isin(cl["recipe"]["menuId"]),
            "qty",
        ].sum(),
    )

    menu_branch = cl["menu"].set_index("id")["branchId"]
    ingredient_branch = cl["ingredient"].set_index("id")["branchId"]

    add(
        "Resep dengan bahan dari cabang berbeda",
        (
            cl["recipe"]["menuId"].map(menu_branch)
            != cl["recipe"]["ingredientId"].map(ingredient_branch)
        ).sum(),
    )

    opname_branch = (
        opname_items["opnameId"]
        .map(cl["opname"].set_index("id")["branchId"])
    )

    add(
        "Item opname dengan bahan dari cabang berbeda",
        (
            opname_branch
            != opname_items["ingredientId"].map(ingredient_branch)
        ).sum(),
    )

    movement = raw["StockMovement"][
        ["ingredientId", "type", "qty", "saleItemId"]
    ].copy()

    movement = movement[
        (movement["type"] == "SALE")
        & movement["saleItemId"].notna()
    ].copy()

    movement["saleItemId"] = movement["saleItemId"].astype("int64")

    item_sale = sale_items[
        ["id", "saleId"]
    ].rename(columns={"id": "saleItemId"})

    sale_branch = sales[
        ["id", "branchName"]
    ].rename(columns={"id": "saleId"})

    movement = movement.merge(
        item_sale,
        on="saleItemId",
    ).merge(
        sale_branch,
        on="saleId",
    )

    movement["actualUsageQty"] = movement["qty"].abs()

    actual = movement.groupby(
        ["branchName", "ingredientId"]
    )["actualUsageQty"].sum()

    theoretical = usage.groupby(
        ["branchName", "ingredientId"]
    )["usageQty"].sum()

    comparison = pd.concat(
        [
            theoretical.rename("teori"),
            actual.rename("aktual"),
        ],
        axis=1,
    ).fillna(0)

    add(
        "Pemakaian movement SALE vs BOM (jumlah bahan berselisih)",
        (
            (comparison["aktual"] - comparison["teori"]).abs()
            > MOVEMENT_TOLERANCE
        ).sum(),
        wajib=False,
    )

    return checks


def build_analysis(cl, raw, start, end, mode, latest, fp, label):
    period_days = (end - start).days + 1
    period_dates = pd.date_range(start, end)

    sales = cl["sales"].copy()
    sale_items = cl["sale_items"]
    menu = cl["menu"]
    ingredient = cl["ingredient"]
    branch_name_by_id = cl["branch_name_by_id"]

    cost_map = ingredient.set_index("id")["costPerBaseUnit"]

    usage = compute_usage(cl)

    usage["costPerBaseUnit"] = usage["ingredientId"].map(cost_map)
    usage["usageValueIdr"] = (
        usage["usageQty"] * usage["costPerBaseUnit"]
    )

    checks = validate(cl, raw, usage)

    blocking = [
        check
        for check in checks
        if check["wajib"] and check["pelanggaran"] != 0
    ]

    if blocking:
        detail = "; ".join(
            f"{check['cek']} = {check['pelanggaran']}"
            for check in blocking
        )

        raise PipelineError(
            f"Validasi wajib gagal, snapshot TIDAK disimpan: {detail}"
        )

    branch_summary = sales.groupby("branchName").agg(
        totalRevenue=("total", "sum"),
        transactionCount=("id", "size"),
    ).reindex(BRANCH_ORDER)

    combined = pd.DataFrame(
        {
            "totalRevenue": [sales["total"].sum()],
            "transactionCount": [len(sales)],
        },
        index=["Gabungan"],
    )

    performance = pd.concat([
        branch_summary,
        combined,
    ])

    performance["avgDailyRevenue"] = (
        performance["totalRevenue"] / period_days
    )

    performance["avgDailyTransactions"] = (
        performance["transactionCount"] / period_days
    )

    performance["avgRevenuePerTransaction"] = (
        performance["totalRevenue"]
        / performance["transactionCount"]
    )

    performance["revenueContributionPct"] = (
        performance["totalRevenue"] / sales["total"].sum() * 100
    )

    revenue_status = sales.pivot_table(
        index="branchName",
        columns="status",
        values="total",
        aggfunc="sum",
        fill_value=0,
    )

    revenue_month = sales.pivot_table(
        index="branchName",
        columns="month",
        values="total",
        aggfunc="sum",
        fill_value=0,
    )

    q1 = {
        "perCabang": to_native(
            short_branch(performance).to_dict(orient="index")
        ),
        "revenuePerBulan": to_native(
            short_branch(revenue_month).to_dict(orient="index")
        ),
        "revenuePerStatus": to_native(
            short_branch(revenue_status).to_dict(orient="index")
        ),
    }

    sale_branch = sales[
        ["id", "branchName"]
    ].rename(columns={"id": "saleId"})

    menu_info = menu[
        ["id", "name", "category"]
    ].rename(columns={"id": "menuId"})

    sold = sale_items.merge(
        sale_branch,
        on="saleId",
    ).merge(
        menu_info,
        on="menuId",
    )

    menu_by_branch = (
        sold.groupby(["branchName", "name", "category"])
        .agg(
            portionsSold=("qty", "sum"),
            revenue=("lineTotal", "sum"),
        )
        .reset_index()
    )

    menu_by_branch["revenueContributionPct"] = (
        menu_by_branch["revenue"]
        / menu_by_branch.groupby("branchName")["revenue"].transform("sum")
        * 100
    )

    menu_combined = (
        sold.groupby(["name", "category"])
        .agg(
            portionsSold=("qty", "sum"),
            revenue=("lineTotal", "sum"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
    )

    menu_combined["revenueContributionPct"] = (
        menu_combined["revenue"]
        / menu_combined["revenue"].sum()
        * 100
    )

    menu_cols = [
        "name",
        "category",
        "portionsSold",
        "revenue",
        "revenueContributionPct",
    ]

    top5_per_branch = (
        menu_by_branch
        .sort_values(
            ["branchName", "revenue"],
            ascending=[True, False],
        )
        .groupby("branchName")
        .head(5)[
            ["branchName", "name", "category", "portionsSold", "revenue"]
        ]
    )

    no_sale = menu.loc[
        menu["isActive"] & ~menu["soldInPeriod"],
        ["branchName", "name", "category"],
    ]

    q2 = {
        "top10RevenueGabungan": records(
            menu_combined.nlargest(10, "revenue")[menu_cols]
        ),
        "top10PortionGabungan": records(
            menu_combined.nlargest(10, "portionsSold")[menu_cols]
        ),
        "bottom10RevenueGabungan": records(
            menu_combined.nsmallest(10, "revenue")[menu_cols]
        ),
        "top5RevenuePerCabang": records(map_branch(top5_per_branch)),
        "menuAktifTanpaTransaksi": records(map_branch(no_sale)),
    }

    sales["dayName"] = (
        sales["businessDate"]
        .dt.day_of_week
        .map(dict(enumerate(DAY_NAMES)))
        .astype(str)
    )

    sales["hour"] = sales["orderedAt"].dt.hour

    transaction_day = (
        sales.groupby(["dayName", "branchName"])
        .size()
        .unstack("branchName", fill_value=0)
    )

    transaction_day = transaction_day.reindex(
        index=DAY_NAMES,
        columns=BRANCH_ORDER,
        fill_value=0,
    )

    transaction_day["Gabungan"] = transaction_day.sum(axis=1)

    day_occurrences = (
        pd.Series(period_dates.day_of_week)
        .map(dict(enumerate(DAY_NAMES)))
        .value_counts()
        .reindex(DAY_NAMES)
    )

    average_day = transaction_day.div(
        day_occurrences,
        axis=0,
    )

    transaction_hour = (
        sales.groupby(["hour", "branchName"])
        .size()
        .unstack("branchName", fill_value=0)
    )

    transaction_hour = transaction_hour.reindex(
        index=HOUR_ORDER,
        columns=BRANCH_ORDER,
        fill_value=0,
    )

    transaction_hour["Gabungan"] = transaction_hour.sum(axis=1)

    percentage_hour = (
        transaction_hour / transaction_hour.sum(axis=0) * 100
    )

    q3 = {
        "rataRataTransaksiPerKemunculanHari": to_native(
            short_branch(average_day).to_dict(orient="index")
        ),
        "persenTransaksiPerJam": to_native(
            short_branch(percentage_hour).to_dict(orient="index")
        ),
        "jamPuncak": to_native(
            percentage_hour.idxmax().rename(BRANCH_SHORT_NAME).to_dict()
        ),
        "persenJamPuncak": to_native(
            percentage_hour.max().rename(BRANCH_SHORT_NAME).to_dict()
        ),
        "transaksiPukul0001": int(
            sales["hour"].isin([0, 1]).sum()
        ),
        "transaksiPukul0209": int(
            sales["hour"].between(2, 9).sum()
        ),
    }

    ingredient_info = ingredient[
        ["id", "name", "baseUnit", "costPerBaseUnit", "branchName"]
    ].rename(columns={"id": "ingredientId"})

    total_usage = (
        usage.groupby(["branchName", "ingredientId"])["usageQty"]
        .sum()
        .rename("totalUsage")
        .reset_index()
    )

    ingredient_summary = total_usage.merge(
        ingredient_info[
            [
                "branchName",
                "ingredientId",
                "name",
                "baseUnit",
                "costPerBaseUnit",
            ]
        ],
        on=["branchName", "ingredientId"],
        how="left",
    )

    ingredient_summary["avgDailyUsage"] = (
        ingredient_summary["totalUsage"] / period_days
    )

    ingredient_summary["usageValueIdr"] = (
        ingredient_summary["totalUsage"]
        * ingredient_summary["costPerBaseUnit"]
    )

    usage_cols = [
        "name",
        "baseUnit",
        "totalUsage",
        "avgDailyUsage",
        "usageValueIdr",
    ]

    top10_usage = {
        BRANCH_SHORT_NAME[branch]: records(
            ingredient_summary.loc[
                ingredient_summary["branchName"] == branch
            ].nlargest(10, "usageValueIdr")[usage_cols]
        )
        for branch in BRANCH_ORDER
    }

    stock_in_dated = cl["stock_in_item"].merge(
        cl["stock_in"][
            ["id", "branchName", "date"]
        ].rename(columns={"id": "stockInId"}),
        on="stockInId",
    )

    stock_in_dated["month"] = (
        stock_in_dated["date"].dt.strftime("%Y-%m")
    )

    stock_in_dated["stockInValue"] = (
        stock_in_dated["qty"] * stock_in_dated["unitCost"]
    )

    stock_in_value = (
        stock_in_dated.groupby(["branchName", "month"])["stockInValue"]
        .sum()
        .rename("stockInValueIdr")
    )

    reject = cl["reject"].copy()

    reject["month"] = reject["date"].dt.strftime("%Y-%m")
    reject["costPerBaseUnit"] = reject["ingredientId"].map(cost_map)

    reject["rejectValueIdr"] = (
        reject["qty"] * reject["costPerBaseUnit"]
    )

    reject_value = reject.groupby(
        ["branchName", "month"]
    )["rejectValueIdr"].sum()

    usage_value = usage.groupby(
        ["branchName", "month"]
    )["usageValueIdr"].sum()

    monthly_value = pd.concat(
        [
            stock_in_value,
            usage_value,
            reject_value,
        ],
        axis=1,
    ).fillna(0)

    cover = ingredient_summary[
        [
            "branchName",
            "ingredientId",
            "name",
            "baseUnit",
            "avgDailyUsage",
            "costPerBaseUnit",
        ]
    ].merge(
        ingredient[
            ["id", "currentStock", "minStock"]
        ].rename(columns={"id": "ingredientId"}),
        on="ingredientId",
        how="left",
    )

    cover["cover7DayNeed"] = cover["avgDailyUsage"] * 7

    cover["coverDays"] = np.where(
        cover["currentStock"] > 0,
        cover["currentStock"] / cover["avgDailyUsage"],
        np.nan,
    )

    cover["shortfall7Day"] = (
        cover["cover7DayNeed"] - cover["currentStock"]
    ).clip(lower=0)

    cover["shortfallValueIdr"] = np.where(
        cover["currentStock"] >= 0,
        cover["shortfall7Day"] * cover["costPerBaseUnit"],
        np.nan,
    )

    cover["negativeShortfallValueIdr"] = np.where(
        cover["currentStock"] < 0,
        cover["shortfall7Day"] * cover["costPerBaseUnit"],
        np.nan,
    )

    cover["stockStatus"] = np.select(
        [
            cover["currentStock"] <= 0,
            cover["currentStock"] < cover["minStock"],
            cover["currentStock"] < cover["cover7DayNeed"],
        ],
        [
            "zeroOrNegativeStock",
            "belowMinimumStock",
            "belowSevenDayNeed",
        ],
        default="aman",
    )

    status_count = (
        cover.groupby(["branchName", "stockStatus"])
        .size()
        .unstack(fill_value=0)
    )

    attention = cover.loc[
        cover["stockStatus"] != "aman"
    ].sort_values(
        ["branchName", "coverDays"]
    )

    attention_cols = [
        "branchName",
        "name",
        "baseUnit",
        "currentStock",
        "minStock",
        "avgDailyUsage",
        "coverDays",
        "stockStatus",
        "shortfallValueIdr",
        "negativeShortfallValueIdr",
    ]

    q4 = {
        "nilaiBulanan": records(
            map_branch(monthly_value.reset_index())
        ),
        "totalNilaiPerCabang": to_native(
            short_branch(
                monthly_value.groupby(level="branchName").sum()
            ).to_dict(orient="index")
        ),
        "top10BahanPemakaianNilai": top10_usage,
        "jumlahBahanPerStatusStok": to_native(
            short_branch(status_count).to_dict(orient="index")
        ),
        "kekurangan7HariIdr": {
            BRANCH_SHORT_NAME[branch]: {
                "saldoNolDanPositif": to_native(
                    cover.loc[
                        cover["branchName"] == branch,
                        "shortfallValueIdr",
                    ].sum()
                ),
                "saldoNegatif": to_native(
                    cover.loc[
                        cover["branchName"] == branch,
                        "negativeShortfallValueIdr",
                    ].sum()
                ),
            }
            for branch in BRANCH_ORDER
        },
        "bahanPerluPerhatian": records(
            map_branch(attention[attention_cols])
        ),
    }

    opname_items = cl["opname_item"].copy()
    ingredient_by_id = ingredient.set_index("id")

    opname_items["name"] = (
        opname_items["ingredientId"].map(ingredient_by_id["name"])
    )

    opname_items["baseUnit"] = (
        opname_items["ingredientId"].map(ingredient_by_id["baseUnit"])
    )

    opname_items["costPerBaseUnit"] = (
        opname_items["ingredientId"].map(cost_map)
    )

    difference = opname_items["diff"]
    system_qty = opname_items["systemQty"]

    opname_items["direction"] = np.select(
        [
            difference < 0,
            difference > 0,
        ],
        [
            "kurang",
            "lebih",
        ],
        default="sesuai",
    )

    opname_items["mismatchPct"] = np.where(
        system_qty > 0,
        difference.abs() / system_qty.where(system_qty > 0) * 100,
        np.nan,
    )

    opname_items["diffValueIdr"] = (
        difference.abs() * opname_items["costPerBaseUnit"]
    )

    has_diff = opname_items["direction"] != "sesuai"

    is_zero_neg = (
        opname_items["systemStockCategory"]
        == "stok_sistem_nol_atau_negatif"
    )

    grouped = opname_items.groupby("branchName")

    opname_summary = pd.DataFrame(
        {
            "sessionCount": grouped["opnameId"].nunique(),
            "itemCount": grouped["ingredientId"].size(),
            "diffItemCount": has_diff.groupby(
                opname_items["branchName"]
            ).sum(),
            "shortageItemCount": (
                opname_items["direction"] == "kurang"
            ).groupby(opname_items["branchName"]).sum(),
            "surplusItemCount": (
                opname_items["direction"] == "lebih"
            ).groupby(opname_items["branchName"]).sum(),
            "zeroOrNegativeItemCount": is_zero_neg.groupby(
                opname_items["branchName"]
            ).sum(),
        }
    ).reindex(BRANCH_ORDER)

    opname_summary["diffItemPct"] = (
        opname_summary["diffItemCount"]
        / opname_summary["itemCount"]
        * 100
    )

    opname_summary["uniqueIngredientCount"] = (
        grouped["ingredientId"].nunique()
    )

    opname_summary["branchIngredientCount"] = (
        ingredient.groupby("branchName")["id"].nunique()
    )

    opname_summary["coveredIngredientPct"] = (
        opname_summary["uniqueIngredientCount"]
        / opname_summary["branchIngredientCount"]
        * 100
    )

    opname_summary["everDiffIngredientCount"] = (
        opname_items.loc[has_diff]
        .groupby("branchName")["ingredientId"]
        .nunique()
    )

    diff_by_category = (
        opname_items.loc[has_diff]
        .groupby(
            ["branchName", "systemStockCategory", "direction"]
        )["diffValueIdr"]
        .sum()
        .unstack("direction", fill_value=0)
    )

    diff_by_category = ensure_direction_columns(diff_by_category)

    diff_by_category["netSurplusMinusShortage"] = (
        diff_by_category["lebih"] - diff_by_category["kurang"]
    )

    diff_by_direction = (
        opname_items.loc[has_diff]
        .groupby(["branchName", "direction"])["diffValueIdr"]
        .sum()
        .unstack("direction", fill_value=0)
    )

    diff_by_direction = ensure_direction_columns(diff_by_direction)

    monthly_diff = (
        opname_items.loc[opname_items["diff"] != 0]
        .groupby(
            ["branchName", "month", "direction"]
        )["diffValueIdr"]
        .sum()
        .unstack("direction", fill_value=0)
    )

    monthly_diff = ensure_direction_columns(monthly_diff)

    monthly_diff["netto"] = (
        monthly_diff["lebih"] - monthly_diff["kurang"]
    )

    median_mismatch = (
        opname_items.loc[
            has_diff & opname_items["mismatchPct"].notna()
        ]
        .groupby("branchName")["mismatchPct"]
        .median()
    )

    top_diff = opname_items.loc[has_diff].nlargest(
        10,
        "diffValueIdr",
    )[
        [
            "month",
            "branchName",
            "name",
            "systemQty",
            "physicalQty",
            "diff",
            "direction",
            "diffValueIdr",
            "systemStockCategory",
        ]
    ]

    category_by_branch = diff_by_category.groupby(
        level="branchName"
    )[["kurang", "lebih"]].sum()

    direction_by_branch = diff_by_direction[
        ["kurang", "lebih"]
    ]

    reconciliation = [
        (
            "Total rupiah per kategori sama dengan total per arah",
            np.allclose(
                category_by_branch.reindex(BRANCH_ORDER).to_numpy(),
                direction_by_branch.reindex(BRANCH_ORDER).to_numpy(),
                atol=1,
            ),
        ),
        (
            "Jumlah item opname sama dengan ringkasan",
            len(opname_items) == int(opname_summary["itemCount"].sum()),
        ),
        (
            "Jumlah item nol/negatif sama dengan ringkasan",
            int(is_zero_neg.sum())
            == int(opname_summary["zeroOrNegativeItemCount"].sum()),
        ),
        (
            "Seluruh item opname memiliki cabang",
            bool(opname_items["branchName"].notna().all()),
        ),
    ]

    for name, is_valid in reconciliation:
        checks.append({
            "cek": f"Rekonsiliasi: {name}",
            "pelanggaran": 0 if is_valid else 1,
            "wajib": True,
        })

    failed_reconciliation = [
        name
        for name, is_valid in reconciliation
        if not is_valid
    ]

    if failed_reconciliation:
        raise PipelineError(
            "Rekonsiliasi gagal: "
            + "; ".join(failed_reconciliation)
        )

    q5 = {
        "ringkasan": to_native(
            short_branch(opname_summary).to_dict(orient="index")
        ),
        "nilaiSelisihPerKategori": records(
            map_branch(diff_by_category.reset_index())
        ),
        "selisihPerBulan": records(
            map_branch(monthly_diff.reset_index())
        ),
        "medianPersenKetidaksesuaianStokPositif": to_native(
            median_mismatch.rename(index=BRANCH_SHORT_NAME).to_dict()
        ),
        "itemSelisihTerbesar10": records(
            map_branch(top_diff)
        ),
        "itemBerselisihTanpaHpp": int(
            (has_diff & opname_items["diffValueIdr"].isna()).sum()
        ),
    }

    detail = build_detail(
        cl,
        sales,
        usage,
        opname_items,
    )

    hasil = {
        "meta": {
            "judul": "Analisis Data Stok SW Game",
            "periodeAnalisis": {
                "mulai": start.strftime("%Y-%m-%d"),
                "selesai": end.strftime("%Y-%m-%d"),
                "jumlahHari": int(period_days),
            },
            "pemilihanPeriode": (
                f"otomatis {DEFAULT_WINDOW_MONTHS} bulan terakhir"
                if mode == "default"
                else "manual (diminta)"
            ),
            "dibuatPada": pd.Timestamp.now(tz=TZ).strftime(
                "%Y-%m-%d %H:%M:%S WITA"
            ),
            "label": label,
            "versiPipeline": PIPELINE_VERSION,
            "sumberData": {
                "versiData": fp["versiData"],
                "tanggalTransaksiTerbaru": latest.strftime("%Y-%m-%d"),
                "jumlahTransaksiPeriode": int(len(sales)),
                "hppDikecualikanSetelahPeriode": int(
                    cl["hpp_excluded"]
                ),
                "bahanTanpaHpp": int(
                    ingredient["costPerBaseUnit"].isna().sum()
                ),
                "tabel": fp["tabel"],
            },
            "validasi": checks,
        },
        "pertanyaan1_performaPenjualan": q1,
        "pertanyaan2_performaMenu": q2,
        "pertanyaan3_polaWaktu": q3,
        "pertanyaan4_bahanBaku": q4,
        "pertanyaan5_selisihOpname": q5,
        "detail": detail,
    }

    return hasil, checks


def ensure_snapshot_table(conn):
    """Pastikan tabel dan kolom snapshot tersedia."""

    conn.execute(text(CREATE_TABLE_SQL))
    conn.execute(text(CREATE_INDEX_SQL))

    for statement in ADD_COLUMN_SQL:
        conn.execute(text(statement))


def save_snapshot(engine, start, end, hasil, label, data_version):
    """Simpan hasil analisis sebagai snapshot baru."""

    with engine.begin() as conn:
        ensure_snapshot_table(conn)

        row = conn.execute(
            text(INSERT_SQL),
            {
                "periodStart": start.date(),
                "periodEnd": end.date(),
                "result": json.dumps(hasil, ensure_ascii=False),
                "label": label,
                "dataVersion": data_version,
            },
        ).mappings().one()

    return row


def list_snapshots(engine, limit=20):
    """Tampilkan daftar snapshot yang tersimpan."""

    with engine.begin() as conn:
        exists = conn.execute(
            text("""SELECT to_regclass('"AnalysisRun"')""")
        ).scalar()

        if exists is None:
            print("Belum ada snapshot tersimpan.")
            return

        ensure_snapshot_table(conn)

        rows = conn.execute(
            text(LIST_SQL),
            {"limit": limit},
        ).mappings().all()

    if not rows:
        print("Belum ada snapshot tersimpan.")
        return

    print(
        f"{'id':>5}  {'dibuat (WITA)':<19}  "
        f"{'periode':<23}  {'versi data':<16}  label"
    )

    for row in rows:
        period = (
            f"{row['periodStart']} s.d. {row['periodEnd']}"
        )

        created_at = row["dibuatWITA"].strftime(
            "%Y-%m-%d %H:%M"
        )

        print(
            f"{row['id']:>5}  {created_at:<19}  "
            f"{period:<23}  "
            f"{str(row['dataVersion'] or '-'):<16}  "
            f"{row['label'] or ''}"
        )


def write_json(hasil, snapshot_id, start, end, mode, snapshot_dir: Path):
    """Tulis hasil analisis ke file JSON."""

    snapshot_dir.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(
        hasil,
        ensure_ascii=False,
        indent=2,
    )

    path = snapshot_dir / (
        f"snapshot_{snapshot_id:05d}_"
        f"{start:%Y-%m-%d}_{end:%Y-%m-%d}.json"
    )

    path.write_text(payload, encoding="utf-8")

    if mode == "default":
        (snapshot_dir / "latest.json").write_text(
            payload,
            encoding="utf-8",
        )

    return path


def print_summary(hasil):
    """Tampilkan ringkasan hasil analisis di konsol."""

    q1 = hasil["pertanyaan1_performaPenjualan"]["perCabang"]
    q2 = hasil["pertanyaan2_performaMenu"]["top10RevenueGabungan"]
    q3 = hasil["pertanyaan3_polaWaktu"]
    q4 = hasil["pertanyaan4_bahanBaku"]
    q5 = hasil["pertanyaan5_selisihOpname"]

    total = q1["Gabungan"]

    print("\nRingkasan hasil")

    print(
        f"  Revenue F&B      : {rp(total['totalRevenue'])} "
        f"dari {total['transactionCount']:,} transaksi"
    )

    for branch in ["Bedugul", "Nangka"]:
        print(
            f"    - {branch:<8}: "
            f"{rp(q1[branch]['totalRevenue'])} "
            f"({q1[branch]['revenueContributionPct']:.1f}%)"
        )

    print(
        f"  Menu revenue #1  : "
        f"{q2[0]['name']} ({rp(q2[0]['revenue'])})"
    )

    print(
        f"  Jam puncak       : "
        f"Bedugul {q3['jamPuncak']['Bedugul']:02d}:00, "
        f"Nangka {q3['jamPuncak']['Nangka']:02d}:00"
    )

    shortage = q4["kekurangan7HariIdr"]

    print(
        f"  Kekurangan 7 hari: "
        f"Bedugul {rp(shortage['Bedugul']['saldoNolDanPositif'] or 0)}, "
        f"Nangka {rp(shortage['Nangka']['saldoNolDanPositif'] or 0)} "
        f"(batas bawah)"
    )

    opname_summary = q5["ringkasan"]

    total_items = sum(
        value["itemCount"]
        for key, value in opname_summary.items()
        if key != "Gabungan"
    )

    diff_items = sum(
        value["diffItemCount"]
        for key, value in opname_summary.items()
        if key != "Gabungan"
    )

    print(
        f"  Opname berselisih: {diff_items} dari {total_items} item "
        f"({diff_items / total_items * 100:.1f}%)"
    )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Pipeline analisis SW Game. Tanpa argumen periode, "
            "otomatis memakai 3 bulan kalender terakhir "
            "hingga tanggal transaksi terbaru."
        )
    )

    parser.add_argument(
        "--start",
        help="Tanggal awal periode (YYYY-MM-DD)",
    )

    parser.add_argument(
        "--end",
        help="Tanggal akhir periode (YYYY-MM-DD)",
    )

    parser.add_argument(
        "--month",
        help="Satu bulan penuh (YYYY-MM), alternatif --start/--end",
    )

    parser.add_argument(
        "--label",
        default=None,
        help="Catatan singkat untuk snapshot ini",
    )

    parser.add_argument(
        "--snapshot-dir",
        default=os.getenv(
            "SNAPSHOT_DIR",
            str(DEFAULT_SNAPSHOT_DIR),
        ),
        help="Folder untuk salinan JSON (default: ./snapshots)",
    )

    parser.add_argument(
        "--no-json",
        action="store_true",
        help="Jangan tulis file JSON",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Hitung dan tampilkan ringkasan tanpa menyimpan",
    )

    parser.add_argument(
        "--list",
        action="store_true",
        help="Tampilkan snapshot yang sudah tersimpan",
    )

    return parser.parse_args(argv)


def run(args) -> int:
    source_url = os.getenv("SOURCE_DATABASE_URL")

    if not source_url:
        raise PipelineError(
            "SOURCE_DATABASE_URL tidak ditemukan di file .env"
        )

    analysis_url = (
        os.getenv("ANALYSIS_DATABASE_URL") or source_url
    )

    if args.list:
        engine = create_engine(analysis_url)

        try:
            list_snapshots(engine)
        finally:
            engine.dispose()

        return 0

    print("[1/4] Membaca tabel dari database sumber")

    source_engine = create_engine(source_url)

    try:
        raw = load_raw_tables(source_engine)
    finally:
        source_engine.dispose()

    latest = latest_business_date(raw)

    start, end, mode = resolve_period(
        args,
        latest,
    )

    print(
        f"[2/4] Periode: {start:%d %b %Y} "
        f"s.d. {end:%d %b %Y} "
        f"({(end - start).days + 1} hari), mode: {mode}"
    )

    print(
        f"      Transaksi terbaru di database: "
        f"{latest:%d %b %Y}"
    )

    if end > latest:
        print(
            "      PERINGATAN: periode melewati transaksi terbaru, "
            "data mungkin belum lengkap."
        )

    data_fingerprint = fingerprint(raw)

    print("[3/4] Cleaning, validasi, dan EDA")

    cleaned = clean(
        raw,
        start,
        end,
    )

    if cleaned["sales"].empty:
        raise PipelineError(
            f"Tidak ada transaksi pada periode "
            f"{start:%Y-%m-%d} s.d. {end:%Y-%m-%d}."
        )

    hasil, checks = build_analysis(
        cleaned,
        raw,
        start,
        end,
        mode,
        latest,
        data_fingerprint,
        args.label,
    )

    for check in checks:
        if not check["wajib"] and check["pelanggaran"]:
            print(
                f"      PERINGATAN (tidak menghentikan proses): "
                f"{check['cek']} = {check['pelanggaran']}"
            )

    print_summary(hasil)

    if args.dry_run:
        print("\nDry run: snapshot tidak disimpan.")
        return 0

    print("\n[4/4] Menyimpan snapshot")

    engine = create_engine(analysis_url)

    try:
        row = save_snapshot(
            engine,
            start,
            end,
            hasil,
            args.label,
            data_fingerprint["versiData"],
        )
    finally:
        engine.dispose()

    print(
        f"      Snapshot id={row['id']} tersimpan "
        f"di tabel AnalysisRun "
        f"({row['createdAtWITA']:%Y-%m-%d %H:%M} WITA)"
    )

    if not args.no_json:
        path = write_json(
            hasil,
            row["id"],
            start,
            end,
            mode,
            Path(args.snapshot_dir),
        )

        print(f"      JSON: {path}")

        if mode == "default":
            print(
                "      latest.json diperbarui "
                "(analisis data terbaru)"
            )

    return 0


def main(argv=None) -> int:
    args = parse_args(argv)

    try:
        return run(args)

    except PipelineError as exc:
        print(
            f"\nERROR: {exc}",
            file=sys.stderr,
        )

        return 1

if __name__ == "__main__":
    sys.exit(main())