-- Transactions may be negative: a refund of an expense, or income given back (FR-007).
-- SQLite cannot change a CHECK, so the table is rebuilt in the same order.
DROP INDEX transaction_category;
ALTER TABLE "transaction" RENAME TO old_transaction;
CREATE TABLE "transaction" (
    id TEXT PRIMARY KEY,
    day TEXT NOT NULL CHECK (day GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'),
    cents INTEGER NOT NULL CHECK (cents <> 0),
    category_id TEXT NOT NULL REFERENCES category (id),
    description TEXT NOT NULL
) STRICT;
INSERT INTO "transaction" (id, day, cents, category_id, description)
    SELECT id, day, cents, category_id, description FROM old_transaction ORDER BY rowid;
DROP TABLE old_transaction;
CREATE INDEX transaction_category ON "transaction" (category_id);

-- Movements of bank statements that were dealt with, so that they are not imported twice
-- (FR-008, FR-015, FR-018). Each became a transaction, or is a job's paycheck, or is neither when
-- it is internal. Deleting the transaction or paycheck makes the movement new again.
CREATE TABLE movement (
    id TEXT PRIMARY KEY,
    booked TEXT NOT NULL CHECK (booked GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'),
    day TEXT NOT NULL CHECK (day GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'),
    cents INTEGER NOT NULL,
    kind TEXT NOT NULL,
    who TEXT NOT NULL,
    text TEXT NOT NULL,
    description TEXT NOT NULL,
    transaction_id TEXT UNIQUE REFERENCES "transaction" (id) ON DELETE CASCADE,
    job_id TEXT,
    month TEXT,
    payment_kind TEXT,
    UNIQUE (job_id, month, payment_kind),
    FOREIGN KEY (job_id, month, payment_kind)
        REFERENCES paycheck (job_id, month, kind) ON DELETE CASCADE,
    CHECK ((job_id IS NULL) = (month IS NULL) AND (job_id IS NULL) = (payment_kind IS NULL)),
    CHECK (transaction_id IS NULL OR job_id IS NULL)
) STRICT;
