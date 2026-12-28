"""Calendar months, the unit in which paychecks are planned."""

import calendar
import re
from dataclasses import dataclass
from datetime import date
from typing import Self

from core.errors import InvalidInput

MIN_YEAR = 1950
MAX_YEAR = 2200


@dataclass(frozen=True, slots=True, order=True)
class Month:
    year: int
    number: int

    def __post_init__(self) -> None:
        if not (MIN_YEAR <= self.year <= MAX_YEAR and 1 <= self.number <= 12):
            raise InvalidInput(f"Choose a month between {MIN_YEAR} and {MAX_YEAR}.")

    @classmethod
    def parse(cls, text: str) -> Self:
        """Read a month written as 2026-12."""
        match = re.fullmatch(r"([0-9]{4})-([0-9]{2})", text.strip())
        if not match:
            raise InvalidInput("Enter a month as year and month, such as 2026-12.")
        return cls(int(match[1]), int(match[2]))

    @classmethod
    def of(cls, day: date) -> Self:
        return cls(day.year, day.month)

    def plus(self, months: int) -> Month:
        years, index = divmod(self.number - 1 + months, 12)
        return Month(self.year + years, index + 1)

    @property
    def label(self) -> str:
        return f"{calendar.month_name[self.number]} {self.year}"

    def __str__(self) -> str:
        return f"{self.year:04}-{self.number:02}"
