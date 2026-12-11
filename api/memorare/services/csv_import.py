"""Parse a CSV of cards (front, back, tags) and report problems per row."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

MAX_ROWS = 5000
MAX_SIDE = 4000


@dataclass(frozen=True, slots=True)
class ParsedCard:
    front: str
    back: str
    tags: list[str]


@dataclass(slots=True)
class ParseResult:
    cards: list[ParsedCard] = field(default_factory=list)
    errors: list[tuple[int, str]] = field(default_factory=list)


def parse_cards(raw: bytes) -> ParseResult:
    """Read UTF-8 (with or without BOM) CSV, comma or semicolon separated.

    A header row with ``front`` and ``back`` (or ``frente`` and ``verso``) is
    detected and skipped. Tags go in a third column, separated by spaces or
    ``|``. Row numbers in errors are 1-based, as a spreadsheet shows them.
    """
    result = ParseResult()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.errors.append((0, "O arquivo precisa estar em UTF-8."))
        return result

    sample = text[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if rows and [c.strip().lower() for c in rows[0][:2]] in (["front", "back"], ["frente", "verso"]):
        rows = rows[1:]
        offset = 2
    else:
        offset = 1
    if len(rows) > MAX_ROWS:
        result.errors.append((0, f"No máximo {MAX_ROWS} linhas por importação."))
        return result

    for index, row in enumerate(rows, start=offset):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) < 2:
            result.errors.append((index, "Faltam colunas: use frente, verso e, opcionalmente, tags."))
            continue
        front, back = row[0].strip(), row[1].strip()
        if not front or not back:
            result.errors.append((index, "Frente e verso não podem ficar vazios."))
            continue
        if len(front) > MAX_SIDE or len(back) > MAX_SIDE:
            result.errors.append((index, f"Cada lado tem no máximo {MAX_SIDE} caracteres."))
            continue
        tags = _split_tags(row[2]) if len(row) > 2 else []
        result.cards.append(ParsedCard(front=front, back=back, tags=tags))
    return result


def _split_tags(cell: str) -> list[str]:
    parts = cell.replace("|", " ").split()
    return list(dict.fromkeys(p.lower()[:40] for p in parts if p))[:20]
