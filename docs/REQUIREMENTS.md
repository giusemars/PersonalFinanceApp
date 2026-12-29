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
| FR-002 | Manage income and expense categories. | Must | Done | 0.2.0 |
| FR-003 | Record income and expenses by hand. | Must | Done | 0.2.0 |
| FR-004 | Edit and delete transactions. | Must | Done | 0.2.0 |
| FR-005 | Show my total money: a starting amount plus all income minus all expenses. | Must | Agreed | |
| FR-006 | Browse transactions, filtered by date, type and category. | Must | Done | 0.2.0 |
| FR-007 | Import transactions from a file exported by the bank. | Must | Done | 0.2.0 |
| FR-008 | Detect likely duplicates during import. | Must | Done | 0.2.0 |
| FR-009 | Create recurring transactions automatically on a schedule. | Must | Agreed | |
| FR-010 | Set monthly and yearly budgets per category. | Must | Agreed | |
| FR-011 | Compare each budget with actual spending. | Must | Agreed | |
| FR-012 | Report income, expenses and the difference between them, by month and by category, with charts. | Must | Agreed | |
| FR-013 | Export all data to an open format. | Must | Agreed | |
| FR-014 | Forecast income, expenses and total money for the coming months. | Must | Agreed | |
| FR-015 | Exclude movements between my own bank accounts from income and expenses. | Must | Done | 0.2.0 |
| FR-016 | Estimate the paychecks of each job: a monthly net amount over a period, plus an optional 13th payment. | Must | Done | 0.1.0 |
| FR-017 | Add a job's actual paycheck from its PDF, checking the figures before they are saved. | Must | Agreed | |
| FR-018 | Use the actual paycheck in place of the estimate, and show the difference between them. | Must | Agreed | |
| FR-019 | Manage several jobs, at the same time or one after another, each with its own estimate and paychecks. | Must | Done | 0.1.0 |

FR-001 was dropped because the app shows all my money as one total, without separate accounts.

The criteria below are drafts until the requirement is built.

### FR-002: Categories

- Each category is for either income or expenses, which cannot be changed later. Names are unique within each type.
- If there are no categories when the app starts, it adds a default set of expense and income categories, which I can rename or delete.
- Deleting a category that is in use moves its transactions to another category of the same type.

### FR-003: Record transactions by hand

- Each transaction is either income or an expense, and has a date, amount and category, and an optional description.
- The category decides whether a transaction is income or an expense.
- A negative amount goes the other way: in an expense category it is a refund, which lowers the spending.

### FR-006: Browse transactions

- The page opens on the current month, newest first. Filters can be combined, and both dates are included.
- It shows the income, expenses and difference of the transactions listed. Pay from jobs is not included.

### FR-007 and FR-008: Import a bank file

- The file is the PDF statement of the Mooney prepaid card, the only format it offers.
- The app checks that the opening balance plus the movements gives the closing balance, and warns me if it does not.
- A card refund is told apart from a transfer received, although the statement gives both the same type.
- Identical payments on the same day in one statement are separate movements, not duplicates.
- I see the transactions before they are saved, and can assign categories or skip rows. Rows are grouped by shop or person, and the category last used for each is suggested.
- For a shop or person not imported before, one of the default categories is suggested if the name or reason makes it clear, such as a supermarket chain or "farmacia". A default category I renamed or deleted is not suggested this way.
- Skipped rows are not remembered: they are offered again the next time.
- Movements already imported are recognised, so the same or an overlapping statement can be imported again. Deleting an imported transaction makes its movement new again.
- A transaction I entered by hand with the same amount, up to 3 days apart, is shown as a likely duplicate. I can link the two instead of adding another.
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

### FR-016: Paycheck estimate

- For each job, I set the net amount, the first month and the period: once, a fixed length such as 3 years, or no end.
- I can add a 13th payment to any job, with its own amount and month.
- When a job's pay changes, I can set a new amount from a chosen month. Earlier months keep the old one.
- An estimated paycheck counts as income once its month arrives, and is marked as estimated. Later months appear only in the forecast (FR-014).

### FR-017: Paycheck PDF

- Each paycheck belongs to one job. The app suggests the job when it recognises the PDF, and I can change it.
- Jobs can have different PDF layouts. For a layout the app does not know, I type the figures in.
- The app reads the month, gross pay, bonuses, taxes, social contributions, other deductions and net pay. Bonuses are shown separately but are part of gross pay.
- I see the figures next to the PDF and can correct them. Nothing is saved until I confirm.
- The app warns me if the figures do not add up to the net pay.
- If the PDF cannot be read, the app says why and I can type the figures in.
- Adding a second paycheck for the same job and payment asks whether to replace the first. The 13th payment is separate from the regular one for that month.
- The PDF is kept with my data, so I can open it later.

### FR-018: Estimated and actual paychecks

- Each payment counts once: the actual net pay if I added the PDF, otherwise the estimate.
- Each month shows estimated, actual and difference, for each job and for all jobs together. Paychecks still waiting for a PDF are easy to see.
- Removing an actual paycheck brings the estimate back.
- An actual paycheck does not change the estimate for later months, or any other job.
- A salary payment found in a bank import (FR-007) is matched to its paycheck, not counted again. If that payment has no paycheck yet, the amount received becomes its actual pay.

### FR-019: Jobs

- Each job has a name, such as the employer's.
- Jobs can overlap, and each has its own amount, period, 13th payment and paychecks.
- A job can be marked as having no paycheck PDFs, so the app does not wait for them. I can still type in the actual amount.
- Ending a job stops its later estimates and keeps its history.
- A job with actual paychecks cannot be deleted by accident: the app says what would be lost and asks first.

## Non-functional

| ID | Requirement | Priority | Status | Version |
| --- | --- | --- | --- | --- |
| NFR-001 | Data storage is strictly separated from functionality. | Must | Done | 0.1.0 |
| NFR-002 | Releases are versioned and their changes recorded. | Must | Done | 0.1.0 |
| NFR-003 | Real financial data is never committed to the repository. | Must | Done | 0.1.0 |
| NFR-004 | The stored data format is versioned, and upgrades preserve existing data. | Must | Done | 0.1.0 |
| NFR-005 | The app runs locally on one PC and is used through a browser. | Must | Done | 0.1.0 |
| NFR-006 | Financial data stays on that PC. | Must | Done | 0.1.0 |
| NFR-007 | The app accepts connections only from the PC it runs on. | Must | Done | 0.1.0 |
| NFR-008 | All amounts are in euro and calculated exactly to the cent, without rounding drift. | Must | Done | 0.1.0 |
| NFR-009 | The interface is clear and pleasant to use. The home screen shows income, expenses and the difference for the current month without any clicks, and charts are interactive. | Must | Agreed | |

## Open questions

- Do unused budget amounts carry over to the next period? Assumed not.
- If a category has both limits, does its spending count towards both? Assumed yes.
- Should the app import its own export? Without that, an export is not a backup that can be restored.
