"""Categories to start with, and which of them suits a shop or transfer (FR-002, FR-007).

Only well-known chains and general words belong here. Local shops and people would show where
the owner goes and whom they know, so those are learned from past imports instead (NFR-003).
"""

import re

from core.transactions import Category, TransactionKind

EXPENSES = (
    "Groceries",
    "Coffee and snacks",
    "Eating out",
    "Car and fuel",
    "Public transport",
    "Travel",
    "Sport",
    "Entertainment",
    "Subscriptions",
    "Games and apps",
    "Clothing",
    "Home",
    "Shopping",
    "Health",
    "Personal care",
    "Gifts",
    "Fees and taxes",
    "Cash withdrawals",
    "Other",
)
INCOMES = (
    "Scholarship",
    "Family and gifts",
    "Work reimbursements",
    "Tax refunds",
    "Insurance payouts",
    "Repayments from friends",
    "Other",
)

FEES = "Fees and taxes"
CASH = "Cash withdrawals"


def _rules(*rules: tuple[str, str]) -> tuple[tuple[str, re.Pattern[str]], ...]:
    return tuple((name, re.compile(rf"\b(?:{words})\b", re.IGNORECASE)) for name, words in rules)


# Whole words, unless they end in \w*. The first rule that matches wins, so the specific ones,
# such as Amazon Prime, come before the general ones, such as Amazon.
_SHOPS = _rules(
    (
        "Subscriptions",
        r"NETFLIX|SPOTIFY|DISNEY ?PLUS|DAZN|AMAZON PRIME|PRIME VIDEO|AUDIBLE|KINDLE UNL\w*",
    ),
    ("Games and apps", r"GOOGLE PLAY|PLAYSTATION|NINTENDO|XBOX|STEAM\w*|APPLE\.COM"),
    (
        "Groceries",
        r"SUPERMERCAT\w*|IPERMERCAT\w*|ALIMENTARI|MACELLERIA|CONAD|CARREFOUR|ESSELUNGA|COOP|LIDL"
        r"|EUROSPIN|ALDI|PENNY|DESPAR|EUROSPAR|TODIS|PAM|OASI|TIGRE\w*",
    ),
    (
        "Car and fuel",
        # Fuel stations are often written as "PV", for point of sale, and a number.
        r"PV ?\d{3,}\w*|Q8|ENI|ESSO|TAMOIL|CARBURANT\w*|TELEPASS|AUTOSTRAD\w*|PARCHEGGI\w*"
        r"|PARKING|AUTOLAVAGGIO|GOMMISTA",
    ),
    ("Public transport", r"TRENITALIA|ITALO|TRENORD|ATAC|(?:WWW\.)?COTRAL\w*|TPER|TAXI"),
    ("Travel", r"EASYJET|RYANAIR|WIZZ ?AIR|ITA AIRWAYS|BOOKING\.COM|AIRBNB|HOTELS?|HOSTEL"),
    ("Entertainment", r"CINEMA\w*|TEATRO|MUSEO|MUSEI|TICKETONE\w*|TICKETMASTER|VIVATICKET"),
    ("Sport", r"DECATHLON|SPORTIV\w*|SPORTING|PALESTRA|PISCIN[AE]|PADEL|PADDLE|FITNESS|GYM"),
    ("Clothing", r"H&M|HM|ZARA|NIKE\w*|ADIDAS|NEW BALANCE|OVS|PRIMARK|UNIQLO|CALZEDONIA|ZALANDO"),
    ("Home", r"IKEA|LEROY MERLIN|BRICO\w*|FERRAMENTA|ELETTRODOM\w*"),
    ("Health", r"\w*FARMACIA|OTTICA|DENTISTA|STUDIO MEDICO"),
    ("Personal care", r"DOUGLAS|SEPHORA|EQUIVALENZA|PROFUMERIA|PARRUCCHIER\w*|BARBIERE"),
    (
        "Eating out",
        r"MC ?DONALD\w*|BURGER\w*|KFC|OLD WILD WEST|RISTORANTE|RESTAURANT|TRATTORIA|OSTERIA"
        r"|PIZZERIA|PUB",
    ),
    ("Coffee and snacks", r"BAR|CAFE|CAFF[EÈ]'?|COFFEE|PASTICCERIA|GELATERIA|AUTOGRILL|STARBUCKS"),
    ("Shopping", r"AMAZON\w*|AMZN|EBAY|TEMU|MEDIAWORLD|UNIEURO"),
)
_SENT = _rules(("Gifts", r"REGAL[OI]"))
_RECEIVED = _rules(
    ("Tax refunds", r"RIMBORSO IRPEF"),
    ("Scholarship", r"BORSA DI STUDIO|DIR\. ?STUDIO|DIRITTO ALLO STUDIO"),
    ("Insurance payouts", r"ASSICURAZION[EI]"),
    ("Work reimbursements", r"RIMBORSO MISSIONE"),
    ("Repayments from friends", r"PRESTITO"),
    ("Family and gifts", r"REGAL[OI]"),
)


def default_categories() -> list[Category]:
    """The categories of a data file that has none."""
    categories: list[Category] = []
    for kind, names in ((TransactionKind.EXPENSE, EXPENSES), (TransactionKind.INCOME, INCOMES)):
        for name in names:
            categories.append(Category.create(name, kind, categories))
    return categories


def shop_category(shop: str) -> str | None:
    """The name of the expense category that suits a shop."""
    return _first_match(_SHOPS, shop)


def transfer_category(text: str, received: bool) -> str | None:
    """The name of the category that suits a transfer: of income if received, else of expenses."""
    return _first_match(_RECEIVED if received else _SENT, text)


def _first_match(rules: tuple[tuple[str, re.Pattern[str]], ...], text: str) -> str | None:
    return next((name for name, words in rules if words.search(text)), None)
