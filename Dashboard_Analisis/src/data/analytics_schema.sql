CREATE SCHEMA IF NOT EXISTS __SCHEMA__;

CREATE TABLE IF NOT EXISTS __SCHEMA__."AnalysisRun" (
    "id" SERIAL PRIMARY KEY,
    "createdAt" TIMESTAMPTZ NOT NULL DEFAULT now(),
    "periodStart" DATE NOT NULL,
    "periodEnd" DATE NOT NULL,
    "result" JSONB NOT NULL,
    "label" TEXT,
    "dataVersion" TEXT
);

CREATE INDEX IF NOT EXISTS "AnalysisRun_createdAt_idx"
ON __SCHEMA__."AnalysisRun" ("createdAt" DESC);

CREATE TABLE IF NOT EXISTS __SCHEMA__.pipeline_run (
    run_id BIGSERIAL PRIMARY KEY,
    triggered_by TEXT NOT NULL,
    triggered_role TEXT,
    mode TEXT NOT NULL DEFAULT 'default' CHECK (mode IN ('default', 'manual')),
    period_arg JSONB,
    label TEXT,
    status TEXT NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    kind TEXT CHECK (kind IN ('VALIDASI', 'ERROR')),
    probe JSONB,
    message TEXT,
    analysis_id INTEGER,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS one_running_pipeline
ON __SCHEMA__.pipeline_run ((status))
WHERE status = 'RUNNING';

CREATE INDEX IF NOT EXISTS pipeline_run_started_idx
ON __SCHEMA__.pipeline_run (started_at DESC);

CREATE TABLE IF NOT EXISTS __SCHEMA__.audit_log (
    id BIGSERIAL PRIMARY KEY,
    at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT,
    detail JSONB
);

CREATE INDEX IF NOT EXISTS audit_at_idx
ON __SCHEMA__.audit_log (at DESC);