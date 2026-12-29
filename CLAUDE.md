# Project context

Personal finance application, developed by its owner mainly for their own use.
Purpose: show how much the owner earns and spends, so they can plan accordingly.
It is a web app that runs locally on one PC, with one central view of all their money in euro and no separate accounts.
Stage: jobs, expected pay and typed-in paychecks with their PDFs work; reading figures from paycheck PDFs waits for masked samples; categories, hand-entered transactions and importing Mooney statements work; other finance features are not built yet. Python managed with `uv`, SQLite through the built-in `sqlite3` module, FastAPI with Jinja2, HTMX and ECharts.

## Read first

- `docs/REQUIREMENTS.md`: what to build
- `docs/ARCHITECTURE.md`: layers and dependency rules
- `docs/decisions/`: decisions already made

## Rules

1. **Requirements first.** Every feature traces to a requirement ID. If none covers the work, propose one and get it agreed before coding.
2. **Storage stays separate.** Only `src/storage` may know how or where data is saved. `src/core` never imports from `src/storage` or `src/app`.
3. **No real financial data in git.** It lives outside the project folder, by default in `Documents\PersonalFinance`. `data/` and tests use made-up data. Never commit credentials.
4. **Record changes.** Add user-visible changes to `[Unreleased]` in `CHANGELOG.md`, citing requirement IDs.
5. **Record decisions.** Choices that are costly to reverse get a file in `docs/decisions/`.

## Versioning

[Semantic Versioning](https://semver.org), with git tags such as `v0.1.0`. While below 1.0.0, a new feature or breaking change bumps the minor version and a fix bumps the patch.
The stored data format has its own version number, because data outlives any app release.

To release: move the `[Unreleased]` entries under the new version and date, mark delivered requirements `Done`, commit, then tag.

## Commands

Run Python only through `uv run`: the bare `python` and `py` commands on this PC start an installer.

- Start with made-up data: `uv run --env-file dev.env finance` (port 8766, data in `data/`)
- Start with real data: `uv run finance` (port 8765). Do not use this for development or testing.
- Test, including the layer rules: `uv run pytest`
- Check types: `uv run mypy`
- Check style: `uv run ruff check` and `uv run ruff format --check`

Run all the checks before calling a change finished.

To change the data format, add the next numbered script in `src/storage/migrations`. Never edit a released one.
