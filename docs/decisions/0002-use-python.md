# 0002: Use Python

- **Date:** 2026-12-28
- **Status:** Accepted
- **Requirements:** FR-007, FR-012, NFR-001, NFR-005

## Context

The app is a local web app maintained by one person. Most of its work is importing, categorising and summarising transactions. TypeScript, C# and Java were also considered.

## Decision

Write the app in Python, with `uv` managing the Python version and dependencies. The web framework and storage technology are separate decisions.

## Consequences

- Bank files in CSV or Excel format are easy to handle, and little setup is needed.
- Python does not enforce the storage boundary or types by itself, so automated checks must cover both.
