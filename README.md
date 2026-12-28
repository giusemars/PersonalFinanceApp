# PersonalFinanceApp

A personal finance application, built mainly for my own use.

**Status:** the app starts and creates its data file, but has no finance features yet.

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
