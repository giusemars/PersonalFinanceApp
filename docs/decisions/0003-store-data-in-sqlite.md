# 0003: Store data in SQLite

- **Date:** 2026-12-28
- **Status:** Accepted
- **Requirements:** NFR-001, NFR-003, NFR-004, NFR-006, NFR-008

## Context

The app needs reliable local storage for one user on one PC, with a few thousand transactions a year. DuckDB, text files and PostgreSQL were also considered.

## Decision

- Store all data in one SQLite file, accessed with SQL through Python's built-in `sqlite3` module. Only `src/storage` uses it.
- Store amounts as whole cents in integer columns.
- Change the data format through numbered SQL scripts, applied in order. SQLite's `user_version` records the current format version. The app copies the database before upgrading it.
- Keep real data outside the project folder, by default in `Documents\PersonalFinance`. The location is configurable. `data/` holds only made-up development data.

## Consequences

- There is no database server or mapping library to install and maintain.
- Cleaning the project folder, for example with `git clean -fdx`, cannot delete real data.
- The file is not encrypted: anyone with access to the Windows account can read it.
- Backing up means copying the file while the app is closed.
