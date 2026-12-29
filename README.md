# PersonalFinanceApp

A personal finance application, built mainly for my own use.

**Status:** you can add jobs, type in their paychecks and compare them with the pay you expected. Paycheck PDFs are kept, but their figures are not read automatically yet. You can also record other income and expenses by hand, in your own categories. The PDF statement of the Mooney prepaid card can be imported too. Budgets and reports are not built yet.

## Run it

Needs [uv](https://docs.astral.sh/uv/), which installs everything else.

```powershell
uv run finance
```

The app opens in the browser. Data is saved in `Documents\PersonalFinance`. Set `FINANCE_DATA_DIR` or `FINANCE_PORT` to change the folder or port.

To try it with made-up data instead, kept in `data/`:

```powershell
uv run --env-file dev.env finance
```

## Teach the app a paycheck layout

This copies the layout of a paycheck to a text file, with names and numbers hidden. The PDF is not changed, and nothing leaves the PC.

```powershell
uv run finance-mask "C:\path\to\paycheck.pdf" data\sample-1.txt
```

Read the text file before sharing it. Words the tool does not know become `Xxxx`. To keep harmless ones, add them at the end, such as `--keep Welfare Buoni`.

## Where things are

| Path | Purpose |
| --- | --- |
| [CLAUDE.md](CLAUDE.md) | Project context and working rules |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | What the app must do, with numbered requirements |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Layers and the storage/functionality boundary |
| [docs/decisions/](docs/decisions/) | Why significant decisions were made |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version |
| `src/` | Source code: `core`, `storage`, `app` |
| `tests/` | Tests, with made-up data only |
| `data/` | Made-up development data, ignored by git |
