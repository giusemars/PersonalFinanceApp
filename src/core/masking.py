"""Hide personal details in a paycheck, keeping its layout (NFR-003, NFR-006).

Everything is hidden unless it is known to be harmless: a word stays readable only if it is
in the list below. The list has ordinary paycheck terms in Italian and English.
"""

import re
import unicodedata
from collections.abc import Collection, Iterable
from dataclasses import replace

from core.pdf import Word

# Left out on purpose: single letters, which could be initials, words that are also names
# (such as "June"), and words that could reveal an illness or union membership.
_TERMS = """
gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre
january february march july september october november december al alla ai agli alle da dal
dalla dei del dell della delle di ed in il la le lo gli per con su tra non the of and to for
from on by acconto addizionale addizionali aggiuntiva aliquota aliquote altre altri altro anno
annua annuo anzianita arretrati arrotondamento assegno assenza assenze assistenza azienda base
bonus busta calcolo carico cedolino codice cognome competenza competenze comunale conguaglio
contingenza contratto contributi contributo contributiva corrente costo cumulativo data datore
debito credito denominazione descrizione detrazione detrazioni detraibile dipendente dirigente
disoccupazione ditta erogazione euro familiari famiglia ferie festivita figurativa figurativi
fine fiscale fiscali fisso giorni giorno giornaliera goduti goduto imponibile imponibili importo
importi imposta imposte impiegato inail indennita inizio inps irap irpef iban lavorate lavorati
lavoratore lavoro liquidazione livello lorda lordi lordo matricola maturata maturati maturato
maturate mensile mensili mensilita mese minimo mansione natura netta netto nome note numero
operaio ora oraria orario ore ordinarie ordinaria ordinario pagamento pagare paga pensione
periodo permessi posizione premio premi presenza presenze prestito previdenza previdenziale
previdenziali progressivi progressivo quota qualifica quantita rateo ratei regionale residuo
residui residue retribuzione retributivi retribuito rimborso rimborsi riferimento riposo
ritenuta ritenute riduzione rol rata sanitaria saldo scatti scatto settimane sociale sociali
spese spettante spettanti spettanza straordinari straordinario stipendio superminimo tassazione
tassabile tasso tfr totale totali trattamento trattenuta trattenute trattenere tredicesima
quattordicesima trasferta ulteriore unitario utile valore variabile variabili versamento voce
voci account additional adjustment advance allowance allowances amount annual balance basic
benefits bonuses code company contribution contributions cost current date days deduction
deductions department description due earnings employee employer end gross health hourly hours
income insurance leave month monthly name net number other overtime paid pay payable payment
payroll payslip pension period quantity rate reference refund reimbursement salary security
social start tax taxable taxes total unit vacation wage wages withholding worked year ytd
"""
HARMLESS = frozenset(_TERMS.split())

_PIECES = re.compile(r"[^\W\d_]+|\d|.", re.DOTALL)
_PLAIN_SIGNS = set(".,:;/%€$+-*()[]'’\"°=_#&@|<>–")


def mask(words: Iterable[Word], keep: Collection[str] = ()) -> list[Word]:
    """Hide digits, and every word that is not harmless or in `keep`."""
    readable = HARMLESS | {_plain(word) for word in keep}
    return [replace(word, text=_mask_text(word.text, readable)) for word in words]


def _mask_text(text: str, readable: Collection[str]) -> str:
    def hide(match: re.Match[str]) -> str:
        piece = match[0]
        if piece.isalpha():
            around = text[max(match.start() - 1, 0) : match.end() + 1]
            in_a_code = any(character.isnumeric() for character in around)
            if _plain(piece) in readable and not in_a_code:
                return piece
            return "".join("X" if letter.isupper() else "x" for letter in piece)
        if piece.isnumeric():
            return "9"
        return piece if piece in _PLAIN_SIGNS else "?"

    return _PIECES.sub(hide, text)


def _plain(text: str) -> str:
    """Lower case, without accents."""
    letters = unicodedata.normalize("NFKD", text.casefold())
    return "".join(letter for letter in letters if not unicodedata.combining(letter))
