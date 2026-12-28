# 0001: Separate storage from functionality

- **Date:** 2026-12-28
- **Status:** Accepted
- **Requirement:** NFR-001

## Context

Data storage and functionality must be strictly separated. The storage technology is not chosen, and the data will outlive any particular version of the app.

## Decision

Split the code into `core`, `storage` and `app`. `core` defines the storage interfaces and `storage` implements them, so dependencies point towards `core`. Details are in [ARCHITECTURE.md](../ARCHITECTURE.md).

## Consequences

- Storage can be replaced without changing the finance rules.
- Finance rules can be tested without a database.
- Each new kind of stored data needs both an interface and an implementation.
