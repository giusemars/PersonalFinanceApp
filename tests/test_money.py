import pytest

from core.errors import InvalidInput
from core.money import format_euro, format_plain, parse_euro, parse_signed_euro


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("1850", 185000),
        ("1850.5", 185050),
        ("1850,50", 185050),
        ("1.850", 185000),
        ("1,850", 185000),
        ("1.850,50", 185050),
        ("1,850.50", 185050),
        ("1.234.567,89", 123456789),
        (" € 1 850,50 ", 185050),
        ("0.29", 29),
    ],
)
def test_amounts_are_read_exactly(text: str, cents: int) -> None:
    assert parse_euro(text) == cents


@pytest.mark.parametrize(
    "text",
    ["", "abc", "0", "-5", "1.8505", "0.850", "1.850.50", "1,85,0", "1e3", "9" * 15, "9" * 9999],
)
def test_unclear_amounts_are_refused(text: str) -> None:
    with pytest.raises(InvalidInput):
        parse_euro(text)


def test_amounts_are_shown_in_euro() -> None:
    assert format_euro(123456705) == "€1,234,567.05"
    assert format_euro(-5) == "-€0.05"


@pytest.mark.parametrize(
    ("text", "cents"), [("0", 0), ("-12,30", -1230), ("\N{MINUS SIGN}5", -500), ("7", 700)]
)
def test_signed_amounts_are_read(text: str, cents: int) -> None:
    assert parse_signed_euro(text) == cents
    assert parse_signed_euro(format_plain(cents)) == cents


@pytest.mark.parametrize("text", ["", "-", "--5", "5-"])
def test_unclear_signed_amounts_are_refused(text: str) -> None:
    with pytest.raises(InvalidInput):
        parse_signed_euro(text)
