"""PDFs that were chosen but not saved yet. They are kept only in memory (FR-017)."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from uuid import uuid4

MAX_DRAFTS = 5


@dataclass(frozen=True, slots=True)
class Draft:
    pdf: bytes
    # Why the figures were not filled in, for the user.
    note: str


class Drafts:
    """The most recent drafts. Older ones are forgotten."""

    def __init__(self) -> None:
        self._drafts: OrderedDict[str, Draft] = OrderedDict()
        self._lock = Lock()

    def add(self, draft: Draft) -> str:
        draft_id = uuid4().hex
        with self._lock:
            self._drafts[draft_id] = draft
            while len(self._drafts) > MAX_DRAFTS:
                self._drafts.popitem(last=False)
        return draft_id

    def get(self, draft_id: str) -> Draft | None:
        return self._drafts.get(draft_id)

    def remove(self, draft_id: str) -> None:
        with self._lock:
            self._drafts.pop(draft_id, None)
