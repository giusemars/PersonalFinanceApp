# 0004: Build pages with FastAPI, HTMX and ECharts

- **Date:** 2026-12-28
- **Status:** Accepted
- **Requirements:** FR-012, NFR-005, NFR-006, NFR-007, NFR-009

## Context

The app needs forms, tables, interactive charts and a pleasant interface, and must work without sending data anywhere. Flask, Django and Streamlit were also considered.

## Decision

- FastAPI serves pages built on the server with Jinja2 templates.
- HTMX updates parts of a page without reloading it. ECharts draws the charts.
- Both libraries are stored in `src/app/static/vendor`, with the version in the file name. Nothing is loaded from the internet.
- The app listens only on `127.0.0.1`. It refuses other host names and changes sent by other websites, and tells the browser to contact only the app itself.

## Consequences

- There is no separate frontend project or build step.
- HTMX and ECharts must be updated by hand.
- Changing the framework affects only `src/app`.
