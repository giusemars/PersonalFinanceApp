"""Reads the PDF statement of the Mooney prepaid card (FR-007)."""

import re
from collections.abc import Iterator, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import date

from core.errors import InvalidInput
from core.money import parse_euro
from core.pdf import PdfError, Word
from core.statements import Movement, MovementKind, Statement, StatementError
from storage.pdf import read_words

# Left edges of the columns, in points. Amounts are aligned to the right, so theirs are limits
# for the right edge: money out ends before OUT_END, and money in before DESCRIPTION.
VALUE_DAY = 72
AMOUNTS = 135
OUT_END = 215
DESCRIPTION = 292
GROUP = 513

# Spaces in descriptions are narrower than the PDF reader expects.
SPACE = 1.5
SAME_LINE = 3

MONTHS = [
    "GENNAIO",
    "FEBBRAIO",
    "MARZO",
    "APRILE",
    "MAGGIO",
    "GIUGNO",
    "LUGLIO",
    "AGOSTO",
    "SETTEMBRE",
    "OTTOBRE",
    "NOVEMBRE",
    "DICEMBRE",
]

NOT_A_STATEMENT = "This is not a statement of the Mooney prepaid card, or its layout has changed."

_CLOSING_DAY = re.compile(r"RENDICONTO ?AL ?(\d{1,2}) ?([A-Z]+) ?(\d{4})")
# The preposition "A" is often joined to the place, as in "AROMA (ITA) BAR".
_CARD = re.compile(
    r"PAGAMENTO POS [\d.]*,\d\d EUR DEL [\d.]{10} ?A ?(?P<place>.*?) ?\([A-Z]{3}\) ?(?P<shop>.*)"
)
_TRANSFER = re.compile(r"RIF: ?\d+ ?(?:ORD|BEN)\. ?(?P<rest>.*)")


@dataclass(slots=True)
class _Lines:
    """A movement whose description is still being read."""

    booked: date
    day: date
    cents: int
    title: str
    details: list[str] = field(default_factory=list)


def read_statement(pdf: bytes) -> Statement:
    """Raises StatementError if any part of the statement is not understood."""
    try:
        words = read_words(pdf, SPACE)
    except PdfError as error:
        raise StatementError(str(error)) from error
    lines = list(_lines(words))
    closing_day = _closing_day(lines)
    opening = closing = None
    found: list[_Lines] = []
    in_table = False
    page = 0
    for line in lines:
        if line[0].page != page:
            page, in_table = line[0].page, False
        if not in_table:
            in_table = {"Data", "Valuta"} <= {word.text for word in line}
            continue
        first = _between(line, 0, VALUE_DAY)
        value_day = _between(line, VALUE_DAY, AMOUNTS)
        text = _between(line, DESCRIPTION, GROUP)
        label = text.replace(" ", "")
        if label == "TOTALI":
            continue
        if label == "SALDOINIZIALE":
            opening = _amount(line)
        elif label == "SALDOFINALE":
            closing = _amount(line)
            break
        elif first:
            booked = _booked(first, closing_day)
            found.append(_Lines(booked, _date(value_day), _amount(line), text))
        elif found and text and line[0].left >= DESCRIPTION:
            found[-1].details.append(" ".join(word.text for word in line))
        else:
            raise _not_understood(line)
    if opening is None or closing is None:
        raise StatementError(NOT_A_STATEMENT)
    return Statement(closing_day, opening, closing, tuple(_movement(lines) for lines in found))


def _lines(words: Sequence[Word]) -> Iterator[list[Word]]:
    """Words at the same height, from left to right."""
    line: list[Word] = []
    for word in sorted(words, key=lambda w: (w.page, w.top)):
        if line and (word.page != line[0].page or word.top - line[0].top > SAME_LINE):
            yield sorted(line, key=lambda w: w.left)
            line = []
        line.append(word)
    if line:
        yield sorted(line, key=lambda w: w.left)


def _between(line: Sequence[Word], left: float, right: float) -> str:
    return " ".join(word.text for word in line if left <= word.left < right)


def _closing_day(lines: Sequence[Sequence[Word]]) -> date:
    for line in lines:
        match = _CLOSING_DAY.search(" ".join(word.text for word in line))
        if match and match[2] in MONTHS:
            try:
                return date(int(match[3]), MONTHS.index(match[2]) + 1, int(match[1]))
            except ValueError:
                break
    raise StatementError(NOT_A_STATEMENT)


def _amount(line: Sequence[Word]) -> int:
    amounts = [word for word in line if AMOUNTS <= word.left < DESCRIPTION]
    if len(amounts) != 1 or not re.fullmatch(r"[\d.]*,\d\d", amounts[0].text):
        raise _not_understood(line)
    [word] = amounts
    try:
        cents = parse_euro(word.text if word.text[0] != "," else f"0{word.text}")
    except InvalidInput:
        if not word.text.strip("0.,"):
            return 0
        raise _not_understood(line) from None
    return -cents if word.right < OUT_END else cents


def _date(text: str) -> date:
    try:
        day, month, year = text.split("/")
        return date(int(year), int(month), int(day))
    except ValueError:
        raise StatementError(f"The date {text!r} in this statement cannot be read.") from None


def _booked(text: str, closing_day: date) -> date:
    """The statement leaves out the year, so take the latest one before it closes."""
    # 29 February may be up to eight years back, across a century that has no leap day.
    for year in range(closing_day.year, closing_day.year - 9, -1):
        with suppress(StatementError):
            booked = _date(f"{text}/{year}")
            if booked <= closing_day:
                return booked
    raise StatementError(f"The date {text!r} in this statement cannot be read.")


def _not_understood(line: Sequence[Word]) -> StatementError:
    text = " ".join(word.text for word in line)
    return StatementError(f"Page {line[0].page} has a line that cannot be read: {text}")


def _movement(lines: _Lines) -> Movement:
    details = " ".join(lines.details)
    title = lines.title
    label = title.replace(" ", "").casefold()
    who, description = title, details or title
    kind = MovementKind.OTHER
    if match := _CARD.fullmatch(details):
        kind = MovementKind.CARD if lines.cents < 0 else MovementKind.REFUND
        shop, place = match["shop"], match["place"]
        who = _without_code(shop) or place or title
        # Online shops have a phone number or code instead of a place.
        is_place = place and not re.search(r"\d", place)
        description = f"{shop}, {place}" if is_place and shop else shop or place or details
    elif match := _TRANSFER.fullmatch(details):
        is_salary = label.startswith("accreditoperemolumenti")
        kind = MovementKind.SALARY if is_salary else MovementKind.TRANSFER
        description = match["rest"] or details
        # Nothing separates the name from the reason, and most names are two words.
        who = " ".join(match["rest"].split()[:2]).rstrip(" -") or title
    elif label.startswith("prelievo"):
        kind = MovementKind.CASH
    elif label.startswith(("commissioni", "impostadibollo")):
        kind = MovementKind.FEE
        description = f"{title}: {details}" if details else title
    text = f"{title} {details}".strip()
    return Movement(lines.booked, lines.day, lines.cents, kind, who, text, description)


def _without_code(shop: str) -> str:
    """Leave out the order or shop number at the end, which can differ at every purchase."""
    name, _, last = shop.rpartition(" ")
    return name if name and len(last) >= 6 and re.search(r"\d", last) else shop
