# Architecture

The app uses Python, SQLite and FastAPI, with HTMX and ECharts in the browser.

## Layers

| Layer | Contains | May depend on |
| --- | --- | --- |
| `src/core` | Finance concepts and rules, plus the storage interfaces they need | Nothing else in `src` |
| `src/storage` | Implementations of those interfaces: files, database, migrations | `core` |
| `src/app` | User interface and startup, which connects storage to core | `core`; `storage` only at startup |

```text
app ──────► core ◄────── storage
 │                          ▲
 └── startup wiring only ───┘
```

## Boundary rules

1. `core` states what it needs, such as "save this transaction", never how it is done.
2. SQL, file paths and file formats appear only in `storage`.
3. `storage` accepts and returns `core` types, not database rows or raw records.
4. `storage` makes no financial decisions. Balances, budgets and categorisation rules belong in `core`.
5. The data location is configuration, never hard-coded.

**Automated:** `tests/test_architecture.py` fails if a layer imports something it should not. The import rules are in `pyproject.toml`.

**Check by hand:** replacing the storage technology should change `src/storage` and the startup code, and nothing else. `core` tests should run without a database or files.

## Data

Real data is one SQLite file outside the project folder, by default in `Documents\PersonalFinance`. `data/` holds only made-up development data. The stored format carries its own version number, and each format change comes with a migration. See [decision 0003](decisions/0003-store-data-in-sqlite.md).
