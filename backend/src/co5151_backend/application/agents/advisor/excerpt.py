"""The part of a provision the writer and the judge read: whole when it fits, else the passages that match the query.

A provision longer than the budget used to be cut after its first `max_chars` characters, which lost the answer when
it sat further down (the 28-credit cap at the end of QĐ 2933 Khoản 5.3, the graduation table of the language
appendix). `query` mode keeps the opening passage (the heading says what the provision is) and then the passages that
share the most words with the search query, in their original order; `head` keeps the old cut. No LLM.
"""

import re
import unicodedata
from dataclasses import dataclass

HEAD, QUERY = "head", "query"
MODES = (HEAD, QUERY)
GAP = " […] "
CHUNK_CHARS = 300  # passages are merged up to about this length
MAX_PIECE_CHARS = 450  # a sentence longer than this (a flattened table) is split at spaces
STOP = frozenset(
    "va la cua cho cac nhung mot thi co khong duoc em toi minh ban sinh vien nao gi bao nhieu the nhu theo trong "
    "khi neu de voi tu den tai ve hay hoac da dang se can phai roi nay do ay a o vay chua sao".split()
)


@dataclass(frozen=True)
class ExcerptLimit:
    """How much of each provision reaches the prompt (`REGULATION_MAX_CHARS`, `REGULATION_EXCERPT`)."""

    max_chars: int = 4000
    mode: str = QUERY

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"excerpt mode must be one of {MODES}, not {self.mode!r}")
        if self.max_chars < 200:
            raise ValueError("max_chars must be at least 200")


def fold(text: str) -> str:
    """Lower case without Vietnamese accents, so "Tín chỉ" and "tin chi" match."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", fold(text))


def _terms(query: str) -> tuple[set[str], set[tuple[str, str]]]:
    words = [w for w in _words(query) if w not in STOP and (len(w) > 1 or w.isdigit())]
    return set(words), set(zip(words, words[1:], strict=False))


def _pieces(text: str) -> list[str]:
    """Sentences (and OCR line breaks `|`), a long one split at spaces."""
    out = []
    for piece in re.split(r"(?<=[.;:!?])\s+|\s+\|\s+", text):
        while len(piece) > MAX_PIECE_CHARS:
            cut = piece.rfind(" ", 0, MAX_PIECE_CHARS)
            cut = cut if cut > 0 else MAX_PIECE_CHARS
            out.append(piece[:cut])
            piece = piece[cut:].lstrip()
        if piece:
            out.append(piece)
    return out


def passages(text: str) -> list[str]:
    """Consecutive pieces merged up to about `CHUNK_CHARS`."""
    out: list[str] = []
    for piece in _pieces(text):
        if out and len(out[-1]) + 1 + len(piece) <= CHUNK_CHARS:
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)
    return out


def _score(passage: str, terms: set[str], pairs: set[tuple[str, str]]) -> int:
    words = _words(passage)
    return len(terms & set(words)) + 2 * len(pairs & set(zip(words, words[1:], strict=False)))


def _with_followers(parts: list[str], i: int, keep: set[int], most: int = 2) -> list[int]:
    """Passage `i` and, when it announces what follows ("… quy đổi tương đương như sau:"), up to `most` passages after
    it: the table it announces scores low on words but is the answer."""
    unit = [i] if i not in keep else []
    j = i
    while parts[j].endswith(":") and j + 1 < len(parts) and len(unit) <= most:
        j += 1
        if j not in keep:
            unit.append(j)
    return unit


def excerpt(text: str, query: str, limit: ExcerptLimit) -> str:
    text = " ".join(text.split())
    if len(text) <= limit.max_chars:
        return text
    terms, pairs = _terms(query)
    parts = passages(text)
    end = GAP.rstrip()
    if limit.mode == HEAD or not terms or len(parts) < 2 or len(parts[0]) + len(end) > limit.max_chars:
        return text[: limit.max_chars]
    scores = [_score(p, terms, pairs) for p in parts]
    keep = {0}
    room = limit.max_chars - len(parts[0]) - len(end)
    for i in sorted(range(1, len(parts)), key=lambda i: (-scores[i], i)):
        if scores[i] == 0:
            break
        unit = _with_followers(parts, i, keep)
        cost = sum(len(parts[j]) + len(GAP) for j in unit)
        if unit and cost <= room:
            keep.update(unit)
            room -= cost
    for i in range(1, len(parts)):  # what is left of the budget: the passages right after the opening
        cost = len(parts[i]) + len(GAP)
        if i in keep:
            continue
        if cost > room:
            break
        keep.add(i)
        room -= cost
    out, last = "", -1
    for i in sorted(keep):
        out += (" " if i == last + 1 else GAP) if out else ""
        out += parts[i]
        last = i
    return out + (end if last < len(parts) - 1 else "")
