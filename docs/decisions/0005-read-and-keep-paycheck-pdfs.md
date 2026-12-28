# 0005: Read PDFs with pdfplumber and keep them in the data file

- **Date:** 2026-12-28
- **Status:** Accepted
- **Requirements:** FR-017, NFR-001, NFR-003, NFR-006

## Context

Paycheck figures must be read on this PC, from layouts that differ by employer. Finding a figure needs the position of each word, not only the text. The original PDF must stay available. pypdf, and keeping the PDFs as separate files, were also considered.

## Decision

- Read words and their positions with `pdfplumber`, only in `src/storage/pdf.py`.
- Keep each PDF in the SQLite data file, with its paycheck.
- Until a paycheck is saved, keep its PDF only in memory.
- Learn layouts from masked text samples made with `finance-mask`, never from real paychecks. The tool hides every word that is not on a list of harmless terms.

## Consequences

- One file still holds all the data, so a backup includes the PDFs.
- The data file grows with each PDF, and so does the copy made before each upgrade.
- `pdfplumber` brings several other libraries with it.
- Scanned paychecks have no text, so their figures must be typed in.
