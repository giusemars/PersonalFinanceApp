"""Categories, and the income and expenses recorded in them (FR-002 to FR-004, FR-006)."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from enum import Enum
from typing import Self
from uuid import uuid4

from core.errors import InvalidInput
from core.months import MAX_YEAR, MIN_YEAR

MAX_CATEGORY_LENGTH = 40
MAX_DESCRIPTION_LENGTH = 200


class TransactionKind(Enum):
    EXPENSE = "expense"
    INCOME = "income"

    @classmethod
    def parse(cls, text: str) -> Self:
        try:
            return cls(text)
        except ValueError:
            raise InvalidInput("Choose income or expense.") from None


@dataclass(frozen=True, slots=True)
class Category:
    """A group of either income or expenses. Its kind never changes."""

    id: str
    name: str
    kind: TransactionKind

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvalidInput("Give the category a name.")
        if len(self.name) > MAX_CATEGORY_LENGTH:
            raise InvalidInput(f"Keep the name within {MAX_CATEGORY_LENGTH} characters.")

    @classmethod
    def create(cls, name: str, kind: TransactionKind, existing: Iterable[Category]) -> Self:
        category = cls(uuid4().hex, name.strip(), kind)
        category._check_name_is_free(existing)
        return category

    def renamed(self, name: str, existing: Iterable[Category]) -> Category:
        category = replace(self, name=name.strip())
        category._check_name_is_free(existing)
        return category

    def _check_name_is_free(self, existing: Iterable[Category]) -> None:
        for other in existing:
            same_name = other.name.casefold() == self.name.casefold()
            if other.id != self.id and other.kind == self.kind and same_name:
                raise InvalidInput(f"There is already an {self.kind.value} category {other.name}.")


@dataclass(frozen=True, slots=True)
class Transaction:
    """Money received or spent. Its category says which of the two it is.

    A negative amount goes the other way, such as a refund of an expense.
    """

    id: str
    day: date
    cents: int
    category_id: str
    description: str = ""

    def __post_init__(self) -> None:
        if not MIN_YEAR <= self.day.year <= MAX_YEAR:
            raise InvalidInput(f"Choose a date between {MIN_YEAR} and {MAX_YEAR}.")
        if self.cents == 0:
            raise InvalidInput("The amount cannot be zero.")
        if len(self.description) > MAX_DESCRIPTION_LENGTH:
            raise InvalidInput(f"Keep the description within {MAX_DESCRIPTION_LENGTH} characters.")

    @classmethod
    def create(cls, day: date, cents: int, category: Category, description: str = "") -> Self:
        return cls(uuid4().hex, day, cents, category.id, description.strip())


@dataclass(frozen=True, slots=True)
class Filter:
    """Which transactions to show. Both days are included, and None means any."""

    first: date | None = None
    last: date | None = None
    kind: TransactionKind | None = None
    category_id: str | None = None

    def __post_init__(self) -> None:
        if self.first and self.last and self.last < self.first:
            raise InvalidInput("The last day cannot be before the first day.")

    def accepts(self, entry: Entry) -> bool:
        day = entry.transaction.day
        return (
            (self.first is None or self.first <= day)
            and (self.last is None or day <= self.last)
            and (self.kind is None or entry.category.kind == self.kind)
            and (self.category_id is None or entry.category.id == self.category_id)
        )


@dataclass(frozen=True, slots=True)
class Entry:
    transaction: Transaction
    category: Category

    @property
    def signed(self) -> int:
        """Positive for money received and negative for money spent."""
        is_income = self.category.kind == TransactionKind.INCOME
        return self.transaction.cents if is_income else -self.transaction.cents


@dataclass(frozen=True, slots=True)
class Selection:
    entries: tuple[Entry, ...] = ()

    @property
    def income(self) -> int:
        return self._total(TransactionKind.INCOME)

    @property
    def expenses(self) -> int:
        return self._total(TransactionKind.EXPENSE)

    @property
    def difference(self) -> int:
        return self.income - self.expenses

    def _total(self, kind: TransactionKind) -> int:
        return sum(e.transaction.cents for e in self.entries if e.category.kind == kind)


def select(
    transactions: Iterable[Transaction], categories: Iterable[Category], wanted: Filter
) -> Selection:
    """The transactions that match, in the order given, with their categories."""
    by_id = {category.id: category for category in categories}
    entries = (Entry(t, by_id[t.category_id]) for t in transactions)
    return Selection(tuple(entry for entry in entries if wanted.accepts(entry)))


def parse_day(text: str) -> date:
    """Read a date written as 2026-12-31."""
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        raise InvalidInput("Enter a date as year, month and day, such as 2026-12-31.") from None
