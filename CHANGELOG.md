# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org).

## [Unreleased]

## [0.2.0] - 2026-12-29

### Added

- Income and expense categories that can be added, renamed, and deleted after moving their transactions to another one (FR-002).
- Default expense and income categories, added when there are none (FR-002).
- Income and expenses recorded by hand, with a date, amount, category and optional description, which can be edited and deleted (FR-003, FR-004).
- Transactions page, filtered by date, type and category, with the income, expenses and difference of what is shown (FR-006).
- Import of the Mooney prepaid card's PDF statement, checked before saving, with movements grouped by shop or person and a warning when the balance does not add up (FR-007).
- Categories suggested during import for well-known shops and clear descriptions, even the first time (FR-007).
- Movements already imported are recognised, and likely duplicates of hand-entered transactions are flagged (FR-008).
- Movements between my own accounts can be marked during import, so that they are not counted (FR-015).
- Salaries in a statement are matched to their paychecks and not counted twice (FR-018, in part).
- Refunds, as negative amounts that lower the spending in a category (FR-003, FR-007).
- Decision on remembering imported movements and recording refunds.

## [0.1.0] - 2026-12-28

### Added

- Project structure, context, requirements and architecture documents.
- Requirements for the first version: FR-001 to FR-015 and NFR-005 to NFR-009.
- Decisions to use Python, SQLite, FastAPI, HTMX and ECharts.
- App skeleton that opens in the browser and is reachable only from this PC (NFR-005, NFR-007).
- SQLite data file with a versioned format, copied before each upgrade (NFR-004).
- Automated check that storage stays separate from functionality (NFR-001).
- Requirements for paychecks from several jobs: FR-016 to FR-019.
- Jobs with their expected net pay, period and optional 13th payment, including pay changes over time (FR-016, FR-019).
- Paychecks page with the expected pay of every job, month by month, and the current month on the home page (FR-016, FR-019).
- Actual paychecks, typed in with an optional breakdown of gross pay, bonuses, taxes, contributions and other deductions, and a warning when the figures do not add up (FR-017).
- Comparison of actual and estimated pay for each payment, job, month and year. The actual pay counts where there is a paycheck, and the estimate otherwise (FR-018).
- Past paychecks not added yet are marked as missing, except for jobs that give no paycheck PDFs (FR-018, FR-019).
- Paycheck PDFs, shown next to the figures while typing them in and kept with the paycheck. The figures are not read from the PDF yet (FR-017, in part).
- `finance-mask` command that copies the layout of a paycheck PDF to a text file with names and numbers hidden, so that the app can learn the layout without real data (FR-017, NFR-003).
- Decision to read PDFs with pdfplumber and keep them in the data file.
- Git ignores PDF files, so that a paycheck is not committed by mistake (NFR-003).

### Fixed

- Stopping the app with Ctrl+C no longer shows an error (NFR-005).
