-- Jobs and their expected net pay (FR-016, FR-019).
-- Months are text such as '2026-12', and amounts are whole cents.
CREATE TABLE job (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    first_month TEXT NOT NULL CHECK (first_month GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
    last_month TEXT CHECK (last_month >= first_month)
) STRICT;

-- Each row applies from start_month until the next row of the same job.
CREATE TABLE job_pay (
    job_id TEXT NOT NULL REFERENCES job (id) ON DELETE CASCADE,
    start_month TEXT NOT NULL CHECK (start_month GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
    cents INTEGER NOT NULL CHECK (cents > 0),
    thirteenth_month INTEGER CHECK (thirteenth_month BETWEEN 1 AND 12),
    thirteenth_cents INTEGER CHECK (thirteenth_cents > 0),
    PRIMARY KEY (job_id, start_month),
    CHECK ((thirteenth_month IS NULL) = (thirteenth_cents IS NULL))
) STRICT;
