"""Files that were chosen but not saved yet. They are kept only in memory (FR-007, FR-017)."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from uuid import uuid4

from fastapi import UploadFile

from core.errors import InvalidInput

MAX_DRAFTS = 5
MAX_PDF_BYTES = 10 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class Draft:
    pdf: bytes
    # Why the figures were not filled in, for the user.
    note: str


class Drafts[T]:
    """The most recent drafts. Older ones are forgotten."""

    def __init__(self) -> None:
        self._drafts: OrderedDict[str, T] = OrderedDict()
        self._lock = Lock()

    def add(self, draft: T) -> str:
        draft_id = uuid4().hex
        with self._lock:
            self._drafts[draft_id] = draft
            while len(self._drafts) > MAX_DRAFTS:
                self._drafts.popitem(last=False)
        return draft_id

    def get(self, draft_id: str) -> T | None:
        return self._drafts.get(draft_id)

    def remove(self, draft_id: str) -> None:
        with self._lock:
            self._drafts.pop(draft_id, None)


def read_pdf_upload(upload: UploadFile) -> bytes:
    pdf = upload.file.read(MAX_PDF_BYTES + 1)
    if len(pdf) > MAX_PDF_BYTES:
        raise InvalidInput("This file is larger than 10 MB.")
    if not pdf.startswith(b"%PDF-"):
        raise InvalidInput("Choose a PDF file.")
    return pdf
