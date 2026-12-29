"""Reads the text of PDF files (FR-007, FR-017)."""

import io
import logging

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException

from core.pdf import PdfError, Word

MAX_PAGES = 100

# Harmless oddities in a file would otherwise fill the console, sometimes quoting its content.
logging.getLogger("pdfminer").setLevel(logging.CRITICAL)


def read_words(pdf: bytes, space: float = 3) -> list[Word]:
    """All words in reading order. Raises PdfError if there is no text to read.

    A gap wider than `space` points separates two words.
    """
    try:
        with pdfplumber.open(io.BytesIO(pdf)) as document:
            if len(document.pages) > MAX_PAGES:
                raise PdfError(f"This PDF has more than {MAX_PAGES} pages.")
            words = [
                Word(
                    number,
                    round(float(word["x0"]), 1),
                    round(float(word["x1"]), 1),
                    round(float(word["top"]), 1),
                    round(float(word["bottom"]), 1),
                    str(word["text"]),
                )
                for number, page in enumerate(document.pages, start=1)
                for word in page.extract_words(x_tolerance=space)
            ]
    except PdfError:
        raise
    except Exception as error:
        # A damaged file can fail anywhere in the library, with many kinds of error.
        if _needs_password(error):
            raise PdfError("This PDF is protected by a password.") from error
        raise PdfError("This PDF is damaged or not a real PDF.") from error
    if not words:
        raise PdfError("This PDF has no text, only images, as if it was scanned.")
    return words


def _needs_password(error: Exception) -> bool:
    return isinstance(error, PDFPasswordIncorrect) or (
        isinstance(error, PdfminerException)
        and any(isinstance(cause, PDFPasswordIncorrect) for cause in error.args)
    )
