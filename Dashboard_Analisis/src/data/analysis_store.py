from __future__ import annotations
import json
import os
from typing import Any, Dict, List, Optional
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from .analysis_config import DEFAULT_SCHEMA, valid_schema

SQL_FILE = os.path.join(
    os.path.dirname(__file__),
    "analytics_schema.sql"
)


class RunInProgress(Exception):
    pass


def _s(schema: str) -> str:
    return f'"{valid_schema(schema)}"'


def ensure_schema(
    engine: Engine,
    schema: str = DEFAULT_SCHEMA,
    sql_file: str = SQL_FILE
) -> None:
    with open(sql_file, encoding="utf-8") as file:
        sql = file.read().replace("__SCHEMA__", _s(schema))

    statements = []

    for chunk in sql.split(";\n"):
        statement = "\n".join(
            line
            for line in chunk.splitlines()
            if not line.strip().startswith("--")
        ).strip()

        if statement:
            statements.append(statement)

    with engine.begin() as connection:
        for statement in statements:
            connection.exec_driver_sql(
                statement.replace("%", "%%")
            )

_LIST_COLS = """
    a."id", a."createdAt", a."periodStart", a."periodEnd", a."label", a."dataVersion",
    a."result"->'meta'->>'pemilihanPeriode' AS mode,
    a."result"->'meta'->>'versiPipeline' AS versi_pipeline,
    a."result"->'meta'->'sumberData'->>'jumlahTransaksiPeriode' AS jumlah_transaksi,
    a."result"->'meta'->'sumberData'->>'tanggalTransaksiTerbaru' AS data_terbaru,
    a."result"->'meta'->'validasi' AS validasi
"""


def _exists(conn, schema: str) -> bool:
    table_name = f'{_s(schema)}."AnalysisRun"'

    return (
        conn.execute(
            text("SELECT to_regclass(:n)"),
            {"n": table_name}
        ).scalar()
        is not None
    )


def list_analyses(
    engine: Engine,
    schema: str = DEFAULT_SCHEMA,
    limit: int = 50
) -> List[Dict[str, Any]]:
    with engine.connect() as connection:
        if not _exists(connection, schema):
            return []

        rows = connection.execute(
            text(
                f'SELECT {_LIST_COLS} '
                f'FROM {_s(schema)}."AnalysisRun" a '
                'ORDER BY a."createdAt" DESC, a."id" DESC '
                'LIMIT :n'
            ),
            {"n": limit}
        ).mappings().all()

    return [dict(row) for row in rows]


def get_analysis(
    engine: Engine,
    analysis_id: int,
    schema: str = DEFAULT_SCHEMA
) -> Optional[Dict[str, Any]]:
    with engine.connect() as connection:
        if not _exists(connection, schema):
            return None

        row = connection.execute(
            text(
                f'SELECT {_LIST_COLS}, a."result" AS result '
                f'FROM {_s(schema)}."AnalysisRun" a '
                'WHERE a."id" = :i'
            ),
            {"i": int(analysis_id)}
        ).mappings().first()

    return dict(row) if row else None


def latest_analysis_id(
    engine: Engine,
    schema: str = DEFAULT_SCHEMA
) -> Optional[int]:
    with engine.connect() as connection:
        if not _exists(connection, schema):
            return None

        return connection.execute(
            text(
                f'SELECT "id" '
                f'FROM {_s(schema)}."AnalysisRun" '
                'ORDER BY "createdAt" DESC, "id" DESC '
                'LIMIT 1'
            )
        ).scalar()


def last_source_probe(
    engine: Engine,
    schema: str = DEFAULT_SCHEMA
) -> Optional[dict]:
    with engine.connect() as connection:
        if not _exists(connection, schema):
            return None

        return connection.execute(
            text(
                f'SELECT "result"->\'meta\'->\'sumberData\'->\'probe\' '
                f'FROM {_s(schema)}."AnalysisRun" '
                'WHERE "result"->\'meta\'->\'sumberData\'->\'probe\' IS NOT NULL '
                'ORDER BY "createdAt" DESC, "id" DESC '
                'LIMIT 1'
            )
        ).scalar()


def start_run(
    engine: Engine,
    schema: str,
    *,
    triggered_by: str,
    role: Optional[str],
    mode: str,
    period_arg: Optional[dict],
    label: Optional[str],
    probe: Optional[dict],
    timeout_minutes: int
) -> int:
    schema_name = _s(schema)

    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    f"UPDATE {schema_name}.pipeline_run "
                    "SET status='FAILED', "
                    "kind='ERROR', "
                    "finished_at=now(), "
                    "message='Proses melewati batas waktu dan dihentikan.' "
                    "WHERE status='RUNNING' "
                    "AND started_at < now() - make_interval(mins => :m)"
                ),
                {"m": timeout_minutes}
            )

            run_id = connection.execute(
                text(
                    f"INSERT INTO {schema_name}.pipeline_run "
                    "(triggered_by, triggered_role, mode, period_arg, "
                    "label, status, probe) "
                    "VALUES (:u, :r, :m, CAST(:pa AS jsonb), "
                    ":l, 'RUNNING', CAST(:p AS jsonb)) "
                    "RETURNING run_id"
                ),
                {
                    "u": triggered_by,
                    "r": role,
                    "m": mode,
                    "pa": json.dumps(period_arg) if period_arg else None,
                    "l": label,
                    "p": json.dumps(probe) if probe else None
                }
            ).scalar_one()

        return run_id

    except IntegrityError:
        raise RunInProgress() from None


def finish_run(
    engine: Engine,
    schema: str,
    run_id: int,
    *,
    ok: bool,
    message: str,
    kind: Optional[str] = None,
    analysis_id: Optional[int] = None
) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                f"UPDATE {_s(schema)}.pipeline_run "
                "SET status=:s, "
                "kind=:k, "
                "message=:m, "
                "analysis_id=:a, "
                "finished_at=now() "
                "WHERE run_id=:i"
            ),
            {
                "s": "SUCCESS" if ok else "FAILED",
                "k": None if ok else kind,
                "m": message[:500],
                "a": analysis_id,
                "i": run_id
            }
        )


def active_run(
    engine: Engine,
    schema: str,
    timeout_minutes: int
) -> Optional[dict]:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                f"SELECT run_id, triggered_by, mode, started_at "
                f"FROM {_s(schema)}.pipeline_run "
                "WHERE status='RUNNING' "
                "AND started_at >= now() - make_interval(mins => :m) "
                "ORDER BY started_at DESC "
                "LIMIT 1"
            ),
            {"m": timeout_minutes}
        ).mappings().first()

    return dict(row) if row else None


def last_run(
    engine: Engine,
    schema: str,
    mode: Optional[str] = None
) -> Optional[dict]:
    query = (
        "SELECT run_id, triggered_by, mode, status, kind, probe, "
        "message, analysis_id, started_at, finished_at, "
        "(now() - finished_at) AS finished_ago "
        f"FROM {_s(schema)}.pipeline_run "
        + ("WHERE mode = :m " if mode else "")
        + "ORDER BY started_at DESC, run_id DESC "
        "LIMIT 1"
    )

    with engine.connect() as connection:
        row = connection.execute(
            text(query),
            {"m": mode} if mode else {}
        ).mappings().first()

    return dict(row) if row else None


def list_runs(
    engine: Engine,
    schema: str,
    limit: int = 30
) -> List[Dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT run_id, triggered_by, mode, label, status, "
                "kind, message, analysis_id, started_at, finished_at "
                f"FROM {_s(schema)}.pipeline_run "
                "ORDER BY started_at DESC, run_id DESC "
                "LIMIT :n"
            ),
            {"n": limit}
        ).mappings().all()

    return [dict(row) for row in rows]


def audit(
    engine: Engine,
    schema: str,
    actor: str,
    action: str,
    status: Optional[str] = None,
    detail: Optional[dict] = None
) -> None:
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    f"INSERT INTO {_s(schema)}.audit_log "
                    "(actor, action, status, detail) "
                    "VALUES (:a, :ac, :s, CAST(:d AS jsonb))"
                ),
                {
                    "a": actor,
                    "ac": action,
                    "s": status,
                    "d": json.dumps(detail) if detail else None
                }
            )

    except Exception:
        pass