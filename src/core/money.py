"""Euro amounts, always held as whole cents (NFR-008)."""

import re

from core.errors import InvalidInput

MAX_CENTS = 100_000_000_00

# Digits, optionally grouped in thousands, then an optional decimal part of one or two digits.
_AMOUNT = re.compile(
    r"(?P<whole>[1-9][0-9]{0,2}(?P<group>[.,])[0-9]{3}(?:(?P=group)[0-9]{3})*|[0-9]+)"
    r"(?:(?P<point>[.,])(?P<cents>[0-9]{1,2}))?"
)


def parse_euro(text: str) -> int:
    """Read a positive amount written as 1850, 1850.50, 1.850,50 or 1,850.50."""
    cents = parse_signed_euro(text)
    if cents <= 0:
        raise InvalidInput("The amount must be more than zero.")
    return cents


def parse_signed_euro(text: str) -> int:
    """Read an amount that may also be zero or start with a minus sign."""
    compact = re.sub(r"[\s€]", "", text).replace("\N{MINUS SIGN}", "-")
    digits = compact.removeprefix("-")
    match = _AMOUNT.fullmatch(digits)
    if not match or (match["point"] and match["point"] == match["group"]):
        raise InvalidInput("Enter an amount in euro, such as 1850.50.")
    if len(digits) > 20:
        raise InvalidInput("The amount is too large.")
    whole = int(re.sub(r"[.,]", "", match["whole"]))
    cents = whole * 100 + int((match["cents"] or "").ljust(2, "0"))
    if cents > MAX_CENTS:
        raise InvalidInput("The amount is too large.")
    return -cents if compact.startswith("-") else cents


def format_euro(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return f"{sign}€{whole:,}.{rest:02}"


def format_plain(cents: int) -> str:
    """Write an amount as it can be typed, such as 1850.50."""
    return format_euro(cents).replace("€", "").replace(",", "")
