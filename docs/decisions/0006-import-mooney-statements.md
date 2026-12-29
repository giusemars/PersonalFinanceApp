# 0006: Remember imported bank movements, and record refunds as negative expenses

- **Date:** 2026-12-29
- **Status:** Accepted
- **Requirements:** FR-007, FR-008, FR-015, FR-018, NFR-006

## Context

The only file the Mooney prepaid card offers is a PDF statement. Statements can overlap, and the same shop is often paid the same amount twice in a day. Whether the bank's reference numbers stay the same between statements is unknown. Card refunds are common, and salaries are already counted as paychecks.

## Decision

- Read the statement by the position of its columns, only in `src/storage/mooney.py`. A line that is not understood stops the import instead of being skipped.
- Keep a record of each movement that was dealt with, whether it became a transaction, a paycheck or an internal movement. Recognise it later by its dates, amount and text, and tell identical ones apart by counting them. The bank's reference number is not used.
- Deleting the transaction or paycheck also deletes the record, so the movement can be imported again.
- Record a refund as a negative amount in an expense category, so that it lowers the spending there.
- Do not keep the statement PDF, which contains the IBAN and tax code. It stays in memory only until it is imported.

## Consequences

- Any statement can be imported again safely, also after importing only part of it.
- Reports and budgets must expect negative amounts.
- If the bank changes how it words old movements, they will look new.
- A change in the statement's layout needs a change in the reader.
