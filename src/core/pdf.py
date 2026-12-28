"""Words of a paycheck PDF and where they are on the page (FR-017)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Word:
    """A word, with its distances in points from the left and top edges of its page."""

    page: int
    left: float
    right: float
    top: float
    bottom: float
    text: str


class PdfError(Exception):
    """The PDF cannot be read. The message is meant for the user."""
