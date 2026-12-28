import sys
from pathlib import Path

import pytest
from pdfs import PAYCHECK, make_pdf

from app import main
from core.masking import mask
from core.pdf import PdfError, Word
from storage.pdf import read_words


def masked(text: str, *keep: str) -> str:
    [word] = mask([Word(1, 0, 0, 0, 0, text)], keep)
    return word.text


def test_words_are_read_with_their_positions() -> None:
    words = read_words(PAYCHECK)
    assert [w.text for w in words[-4:]] == ["Netto", "del", "mese", "1.920,00"]
    assert (words[-1].page, words[-1].left) == (1, 450)
    assert abs(words[-1].top - words[-4].top) < 1


@pytest.mark.parametrize(
    ("pdf", "reason"),
    [(make_pdf(), "no text"), (b"%PDF-1.4 broken", "damaged"), (b"", "damaged")],
)
def test_unreadable_pdfs_are_explained(pdf: bytes, reason: str) -> None:
    with pytest.raises(PdfError, match=reason):
        read_words(pdf)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("NETTO", "NETTO"),
        ("Indennità", "Indennità"),
        ("Verdini", "Xxxxxxx"),
        ("1.920,00", "9.999,99"),
        ("VRDTZI80A01H501X", "XXXXXX99X99X999X"),
        ("mese2netto", "xxxx9xxxxx"),
        ("A.", "X."),
        ("tizio@example.com", "xxxxx@xxxxxxx.xxx"),
        ("Netto:Verdini", "Netto:Xxxxxxx"),
        ("nettoverdini", "xxxxxxxxxxxx"),
        ("²☎", "9?"),
    ],
)
def test_only_known_words_stay_readable(text: str, expected: str) -> None:
    assert masked(text) == expected


def test_chosen_words_can_stay_readable() -> None:
    assert masked("Welfare", "welfare") == "Welfare"


def run_mask(monkeypatch: pytest.MonkeyPatch, *arguments: object) -> None:
    monkeypatch.setattr(sys, "argv", ["finance-mask", *map(str, arguments)])
    main.run_mask()


def test_mask_command_hides_names_and_never_overwrites(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, output = tmp_path / "paycheck.pdf", tmp_path / "sample.txt"
    source.write_bytes(PAYCHECK)
    run_mask(monkeypatch, source, output)
    sample = output.read_text(encoding="utf-8")
    assert "Netto" in sample
    assert "9.999,99" in sample
    for secret in ["Verdini", "Tizio", "1.920"]:
        assert secret not in sample + capsys.readouterr().out
    with pytest.raises(SystemExit, match="already exists"):
        run_mask(monkeypatch, source, output)
    with pytest.raises(SystemExit):
        run_mask(monkeypatch, tmp_path / "missing.pdf", tmp_path / "other.txt")
    assert not (tmp_path / "other.txt").exists()
