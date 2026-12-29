-- Categories, and the income and expenses recorded in them (FR-002, FR-003).
-- Days are text such as '2026-12-31', and amounts are whole cents, always positive.
CREATE TABLE category (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('expense', 'income'))
) STRICT;

CREATE TABLE "transaction" (
    id TEXT PRIMARY KEY,
    day TEXT NOT NULL CHECK (day GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'),
    cents INTEGER NOT NULL CHECK (cents > 0),
    category_id TEXT NOT NULL REFERENCES category (id),
    description TEXT NOT NULL
) STRICT;

CREATE INDEX transaction_category ON "transaction" (category_id);
