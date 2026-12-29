"""Bank statements, and how their movements become transactions (FR-007, FR-008, FR-015)."""

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from uuid import uuid4

from core.defaults import CASH, FEES, shop_category, transfer_category
from core.errors import InvalidInput
from core.jobs import Job, PaymentKind
from core.months import Month
from core.paychecks import Paycheck, PaymentId
from core.transactions import (
    MAX_DESCRIPTION_LENGTH,
    Category,
    Entry,
    Transaction,
    TransactionKind,
)

# A hand-entered transaction this close to a movement of the same amount may be the same one.
NEARBY = timedelta(days=3)


class StatementError(Exception):
    """The statement cannot be read. The message is meant for the user."""


class MovementKind(Enum):
    CARD = "card"
    REFUND = "refund"
    TRANSFER = "transfer"
    SALARY = "salary"
    CASH = "cash"
    FEE = "fee"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class Movement:
    """One line of a statement. `cents` is negative for money that left the account.

    `day` is when it happened and `booked` when the bank recorded it. `who` is the shop or
    person, `text` is what the bank wrote, and `description` a shorter version of it.
    """

    booked: date
    day: date
    cents: int
    kind: MovementKind
    who: str
    text: str
    description: str

    @property
    def fingerprint(self) -> tuple[date, date, int, str]:
        """The same in every statement that contains this movement."""
        return self.booked, self.day, self.cents, re.sub(r"\s", "", self.text)


@dataclass(frozen=True, slots=True)
class Statement:
    closing_day: date
    opening: int
    closing: int
    movements: tuple[Movement, ...]

    @property
    def gap(self) -> int:
        """How far the closing balance is from what the movements add up to."""
        return self.closing - self.opening - sum(m.cents for m in self.movements)


@dataclass(frozen=True, slots=True)
class Settled:
    """A movement that was dealt with: a transaction, a job's payment, or neither if internal."""

    id: str
    movement: Movement
    transaction_id: str | None = None
    payment_id: PaymentId | None = None


@dataclass(frozen=True, slots=True)
class PaymentOption:
    """A payment of a job that a movement could be."""

    id: PaymentId
    job_name: str
    expected: int | None
    actual: int | None


@dataclass(frozen=True, slots=True)
class Row:
    """A movement under review. `index` is its place in the statement."""

    index: int
    movement: Movement
    settled: Settled | None = None
    # A transaction entered by hand that may be this movement.
    recorded: Entry | None = None
    payments: tuple[PaymentOption, ...] = ()
    suggested_payment: PaymentId | None = None


@dataclass(frozen=True, slots=True)
class Group:
    """Open rows with the same shop or person, all money in or all money out."""

    who: str
    rows: tuple[Row, ...]
    suggested_category: str | None

    @property
    def key(self) -> int:
        return self.rows[0].index

    @property
    def total(self) -> int:
        return sum(row.movement.cents for row in self.rows)

    @property
    def needs_attention(self) -> bool:
        return any(row.recorded or row.movement.kind == MovementKind.SALARY for row in self.rows)


@dataclass(frozen=True, slots=True)
class Review:
    groups: tuple[Group, ...]
    settled: tuple[Row, ...]


class Mark(Enum):
    INTERNAL = "internal"
    RECORDED = "recorded"


type Choice = Category | PaymentId | Mark


@dataclass(frozen=True, slots=True)
class Import:
    """What to save, all together or not at all."""

    settled: tuple[Settled, ...]
    transactions: tuple[Transaction, ...]
    paychecks: tuple[Paycheck, ...]


def review(
    statement: Statement,
    settled: Sequence[Settled],
    entries: Sequence[Entry],
    jobs: Sequence[Job],
    paychecks: Sequence[Paycheck],
    categories: Sequence[Category] = (),
) -> Review:
    """Compare a statement with what is already saved."""
    known: dict[object, list[Settled]] = defaultdict(list)
    for old in settled:
        known[old.movement.fingerprint].append(old)
    done, open_movements = [], []
    for index, movement in enumerate(statement.movements):
        # Identical movements are told apart by counting them.
        if matches := known[movement.fingerprint]:
            done.append(Row(index, movement, settled=matches.pop(0)))
        else:
            open_movements.append((index, movement))

    from_bank = {old.transaction_id for old in settled}
    by_hand = [entry for entry in entries if entry.transaction.id not in from_bank]
    paid = {old.payment_id for old in settled}
    options = {
        index: tuple(o for o in _payment_options(movement, jobs, paychecks) if o.id not in paid)
        for index, movement in open_movements
    }
    suggestions = _suggest_payments(open_movements, options)
    grouped: dict[tuple[str, bool], list[Row]] = defaultdict(list)
    for index, movement in open_movements:
        recorded = next(
            (
                entry
                for entry in by_hand
                if entry.signed == movement.cents
                and abs(entry.transaction.day - movement.day) <= NEARBY
            ),
            None,
        )
        if recorded:
            by_hand.remove(recorded)
        row = Row(index, movement, None, recorded, options[index], suggestions.get(index))
        grouped[_group_key(movement)].append(row)

    learned = _learned_categories(settled, entries)
    groups = [
        Group(
            rows[0].movement.who,
            tuple(rows),
            learned.get(key) or _usual_category(rows, categories),
        )
        for key, rows in grouped.items()
    ]
    groups.sort(key=lambda group: (-len(group.rows), group.who.casefold(), group.key))
    return Review(tuple(groups), tuple(done))


def decide(choices: Iterable[tuple[Row, Choice]], paychecks: Iterable[Paycheck]) -> Import:
    """Turn the user's choices into what has to be saved."""
    has_paycheck = {paycheck.id for paycheck in paychecks}
    settled: list[Settled] = []
    transactions: list[Transaction] = []
    new_paychecks: list[Paycheck] = []
    used: set[PaymentId] = set()
    for row, choice in choices:
        movement = row.movement
        transaction_id = payment_id = None
        if isinstance(choice, Category):
            transaction = _transaction(movement, choice)
            transactions.append(transaction)
            transaction_id = transaction.id
        elif isinstance(choice, PaymentId):
            if choice not in {option.id for option in row.payments}:
                raise InvalidInput("This payment cannot be matched to that movement.")
            if choice in used:
                raise InvalidInput(
                    f"Two movements are matched to the same payment of {choice.month.label}."
                )
            used.add(choice)
            payment_id = choice
            if choice not in has_paycheck:
                new_paychecks.append(Paycheck(choice, movement.cents))
        elif choice is Mark.RECORDED:
            if row.recorded is None:
                raise InvalidInput("There is no recorded transaction to match.")
            transaction_id = row.recorded.transaction.id
        settled.append(Settled(uuid4().hex, movement, transaction_id, payment_id))
    return Import(tuple(settled), tuple(transactions), tuple(new_paychecks))


def _transaction(movement: Movement, category: Category) -> Transaction:
    if category.kind == TransactionKind.EXPENSE:
        # Money received in an expense category is a refund, which lowers the spending.
        cents = -movement.cents
    elif movement.cents > 0:
        cents = movement.cents
    else:
        raise InvalidInput("Money you spent needs an expense category.")
    description = movement.description[:MAX_DESCRIPTION_LENGTH]
    return Transaction.create(movement.day, cents, category, description)


def _group_key(movement: Movement) -> tuple[str, bool]:
    return movement.who.casefold(), movement.cents > 0


def _learned_categories(
    settled: Iterable[Settled], entries: Iterable[Entry]
) -> dict[tuple[str, bool], str]:
    """The category last used for each shop or person."""
    categories = {entry.transaction.id: entry.category.id for entry in entries}
    learned = {}
    for old in sorted(settled, key=lambda s: s.movement.day):
        if old.transaction_id in categories:
            learned[_group_key(old.movement)] = categories[old.transaction_id]
    return learned


def _usual_category(rows: Iterable[Row], categories: Iterable[Category]) -> str | None:
    """The category that suits all of the movements, if it has not been renamed or deleted."""
    ids = {(category.kind, category.name.casefold()): category.id for category in categories}
    found = {_usual_name(row.movement) for row in rows}
    if len(found) != 1:
        return None
    kind, name = found.pop()
    return ids.get((kind, name.casefold())) if name else None


def _usual_name(movement: Movement) -> tuple[TransactionKind, str | None]:
    received = movement.cents > 0
    match movement.kind:
        case MovementKind.CARD | MovementKind.REFUND:
            return TransactionKind.EXPENSE, shop_category(movement.who)
        case MovementKind.TRANSFER:
            kind = TransactionKind.INCOME if received else TransactionKind.EXPENSE
            return kind, transfer_category(movement.description, received)
        case MovementKind.FEE:
            return TransactionKind.EXPENSE, FEES
        case MovementKind.CASH:
            return TransactionKind.EXPENSE, CASH
        case _:
            # A salary is matched to a job's payment instead.
            return TransactionKind.EXPENSE, None


def _payment_options(
    movement: Movement, jobs: Iterable[Job], paychecks: Iterable[Paycheck]
) -> list[PaymentOption]:
    """Payments of the month the money arrived, then of the month before."""
    if movement.cents <= 0:
        return []
    actual = {paycheck.id: paycheck.net for paycheck in paychecks}
    arrived = Month.of(movement.booked)
    found = []
    for month in (arrived, arrived.plus(-1)):
        for job in jobs:
            expected = {payment.kind: payment.cents for payment in job.expected_payments(month)}
            for kind in PaymentKind:
                payment_id = PaymentId(job.id, month, kind)
                if kind in expected or payment_id in actual:
                    found.append(
                        PaymentOption(
                            payment_id, job.name, expected.get(kind), actual.get(payment_id)
                        )
                    )
    return found


def _suggest_payments(
    movements: Iterable[tuple[int, Movement]], options: dict[int, tuple[PaymentOption, ...]]
) -> dict[int, PaymentId]:
    """Pair each salary with the most similar payment, using each payment once."""
    pairs = []
    for index, movement in movements:
        if movement.kind != MovementKind.SALARY:
            continue
        for option in options[index]:
            amount = option.actual if option.actual is not None else option.expected or 0
            distance = abs(amount - movement.cents)
            same_month = option.id.month == Month.of(movement.booked)
            if distance == 0 or (same_month and distance * 2 <= movement.cents):
                pairs.append((distance, not same_month, index, option.id))
    pairs.sort(key=lambda pair: pair[:3])
    chosen: dict[int, PaymentId] = {}
    for _, _, index, payment_id in pairs:
        if index not in chosen and payment_id not in chosen.values():
            chosen[index] = payment_id
    return chosen
