"""Local format searches. Keep unknown words for the strict filter parser."""

import re
from decimal import Decimal
from math import ceil, floor
from typing import NamedTuple

from mobopt.android.files import CATEGORY_BY_EXTENSION

OFFICE = ("doc", "docx", "xls", "xlsx", "ppt", "pptx")
ALIASES = {
    "office": OFFICE,
    "word": OFFICE[:2],
    "excel": OFFICE[2:4],
    "powerpoint": OFFICE[4:],
    "pdfs": ("pdf",),
}
EXPLICIT = re.compile(
    r"\b(?:(?:with |con )?(?:the |l')?(?:extension|estensione)|in formato) "
    r"\.?(\w[\w+-]{0,254})(?=\s|,|$)"
)
VALUE = r"[0-9]{1,15}(?:[.,][0-9]{1,2})?"
UNIT = r"bytes?|b|[kmgt]i?b|kilobytes?|megabytes?|gigabytes?|terabytes?"
COMPARISONS = {
    ("min_bytes", 1): (
        "over",
        "larger than",
        "bigger than",
        "greater than",
        "more than",
        "above",
        "oltre",
        "piu grandi di",
        "piu pesanti di",
        "maggiori di",
        "superiori a",
        "piu di",
        "sopra",
        ">",
    ),
    ("min_bytes", 0): ("at least", "almeno", ">=", "≥"),
    ("max_bytes", -1): (
        "under",
        "smaller than",
        "less than",
        "below",
        "piu piccoli di",
        "minori di",
        "meno di",
        "inferiori a",
        "sotto",
        "<",
    ),
    ("max_bytes", 0): ("at most", "al massimo", "<=", "≤"),
}
LIMITS = {term: key for key, terms in COMPARISONS.items() for term in terms}
TERMS = "|".join(re.escape(term).replace("piu", "pi[uù]") for term in LIMITS)
BOUND = re.compile(
    rf"(?<!\S)(?:che (?:pesano|occupano) |di dimensioni |that are )?"
    rf"({TERMS})(?: |(?<=[<>=≤≥]))({VALUE}) *({UNIT})\b"
)


def uncertain_size(text):
    remaining, count = BOUND.subn("", text)
    return count > 1 or re.search(rf"(?<!\S)(?:{TERMS})(?: |(?=[0-9]))", remaining)


def amount(value, unit):
    scale = {"k": 1, "m": 2, "g": 3, "t": 4}.get(unit[0], 0)
    return Decimal(value.replace(",", ".")) * 1024**scale


def size_label(value, unit):
    suffix = "B" if unit in {"byte", "bytes"} else unit.upper()
    return f"{value} {suffix}"


class Bound(NamedTuple):
    key: str
    value: Decimal
    offset: int
    label: str

    def threshold(self, value=None):
        # Even when correcting a reversed range, round towards an allowed byte.
        size = self.value if value is None else value
        if self.key == "min_bytes":
            return floor(size) + 1 if self.offset else ceil(size)
        return ceil(size) - 1 if self.offset else floor(size)


def bound(match):
    comparison, value, unit = match.groups()
    key, offset = LIMITS[comparison.replace("ù", "u")]
    return Bound(key, amount(value, unit), offset, size_label(value, unit))


def suffixes(word):
    if word == "apk":
        return ()  # Keep the existing app-installer category for bare APK.
    if word in ALIASES:
        return ALIASES[word]
    if re.fullmatch(r"\.\w[\w+-]{0,254}", word):
        return (word[1:],)
    if word in CATEGORY_BY_EXTENSION or word in {"gpx", "csv", "odt", "ods", "odp"}:
        return (word,)
    return ()


def extract(text, fields):
    """Only join alternatives when both sides name a file format."""
    text = EXPLICIT.sub(r".\1", text)
    if match := BOUND.search(text):
        limit = bound(match)
        value = limit.threshold()
        if limit.key not in fields and 0 <= value < 2**53:
            fields[limit.key] = value
            text = text[: match.start()] + text[match.end() :]
    words = re.sub(r",\s*(?:(?:and|or|e|o) )?", " , ", text).split()
    extensions = []
    remaining = []
    for i, word in enumerate(words):
        if formats := suffixes(word):
            extensions.extend(formats)
        elif (
            word in {",", "and", "or", "e", "ed", "o", "oppure"}
            and 0 < i < len(words) - 1
            and suffixes(words[i - 1])
            and suffixes(words[i + 1])
        ):
            continue
        else:
            remaining.append(word)
    if not extensions:
        return text
    fields["extensions"] = extensions
    return " ".join(remaining)
