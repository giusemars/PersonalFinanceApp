-- Actual paychecks (FR-017, FR-018), and jobs that give none (FR-019).
ALTER TABLE job ADD COLUMN has_pdfs INTEGER NOT NULL DEFAULT 1 CHECK (has_pdfs IN (0, 1));

-- The breakdown is either complete or absent. Deductions are negative when money is given back.
CREATE TABLE paycheck (
    job_id TEXT NOT NULL REFERENCES job (id) ON DELETE CASCADE,
    month TEXT NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
    kind TEXT NOT NULL CHECK (kind IN ('regular', 'thirteenth')),
    net_cents INTEGER NOT NULL CHECK (net_cents >= 0),
    gross_cents INTEGER CHECK (gross_cents >= 0),
    bonuses_cents INTEGER CHECK (bonuses_cents BETWEEN 0 AND gross_cents),
    taxes_cents INTEGER,
    contributions_cents INTEGER,
    other_deductions_cents INTEGER,
    PRIMARY KEY (job_id, month, kind),
    CHECK ((gross_cents IS NULL) = (bonuses_cents IS NULL)),
    CHECK ((gross_cents IS NULL) = (taxes_cents IS NULL)),
    CHECK ((gross_cents IS NULL) = (contributions_cents IS NULL)),
    CHECK ((gross_cents IS NULL) = (other_deductions_cents IS NULL))
) STRICT;
