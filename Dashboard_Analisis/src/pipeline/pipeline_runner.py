from __future__ import annotations
import importlib.util
import logging
import sys
import threading
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Optional
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from src.data import analysis_store
from src.data.analysis_config import AppSettings

log = logging.getLogger("swbi.runner")

PIPELINE_PATH = (
    Path(__file__).resolve().parent.parent
    / "pipeline"
    / "pipeline_analysis.py"
)

SOURCE_COLUMNS = {
    "Branch": ["id", "name"],
    "Sale": [
        "id",
        "branchId",
        "status",
        "businessDate",
        "orderedAt",
        "total",
    ],
    "SaleItem": [
        "id",
        "saleId",
        "menuId",
        "qty",
        "unitPrice",
        "lineTotal",
    ],
    "Menu": [
        "id",
        "branchId",
        "name",
        "category",
        "isActive",
    ],
    "RecipeItem": [
        "id",
        "menuId",
        "ingredientId",
        "qty",
    ],
    "Ingredient": [
        "id",
        "branchId",
        "name",
        "baseUnit",
        "currentStock",
        "minStock",
    ],
    "StockIn": [
        "id",
        "branchId",
        "date",
    ],
    "StockInItem": [
        "id",
        "stockInId",
        "ingredientId",
        "qty",
        "unitCost",
    ],
    "StockReject": [
        "id",
        "branchId",
        "ingredientId",
        "qty",
        "date",
    ],
    "StockMovement": [
        "id",
        "ingredientId",
        "type",
        "qty",
        "saleItemId",
    ],
    "StockOpname": [
        "id",
        "branchId",
        "opnameDate",
        "analysisSource",
    ],
    "StockOpnameItem": [
        "id",
        "opnameId",
        "ingredientId",
        "systemQty",
        "physicalQty",
        "diff",
    ],
}

STAGES = [
    "Memeriksa sumber data",
    "Membaca tabel sumber",
    "Menentukan periode",
    "Membersihkan, memvalidasi, dan menganalisis",
    "Menyimpan hasil",
]

MSG_GENERIC = (
    "Pembaruan belum berhasil karena gangguan teknis. "
    "Dashboard tetap menampilkan hasil sebelumnya. "
    "Coba lagi nanti atau hubungi admin bila berulang."
)

MSG_CONNECT = (
    "Tidak dapat memeriksa sumber data saat ini. "
    "Dashboard menampilkan hasil sebelumnya."
)


@dataclass
class Outcome:
    ok: bool
    message: str
    analysis_id: Optional[int] = None
    kind: Optional[str] = None

_pipe_lock = threading.Lock()
_pipe = None


def pipeline(path: Path = PIPELINE_PATH):
    """Memuat pipeline pengguna tanpa mengubah isinya. Dimuat sekali per proses."""

    global _pipe

    with _pipe_lock:
        if _pipe is None or getattr(_pipe, "__file__", None) != str(path):
            spec = importlib.util.spec_from_file_location(
                "sw_game_pipeline",
                path,
            )

            mod = importlib.util.module_from_spec(spec)
            sys.modules["sw_game_pipeline"] = mod
            spec.loader.exec_module(mod)

            _pipe = mod

        return _pipe


def load_source(src: Engine) -> dict:
    """Membaca tabel sumber dengan kolom yang dibutuhkan pipeline."""

    raw = {}

    with src.connect() as conn:
        conn.exec_driver_sql("SET TRANSACTION READ ONLY")

        for table_name, columns in SOURCE_COLUMNS.items():
            selected_columns = ", ".join(
                f'"{column}"' for column in columns
            )

            query = text(
                f'SELECT {selected_columns} '
                f'FROM public."{table_name}" '
                'ORDER BY "id"'
            )

            raw[table_name] = pd.read_sql_query(query, conn)

    return raw


def _probe_sql() -> str:
    """Menyusun query agregat untuk mendeteksi perubahan data sumber."""

    parts = []

    for table_name in SOURCE_COLUMNS:
        parts.append(
            f'(SELECT count(*) FROM public."{table_name}") '
            f'AS "{table_name}.n"'
        )

        parts.append(
            f'(SELECT max("id") FROM public."{table_name}") '
            f'AS "{table_name}.maxid"'
        )

    extra = {
        "Sale.total": (
            'round(coalesce((SELECT sum("total") '
            'FROM public."Sale"), 0)::numeric, 4)'
        ),
        "Sale.status": (
            'coalesce((SELECT sum(hashtext("status"::text)::bigint) '
            'FROM public."Sale"), 0)'
        ),
        "Sale.maxdate": (
            '(SELECT max("businessDate") FROM public."Sale")'
        ),
        "SaleItem.lineTotal": (
            'round(coalesce((SELECT sum("lineTotal") '
            'FROM public."SaleItem"), 0)::numeric, 4)'
        ),
        "Ingredient.stock": (
            'round(coalesce((SELECT sum("currentStock") '
            'FROM public."Ingredient"), 0)::numeric, 4)'
        ),
        "Ingredient.min": (
            'round(coalesce((SELECT sum("minStock") '
            'FROM public."Ingredient"), 0)::numeric, 4)'
        ),
        "StockInItem.qty": (
            'round(coalesce((SELECT sum("qty") '
            'FROM public."StockInItem"), 0)::numeric, 4)'
        ),
        "StockInItem.cost": (
            'round(coalesce((SELECT sum("unitCost") '
            'FROM public."StockInItem"), 0)::numeric, 4)'
        ),
        "StockOpnameItem.physical": (
            'round(coalesce((SELECT sum("physicalQty") '
            'FROM public."StockOpnameItem"), 0)::numeric, 4)'
        ),
        "StockOpnameItem.system": (
            'round(coalesce((SELECT sum("systemQty") '
            'FROM public."StockOpnameItem"), 0)::numeric, 4)'
        ),
    }

    parts += [
        f'{expression} AS "{key}"'
        for key, expression in extra.items()
    ]

    return "SELECT " + ", ".join(parts)


def probe(src: Engine) -> dict:
    """Mengambil ciri agregat data sumber tanpa membaca isi baris."""

    with src.connect() as conn:
        conn.exec_driver_sql("SET TRANSACTION READ ONLY")

        row = conn.execute(
            text(_probe_sql())
        ).mappings().one()

    return {
        key: None if value is None else str(value)
        for key, value in row.items()
    }


def data_range(src: Engine):
    """Mengambil tanggal bisnis pertama dan terakhir dari sumber."""

    with src.connect() as conn:
        conn.exec_driver_sql("SET TRANSACTION READ ONLY")

        start_date, end_date = conn.execute(
            text(
                'SELECT min("businessDate"), max("businessDate") '
                'FROM public."Sale"'
            )
        ).one()

    return (
        (start_date, end_date)
        if start_date and end_date
        else None
    )


def has_new_data(current: dict, stored: Optional[dict]) -> bool:
    """Memeriksa apakah ciri data sumber berbeda dari analisis terakhir."""

    return stored is None or dict(stored) != dict(current)


def auto_check(
    src: Engine,
    ana: Engine,
    *,
    settings: AppSettings,
) -> str:
    """Memeriksa perubahan data tanpa menjalankan pipeline.

    Status:
    - terbaru: tidak ada perubahan data;
    - perlu_konfirmasi: ada perubahan data;
    - sedang_berjalan: analisis lain sedang berjalan;
    - tunggu_retry: run terakhir gagal dan jeda retry belum lewat;
    - tidak_terbaca: sumber data tidak dapat diperiksa.
    """

    schema = settings.schema

    try:
        current = probe(src)

        if analysis_store.active_run(
            ana,
            schema,
            settings.run_timeout_minutes,
        ):
            return "sedang_berjalan"

        stored = analysis_store.last_source_probe(
            ana,
            schema,
        )

        last = analysis_store.last_run(
            ana,
            schema,
        )

    except Exception:
        log.exception("Pengecekan perubahan data gagal")
        return "tidak_terbaca"

    if not has_new_data(current, stored):
        return "terbaru"

    if (
        last
        and last["status"] == "FAILED"
        and last["finished_ago"] is not None
        and last["finished_ago"] < timedelta(minutes=settings.retry_after_minutes)
    ):
        return "tunggu_retry"

    return "perlu_konfirmasi"


def _args(period: Optional[dict]):
    """Menyiapkan argumen periode untuk pipeline."""

    period = period or {}

    return SimpleNamespace(
        month=period.get("month"),
        start=period.get("start"),
        end=period.get("end"),
    )


def execute(
    src: Engine,
    ana: Engine,
    *,
    settings: AppSettings,
    triggered_by: str,
    period: Optional[dict] = None,
    label: Optional[str] = None,
    progress: Optional[Callable[[str], None]] = None,
    pipe=None,
) -> Outcome:
    """Menjalankan pipeline sekali dan menyimpan hasil analisis.

    period=None menggunakan periode default pipeline
    (tiga bulan kalender terakhir).

    RunInProgress diteruskan jika proses lain sedang berjalan.
    Galat pipeline dikembalikan sebagai Outcome yang aman.
    """

    pipe = pipe or pipeline()
    mode = "manual" if period else "default"
    say = progress or (lambda _message: None)
    schema = settings.schema

    try:
        say(STAGES[0])
        current = probe(src)

    except Exception:
        log.exception("Pengecekan sumber data gagal")

        return Outcome(
            False,
            MSG_CONNECT,
            kind="ERROR",
        )

    run_id = analysis_store.start_run(
        ana,
        schema,
        triggered_by=triggered_by,
        role=None,
        mode=mode,
        period_arg=period,
        label=label,
        probe=current,
        timeout_minutes=settings.run_timeout_minutes,
    )

    analysis_store.audit(
        ana,
        schema,
        triggered_by,
        "RUN_START",
        "RUNNING",
        {
            "run_id": run_id,
            "mode": mode,
        },
    )

    try:
        say(STAGES[1])
        raw = load_source(src)

        say(STAGES[2])

        latest = pipe.latest_business_date(raw)

        start, end, period_mode = pipe.resolve_period(
            _args(period),
            latest,
        )

        fingerprint = pipe.fingerprint(raw)

        say(STAGES[3])

        cleaned = pipe.clean(
            raw,
            start,
            end,
        )

        if cleaned["sales"].empty:
            raise pipe.PipelineError(
                f"Tidak ada transaksi pada periode "
                f"{start:%Y-%m-%d} s.d. {end:%Y-%m-%d}."
            )

        result, checks = pipe.build_analysis(
            cleaned,
            raw,
            start,
            end,
            period_mode,
            latest,
            fingerprint,
            label,
        )

        result["meta"]["sumberData"]["probe"] = current

        say(STAGES[4])

        row = pipe.save_snapshot(
            ana,
            start,
            end,
            result,
            label,
            fingerprint["versiData"],
        )

    except pipe.PipelineError as exc:
        message = str(exc)

        analysis_store.finish_run(
            ana,
            schema,
            run_id,
            ok=False,
            message=message,
            kind="VALIDASI",
        )

        analysis_store.audit(
            ana,
            schema,
            triggered_by,
            "RUN_FAILED",
            "FAILED",
            {
                "run_id": run_id,
                "kind": "VALIDASI",
            },
        )

        return Outcome(
            False,
            message,
            kind="VALIDASI",
        )

    except Exception:
        log.exception(
            "Pipeline gagal (run_id=%s)",
            run_id,
        )

        analysis_store.finish_run(
            ana,
            schema,
            run_id,
            ok=False,
            message=MSG_GENERIC,
            kind="ERROR",
        )

        analysis_store.audit(
            ana,
            schema,
            triggered_by,
            "RUN_FAILED",
            "FAILED",
            {
                "run_id": run_id,
                "kind": "ERROR",
            },
        )

        return Outcome(
            False,
            MSG_GENERIC,
            kind="ERROR",
        )

    analysis_id = int(row["id"])

    message = (
        f"Analisis baru tersimpan untuk periode "
        f"{start:%d %b %Y} s.d. {end:%d %b %Y}."
    )

    analysis_store.finish_run(
        ana,
        schema,
        run_id,
        ok=True,
        message=message,
        analysis_id=analysis_id,
    )

    analysis_store.audit(
        ana,
        schema,
        triggered_by,
        "RUN_SUCCESS",
        "SUCCESS",
        {
            "run_id": run_id,
            "analysis_id": analysis_id,
        },
    )

    return Outcome(
        True,
        message,
        analysis_id=analysis_id,
    )


def renew_manual(
    src: Engine,
    ana: Engine,
    *,
    settings: AppSettings,
    period: Optional[dict] = None,
    label: Optional[str] = None,
    progress: Optional[Callable[[str], None]] = None,
) -> Outcome:
    """Menjalankan Renew Data setelah konfirmasi pengguna."""

    return execute(
        src,
        ana,
        settings=settings,
        triggered_by="MANUAL",
        period=period,
        label=(label or "").strip()[:80] or None,
        progress=progress,
    )