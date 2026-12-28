# Requirements

IDs are permanent: never renumber or reuse one. Mark a requirement `Dropped` instead of deleting it.

- **Status:** `Proposed` → `Agreed` → `Done`, or `Dropped`
- **Priority:** `Must`, `Should`, `Could`
- **Version:** the release that delivered it, filled in when `Done`

## Purpose

Show me how much I earn and spend, so I can plan accordingly. When features compete, the one that serves this comes first.

## Scope of the first version

A web app that runs locally on one PC and gives one central view of all my money in euro, through transactions, budgets and reports.

Out of scope: separate accounts, investments, multiple currencies, phone access, and sync between devices.

## Functional

| ID | Requirement | Priority | Status | Version |
| --- | --- | --- | --- | --- |
| FR-001 | Manage accounts, each with a name and an opening balance. | Must | Dropped | |
| FR-002 | Manage income and expense categories. | Must | Agreed | |
| FR-003 | Record income and expenses by hand. | Must | Agreed | |
| FR-004 | Edit and delete transactions. | Must | Agreed | |
| FR-005 | Show my total money: a starting amount plus all income minus all expenses. | Must | Agreed | |
| FR-006 | Browse transactions, filtered by date, type and category. | Must | Agreed | |
| FR-007 | Import transactions from a file exported by the bank. | Must | Agreed | |
| FR-008 | Detect likely duplicates during import. | Must | Agreed | |
| FR-009 | Create recurring transactions automatically on a schedule. | Must | Agreed | |
| FR-010 | Set monthly and yearly budgets per category. | Must | Agreed | |
| FR-011 | Compare each budget with actual spending. | Must | Agreed | |
| FR-012 | Report income, expenses and the difference between them, by month and by category, with charts. | Must | Agreed | |
| FR-013 | Export all data to an open format. | Must | Agreed | |
| FR-014 | Forecast income, expenses and total money for the coming months. | Must | Agreed | |
| FR-015 | Exclude movements between my own bank accounts from income and expenses. | Must | Agreed | |

FR-001 was dropped because the app shows all my money as one total, without separate accounts.

The criteria below are drafts until the requirement is built.

### FR-003: Record transactions by hand

- Each transaction is either income or an expense, and has a date, amount and category, and an optional description.

### FR-007 and FR-008: Import a bank file

- I see the transactions before they are saved, and can assign categories or skip rows.
- Likely duplicates are flagged, and I decide whether to import them.
- If the file cannot be read, nothing is saved and the app says why.

### FR-009: Recurring transactions

- I set the type, amount, category, frequency, start date and optional end date.
- If the app was closed on a due date, the missed transactions are created at the next start, exactly once.
- Changing a schedule does not alter transactions already created.

### FR-010 and FR-011: Budgets

- A category can have a monthly limit, a yearly limit, or both.
- Each budget shows the limit, the amount spent and the amount left, and makes overspending clear.

### FR-013: Export

- The export covers the starting amount, categories, transactions, recurring schedules and budgets.
- The files can be read without this app.

### FR-014: Forecast

- The forecast uses recurring transactions, plus budgets for spending that is not recurring.
- Forecast amounts are clearly distinguished from actual ones.
- An expense that is both recurring and budgeted is counted once.

### FR-015: Movements between my own bank accounts

- During import, I can mark a row as an internal movement, such as a transfer to savings.
- Marked rows do not affect income, expenses, budgets or total money.
- They are remembered, so importing the same file again does not bring them back as new.

## Non-functional

| ID | Requirement | Priority | Status | Version |
| --- | --- | --- | --- | --- |
| NFR-001 | Data storage is strictly separated from functionality. | Must | Agreed | |
| NFR-002 | Releases are versioned and their changes recorded. | Must | Agreed | |
| NFR-003 | Real financial data is never committed to the repository. | Must | Agreed | |
| NFR-004 | The stored data format is versioned, and upgrades preserve existing data. | Must | Agreed | |
| NFR-005 | The app runs locally on one PC and is used through a browser. | Must | Agreed | |
| NFR-006 | Financial data stays on that PC. | Must | Agreed | |
| NFR-007 | The app accepts connections only from the PC it runs on. | Must | Agreed | |
| NFR-008 | All amounts are in euro and calculated exactly to the cent, without rounding drift. | Must | Agreed | |
| NFR-009 | The interface is clear and pleasant to use. The home screen shows income, expenses and the difference for the current month without any clicks, and charts are interactive. | Must | Agreed | |

## Open questions

- Which file format does the bank export? This blocks FR-007.
- Do unused budget amounts carry over to the next period? Assumed not.
- If a category has both limits, does its spending count towards both? Assumed yes.
- Should the app import its own export? Without that, an export is not a backup that can be restored.
