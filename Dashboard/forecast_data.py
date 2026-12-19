import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv(Path(r"D:\ASSETS ADSI\Cleaning\Dashboard\.env"))

CACHE_SECONDS = 300
NUMERIC_COLUMNS = ["forecast_qty", "safety_stock", "current_stock", "buy_qty"]


def get_database_url():
    """Streamlit Cloud: st.secrets. Lokal: .env."""
    try:
        if "DASHBOARD_DATABASE_URL" in st.secrets:
            return st.secrets["DASHBOARD_DATABASE_URL"]
    except Exception:
        pass
    return os.getenv("DASHBOARD_DATABASE_URL")


@st.cache_resource
def get_engine():
    url = get_database_url()
    if not url:
        return None
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args={"connect_timeout": 20},  # Neon bisa perlu waktu bangun
    )


def run_query(sql, params=None):
    engine = get_engine()
    if engine is None:
        raise RuntimeError("DASHBOARD_DATABASE_URL belum diisi")
    with engine.connect() as connection:
        return pd.read_sql(text(sql), connection, params=params or {})


@st.cache_data(ttl=CACHE_SECONDS)
def load_run_list():
    """Daftar run terbaru beserta periode prediksinya."""
    return run_query(
        """
        SELECT r.run_id::text AS run_id, r.run_at, r.data_end,
               MIN(i.target_start) AS period_start, MAX(i.target_end) AS period_end
        FROM forecasting.forecast_run r
        JOIN forecasting.forecast_item i ON i.run_id = r.run_id
        GROUP BY r.run_id, r.run_at, r.data_end
        ORDER BY r.run_at DESC
        LIMIT 30
        """
    )


@st.cache_data(ttl=CACHE_SECONDS)
def load_forecast_items(run_id):
    items = run_query(
        """
        SELECT branch, ingredient_id, ingredient_name, base_unit, model_used,
               target_start, target_end, forecast_qty, safety_stock,
               current_stock, buy_qty, status
        FROM forecasting.forecast_item
        WHERE run_id = CAST(:run_id AS uuid)
        """,
        {"run_id": run_id},
    )
    for column in NUMERIC_COLUMNS:
        items[column] = pd.to_numeric(items[column], errors="coerce")
    return items


@st.cache_data(ttl=CACHE_SECONDS)
def load_snapshot(run_id, snapshot_type):
    return run_query(
        """
        SELECT branch, payload
        FROM forecasting.forecast_snapshot
        WHERE run_id = CAST(:run_id AS uuid) AND snapshot_type = :snapshot_type
        """,
        {"run_id": run_id, "snapshot_type": snapshot_type},
    )


def convert_payload_to_table(payload):
    """Ubah payload JSON snapshot menjadi DataFrame (bentuk payload dicoba beberapa cara)."""
    if isinstance(payload, str):
        payload = json.loads(payload)

    if isinstance(payload, list):
        return pd.json_normalize(payload)

    if isinstance(payload, dict):
        for value in payload.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                return pd.json_normalize(value)
        try:
            return pd.DataFrame(payload)
        except Exception:
            return pd.json_normalize(payload)

    return pd.DataFrame()


def find_column(table, keywords):
    """Kolom pertama yang namanya memuat salah satu kata kunci (urutan kata kunci = prioritas)."""
    for keyword in keywords:
        for column in table.columns:
            if keyword in str(column).lower():
                return column
    return None


def convert_table_to_long(table):
    """Tabel panjang (date, ingredient_name, quantity), atau None kalau bentuknya tidak dikenali."""
    if table is None or table.empty:
        return None

    ingredient_column = find_column(table, ["ingredient_name", "nama", "bahan", "ingredient"])
    date_column = find_column(table, ["tanggal", "date", "tgl"])
    quantity_column = find_column(table, ["tebakan", "prediksi", "forecast", "pred", "qty", "nilai", "yhat"])

    if ingredient_column and date_column and quantity_column:
        long_table = table[[date_column, ingredient_column, quantity_column]].copy()
        long_table.columns = ["date", "ingredient_name", "quantity"]
    elif ingredient_column:
        date_columns = [
            column for column in table.columns
            if column != ingredient_column and pd.notna(pd.to_datetime(str(column), errors="coerce"))
        ]
        if len(date_columns) < 2:
            return None
        long_table = table.melt(
            id_vars=[ingredient_column], value_vars=date_columns,
            var_name="date", value_name="quantity",
        ).rename(columns={ingredient_column: "ingredient_name"})
    else:
        return None

    long_table["date"] = pd.to_datetime(long_table["date"], errors="coerce")
    long_table["quantity"] = pd.to_numeric(long_table["quantity"], errors="coerce")
    return long_table.dropna(subset=["date"])


def parse_daily_payload(payload):
    """Payload snapshot prediksi harian menjadi tabel panjang, atau None kalau gagal dibaca."""
    try:
        long_table = convert_table_to_long(convert_payload_to_table(payload))
    except Exception:
        return None

    if long_table is None or long_table.empty:
        return None
    return long_table