# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org).

## [Unreleased]

### Added

- Project structure, context, requirements and architecture documents.
- Requirements for the first version: FR-001 to FR-015 and NFR-005 to NFR-009.
- Decisions to use Python, SQLite, FastAPI, HTMX and ECharts.
- App skeleton that opens in the browser and is reachable only from this PC (NFR-005, NFR-007).
- SQLite data file with a versioned format, copied before each upgrade (NFR-004).
- Automated check that storage stays separate from functionality (NFR-001).

### Fixed

- Stopping the app with Ctrl+C no longer shows an error (NFR-005).
