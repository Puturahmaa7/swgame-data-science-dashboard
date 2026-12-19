from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import pandas as pd
import streamlit as st
from . import analysis_store, database_connection
from .analysis_config import BRANCHES, GABUNGAN, AppSettings
from .formatting import tgl


BRANCH_NORMALIZATION = {
    "BEDUGUL": "Bedugul",
    "Bedugul": "Bedugul",
    "CBG1": "Bedugul",
    "NANGKA": "Nangka",
    "Nangka": "Nangka",
    "CBG2": "Nangka",
}


def normalize_result(value):
    """Normalisasi nama cabang secara rekursif pada seluruh result."""

    if isinstance(value, dict):
        return {
            key: normalize_result(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            normalize_result(item)
            for item in value
        ]

    if isinstance(value, str):
        return BRANCH_NORMALIZATION.get(value, value)

    return value


def secret(section: str, key: str, default=None):
    try:
        return st.secrets[section].get(key, default)
    except Exception:
        return default


def settings_getter(key: str):
    return secret("db", key)


@st.cache_resource
def get_settings() -> AppSettings:
    try:
        return AppSettings.from_mapping(
            dict(st.secrets.get("analysis", {}))
        )
    except Exception:
        return AppSettings()


@st.cache_resource
def get_engines():
    source_engine, analytics_engine = database_connection.engines_from_settings(
        settings_getter,
        get_settings().schema,
    )
    analysis_store.ensure_schema(
        analytics_engine,
        get_settings().schema,
    )
    return source_engine, analytics_engine


@st.cache_data(ttl=10, show_spinner=False)
def analyses(limit: int = 50) -> list:
    _, analytics_engine = get_engines()

    return analysis_store.list_analyses(
        analytics_engine,
        get_settings().schema,
        limit,
    )


@st.cache_data(show_spinner=False)
def analysis(analysis_id: int) -> Optional[dict]:
    _, analytics_engine = get_engines()

    analysis = analysis_store.get_analysis(
        analytics_engine,
        analysis_id,
        get_settings().schema,
    )

    if analysis and analysis.get("result"):
        analysis["result"] = normalize_result(
            analysis["result"]
        )

    return analysis

def active_run() -> Optional[dict]:
    try:
        _, analytics_engine = get_engines()
        settings = get_settings()

        return analysis_store.active_run(
            analytics_engine,
            settings.schema,
            settings.run_timeout_minutes,
        )

    except Exception:
        return None


@st.cache_data(ttl=10, show_spinner=False)
def last_run() -> Optional[dict]:
    try:
        _, analytics_engine = get_engines()

        return analysis_store.last_run(
            analytics_engine,
            get_settings().schema,
        )

    except Exception:
        return None


@st.cache_data(ttl=60, show_spinner=False)
def source_range():
    try:
        from ..pipeline import pipeline_runner

        source_engine, _ = get_engines()

        return pipeline_runner.data_range(source_engine)

    except Exception:
        return None


@dataclass
class View:
    row: dict
    result: dict
    branch: str = GABUNGAN
    date_range: Optional[tuple] = None

    @property
    def meta(self) -> dict:
        return self.result["meta"]

    def _filtered_sales_question(self) -> dict:
        question_key = "pertanyaan1_performaPenjualan"
        saved_question = self.result.get(question_key, {})
        detail = self.result.get("detail")

        if not isinstance(detail, dict) or not isinstance(detail.get("sales"), list):
            return saved_question

        sales = pd.DataFrame(detail["sales"])
        required = {"branchName", "businessDate", "total", "status"}
        if sales.empty or not required.issubset(sales.columns):
            return {
                "perCabang": {},
                "revenuePerBulan": {},
                "revenuePerStatus": {},
            }

        sales = sales.copy()
        sales["businessDate"] = pd.to_datetime(
            sales["businessDate"], errors="coerce"
        ).dt.date
        sales["total"] = pd.to_numeric(sales["total"], errors="coerce").fillna(0)
        sales = sales.dropna(subset=["businessDate"])

        if self.date_range:
            start_date, end_date = self.date_range
            sales = sales[
                sales["businessDate"].between(start_date, end_date)
            ]

        if not self.gabungan:
            sales = sales[sales["branchName"] == self.branch]

        if sales.empty:
            return {
                "perCabang": {},
                "revenuePerBulan": {},
                "revenuePerStatus": {},
            }

        if self.date_range:
            days = max((self.date_range[1] - self.date_range[0]).days + 1, 1)
        else:
            dates = sales["businessDate"]
            days = max((dates.max() - dates.min()).days + 1, 1)

        branch_summary = sales.groupby("branchName").agg(
            totalRevenue=("total", "sum"),
            transactionCount=("total", "size"),
        )
        combined_revenue = float(sales["total"].sum())
        combined_count = int(len(sales))
        branch_summary.loc["Gabungan"] = [combined_revenue, combined_count]

        branch_summary["avgDailyRevenue"] = branch_summary["totalRevenue"] / days
        branch_summary["avgDailyTransactions"] = branch_summary["transactionCount"] / days
        branch_summary["avgRevenuePerTransaction"] = (
            branch_summary["totalRevenue"]
            / branch_summary["transactionCount"].replace(0, pd.NA)
        ).fillna(0)
        branch_summary["revenueContributionPct"] = (
            branch_summary["totalRevenue"] / combined_revenue * 100
            if combined_revenue
            else 0
        )

        performance = branch_summary[
            [
                "totalRevenue",
                "revenueContributionPct",
                "avgDailyRevenue",
                "avgRevenuePerTransaction",
                "transactionCount",
                "avgDailyTransactions",
            ]
        ]

        sales["month"] = pd.to_datetime(sales["businessDate"]).dt.strftime("%Y-%m")
        revenue_month = sales.pivot_table(
            index="branchName", columns="month", values="total",
            aggfunc="sum", fill_value=0,
        )
        revenue_status = sales.pivot_table(
            index="branchName", columns="status", values="total",
            aggfunc="sum", fill_value=0,
        )

        def native_records(frame):
            return {
                str(index): {
                    str(column): (
                        int(value)
                        if column == "transactionCount" and pd.notna(value)
                        else 0 if pd.isna(value)
                        else float(value) if isinstance(value, (float,))
                        else int(value) if isinstance(value, (int,))
                        else value
                    )
                    for column, value in row.items()
                }
                for index, row in frame.iterrows()
            }

        return {
            "perCabang": native_records(performance),
            "revenuePerBulan": native_records(revenue_month),
            "revenuePerStatus": native_records(revenue_status),
        }

    def q(self, question_number: int) -> dict:
        question_keys = {
            1: "pertanyaan1_performaPenjualan",
            2: "pertanyaan2_performaMenu",
            3: "pertanyaan3_polaWaktu",
            4: "pertanyaan4_bahanBaku",
            5: "pertanyaan5_selisihOpname",
        }

        key = question_keys[question_number]

        if key not in self.result:
            raise LookupError(key)

        if question_number == 1:
            return self._filtered_sales_question()

        return self.result[key]

    @property
    def gabungan(self) -> bool:
        return self.branch == GABUNGAN

    @property
    def shown(self) -> tuple:
        return BRANCHES if self.gabungan else (self.branch,)

    @property
    def scope_label(self) -> str:
        return "Semua Cabang" if self.gabungan else self.branch

    @property
    def days(self) -> int:
        if self.date_range:
            return max((self.date_range[1] - self.date_range[0]).days + 1, 1)
        return int(self.meta["periodeAnalisis"]["jumlahHari"])

    @property
    def period_text(self) -> str:
        start, end = self.date_range or (
            self.row["periodStart"], self.row["periodEnd"]
        )
        return f"{tgl(start)} – {tgl(end)} ({self.days} hari)"

    @property
    def caption(self) -> str:
        return f"{self.scope_label} · {self.period_text}"