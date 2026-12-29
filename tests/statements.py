"""Makes statements in the layout of the Mooney prepaid card, with made-up movements."""

import textwrap

from pdfs import Line, make_pages

# Booked, value day, money out, money in, and the lines of the description.
type Item = tuple[str, str, str, str, tuple[str, ...]]

OUT_EDGE = 198.6
IN_EDGE = 277.9


def card(booked: str, day: str, amount: str, place_and_shop: str, refund: bool = False) -> Item:
    details = f"PAGAMENTO POS {amount} EUR DEL {day.replace('/', '.')} A{place_and_shop}"
    title = "Bonifico a vostro favore per ordine e conto" if refund else "Pagamento tramite POS"
    out, into = ("", amount) if refund else (amount, "")
    return booked, day, out, into, (title, *textwrap.wrap(details, 44))


def salary(booked: str, day: str, amount: str) -> Item:
    details = "RIF:000000001ORD. FORNO VERDI EMOLUMENTI"
    return booked, day, "", amount, ("Accredito per emolumenti", details)


SHOP = card("10/01", "08/01/2026", "3,50", "ROMA (ITA) BAR ROSSI")
ITEMS: tuple[Item, ...] = (
    card("02/01", "31/12/2025", ",90", "ROMA (ITA) BAR ROSSI"),
    SHOP,
    SHOP,
    card("12/01", "11/01/2026", "1.013,99", "123456789 (LUX) WEB SHOP 441GW7J"),
    card("20/01", "19/01/2026", "13,99", "123456789 (LUX) WEB SHOP 9X2AB31", refund=True),
    salary("27/01", "27/01/2026", "1.200,00"),
    (
        "28/01",
        "28/01/2026",
        "100,00",
        "",
        ("Disposizione di pagamento", "RIF:000000002BEN. TIZIO VERDINI RISPARMI"),
    ),
    ("31/01", "31/01/2026", "2,00", "", ("Imposta di bollo", "su e/c")),
)


def make_statement(
    items: tuple[Item, ...] = ITEMS,
    closing: str = "1.090,10",
    title: str = "RENDICONTO AL 31 GENNAIO 2026",
    per_page: int = 5,
) -> bytes:
    pages = []
    for start in range(0, len(items), per_page):
        lines: list[Line] = [(334, 790, title)] if start == 0 else []
        lines += [(42, 700, "Data"), (83, 700, "Valuta"), (297, 700, "DESCRIZIONE")]
        height = 685.0
        if start == 0:
            lines += [(42, height, "31/12"), _right(IN_EDGE, height, "1.000,00")]
            lines.append((297, height, "SALDO INIZIALE"))
            height -= 11
        for number, (booked, day, out, into, text) in enumerate(items[start:][:per_page], start):
            lines += [(42, height, booked), (76, height, day)]
            if out:
                lines.append(_right(OUT_EDGE, height, out))
            if into:
                lines.append(_right(IN_EDGE, height, into))
            lines += [(522, height, "4"), (543, height, str(1008 + number))]
            for part in text:
                lines.append((297, height, part))
                height -= 10
        if start + per_page >= len(items):
            lines += [_right(OUT_EDGE, height, "1,00"), (297, height, "TOTALI")]
            height -= 15
            lines += [_right(IN_EDGE, height, closing), (297, height, "SALDO FINALE")]
            lines.append((420, height - 30, "Mooney S.p.A."))
        pages.append(tuple(lines))
    return make_pages(*pages)


def _right(edge: float, height: float, amount: str) -> Line:
    """Place an amount so that it ends at `edge`. Helvetica digits are 5.56 points wide."""
    return edge - sum(5.56 if c.isdigit() else 2.78 for c in amount), height, amount
