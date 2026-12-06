"""New Testament quotations of the Old Testament, compared in Greek, Hebrew and Latin.  Informational, never a vote.

Three parts, each usable on its own:

1. Swete's table (``parse_swete_html`` / ``load_swete_table``)
   H. B. Swete, *An Introduction to the Old Testament in Greek*, Part II, chapter II ("Quotations from the LXX.
   in the New Testament"), "Table of O. T. passages quoted in the N. T." (public domain), as transcribed by the
   Christian Classics Ethereal Library: https://ccel.org/ccel/swete/greekot/greekot.v.ii.html (saved copy of
   4 Dec 2026: sha256 ``SWETE_SOURCE['sha256']``, 485,916 bytes).  The PRINTED references are parsed (CCEL's
   ASV hyperlink targets are ignored: they do not convert Swete's Greek numbering); the parser reads roman
   numerals, ``f.`` / ``ff.``, ranges, half verses (``3 b``), continuation rows that omit the book or the
   chapter, the Greek book names (``2 Regn.`` = 2 Kingdoms = 2 Samuel, ``2 Esdr.`` xi-xxiii = Nehemiah i-xiii,
   ``Paral.`` = Chronicles), the NT abbreviations, a query ``(?)``, and parenthesised alternates: ``(Ps. xcvi.
   7)`` is an alternate / parallel OT candidate (kept, never merged into the primary), ``(17)`` or ``(xli.)`` is
   the same passage's number in the other numbering (kept as a note).  Typographical slips of the transcription
   are tolerated and logged per row (``normalisations``); nothing is corrected silently.

   Two groups of tables are read:

   * ``ot_order``: the five tables in Old Testament order (pp. 382-386), 171 rows.  This is the table the
     section is named after; Swete says these are the passages "formally quoted" (with an introductory formula or
     evidently intended as quotations);
   * ``nt_order``: the same evidence re-sorted by New Testament groups (pp. 387-391: Synoptic Gospels, Fourth
     Gospel, Acts, Catholic Epistles, Paul, Hebrews), which adds a few pairs the first group lacks (e.g. John
     19:37 / Zech 12:10) and has its own slips (John 12:15 printed "Ezech. ix. 9").

   The extracted facts (reference pairs, printed reference strings, page, row, table) are vendored in
   ``vendored/swete_nt_quotations.json`` with the citation, the page's sha256 and ``PARSER_VERSION``.  Re-parsing
   the archived copy gives the same file (``parse_swete_html(path)``).  Two digests are pinned: the raw sha256 of
   the archived copy (``SWETE_SOURCE['sha256']``) and a normalised sha256 (``normalised_sha256``: the page with
   only the value of its per-request ``<meta name="csrf-token">`` blanked, rule ``SWETE_NORMALISATION``).  A
   freshly saved CCEL page differs in the raw digest only: recorded (``SweteDigestWarning``, ``sha256_matches``
   False), never an error, and its logical payload equals the vendored one except ``source.parsed_sha256`` /
   ``source.sha256_matches``.  A page whose normalised digest or shape (``EXPECTED_SHAPE``: tables, rows, pairs,
   rows that failed to parse) differs is rejected (``SweteContentWarning`` / ``SweteShapeWarning``;
   ``SweteSourceError`` with ``strict=True``).

   Numbering.  Swete gives the Old Testament "according to the order and numeration of the Greek Bible"
   (p. 392); the Studio Greek follows Swete's edition, so a printed reference is read as a Studio Greek
   reference.  Where the Studio Greek numbers a passage differently (it has no Joel 2:28-32: its Joel has four
   chapters; no Nahum 1:15; its Micah 5:1 is Swete's "v. 2"), the printed reference is kept and flagged
   (``check_numbering``, shown as ``numbering_check``) and a nearby verse whose text the NT passage shares more
   is reported as a suggestion (heuristic, never substituted).  When a row prints several OT and several NT
   passages, Swete does not say which goes with which: every combination is listed and marked
   ``pairing: 'cross_product_of_row'``.

2. Numbering bridge (``map_ot_ref`` / ``map_nt_ref``)
   An Old Testament reference in Studio Greek numbering goes to its Saints.Bible verse(s) (``to_saints``) and from
   there to the MT and Clementine Latin verses (``mapping.saints_row``: refs, cardinality 0 / 1 / many, status);
   a New Testament reference to its Saints verse(s) and Latin verses.  Nothing is paired by raw verse number.

3. Detection and comparison (``detect_candidates`` / ``quotation_index``)
   * shingles: Greek word n-grams (``DEFAULT_PARAMS['n']`` = 3) of accent-stripped, lower-cased forms
     (``lemmatize.greek_bare``; elision marks dropped) over every Old Testament chapter of the Greek critical
     text, crossing verse boundaries inside a chapter.  A shingle is informative when at most ``max_frequent``
     (2) of its words are among the ``stop_top_k`` (100) most frequent forms of the indexed text and it occurs
     at most ``max_df`` (30) times in the Old Testament.  An NT verse and an OT verse are a candidate when the NT
     tokens covered by shared informative shingles number at least ``min_covered`` (4), at least ``min_content``
     (2) of them are not frequent forms and the IDF of those forms adds up to ``min_idf`` (12.0); the score is
     the covered count, with the coverage (covered / NT tokens) and the longest common run.  These thresholds
     were tuned on Swete's own pairs (in-sample), so ``measure_recall`` is not an out-of-sample estimate.
     Consecutive NT verses whose candidates lie close together in one OT chapter, or in one Swete span, form a
     passage;
   * introductory formulas (``find_formulas``, after Swete p. 382: γέγραπται, γεγραμμένον ἐστίν, ἵνα πληρωθῇ,
     τὸ ῥηθέν, ἡ γραφή, Μωυσῆς / Δαυείδ / Ἠσαΐας ... λέγει, and a verb of saying followed by '·' and a capital) are
     matched on the bare forms and reported with the text that follows them (heuristic: γέγραπται inside a
     quotation, as in Heb 10:7, is reported too);
   * every NT passage gets 0 / 1 / many candidates, each marked when Swete's table names the pair; no candidate
     is ever chosen over another;
   * analysis bases (``analysis_bases``; Codex QA, second batch): Swete's CITED span (his printed OT verses
     against the NT verses his NT span covers) and the n-gram DETECTED span (the OT verses found against the NT
     verses they were found for) are distinct bases, both reported; a single n-gram hit inside a two-verse
     citation never shrinks the cited span.  A third basis is the numbering check's suggested nearby verse.
     ``analysis`` is the primary basis (cited, else detected, else the suggestion) and says which one it uses
     (``analysis['ot_basis']['basis']``); the other distinct bases are analysed in ``alternative_analyses``;
   * per candidate (``analyse_candidate``): shared Greek tokens and lemmas with the LXX verse(s) (NT lemmas from
     the lemmatizer; a pack lemma of the NT verse that no token was resolved to is credited to the quoted words
     only when every unresolved non-function token lies there, ``via: 'pack_residual'``); MT agreement
     through the statistical bridge (``bridge.Bridge.partners``: an NT lemma "agrees with the MT" when one of
     its Hebrew partners is in the MT verse's pack lemma set); specific agreements: ``lxx_only`` (NT lemma in
     the LXX, none of its Hebrew partners in the MT), ``mt_only`` (a Hebrew partner in the MT, the lemma not in
     the LXX), MT lemmas with no Greek partner in the NT (what the NT lacks of the MT, e.g. אֹזֶן 'ear' against
     σῶμα in Heb 10:5); Latin columns (Latin critical text in Clementine numbering, NT and OT, and their shared
     lemmas; for Psalms also Jerome's Psalter iuxta Hebraeos when an open registry record holds it).
   Heuristic numbers carry ``label: 'heuristic'`` with their thresholds; bridge-based ones ``'statistical'``.

Nothing here reads or writes ``studio.db``; the vendored JSON is the only file this module ships, and nothing is
written unless a caller passes an explicit path (``write_swete_json``).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
import unicodedata
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from ..lexica import versification as vf
from . import mapping
from .lemmatize import GREEK_FUNCTION_FORMS as _GREEK_FUNCTION_FORMS, greek_bare
from .refs import (
    PRESENT,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    book as book_info,
    books as all_books,
    is_canon_book,
)

SCHEMA = "saints-trilingual-swete-quotations/v1"
PARSER_VERSION = "1"
LABEL = "informational (never a vote)"
HEURISTIC = "heuristic"
STATISTICAL = "statistical"

VENDORED_PATH = Path(__file__).resolve().parent / "vendored" / "swete_nt_quotations.json"

SWETE_SOURCE: Dict[str, Any] = {
    "author": "Henry Barclay Swete",
    "title": "An Introduction to the Old Testament in Greek",
    "section": "Part II, chapter II: Quotations from the LXX. in the New Testament; "
               "'Table of O. T. passages quoted in the N. T.' and the tables by groups of N. T. writings",
    "printed_pages": "381-391 (CCEL page markers)",
    "edition": "as transcribed by CCEL; the edition is not stated on the page",
    "licence": "Public Domain",
    "transcription": "Christian Classics Ethereal Library (CCEL)",
    "url": "https://ccel.org/ccel/swete/greekot/greekot.v.ii.html",
    "fetched": "2026-12-04",
    "bytes": 485916,
    "sha256": "e4e0369d7bc707b19348549598f87de293c15d021710ef4ee80b163a7b69beef",
    "sha256_pins": "the archived copy of 4 Dec 2026 (raw bytes); a freshly saved page has another raw sha256 "
                   "because of its per-request CSRF token (SweteDigestWarning, recorded, not a failure)",
    "normalised_sha256": "a075dab963542d2458b3bb630ffcc6a6fe73e508a3e43e0ddb0ddf8eb19c397b",
    "normalisation": "",                     # SWETE_NORMALISATION (filled in below)
    "what_is_kept": "reference pairs and the printed reference strings only (facts from a public-domain book); "
                    "no running text of the book",
    "numbering": "Swete prints the O. T. 'according to the order and numeration of the Greek Bible' (p. 392); read as "
                 "Studio Greek numbering, checked verse by verse (check_numbering)",
}

#: Licences of the texts a record quotes (THIRD_PARTY_NOTICES.md); the Swete table itself is public domain.
TEXT_LICENCES: Dict[str, str] = {
    "greek_ot": "GNU GPL-3.0 (Saints Greek Critical Text, Old Testament)",
    "greek_nt": "CC BY-SA 4.0 (Saints Greek Critical Text, New Testament)",
    "hebrew": "CC BY-SA 4.0 (Saints Hebrew Critical Text)",
    "latin": "CC BY-SA 4.0 (Saints Latin Critical Text)",
    "concordance_pack": "CC BY-SA 4.0 (Greek, Latin) / CC BY 4.0 (Hebrew) (Saints Concordance Pack)",
    "swete_table": "Public Domain (reference pairs from H. B. Swete, transcribed by CCEL)",
}

#: Rows Codex counted in the first five (Old Testament order) tables; ``parse_swete_html`` checks it.
EXPECTED_OT_ORDER_ROWS = 171

#: Shape of the parsed archived page (Codex reproduced it on four fresh fetches: 368 rows, 590 pairs, 5 Old
#: Testament order / 8 New Testament order tables).  ``parse_swete_html`` checks it when the page is checked
#: against the pinned source (no ``expected_sha256`` given) and warns ``SweteShapeWarning`` on any difference.
EXPECTED_SHAPE: Dict[str, int] = {"ot_order_tables": 5, "nt_order_tables": 8, "ot_order_rows": 171,
                                  "nt_order_rows": 197, "rows": 368, "pairs": 590, "rows_with_errors": 0}

#: Matching window of an open-ended 'ff.' (the printed verse and this many following verses).  Heuristic.
FF_SPAN = 3


class SweteSourceWarning(UserWarning):
    """The local copy of the Swete page is not the one the vendored table was parsed from (base class)."""


class SweteDigestWarning(SweteSourceWarning):
    """The page's RAW sha256 differs from the pin.  Expected for a freshly saved CCEL page: CCEL writes a new
    CSRF token into every response (Codex QA, fourth batch: four GETs, four raw digests, one normalised
    digest).  Recorded (``source.sha256_matches`` False), never a failure on its own."""


class SweteContentWarning(SweteSourceWarning):
    """The page's NORMALISED sha256 (``normalise_swete_page``) differs from the pin: the page differs from the
    archived copy in more than the CSRF token value."""


class SweteShapeWarning(SweteSourceWarning):
    """The parsed tables do not have the expected shape (tables, rows, pairs, rows that failed to parse)."""


class SweteSourceError(ValueError):
    """``parse_swete_html(..., strict=True)``: a content or shape problem (never a raw-digest difference)."""


#: The per-request CSRF meta tag of a CCEL page: ``<meta name="csrf-token" content="...">`` (either attribute
#: order).  ``normalise_swete_page`` blanks exactly its content value.
_META_TAG_RE = re.compile(rb"<meta\b[^>]*>", re.IGNORECASE)
_CSRF_NAME_RE = re.compile(rb"""\bname\s*=\s*(["'])csrf-token\1""", re.IGNORECASE)
_CONTENT_VALUE_RE = re.compile(rb"""(\bcontent\s*=\s*)(["'])(.*?)\2""", re.IGNORECASE | re.DOTALL)

#: How the normalised digest is computed (recorded in the provenance, ``SWETE_SOURCE['normalisation']``).
SWETE_NORMALISATION = ("sha256 of the page bytes after the value of the CSRF meta token -- the content attribute "
                       "of <meta name=\"csrf-token\" content=\"...\"> -- is replaced by the empty string "
                       "(quotations.normalise_swete_page); no other byte is changed (no line-ending, white-space or "
                       "encoding normalisation).  CCEL writes a new token into every response, which is the only "
                       "difference between fetches (Codex QA, fourth batch).")


def normalise_swete_page(data: bytes) -> Tuple[bytes, int]:
    """(page bytes with the value of every ``<meta name="csrf-token" content="...">`` tag blanked, number of
    tokens blanked).  Exactly the token value changes; the quotes and every other byte stay as they are."""
    count = 0

    def one(m: "re.Match[bytes]") -> bytes:
        nonlocal count
        tag = m.group(0)
        if not _CSRF_NAME_RE.search(tag):
            return tag
        new, n = _CONTENT_VALUE_RE.subn(lambda c: c.group(1) + c.group(2) + c.group(2), tag, count=1)
        count += n
        return new
    return _META_TAG_RE.sub(one, data), count


SWETE_SOURCE["normalisation"] = SWETE_NORMALISATION


def swete_page_digests(path: Union[str, Path]) -> Dict[str, Any]:
    """``{sha256, bytes, normalised_sha256, csrf_tokens_blanked}`` of a local copy of the Swete page."""
    data = Path(path).read_bytes()
    norm, n = normalise_swete_page(data)
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "normalised_sha256": hashlib.sha256(norm).hexdigest(), "csrf_tokens_blanked": n}


# ---------------------------------------------------------------------------------------------------
# Book names as printed by Swete
# ---------------------------------------------------------------------------------------------------

#: Printed abbreviation (normalised: lower case, no period, single spaces) -> Studio book slug.  ``None`` = a
#: book outside the Studio's 70 books.  '2 esdr' is special-cased (chapters xi-xxiii are Nehemiah).
BOOK_ABBREVIATIONS: Dict[str, Optional[str]] = {
    # Old Testament (Greek names and English ones)
    "gen": "genesis", "exod": "exodus", "ex": "exodus", "lev": "leviticus", "num": "numbers", "deut": "deuteronomy",
    "jos": "joshua", "josh": "joshua", "jud": "judges", "judg": "judges", "ruth": "ruth",
    "1 regn": "1-samuel", "2 regn": "2-samuel", "3 regn": "1-kings", "4 regn": "2-kings",
    "1 sam": "1-samuel", "2 sam": "2-samuel", "1 kings": "1-kings", "2 kings": "2-kings",
    "1 paral": "1-chronicles", "2 paral": "2-chronicles", "1 chron": "1-chronicles", "2 chron": "2-chronicles",
    "1 esdr": None, "2 esdr": "ezra", "ezra": "ezra", "neh": "nehemiah", "esth": "esther", "est": "esther",
    "1 macc": "1-maccabees", "2 macc": "2-maccabees", "job": "job", "ps": "psalms", "psalm": "psalms",
    "psalms": "psalms", "prov": "proverbs", "eccl": "ecclesiastes", "eccles": "ecclesiastes", "cant": "song-of-songs",
    "lam": "lamentations", "sap": "wisdom-of-solomon", "wisd": "wisdom-of-solomon", "sir": "sirach", "ecclus": "sirach",
    "isa": "isaiah", "jer": "jeremiah", "ezek": "ezekiel", "ezech": "ezekiel", "dan": "daniel", "hos": "hosea",
    "joel": "joel", "amos": "amos", "obad": "obadiah", "abd": "obadiah", "jon": "jonah", "jonah": "jonah",
    "mic": "micah", "nah": "nahum", "hab": "habakkuk", "zeph": "zephaniah", "soph": "zephaniah", "hagg": "haggai",
    "agg": "haggai", "zech": "zechariah", "zach": "zechariah", "mal": "malachi",
    "tob": None, "judith": None, "bar": None,
    # New Testament
    "mt": "matthew", "matt": "matthew", "mc": "mark", "mk": "mark", "mark": "mark", "lc": "luke", "lk": "luke",
    "luke": "luke", "jo": "john", "joh": "john", "john": "john", "acts": "acts", "rom": "romans",
    "1 cor": "1-corinthians", "2 cor": "2-corinthians", "gal": "galatians", "eph": "ephesians", "phil": "philippians",
    "col": "colossians", "1 thess": "1-thessalonians", "2 thess": "2-thessalonians", "1 tim": "1-timothy",
    "2 tim": "2-timothy", "tit": "titus", "philem": "philemon", "heb": "hebrews", "jas": "james", "james": "james",
    "1 pet": "1-peter", "1 peter": "1-peter", "2 pet": "2-peter", "2 peter": "2-peter", "1 jo": "1-john",
    "jude": "jude", "apoc": "revelation", "rev": "revelation",
}

#: Books with one chapter: a bare number is a verse of chapter 1 ("Jude 9").
SINGLE_CHAPTER_BOOKS = frozenset({"obadiah", "philemon", "2-john", "3-john", "jude"})

#: Swete's 2 Esdras = Ezra 1-10 + Nehemiah 1-13 (chapters xi-xxiii).
ESDRAS_B_NEHEMIAH_OFFSET = 10

_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
_ROMAN_RE = re.compile(r"^[ivxlcdm]+$")


def roman_to_int(s: str) -> int:
    """'xcvi' -> 96 (lower or upper case; subtractive pairs)."""
    t = str(s).strip().lower()
    if not t or not _ROMAN_RE.match(t):
        raise ValueError("not a roman numeral: %r" % s)
    total = 0
    for i, ch in enumerate(t):
        val = _ROMAN[ch]
        nxt = _ROMAN[t[i + 1]] if i + 1 < len(t) else 0
        total += -val if val < nxt else val
    return total


def _book_key(printed: str) -> str:
    return re.sub(r"\s+", " ", printed.replace(".", " ")).strip().lower()


def book_slug(printed: str) -> Tuple[Optional[str], bool]:
    """(slug or None, known) for a printed book abbreviation."""
    key = _book_key(printed)
    if key in BOOK_ABBREVIATIONS:
        return BOOK_ABBREVIATIONS[key], True
    return None, False


def _studio_book_chapter(printed_book_key: str, slug: Optional[str], chapter: int) -> Tuple[Optional[str], int, str]:
    """Studio (slug, chapter) of a printed book + chapter (2 Esdras xi-xxiii -> Nehemiah i-xiii)."""
    if printed_book_key == "2 esdr":
        if chapter > ESDRAS_B_NEHEMIAH_OFFSET:
            return "nehemiah", chapter - ESDRAS_B_NEHEMIAH_OFFSET, "2 Esdras %d = Nehemiah %d" % (
                chapter, chapter - ESDRAS_B_NEHEMIAH_OFFSET)
        return "ezra", chapter, "2 Esdras %d = Ezra %d" % (chapter, chapter)
    return slug, chapter, ""


# ---------------------------------------------------------------------------------------------------
# Spans (one printed reference)
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Span:
    """One printed reference, read as Swete printed it: ``book`` (slug, Studio numbering after the 2 Esdras
    conversion), ``chapter``, ``verse`` .. ``end`` (``end`` None for an open 'ff.'), ``part`` ('a' / 'b' half
    verse), ``printed`` (the item as printed, with its book when printed)."""

    book: Optional[str]
    chapter: int
    verse: int
    end: Optional[int]
    suffix: str = ""            # '', 'f.', 'ff.', 'range'
    part: str = ""              # '', 'a', 'b'
    end_chapter: Optional[int] = None
    printed: str = ""
    printed_book: str = ""
    note: str = ""

    def verses(self, ff_span: int = FF_SPAN) -> List[Tuple[int, int]]:
        """(chapter, verse) of the span; an open 'ff.' covers ``ff_span`` following verses (heuristic)."""
        if self.end_chapter is not None and self.end_chapter != self.chapter:
            out = [(self.chapter, v) for v in range(self.verse, self.verse + 40)]
            out += [(self.end_chapter, v) for v in range(1, (self.end or 1) + 1)]
            return out
        end = self.end if self.end is not None else self.verse + ff_span
        return [(self.chapter, v) for v in range(self.verse, max(end, self.verse) + 1)]

    def label(self) -> str:
        if self.book is None:
            return self.printed
        tail = ""
        if self.suffix == "ff.":
            tail = "ff."
        elif self.end_chapter is not None and self.end_chapter != self.chapter:
            tail = "-%d:%d" % (self.end_chapter, self.end or 0)
        elif self.end is not None and self.end != self.verse:
            tail = "-%d" % self.end
        return "%s %d:%d%s%s" % (self.book, self.chapter, self.verse, self.part, tail)

    def to_dict(self) -> Dict[str, Any]:
        d = {"book": self.book, "chapter": self.chapter, "verse": self.verse, "end": self.end}
        if self.end_chapter is not None:
            d["end_chapter"] = self.end_chapter
        if self.suffix:
            d["suffix"] = self.suffix
        if self.part:
            d["part"] = self.part
        d["printed"] = self.printed
        if self.printed_book:
            d["printed_book"] = self.printed_book
        if self.note:
            d["note"] = self.note
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Span":
        return cls(d.get("book"), int(d["chapter"]), int(d["verse"]), None if d.get("end") is None else int(d["end"]),
                   str(d.get("suffix", "")), str(d.get("part", "")),
                   None if d.get("end_chapter") is None else int(d["end_chapter"]), str(d.get("printed", "")),
                   str(d.get("printed_book", "")), str(d.get("note", "")))


_BOOK_PAT = r"(?:[1-4]\s+)?[A-Z][a-z]+\.?"
_ITEM_RE = re.compile(
    r"^\s*(?:(?P<book>%s)\s*)?"
    r"(?:(?P<chap>[ivxlc]+|\d{1,3})\.\s*(?=\d))?"
    r"(?P<v1>\d{1,3})\s*(?P<p1>[ab](?![a-z]))?\s*(?P<stray>\.)?\s*"
    r"(?:(?P<ff>ff?\.?)|[—–-]\s*(?:(?P<chap2>[ivxlc]+)\.\s*)?(?P<v2>\d{1,3})\s*(?P<p2>[ab](?![a-z]))?)?"
    r"\s*(?P<etc>etc\.?)?\s*$" % _BOOK_PAT)
_PAREN_RE = re.compile(r"\(([^()]*)\)")


class ItemContext:
    """Book / chapter carried from item to item (and row to row) while a cell is read."""

    def __init__(self, book_printed: str = "", chapter: Optional[int] = None) -> None:
        self.book_printed = book_printed
        self.chapter = chapter

    def copy(self) -> "ItemContext":
        return ItemContext(self.book_printed, self.chapter)


def parse_items(text: str, ctx: ItemContext, notes: List[str]) -> List[Span]:
    """Parse a comma-separated run of printed references ('xix. 4, Mc. x. 6').  ``ctx`` is updated in place
    (book and chapter carry to the next item); unreadable items are reported in ``notes`` and skipped."""
    out: List[Span] = []
    raw_items = text.split(",")
    for raw in raw_items:
        item = raw.strip()
        if not item:
            if raw_items and len(raw_items) > 1:
                notes.append("empty item between commas ignored (printed ',,')")
            continue
        m = _ITEM_RE.match(item)
        if not m:
            notes.append("unreadable reference item %r skipped" % item)
            continue
        book_printed = m.group("book")
        if book_printed:
            slug, known = book_slug(book_printed)
            if not known:
                notes.append("unknown book abbreviation %r in %r" % (book_printed, item))
                continue
            ctx.book_printed = book_printed.strip()
            ctx.chapter = None
        if not ctx.book_printed:
            notes.append("no book for item %r" % item)
            continue
        key = _book_key(ctx.book_printed)
        slug = BOOK_ABBREVIATIONS.get(key)
        chap_s = m.group("chap")
        if chap_s:
            if chap_s.isdigit():
                chapter = int(chap_s)
                notes.append("arabic chapter numeral %r read as a chapter (printed %r)" % (chap_s, item))
            else:
                chapter = roman_to_int(chap_s)
            ctx.chapter = chapter
        elif ctx.chapter is None:
            if slug in SINGLE_CHAPTER_BOOKS:
                ctx.chapter = 1
            else:
                notes.append("no chapter for item %r" % item)
                continue
        if m.group("stray"):
            notes.append("stray period after the verse number ignored (printed %r)" % item)
        v1 = int(m.group("v1"))
        studio_slug, chapter, conv = _studio_book_chapter(key, slug, int(ctx.chapter))
        end: Optional[int] = v1
        end_chapter = None
        suffix = ""
        if m.group("ff"):
            ff = m.group("ff").rstrip(".")
            suffix = "ff." if ff == "ff" else "f."
            end = None if suffix == "ff." else v1 + 1
        elif m.group("v2"):
            suffix = "range"
            end = int(m.group("v2"))
            if m.group("chap2"):
                c2 = roman_to_int(m.group("chap2"))
                _s2, end_chapter, _c = _studio_book_chapter(key, slug, c2)
                ctx.chapter = c2
        note_parts = [conv] if conv else []
        if m.group("etc"):
            note_parts.append("'etc.' printed after the reference")
        part = m.group("p1") or ""
        out.append(Span(studio_slug, chapter, v1, end, suffix, part, end_chapter, item,
                        ctx.book_printed if book_printed else "", "; ".join(note_parts)))
    return out


def _split_parens(text: str) -> Tuple[str, List[str]]:
    groups = _PAREN_RE.findall(text)
    rest = _PAREN_RE.sub(" ", text)
    return re.sub(r"\s+", " ", rest).strip(), [g.strip() for g in groups]


def parse_cell(text: str, ctx: ItemContext, notes: List[str]) -> Dict[str, Any]:
    """A reference cell: primary spans, alternates (parenthesised passages, '(cf. ...)'), composite parts
    ('a + b'), other-numbering notes ('(17)', '(xli.)'), a query '(?)'."""
    out: Dict[str, Any] = {"spans": [], "alternates": [], "composite": False, "other_numbering": [],
                           "query": False, "cf": []}
    main, groups = _split_parens(text)
    if "?" in main:
        out["query"] = True
        main = main.replace("?", " ").strip()
    alt_ctx_base = None
    pieces = [p.strip() for p in main.split("+")]
    if len(pieces) > 1:
        out["composite"] = True
    for piece in pieces:
        if not piece:
            continue
        spans = parse_items(piece, ctx, notes)
        out["spans"].extend(spans)
    alt_ctx_base = ctx.copy()
    for g in groups:
        g2 = g.strip()
        if g2 in ("?", ""):
            out["query"] = out["query"] or g2 == "?"
            continue
        if re.fullmatch(r"\d{1,3}", g2) or re.fullmatch(r"[ivxlc]+\.", g2):
            out["other_numbering"].append(g2)
            continue
        cf = False
        if g2.lower().startswith("cf."):
            cf = True
            g2 = g2[3:].strip()
        actx = alt_ctx_base.copy()
        actx.chapter = None
        spans = []
        for piece in [p.strip() for p in g2.split("+")]:
            spans.extend(parse_items(piece, actx, notes))
        (out["cf"] if cf else out["alternates"]).extend(spans)
    return out


# ---------------------------------------------------------------------------------------------------
# HTML reading
# ---------------------------------------------------------------------------------------------------

class _PageParser(HTMLParser):
    """Collects, in document order, paragraphs (text), page markers and tables (rows of cells with rowspan /
    colspan expanded) of the CCEL page.  Footnote markers and footnote bodies are skipped."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: List[Tuple[str, Any]] = []
        self._skip = 0
        self._skip_stack: List[str] = []
        self._buf: List[str] = []
        self._table: Optional[Dict[str, Any]] = None
        self._row: Optional[List[Dict[str, Any]]] = None
        self._cell: Optional[Dict[str, Any]] = None
        self._pending_rowspans: Dict[int, Tuple[int, Dict[str, Any]]] = {}
        self._page_marker = False

    # skipping: scripts, styles, footnote markers (<sup class="Note">) and bodies (<span class="mnote">)
    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        cls = a.get("class", "")
        if self._skip:
            if tag == self._skip_stack[-1]:
                self._skip += 1
            return
        if tag in ("script", "style") or (tag == "sup" and "Note" in cls.split()) or (tag == "span" and "mnote" in cls.split()):
            self._skip = 1
            self._skip_stack.append(tag)
            return
        if tag == "span" and "pb" in cls.split():
            m = re.search(r"Page_(\d+)", a.get("id", ""))
            if m:
                self._flush()
                self.events.append(("page", int(m.group(1))))
                self._page_marker = True
            return
        if tag == "table":
            self._flush()
            self._table = {"id": a.get("id", ""), "class": cls, "rows": []}
            self._pending_rowspans = {}
        elif tag == "tr" and self._table is not None:
            self._row = []
            self._row_id = a.get("id", "")
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"text": [], "rowspan": int(a.get("rowspan") or 1), "colspan": int(a.get("colspan") or 1)}
        elif tag in ("p", "div", "br", "h1", "h2", "h3", "h4"):
            if self._cell is not None:
                self._cell["text"].append(" ")
            else:
                self._flush()

    def handle_endtag(self, tag: str) -> None:
        if self._skip:
            if tag == self._skip_stack[-1]:
                self._skip -= 1
                if not self._skip:
                    self._skip_stack.pop()
            return
        if tag == "span" and self._page_marker:
            self._page_marker = False
            return
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._cell["value"] = re.sub(r"\s+", " ", "".join(self._cell["text"])).strip()
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            self._table["rows"].append({"id": getattr(self, "_row_id", ""), "cells": self._expand(self._row)})
            self._row = None
        elif tag == "table" and self._table is not None:
            self.events.append(("table", self._table))
            self._table = None
        elif tag in ("p", "div", "h1", "h2", "h3", "h4") and self._cell is None:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip or self._page_marker:
            return
        if self._cell is not None:
            self._cell["text"].append(data)
        elif self._table is None:
            self._buf.append(data)

    def _flush(self) -> None:
        t = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        if t:
            self.events.append(("text", t))
        self._buf = []

    def _expand(self, cells: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Place the row's cells into columns, filling columns still covered by an earlier rowspan."""
        out: List[Dict[str, Any]] = []
        col = 0
        queue = list(cells)
        while queue or col in self._pending_rowspans:
            if col in self._pending_rowspans:
                left, cell = self._pending_rowspans[col]
                out.append({"value": cell["value"], "spanned": True})
                if left <= 1:
                    del self._pending_rowspans[col]
                else:
                    self._pending_rowspans[col] = (left - 1, cell)
                col += 1
                continue
            cell = queue.pop(0)
            for _k in range(cell["colspan"]):
                out.append({"value": cell["value"], "spanned": False})
                if cell["rowspan"] > 1:
                    self._pending_rowspans[col] = (cell["rowspan"] - 1, cell)
                col += 1
        return out

    def close(self) -> None:
        super().close()
        self._flush()


def _file_sha256(path: Union[str, Path]) -> Tuple[str, int]:
    data = Path(path).read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def _section_tables(events: Sequence[Tuple[str, Any]]
                    ) -> Tuple[List[Tuple[Dict[str, Any], int]], List[Tuple[Dict[str, Any], int, str]]]:
    """(ot_order tables with their page, nt_order tables with page and section title)."""
    ot: List[Tuple[Dict[str, Any], int]] = []
    nt: List[Tuple[Dict[str, Any], int, str]] = []
    page = 0
    state = "before"
    section = ""
    for kind, val in events:
        if kind == "page":
            page = int(val)
            continue
        if kind == "text":
            t = str(val)
            if t.startswith("Table of O. T. passages quoted in the N. T."):
                state = "ot"
            elif state == "ot" and t.startswith("Thus upon a rough estimate"):
                state = "between"
            elif re.match(r"^\(\d\) Quotations in ", t) and state in ("between", "nt"):
                state = "nt"
                section = re.sub(r"^\(\d\)\s*", "", t).rstrip(".")
            elif state == "nt" and t.startswith("Some interesting results"):
                state = "after"
            continue
        if kind == "table":
            if state == "ot":
                ot.append((val, page))
            elif state == "nt":
                nt.append((val, page, section))
    return ot, nt


def _cell_values(row: Mapping[str, Any]) -> List[Tuple[str, bool]]:
    return [(c["value"], bool(c.get("spanned"))) for c in row["cells"]]


def _span_list(spans: Iterable[Span]) -> List[Dict[str, Any]]:
    return [s.to_dict() for s in spans]


def _parse_ot_order(tables: Sequence[Tuple[Dict[str, Any], int]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    ot_book = ""
    ot_ctx = ItemContext()
    nt_book = ""
    nt_ctx = ItemContext()
    for t_index, (table, page) in enumerate(tables, start=1):
        for r in table["rows"]:
            cells = _cell_values(r)
            vals = [v for v, _s in cells]
            notes: List[str] = []
            if len(vals) == 3:                      # the OT book cell is absent (no rowspan): continuation
                vals = [""] + vals
                notes.append("row has three cells: book column read as a continuation")
            if len(vals) != 4:
                rows.append({"group": "ot_order", "table": t_index, "table_id": table["id"], "tr_id": r["id"],
                             "page": page, "cells": vals, "error": "expected 4 cells, got %d" % len(vals)})
                continue
            ot_b, ot_ref, nt_b, nt_ref = vals
            if ot_b and ot_b != ot_book:
                ot_book = ot_b
                ot_ctx = ItemContext(ot_b, None)
            else:
                ot_ctx.book_printed = ot_book
            if nt_b:
                nt_ctx = ItemContext(nt_b, None)
                nt_book = nt_b
            else:
                nt_ctx.book_printed = nt_book
            ot_cell = parse_cell(ot_ref, ot_ctx, notes)
            nt_cell = parse_cell(nt_ref, nt_ctx, notes)
            # the next row's continuation reads the chapter of the last primary item
            if ot_cell["spans"]:
                last = ot_cell["spans"][-1]
                ot_ctx.book_printed = ot_book
                ot_ctx.chapter = _printed_chapter(ot_book, last)
            nt_ctx.book_printed = nt_book
            nt_ctx.chapter = _last_chapter_of_book(nt_cell["spans"], nt_book, nt_ctx.chapter)
            rows.append({
                "group": "ot_order", "table": t_index, "table_id": table["id"], "tr_id": r["id"], "page": page,
                "printed": {"ot_book": ot_b, "ot": ot_ref, "nt_book": nt_b, "nt": nt_ref},
                "ot_book_carried": (not ot_b) or bool(cells and cells[0][1]),
                "nt_book_carried": not bool(nt_b),
                "ot": _span_list(ot_cell["spans"]), "ot_alternates": _span_list(ot_cell["alternates"]),
                "ot_cf": _span_list(ot_cell["cf"]), "ot_composite": ot_cell["composite"],
                "ot_other_numbering": ot_cell["other_numbering"],
                "nt": _span_list(nt_cell["spans"]), "nt_alternates": _span_list(nt_cell["alternates"]),
                "query": bool(ot_cell["query"] or nt_cell["query"]),
                "normalisations": notes,
            })
    return rows


def _printed_chapter(book_printed: str, span: Span) -> int:
    """The chapter as printed (undo the 2 Esdras -> Nehemiah conversion for carrying)."""
    if _book_key(book_printed) == "2 esdr" and span.book == "nehemiah":
        return span.chapter + ESDRAS_B_NEHEMIAH_OFFSET
    return span.end_chapter if span.end_chapter is not None else span.chapter


def _last_chapter_of_book(spans: Sequence[Span], book_printed: str, default: Optional[int]) -> Optional[int]:
    slug = BOOK_ABBREVIATIONS.get(_book_key(book_printed)) if book_printed else None
    for s in reversed(list(spans)):
        if s.book == slug:
            return s.end_chapter if s.end_chapter is not None else s.chapter
    return default


def _parse_nt_order(tables: Sequence[Tuple[Dict[str, Any], int, str]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    prev_section = None
    for t_index, (table, page, section) in enumerate(tables, start=1):
        if section != prev_section:
            nt_book = ""
            nt_ctx = ItemContext()
            ot_ctx = ItemContext()
            syn_ctx = {"Mt.": ItemContext("Mt."), "Mc.": ItemContext("Mc."), "Lc.": ItemContext("Lc.")}
            prev_section = section
        for r in table["rows"]:
            vals = [v for v, _s in _cell_values(r)]
            notes: List[str] = []
            if "O.T." in vals and "Mt." in vals:
                continue                                    # header row of the Synoptic table
            if "Synoptic" in section:
                if len(vals) != 7:
                    rows.append({"group": "nt_order", "section": section, "table": t_index, "table_id": table["id"],
                                 "tr_id": r["id"], "page": page, "cells": vals,
                                 "error": "expected 7 cells, got %d" % len(vals)})
                    continue
                nt_spans: List[Span] = []
                nt_alts: List[Span] = []
                printed_nt = []
                for (name, ci, vi) in (("Mt.", 0, 1), ("Mc.", 2, 3), ("Lc.", 4, 5)):
                    ch_s, v_s = vals[ci], vals[vi]
                    if ch_s:
                        syn_ctx[name].chapter = roman_to_int(ch_s.rstrip(". "))
                    if not v_s:
                        continue
                    printed_nt.append("%s %s%s" % (name, (ch_s + " ") if ch_s else "", v_s))
                    cell = parse_cell(v_s, syn_ctx[name], notes)
                    nt_spans.extend(cell["spans"])
                    nt_alts.extend(cell["alternates"])
                ot_text = vals[6]
                nt_printed = "; ".join(printed_nt)
                nt_book_p = ""
            else:
                if len(vals) != 4:
                    rows.append({"group": "nt_order", "section": section, "table": t_index, "table_id": table["id"],
                                 "tr_id": r["id"], "page": page, "cells": vals,
                                 "error": "expected 4 cells, got %d" % len(vals)})
                    continue
                nb, nref, ob, oref = vals
                if nb:
                    nt_book = nb
                    nt_ctx = ItemContext(nb, None)
                else:
                    nt_ctx.book_printed = nt_book
                cell = parse_cell(nref, nt_ctx, notes)
                nt_spans, nt_alts = cell["spans"], cell["alternates"]
                nt_ctx.chapter = _last_chapter_of_book(nt_spans, nt_book, nt_ctx.chapter)
                ot_text = (ob + " " + oref).strip() if ob else oref
                if ob:
                    ot_ctx = ItemContext("", None)
                nt_printed = nref
                nt_book_p = nb
            ocell = parse_cell(ot_text, ot_ctx, notes)
            if ocell["spans"]:
                ot_ctx.chapter = _printed_chapter(ot_ctx.book_printed, ocell["spans"][-1])
            rows.append({
                "group": "nt_order", "section": section, "table": t_index, "table_id": table["id"], "tr_id": r["id"],
                "page": page, "printed": {"nt_book": nt_book_p, "nt": nt_printed, "ot": ot_text},
                "nt": _span_list(nt_spans), "nt_alternates": _span_list(nt_alts),
                "ot": _span_list(ocell["spans"]), "ot_alternates": _span_list(ocell["alternates"]),
                "ot_cf": _span_list(ocell["cf"]), "ot_composite": ocell["composite"],
                "ot_other_numbering": ocell["other_numbering"], "query": bool(ocell["query"]),
                "normalisations": notes,
            })
    return rows


def _row_checks(row: Mapping[str, Any]) -> List[str]:
    """Printed NT references with no verse in the Studio Greek NT (whose numbering is the standard one), e.g. a
    chapter carried from the previous row where Swete or the transcription dropped one.  Reported, not fixed;
    Old Testament numbering differences are left to ``check_numbering``."""
    out: List[str] = []
    for key in ("nt", "nt_alternates"):
        for d in row.get(key, []):
            sp = Span.from_dict(d)
            if sp.book and not any(vf.studio_greek_has(sp.book, c, v) for c, v in sp.verses()):
                out.append("printed NT reference %r read as %s: no such verse in the Studio Greek"
                           % (sp.printed, sp.label()))
    return out


_PINNED = object()     # default of the keyword-only checks of parse_swete_html: "the pinned value"


def _shape_of(data: Mapping[str, Any]) -> Dict[str, int]:
    c = data["counts"]
    return {"ot_order_tables": c["ot_order_tables"], "nt_order_tables": c["nt_order_tables"],
            "ot_order_rows": c["ot_order"]["rows"], "nt_order_rows": c["nt_order"]["rows"],
            "rows": len(data["rows"]), "pairs": len(data["pairs"]),
            "rows_with_errors": c["ot_order"]["rows_with_errors"] + c["nt_order"]["rows_with_errors"]}


def parse_swete_html(path: Union[str, Path], expected_sha256: Optional[str] = None,
                     expected_ot_rows: Optional[int] = EXPECTED_OT_ORDER_ROWS, *,
                     expected_normalised_sha256: Any = _PINNED, expected_shape: Any = _PINNED,
                     strict: bool = False) -> Dict[str, Any]:
    """Parse a local copy of the CCEL page into the vendored-table structure (``load_swete_table`` reads it).

    Integrity checks (Codex QA, fourth batch), each a ``SweteSourceWarning`` subclass:

    * raw digest: the file's sha256 against ``expected_sha256`` (default: the pinned archived copy,
      ``SWETE_SOURCE['sha256']``) -> ``SweteDigestWarning`` and ``source.sha256_matches`` False.  A freshly
      saved CCEL page always differs here (per-request CSRF token): recorded, never an error;
    * normalised digest: sha256 after ``normalise_swete_page`` (exactly the CSRF meta token value blanked)
      against ``expected_normalised_sha256`` (default: the pin ``SWETE_SOURCE['normalised_sha256']`` when the
      page is checked against the pinned source, i.e. no ``expected_sha256`` is given; None skips) ->
      ``SweteContentWarning`` (the page differs in more than the token);
    * shape: ``expected_shape`` (default: ``EXPECTED_SHAPE`` when checked against the pinned source; None
      skips; a mapping checks those keys), ``expected_ot_rows`` (None skips) and any row that failed to parse
      (always) -> ``SweteShapeWarning`` (one per difference).

    ``strict=True`` raises ``SweteSourceError`` instead of warning for a content or shape problem (a raw-digest
    difference still only warns).  ``source`` records ``parsed_sha256`` / ``parsed_bytes`` / ``sha256_matches``
    and ``parsed_normalised_sha256`` / ``normalised_sha256_matches``; for a fresh copy that differs only in
    the token, only ``parsed_sha256`` and ``sha256_matches`` differ from the vendored file.
    """
    name = Path(path).name
    dig = swete_page_digests(path)
    sha, size = dig["sha256"], dig["bytes"]
    pinned_source = expected_sha256 is None
    want = expected_sha256 or SWETE_SOURCE["sha256"]
    if expected_normalised_sha256 is _PINNED:
        expected_normalised_sha256 = SWETE_SOURCE["normalised_sha256"] if pinned_source else None
    if expected_shape is _PINNED:
        expected_shape = EXPECTED_SHAPE if pinned_source else None
    problems: List[Tuple[type, str]] = []
    if sha != want:
        warnings.warn("Swete page %s has sha256 %s, expected %s (raw digest; a freshly saved CCEL page differs in "
                      "its per-request CSRF token): re-check the parsed rows" % (name, sha, want),
                      SweteDigestWarning, stacklevel=2)
    if expected_normalised_sha256 is not None and dig["normalised_sha256"] != expected_normalised_sha256:
        problems.append((SweteContentWarning,
                         "Swete page %s: normalised sha256 %s (%d CSRF token(s) blanked), expected %s: the page "
                         "differs from the archived copy in more than the CSRF token"
                         % (name, dig["normalised_sha256"], dig["csrf_tokens_blanked"], expected_normalised_sha256)))
    parser = _PageParser()
    parser.feed(Path(path).read_text(encoding="utf-8"))
    parser.close()
    ot_tables, nt_tables = _section_tables(parser.events)
    ot_rows = _parse_ot_order(ot_tables)
    nt_rows = _parse_nt_order(nt_tables)
    for i, r in enumerate(ot_rows, start=1):
        r["row"] = "ot-%03d" % i
    for i, r in enumerate(nt_rows, start=1):
        r["row"] = "nt-%03d" % i
    for r in ot_rows + nt_rows:
        r["checks"] = _row_checks(r)
    source = dict(SWETE_SOURCE)
    source.update({"parsed_sha256": sha, "parsed_bytes": size, "sha256_matches": sha == SWETE_SOURCE["sha256"],
                   "parsed_normalised_sha256": dig["normalised_sha256"],
                   "normalised_sha256_matches": dig["normalised_sha256"] == SWETE_SOURCE["normalised_sha256"]})
    data = {
        "schema": SCHEMA, "parser_version": PARSER_VERSION, "label": LABEL, "source": source,
        "counts": {},
        "rows": ot_rows + nt_rows,
    }
    data["counts"] = _counts(data["rows"], len(ot_tables), len(nt_tables))
    data["pairs"] = [p.to_compact() for p in _pairs_of_rows(data["rows"])]
    shape = _shape_of(data)
    if expected_ot_rows is not None and len(ot_rows) != expected_ot_rows:
        problems.append((SweteShapeWarning, "Swete page %s: %d rows in the Old Testament order tables, expected %d"
                         % (name, len(ot_rows), expected_ot_rows)))
    for key, want_n in (expected_shape or {}).items():
        if key == "ot_order_rows" and expected_ot_rows is not None:
            continue                                  # reported above
        if shape.get(key) != want_n:
            problems.append((SweteShapeWarning, "Swete page %s: %s = %s, expected %s" % (name, key, shape.get(key), want_n)))
    if shape["rows_with_errors"] and "rows_with_errors" not in (expected_shape or {}):
        problems.append((SweteShapeWarning, "Swete page %s: %d row(s) failed to parse (%s)" % (
            name, shape["rows_with_errors"], ", ".join(r["row"] for r in data["rows"] if r.get("error")))))
    if problems and strict:
        raise SweteSourceError("; ".join(msg for _cls, msg in problems))
    for cls, msg in problems:
        warnings.warn(msg, cls, stacklevel=2)
    return data


# ---------------------------------------------------------------------------------------------------
# Pairs and the loaded table
# ---------------------------------------------------------------------------------------------------

ROLE_PRIMARY = "primary"            # the row's printed OT passage
ROLE_ALTERNATE = "alternate"        # a parenthesised alternate / parallel OT passage
ROLE_CF = "cf"                      # '(cf. ...)'
ROLE_NT_ALTERNATE = "nt_alternate"  # a parenthesised NT parallel ('Heb. v. 6 (vii. 17, 21)')
PAIRING_PRINTED = "printed"                 # one side of the row has a single span: the pairing is what is printed
PAIRING_CROSS = "cross_product_of_row"      # several OT and several NT spans in one row: Swete does not print
                                            # which goes with which, so every combination is listed


@dataclass(frozen=True)
class SwetePair:
    """One (NT span, OT span) pair of a Swete row."""

    row: str
    group: str
    role: str
    nt: Span
    ot: Span
    query: bool = False
    composite: bool = False
    pairing: str = PAIRING_PRINTED

    def to_compact(self) -> Dict[str, Any]:
        d = {"row": self.row, "group": self.group, "role": self.role, "nt": self.nt.label(), "ot": self.ot.label()}
        if self.query:
            d["query"] = True
        if self.composite:
            d["composite"] = True
        if self.pairing != PAIRING_PRINTED:
            d["pairing"] = self.pairing
        return d


def _pairs_of_rows(rows: Sequence[Mapping[str, Any]]) -> List[SwetePair]:
    out: List[SwetePair] = []
    for r in rows:
        if r.get("error"):
            continue
        nts = [Span.from_dict(x) for x in r.get("nt", [])]
        nt_alts = [Span.from_dict(x) for x in r.get("nt_alternates", [])]
        ots = [Span.from_dict(x) for x in r.get("ot", [])]
        alts = [Span.from_dict(x) for x in r.get("ot_alternates", [])]
        cfs = [Span.from_dict(x) for x in r.get("ot_cf", [])]
        q, comp = bool(r.get("query")), bool(r.get("ot_composite"))
        pr = PAIRING_CROSS if (len(nts) + len(nt_alts) > 1 and len(ots) > 1 and not comp) else PAIRING_PRINTED
        for n in nts:
            for o in ots:
                out.append(SwetePair(r["row"], r["group"], ROLE_PRIMARY, n, o, q, comp, pr))
            for o in alts:
                out.append(SwetePair(r["row"], r["group"], ROLE_ALTERNATE, n, o, q, comp, pr))
            for o in cfs:
                out.append(SwetePair(r["row"], r["group"], ROLE_CF, n, o, q, comp, pr))
        for n in nt_alts:
            for o in ots:
                out.append(SwetePair(r["row"], r["group"], ROLE_NT_ALTERNATE, n, o, q, comp, pr))
    return out


def _counts(rows: Sequence[Mapping[str, Any]], n_ot_tables: int, n_nt_tables: int) -> Dict[str, Any]:
    pairs = _pairs_of_rows(rows)
    c: Dict[str, Any] = {"ot_order_tables": n_ot_tables, "nt_order_tables": n_nt_tables}
    for g in ("ot_order", "nt_order"):
        rs = [r for r in rows if r["group"] == g]
        c[g] = {
            "rows": len(rs),
            "rows_with_errors": sum(1 for r in rs if r.get("error")),
            "rows_per_table": dict(sorted(Counter(r["table"] for r in rs).items())),
            "rows_with_alternates": sum(1 for r in rs if r.get("ot_alternates")),
            "rows_with_query": sum(1 for r in rs if r.get("query")),
            "rows_with_normalisations": sum(1 for r in rs if r.get("normalisations")),
            "rows_with_checks": sum(1 for r in rs if r.get("checks")),
            "ot_spans": sum(len(r.get("ot", [])) for r in rs),
            "ot_alternate_spans": sum(len(r.get("ot_alternates", [])) for r in rs),
            "nt_spans": sum(len(r.get("nt", [])) for r in rs),
            "pairs": dict(sorted(Counter(p.role for p in pairs if p.group == g).items())),
            "rows_cross_product_pairing": len({p.row for p in pairs if p.group == g and p.pairing == PAIRING_CROSS}),
        }
    return c


class SweteTable:
    """The parsed Swete table: ``rows`` (dicts as vendored), ``pairs`` (``SwetePair``), ``source``, ``counts``."""

    def __init__(self, data: Mapping[str, Any]) -> None:
        if data.get("schema") != SCHEMA:
            raise ValueError("not a Swete quotation table (schema %r)" % data.get("schema"))
        self.data = dict(data)
        self.rows: List[Dict[str, Any]] = list(data.get("rows", []))
        self.source: Dict[str, Any] = dict(data.get("source", {}))
        self.counts: Dict[str, Any] = dict(data.get("counts", {}))
        self.parser_version = str(data.get("parser_version", ""))
        self.pairs: List[SwetePair] = _pairs_of_rows(self.rows)
        self._by_nt: Dict[Tuple[str, int, int], List[SwetePair]] = defaultdict(list)
        for p in self.pairs:
            if p.nt.book is None:
                continue
            for (c, v) in p.nt.verses():
                self._by_nt[(p.nt.book, c, v)].append(p)

    def rows_of(self, group: str) -> List[Dict[str, Any]]:
        return [r for r in self.rows if r["group"] == group]

    def pairs_for_nt(self, book: str, chapter: int, verse: int) -> List[SwetePair]:
        """Swete pairs whose NT span covers the verse (an open 'ff.' covers ``FF_SPAN`` more verses)."""
        return list(self._by_nt.get((book, int(chapter), int(verse)), ()))

    def nt_books(self) -> List[str]:
        return sorted({p.nt.book for p in self.pairs if p.nt.book}, key=lambda s: book_info(s).order)

    def to_dict(self) -> Dict[str, Any]:
        return json.loads(json.dumps(self.data, ensure_ascii=False))


def load_swete_table(path: Optional[Union[str, Path]] = None) -> SweteTable:
    """The vendored Swete table (``vendored/swete_nt_quotations.json``), or a JSON written by
    ``write_swete_json``, or — when ``path`` ends in ``.html`` / ``.htm`` — a local copy of the CCEL page parsed on
    the fly (``parse_swete_html``, which warns when its sha256 differs)."""
    p = Path(path) if path is not None else VENDORED_PATH
    if p.suffix.lower() in (".html", ".htm"):
        return SweteTable(parse_swete_html(p))
    return SweteTable(json.loads(p.read_text(encoding="utf-8")))


def dump_swete_json(data: Mapping[str, Any]) -> str:
    """Stable JSON text of a parsed table: header keys indented, one line per row and per pair (diff-friendly)."""
    def one(x: Any) -> str:
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    lines = ["{"]
    keys = [k for k in data if k not in ("rows", "pairs")]
    for k in keys:
        lines.append(" %s: %s," % (json.dumps(k), json.dumps(data[k], ensure_ascii=False, indent=None)))
    for k in ("rows", "pairs"):
        items = list(data.get(k, []))
        lines.append(" %s: [" % json.dumps(k))
        for i, x in enumerate(items):
            lines.append("  %s%s" % (one(x), "," if i + 1 < len(items) else ""))
        lines.append(" ]%s" % ("," if k == "rows" else ""))
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_swete_json(data: Mapping[str, Any], path: Union[str, Path]) -> Path:
    """Write a parsed table (``parse_swete_html``) to an explicit path (``dump_swete_json``).  Written as bytes,
    so the line ends are ``\\n`` on every platform (text mode would write CR LF on Windows and change the
    table's sha256)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(dump_swete_json(data).encode("utf-8"))
    return p


# ---------------------------------------------------------------------------------------------------
# Numbering: Studio Greek -> Saints -> MT / Latin
# ---------------------------------------------------------------------------------------------------

REASON_NOT_IN_STUDIO_GREEK = "printed_ref_not_in_studio_greek"
REASON_NO_SAINTS = "no_saints_counterpart"
REASON_BOOK_OUTSIDE = "book_not_in_studio"


def _lang_summary(m: Any) -> Dict[str, Any]:
    d = m.to_dict()
    return {"refs": d["refs"], "cardinality": d["cardinality"], "status": d["status"], "reason": d["reason"],
            "shared": d["shared"]}


@lru_cache(maxsize=8192)
def _map_ref_cached(book: str, chapter: int, verse: int) -> str:
    if book is None or not is_canon_book(book):
        return json.dumps({"book": book, "chapter": chapter, "verse": verse, "status": STATUS_MISSING_DATA,
                           "reason": REASON_BOOK_OUTSIDE, "in_studio_greek": False, "saints": []})
    slug = book_info(book).slug
    out: Dict[str, Any] = {"book": slug, "chapter": chapter, "verse": verse,
                           "label": "greek %s %d:%d" % (slug, chapter, verse),
                           "in_studio_greek": bool(vf.studio_greek_has(slug, chapter, verse)), "saints": []}
    if not out["in_studio_greek"]:
        out.update(status=STATUS_UNCERTAIN, reason=REASON_NOT_IN_STUDIO_GREEK)
        return json.dumps(out)
    targets = [(int(c), int(v)) for c, v in vf.to_saints("greek", slug, chapter, verse)]
    for sc, sv in targets:
        row = mapping.saints_row(slug, sc, sv)
        out["saints"].append({"ref": [sc, sv], "anchor": row.anchor,
                              "greek": _lang_summary(row["greek"]), "hebrew": _lang_summary(row["hebrew"]),
                              "latin": _lang_summary(row["latin"])})
    if not targets:
        out.update(status=STATUS_MISSING_MATERIAL, reason=REASON_NO_SAINTS)
    elif len(targets) > 1:
        out.update(status=STATUS_UNCERTAIN, reason=mapping.REASON_SHARED)
    else:
        g = out["saints"][0]["greek"]
        out.update(status=g["status"], reason=g["reason"])
    return json.dumps(out)


def map_ref(book: Optional[str], chapter: int, verse: int) -> Dict[str, Any]:
    """A Studio Greek reference (OT: Swete numbering; NT) and its Saints.Bible verse(s) (0 / 1 / many), each with
    the MT and Latin refs of ``mapping.saints_row`` (refs, cardinality, status, reason, shared targets).

    ``status``: the Greek mapping's status; ``uncertain_alignment`` / ``printed_ref_not_in_studio_greek`` when the
    Studio Greek has no such verse (a numbering difference: never re-mapped here), ``missing_material`` /
    ``no_saints_counterpart`` when the verse has no Saints verse, ``missing_data`` / ``book_not_in_studio`` for a
    book outside the 70 (1 Esdras)."""
    return json.loads(_map_ref_cached(book, int(chapter), int(verse)))


map_ot_ref = map_ref
map_nt_ref = map_ref


# ---------------------------------------------------------------------------------------------------
# Greek tokens
# ---------------------------------------------------------------------------------------------------

_GREEK_WORD_RE = re.compile("[Ͱ-ͳͶ-ͽͿ-ΆΈ-Ͽἀ-῿̀-ͯ]+")
_SEGMENT_PUNCT = ("·", "·", ":", ";")


@dataclass(frozen=True)
class Tok:
    surface: str
    bare: str
    start: int
    end: int


def greek_tokens(text: str) -> List[Tok]:
    """Word tokens of a Greek text with their bare key (``lemmatize.greek_bare``) and character offsets in the
    NFC text.  Tokens whose bare key is empty (stray marks) are dropped."""
    t = unicodedata.normalize("NFC", text or "")
    out: List[Tok] = []
    for m in _GREEK_WORD_RE.finditer(t):
        bare = greek_bare(m.group(0))
        bare = "".join(ch for ch in bare if "α" <= ch <= "ω" or ch == "ς")
        if bare:
            out.append(Tok(m.group(0), bare, m.start(), m.end()))
    return out


# ---------------------------------------------------------------------------------------------------
# Introductory formulas (after Swete p. 382)
# ---------------------------------------------------------------------------------------------------

FORMULA_SCRIPTURE = "scripture_formula"     # γέγραπται, πληρωθῇ, τὸ ῥηθέν, ἡ γραφή ...
FORMULA_SPEAKER = "named_speaker"           # Μωυσῆς / Δαυείδ / Ἠσαΐας / ὁ προφήτης / τὸ πνεῦμα τὸ ἅγιον + λέγει ...
FORMULA_SPEECH = "speech_marker"            # a verb of saying followed by '·' and a capital (direct speech)

# Bare keys (``greek_bare``: final sigma becomes σ), so the lists are passed through it.
_SCRIPTURE_FORMS = frozenset(greek_bare(w) for w in """γεγραπται γεγραμμενον γεγραμμενα εγραφη πληρωθη πληρωθηναι επληρωθη
πεπληρωται ρηθεν ερρεθη ειρηται ειρηκεν γραφη γραφης γραφαι γραφαις ανεγνωτε ανεγνως αναγινωσκεις""".split())
_SPEAKER_FORMS = frozenset(greek_bare(w) for w in """μωυσης μωυσεως μωυσει μωσης μωσεως δαυειδ δαυιδ δαβιδ ησαιας ησαιου ιερεμιας
ιερεμιου ωσηε ιωηλ προφητης προφητου προφητων προφηταις πνευμα""".split())
_SAYING_FORMS = frozenset(greek_bare(w) for w in """λεγει λεγων λεγοντος λεγουσα ειπεν ειπων λεγει γραφει εγραψεν κραζει λαλει ελαλησεν
φησιν προεφητευσεν επροφητευσεν προειρηκεν μαρτυρει μαρτυρειται""".split())
FORMULA_WINDOW = 4          # tokens between a named speaker and the verb of saying (heuristic)
SEGMENT_WINDOW = 10         # a '·' this many tokens after the formula starts the quoted text (heuristic)


def find_formulas(text: str) -> List[Dict[str, Any]]:
    """Introductory formulas in a Greek verse, in text order.  Each: ``kind``, ``matched`` (surface words),
    ``token`` index range, ``segment_start`` (token index where the quoted words are taken to begin: after the
    first '·' / ':' within ``SEGMENT_WINDOW`` tokens, else right after the formula), ``label`` heuristic."""
    toks = greek_tokens(text)
    nfc = unicodedata.normalize("NFC", text or "")
    found: List[Dict[str, Any]] = []
    used: Set[int] = set()

    def seg_after(end_tok: int) -> int:
        for j in range(end_tok, min(len(toks), end_tok + SEGMENT_WINDOW + 1)):
            nxt = toks[j + 1].start if j + 1 < len(toks) else len(nfc)
            gap = nfc[toks[j].end:nxt]
            if any(p in gap for p in _SEGMENT_PUNCT):
                return j + 1
        return end_tok + 1

    for i, t in enumerate(toks):
        if t.bare in _SCRIPTURE_FORMS:
            found.append({"kind": FORMULA_SCRIPTURE, "tokens": [i, i], "matched": t.surface,
                          "segment_start": seg_after(i)})
            used.add(i)
    for i, t in enumerate(toks):
        if t.bare in _SPEAKER_FORMS and i not in used:
            lo, hi = max(0, i - FORMULA_WINDOW), min(len(toks), i + FORMULA_WINDOW + 1)
            for j in range(lo, hi):
                if j != i and toks[j].bare in _SAYING_FORMS:
                    a, b = min(i, j), max(i, j)
                    found.append({"kind": FORMULA_SPEAKER, "tokens": [a, b],
                                  "matched": nfc[toks[a].start:toks[b].end], "segment_start": seg_after(b)})
                    used.update(range(a, b + 1))
                    break
    for i, t in enumerate(toks):
        if t.bare in _SAYING_FORMS and i not in used and i + 1 < len(toks):
            gap = nfc[t.end:toks[i + 1].start]
            if any(p in gap for p in ("·", "·", ":")) and toks[i + 1].surface[:1].isupper():
                found.append({"kind": FORMULA_SPEECH, "tokens": [i, i], "matched": t.surface, "segment_start": i + 1})
    found.sort(key=lambda f: (f["tokens"][0], f["kind"]))
    for f in found:
        f["label"] = HEURISTIC
        s = f["segment_start"]
        f["segment_text"] = nfc[toks[s].start:].strip() if s < len(toks) else ""
    return found


# ---------------------------------------------------------------------------------------------------
# Shingle index over the Greek Old Testament
# ---------------------------------------------------------------------------------------------------

DEFAULT_PARAMS: Dict[str, Any] = {
    "n": 3,               # words per shingle
    "stop_top_k": 100,    # the most frequent bare forms of the indexed OT text count as 'frequent'
    "max_frequent": 2,    # a shingle with more frequent forms than this is not informative
    "max_df": 30,         # a shingle occurring in more OT places than this is not informative (formulaic)
    "min_covered": 4,     # NT tokens covered by shared informative shingles needed for a candidate
    "min_content": 2,     # ... of which at least this many are not frequent forms
    "min_idf": 12.0,      # ... and the IDF of those distinct forms (ln(OT verses / OT verses holding the form))
                          #     adds up to at least this
}
# The last four values were chosen by measuring recall and candidate counts against Swete's own table (in-sample
# tuning); recall measured with them on that table (``measure_recall``) is therefore optimistic.


@dataclass
class GreekVerse:
    book: str
    chapter: int
    verse: int
    text: str
    tokens: List[Tok]


class ShingleIndex:
    """Informative Greek word n-grams of the Old Testament critical text -> the OT verses holding them.

    Built from an ``exports.ExportsReader`` (read-only).  A shingle may cross a verse boundary inside a chapter;
    it is then posted to both verses.  Deterministic: books in canonical order, chapters and verses sorted."""

    def __init__(self, reader: Any, books: Optional[Iterable[str]] = None,
                 params: Optional[Mapping[str, Any]] = None) -> None:
        t0 = time.perf_counter()
        self.params = dict(DEFAULT_PARAMS)
        self.params.update(params or {})
        n = int(self.params["n"])
        slugs = [b.slug for b in all_books() if b.testament == "OT" and b.greek]
        if books is not None:
            wanted = {book_info(b).slug for b in books}
            slugs = [s for s in slugs if s in wanted]
        self.verses: List[GreekVerse] = []
        self.by_ref: Dict[Tuple[str, int, int], int] = {}
        chapters: List[List[int]] = []
        freq: Counter = Counter()
        for slug in slugs:
            for c in sorted(reader.chapter_files("greek", slug)):
                ch = reader.chapter("greek", slug, c)
                if not ch.present:
                    continue
                ids = []
                for v in sorted(ch.verses):
                    rec = ch.verses[v]
                    toks = greek_tokens(rec.critical_text)
                    gv = GreekVerse(slug, int(c), int(v), rec.critical_text, toks)
                    self.by_ref[(slug, int(c), int(v))] = len(self.verses)
                    ids.append(len(self.verses))
                    self.verses.append(gv)
                    freq.update(t.bare for t in toks)
                chapters.append(ids)
        present = {b for (b, _c, _v) in self.by_ref}
        self.books = [s for s in slugs if s in present]          # books that contributed verses
        self.token_count = sum(freq.values())
        self.frequent: FrozenSet[str] = frozenset(f for f, _c in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
                                                  [: int(self.params["stop_top_k"])])
        vdf: Counter = Counter()
        for gv in self.verses:
            vdf.update({t.bare for t in gv.tokens})
        n_verses = max(1, len(self.verses))
        self.idf: Dict[str, float] = {f: math.log(n_verses / c) for f, c in vdf.items()}
        self.unseen_idf = math.log(n_verses)
        postings: Dict[str, Set[int]] = defaultdict(set)
        df: Counter = Counter()
        for ids in chapters:
            stream: List[Tuple[str, int]] = [(t.bare, vid) for vid in ids for t in self.verses[vid].tokens]
            for i in range(len(stream) - n + 1):
                gram = stream[i:i + n]
                forms = [g[0] for g in gram]
                if sum(1 for f in forms if f in self.frequent) > int(self.params["max_frequent"]):
                    continue
                key = " ".join(forms)
                df[key] += 1
                postings[key].update(g[1] for g in gram)
        max_df = int(self.params["max_df"])
        self.postings: Dict[str, Tuple[int, ...]] = {k: tuple(sorted(v)) for k, v in postings.items() if df[k] <= max_df}
        self.df: Dict[str, int] = {k: df[k] for k in self.postings}
        self.dropped_formulaic = sum(1 for k in df if df[k] > max_df)
        self.seconds = round(time.perf_counter() - t0, 2)

    def informative(self, forms: Sequence[str]) -> bool:
        return sum(1 for f in forms if f in self.frequent) <= int(self.params["max_frequent"])

    def describe(self) -> Dict[str, Any]:
        return {"params": dict(self.params), "books": len(self.books), "verses": len(self.verses),
                "tokens": self.token_count, "informative_shingles": len(self.postings),
                "formulaic_shingles_dropped": self.dropped_formulaic, "build_seconds": self.seconds,
                "label": HEURISTIC}

    def match(self, tokens: Sequence[Tok]) -> Dict[int, Dict[str, Any]]:
        """{OT verse id: {covered NT token positions, shingles}} for an NT token list.  A shingle repeated in the
        NT verse counts once (its first occurrence), so a refrain cannot inflate the coverage."""
        n = int(self.params["n"])
        hits: Dict[int, Dict[str, Any]] = {}
        forms = [t.bare for t in tokens]
        seen: Set[str] = set()
        for i in range(len(forms) - n + 1):
            key = " ".join(forms[i:i + n])
            if key in seen:
                continue
            seen.add(key)
            post = self.postings.get(key)
            if not post:
                continue
            for vid in post:
                h = hits.setdefault(vid, {"covered": set(), "shingles": []})
                h["covered"].update(range(i, i + n))
                h["shingles"].append(key)
        return hits


def _longest_run(positions: Iterable[int]) -> int:
    best = run = 0
    prev = None
    for p in sorted(positions):
        run = run + 1 if prev is not None and p == prev + 1 else 1
        best = max(best, run)
        prev = p
    return best


@lru_cache(maxsize=4)
def _cached_index(root_key: str, open_only: bool, books_key: Optional[Tuple[str, ...]], params_key: str) -> ShingleIndex:
    from .exports import ExportsReader
    return ShingleIndex(ExportsReader(root_key, open_only=open_only), books_key, json.loads(params_key))


def shingle_index(ctx: Any, books: Optional[Iterable[str]] = None,
                  params: Optional[Mapping[str, Any]] = None) -> ShingleIndex:
    """The (process-cached) shingle index of the Greek OT read through ``ctx.reader``."""
    from .exports import ExportsReader
    prm = dict(DEFAULT_PARAMS)
    prm.update(params or {})
    if not isinstance(ctx.reader, ExportsReader):          # another reader (tests): built each time, not cached
        return ShingleIndex(ctx.reader, books, prm)
    key = tuple(sorted(book_info(b).slug for b in books)) if books is not None else None
    return _cached_index(str(ctx.reader.root), bool(getattr(ctx.reader, "open_only", True)), key,
                         json.dumps(prm, sort_keys=True))


# ---------------------------------------------------------------------------------------------------
# Detection (n-gram channel)
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class VerseCandidate:
    """One OT verse sharing informative shingles with one NT verse."""

    nt: Tuple[str, int, int]
    ot: Tuple[str, int, int]
    covered: int                 # NT tokens covered by shared informative shingles
    content: int                 # ... of which not among the index's frequent forms
    idf: float                   # summed IDF of the distinct covered non-frequent forms
    nt_tokens: int
    longest_run: int             # longest run of consecutive covered NT tokens
    shingles: Tuple[str, ...]    # shared shingles (bare forms), in NT order, distinct

    @property
    def coverage(self) -> float:
        return round(self.covered / self.nt_tokens, 4) if self.nt_tokens else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {"ot": {"book": self.ot[0], "chapter": self.ot[1], "verse": self.ot[2]}, "covered": self.covered,
                "content": self.content, "idf": round(self.idf, 2), "nt_tokens": self.nt_tokens,
                "coverage": self.coverage, "longest_run": self.longest_run,
                "shingles": list(self.shingles), "label": HEURISTIC}


def nt_books_with_greek() -> List[str]:
    return [b.slug for b in all_books() if b.testament == "NT" and b.greek]


def _nt_verses(ctx: Any, nt_books: Optional[Iterable[str]] = None) -> List[GreekVerse]:
    slugs = nt_books_with_greek()
    if nt_books is not None:
        wanted = {book_info(b).slug for b in nt_books}
        slugs = [s for s in slugs if s in wanted]
    out: List[GreekVerse] = []
    for slug in slugs:
        for c in sorted(ctx.reader.chapter_files("greek", slug)):
            ch = ctx.reader.chapter("greek", slug, c)
            if not ch.present:
                continue
            for v in sorted(ch.verses):
                rec = ch.verses[v]
                out.append(GreekVerse(slug, int(c), int(v), rec.critical_text, greek_tokens(rec.critical_text)))
    return out


def match_verse(index: ShingleIndex, nt_ref: Tuple[str, int, int], tokens: Sequence[Tok],
                min_covered: Optional[int] = None, min_content: Optional[int] = None,
                min_idf: Optional[float] = None) -> List[VerseCandidate]:
    """Candidates of one NT verse (every OT verse with at least ``min_covered`` covered NT tokens, ``min_content``
    of them not frequent forms), best first (by covered tokens; the order is not a choice)."""
    minc = int(index.params["min_covered"] if min_covered is None else min_covered)
    mincont = int(index.params.get("min_content", 0) if min_content is None else min_content)
    minidf = float(index.params.get("min_idf", 0.0) if min_idf is None else min_idf)
    out: List[VerseCandidate] = []
    for vid, h in index.match(tokens).items():
        covered = len(h["covered"])
        if covered < minc:
            continue
        content_forms = [tokens[i].bare for i in h["covered"] if tokens[i].bare not in index.frequent]
        content = len(content_forms)
        if content < mincont:
            continue
        idf = sum(index.idf.get(f, index.unseen_idf) for f in set(content_forms))
        if idf < minidf:
            continue
        ov = index.verses[vid]
        seen: List[str] = []
        for s in h["shingles"]:
            if s not in seen:
                seen.append(s)
        out.append(VerseCandidate(nt_ref, (ov.book, ov.chapter, ov.verse), covered, content, idf, len(tokens),
                                  _longest_run(h["covered"]), tuple(seen)))
    out.sort(key=lambda c: (-c.covered, -c.longest_run, book_info(c.ot[0]).order, c.ot[1], c.ot[2]))
    return out


def detect_candidates(ctx: Any, nt_books: Optional[Iterable[str]] = None, ot_books: Optional[Iterable[str]] = None,
                      params: Optional[Mapping[str, Any]] = None,
                      index: Optional[ShingleIndex] = None) -> Dict[Tuple[str, int, int], List[VerseCandidate]]:
    """The n-gram channel: {NT verse (book, chapter, verse): [VerseCandidate, ...]} for every NT verse of the Greek
    critical text (``nt_books`` to restrict), against the OT books of the index (``ot_books``).  Verses without a
    candidate map to ``[]``.  Every candidate passing ``min_covered`` is kept; none is chosen."""
    idx = index if index is not None else shingle_index(ctx, ot_books, params)
    out: Dict[Tuple[str, int, int], List[VerseCandidate]] = {}
    for gv in _nt_verses(ctx, nt_books):
        ref = (gv.book, gv.chapter, gv.verse)
        out[ref] = match_verse(idx, ref, gv.tokens)
    return out


# ---------------------------------------------------------------------------------------------------
# Swete's printed numbering against the Studio Greek text
# ---------------------------------------------------------------------------------------------------

CHECK_PRINTED = "printed_ref_shares_text"
CHECK_NEARBY = "nearby_verse_shares_more"
CHECK_ABSENT = "printed_ref_not_in_studio_greek"
CHECK_NONE = "no_shared_trigram"
CHECK_NT_ABSENT = "nt_ref_not_in_studio_greek"
NEARBY_VERSES = 3          # same chapter, this many verses either side, or any verse of the adjacent chapters


def _trigrams(forms: Sequence[str], n: int = 3) -> Set[str]:
    return {" ".join(forms[i:i + n]) for i in range(len(forms) - n + 1)}


def _verse_forms(ctx: Any, index: Optional[ShingleIndex], book: str, c: int, v: int) -> Optional[List[str]]:
    if index is not None and (book, c, v) in index.by_ref:
        return [t.bare for t in index.verses[index.by_ref[(book, c, v)]].tokens]
    look = ctx.reader.verse("greek", book, c, v)
    if look.status != PRESENT:
        return None
    return [t.bare for t in greek_tokens(look.text)]


def check_numbering(ctx: Any, pair: SwetePair, index: Optional[ShingleIndex] = None) -> Dict[str, Any]:
    """Does Swete's printed OT reference hold the words the NT span quotes, in the Studio Greek?  Counts shared
    word trigrams (bare forms, every trigram) between the NT span and each printed OT verse, and between the NT
    span and the verses nearby (``NEARBY_VERSES`` either side in the chapter, the adjacent chapters).  A nearby
    verse sharing more trigrams than every printed verse (at least 2) is reported as ``suggested`` (heuristic):
    the printed reference is never replaced."""
    out: Dict[str, Any] = {"label": HEURISTIC, "printed": [], "suggested": None}
    if pair.nt.book is None or pair.ot.book is None:
        out["outcome"] = CHECK_ABSENT if pair.ot.book is None else CHECK_NT_ABSENT
        return out
    nt_forms: List[str] = []
    for c, v in pair.nt.verses():
        f = _verse_forms(ctx, None, pair.nt.book, c, v)
        if f:
            nt_forms.extend(f)
    if not nt_forms:
        out["outcome"] = CHECK_NT_ABSENT
        return out
    nt_tri = _trigrams(nt_forms)
    printed = set()
    best_printed = 0
    any_absent = False
    for c, v in pair.ot.verses():
        has = bool(vf.studio_greek_has(pair.ot.book, c, v))
        f = _verse_forms(ctx, index, pair.ot.book, c, v) if has else None
        shared = len(nt_tri & _trigrams(f)) if f else 0
        if not has:
            if pair.ot.suffix == "ff." and (c, v) != (pair.ot.chapter, pair.ot.verse):
                continue                       # the open end of 'ff.' may run past the chapter
            any_absent = True
        out["printed"].append({"ref": [c, v], "in_studio_greek": has, "shared_trigrams": shared})
        printed.add((c, v))
        best_printed = max(best_printed, shared)
    cands: List[Tuple[int, int]] = []
    c0 = pair.ot.chapter
    for c in (c0 - 1, c0, c0 + 1):
        verses = sorted(vf.inventory("greek").get(pair.ot.book, {}).get(c, ()))
        for v in verses:
            if (c, v) in printed:
                continue
            if c == c0 and not any(abs(v - pv) <= NEARBY_VERSES for pc, pv in printed if pc == c0) and printed:
                continue
            cands.append((c, v))
    best: Optional[Tuple[int, Tuple[int, int]]] = None
    for c, v in cands:
        f = _verse_forms(ctx, index, pair.ot.book, c, v)
        if not f:
            continue
        shared = len(nt_tri & _trigrams(f))
        if shared >= 2 and shared > best_printed and (best is None or shared > best[0]):
            best = (shared, (c, v))
    if best is not None:
        out["suggested"] = {"ref": list(best[1]), "label": "greek %s %d:%d" % (pair.ot.book, best[1][0], best[1][1]),
                            "shared_trigrams": best[0]}
    if any_absent and best_printed == 0:
        out["outcome"] = CHECK_ABSENT
    elif best is not None:
        out["outcome"] = CHECK_NEARBY
    elif best_printed > 0:
        out["outcome"] = CHECK_PRINTED
    else:
        out["outcome"] = CHECK_NONE
    return out


# ---------------------------------------------------------------------------------------------------
# Per candidate: LXX, MT (through the bridge) and Latin
# ---------------------------------------------------------------------------------------------------

AGREE_BOTH = "lxx_and_mt"
AGREE_LXX_ONLY = "lxx_only"
AGREE_LXX_UNBRIDGEABLE = "lxx_unbridgeable"
AGREE_MT_ONLY = "mt_only"
AGREE_NEITHER = "neither"
AGREE_UNBRIDGEABLE = "unbridgeable_absent"


def _lemma_view(ctx: Any, lang: str, lid: int) -> Dict[str, Any]:
    lem = ctx.pack.lang(lang).lemma(int(lid))
    if lem is None:
        return {"id": int(lid), "lemma": "", "gloss": ""}
    return {"id": lem.id, "lemma": lem.lemma, "gloss": lem.gloss}


def _pack_set(ctx: Any, lang: str, slug: str, c: int, v: int) -> Set[int]:
    lp = ctx.pack.lang(lang)
    if lp.postings_status != PRESENT:
        return set()
    return set(lp.verse_lemmas(slug, c, v))


def _saints_of(m: Mapping[str, Any]) -> List[Tuple[int, int]]:
    return [tuple(s["ref"]) for s in m.get("saints", [])]  # type: ignore[misc]


def _texts(ctx: Any, lang: str, book: str, refs: Iterable[Sequence[int]]) -> List[Dict[str, Any]]:
    out = []
    for r in refs:
        look = ctx.reader.verse(lang, book, int(r[0]), int(r[1]))
        out.append({"ref": [int(r[0]), int(r[1])], "status": look.status, "text": look.text if look.status == PRESENT else ""})
    return out


def _segment(text: str, formulas: Sequence[Mapping[str, Any]]) -> Tuple[str, Optional[Dict[str, Any]]]:
    """The quoted words of a verse: the text after the last scripture / speaker formula (or the first speech
    marker when there is none); the whole verse when no formula is found."""
    pick = None
    for f in formulas:
        if f["kind"] in (FORMULA_SCRIPTURE, FORMULA_SPEAKER):
            pick = f
    if pick is None:
        for f in formulas:
            if f["kind"] == FORMULA_SPEECH:
                pick = f
                break
    if pick is None or not pick.get("segment_text"):
        return unicodedata.normalize("NFC", text), None
    return pick["segment_text"], pick


# Bare forms of Greek function words (article, pronouns, particles, prepositions, conjunctions).  They are
# ignored when deciding where an unresolved content word lies (``analyse_candidate``'s pack residual).  The
# list lives in ``lemmatize`` (shared with ``compare``); the name is kept here for callers.
GREEK_FUNCTION_FORMS = _GREEK_FUNCTION_FORMS


def _greek_lemma_ids(ctx: Any, text: str) -> List[int]:
    if ctx.lemmatizer is None:
        return []
    return [i for _t, i in ctx.lemmatizer.lemmatize("greek", text) if i is not None]


def analyse_candidate(ctx: Any, nt_refs: Sequence[Tuple[str, int, int]], ot_refs: Sequence[Tuple[str, int, int]],
                      nt_texts: Optional[Mapping[Tuple[str, int, int], str]] = None) -> Dict[str, Any]:
    """LXX / MT / Latin comparison of one candidate (NT verses against OT verses, Studio Greek numbering).

    NT lemmas: the lemmatizer's lemmas of the quoted words (``_segment``: the text after an introductory formula
    in the first verse; the whole of the other verses), or the pack lemmas of the NT verses without a lemmatizer.
    LXX lemmas: the pack lemmas of the OT verses' Saints verses plus the lemmatizer's lemmas of the Greek text.
    MT lemmas: the Hebrew pack lemmas of the same Saints verses (filed from the MT verses ``mapping`` gives).
    Each NT lemma is classified ``lxx_and_mt`` / ``lxx_only`` / ``lxx_unbridgeable`` / ``mt_only`` / ``neither``
    / ``unbridgeable_absent`` (MT agreement = one of its bridge partners is in the MT set); each MT lemma by
    whether a Greek partner is in the NT and / or the LXX.  Statistical (bridge) and heuristic (segment)."""
    nt_texts = dict(nt_texts or {})
    out: Dict[str, Any] = {"label": STATISTICAL, "basis": {}}
    # --- NT side
    nt_ids: List[int] = []
    nt_forms: List[str] = []
    nt_pack: Set[int] = set()
    residual_ids: Set[int] = set()
    unresolved: List[Dict[str, Any]] = []
    unplaced: Set[int] = set()
    segment_info = None
    nt_saints: List[Tuple[str, int, int]] = []
    for i, ref in enumerate(nt_refs):
        text = nt_texts.get(ref)
        if text is None:
            look = ctx.reader.verse("greek", ref[0], ref[1], ref[2])
            text = look.text if look.status == PRESENT else ""
        seg = text
        if i == 0:
            seg, segment_info = _segment(text, find_formulas(text))
        nt_forms.extend(t.bare for t in greek_tokens(seg))
        m = map_ref(*ref)
        verse_pack: Set[int] = set()
        for sc, sv in _saints_of(m):
            nt_saints.append((ref[0], sc, sv))
            verse_pack |= _pack_set(ctx, "greek", ref[0], sc, sv)
        nt_pack |= verse_pack
        if ctx.lemmatizer is None:
            continue
        whole = ctx.lemmatizer.lemmatize("greek", text)
        part = ctx.lemmatizer.lemmatize("greek", seg)
        nt_ids.extend(x for _t, x in part if x is not None)
        # Pack residual: content lemmas of the NT verse that no token of the verse was resolved to.  They are
        # credited to the quoted words only when every unresolved non-function token of the verse
        # (GREEK_FUNCTION_FORMS) lies in the quoted part and there are no more residual lemmas than such
        # tokens there; otherwise they are reported as unplaced.
        outside = whole[:max(0, len(whole) - len(part))]
        miss_in = [t for t, x in part if x is None and greek_bare(t) not in GREEK_FUNCTION_FORMS]
        miss_out = [t for t, x in outside if x is None and greek_bare(t) not in GREEK_FUNCTION_FORMS]
        rest = verse_pack - {x for _t, x in whole if x is not None}
        if miss_in or miss_out:
            unresolved.append({"ref": [ref[1], ref[2]], "in_quoted_words": miss_in, "outside": miss_out})
        if rest and miss_in and not miss_out and len(rest) <= len(miss_in):
            residual_ids |= rest
        else:
            unplaced |= rest
    if ctx.lemmatizer is None:
        nt_set = set(nt_pack)
        out["basis"]["nt_lemmas"] = "pack lemmas of the NT verses (no lemmatizer)"
    else:
        nt_set = set(nt_ids) | residual_ids
        out["basis"]["nt_lemmas"] = ("lemmatizer lemmas of the quoted words, plus pack lemmas of the NT verse that "
                                     "no token was resolved to when every unresolved token is in the quoted words")
    out["segment"] = {"formula": segment_info, "forms": len(nt_forms), "unresolved_tokens": unresolved,
                      "unplaced_pack_lemmas": [_lemma_view(ctx, "greek", x)["lemma"] for x in sorted(unplaced)]}
    # --- OT side
    lxx_set: Set[int] = set()
    mt_set: Set[int] = set()
    lat_ot: Set[int] = set()
    ot_forms: List[str] = []
    ot_saints: List[Tuple[str, int, int]] = []
    mt_refs: List[Dict[str, Any]] = []
    for ref in ot_refs:
        look = ctx.reader.verse("greek", ref[0], ref[1], ref[2])
        gtext = look.text if look.status == PRESENT else ""
        ot_forms.extend(t.bare for t in greek_tokens(gtext))
        lxx_set.update(_greek_lemma_ids(ctx, gtext))
        m = map_ref(*ref)
        for s in m.get("saints", []):
            sc, sv = s["ref"]
            ot_saints.append((ref[0], sc, sv))
            lxx_set |= _pack_set(ctx, "greek", ref[0], sc, sv)
            mt_set |= _pack_set(ctx, "hebrew", ref[0], sc, sv)
            lat_ot |= _pack_set(ctx, "latin", ref[0], sc, sv)
            mt_refs.append({"saints": [sc, sv], "hebrew": s["hebrew"]})
    hebrew_available = ctx.pack.lang("hebrew").postings_status == PRESENT and bool(mt_set)
    # --- tokens
    shared_forms = sorted(set(nt_forms) & set(ot_forms))
    out["greek_tokens"] = {"nt_forms": len(set(nt_forms)), "lxx_forms": len(set(ot_forms)),
                           "shared": shared_forms, "nt_only": sorted(set(nt_forms) - set(ot_forms)),
                           "shared_trigrams": len(_trigrams(nt_forms) & _trigrams(ot_forms)), "label": HEURISTIC}
    # --- NT lemmas against LXX and MT
    items: List[Dict[str, Any]] = []
    counts: Counter = Counter()
    for x in sorted(nt_set):
        in_lxx = x in lxx_set
        partners = ctx.bridge.partners("greek", x, "hebrew") if ctx.bridge is not None else frozenset()
        hits = sorted(partners & mt_set)
        if in_lxx and hits:
            cat = AGREE_BOTH
        elif in_lxx and partners:
            cat = AGREE_LXX_ONLY
        elif in_lxx:
            cat = AGREE_LXX_UNBRIDGEABLE
        elif hits:
            cat = AGREE_MT_ONLY
        elif partners:
            cat = AGREE_NEITHER
        else:
            cat = AGREE_UNBRIDGEABLE
        if not hebrew_available and cat in (AGREE_LXX_ONLY, AGREE_NEITHER):
            cat = AGREE_LXX_UNBRIDGEABLE if in_lxx else AGREE_UNBRIDGEABLE
        counts[cat] += 1
        info = _lemma_view(ctx, "greek", x)
        info.update({"in_lxx": in_lxx, "category": cat,
                     "via": "pack_residual" if (x in residual_ids and x not in nt_ids) else
                            ("pack" if ctx.lemmatizer is None else "lemmatizer"),
                     "mt_partners_present": [_lemma_view(ctx, "hebrew", h) for h in hits],
                     "mt_partners": [_lemma_view(ctx, "hebrew", h)["lemma"] for h in sorted(partners)][:6]})
        items.append(info)
    out["nt_lemmas"] = items
    out["counts"] = dict(sorted(counts.items()))
    out["specific_agreements"] = {
        "lxx_only": [i for i in items if i["category"] == AGREE_LXX_ONLY],
        "mt_only": [i for i in items if i["category"] == AGREE_MT_ONLY],
    }
    n = len(items)
    out["lxx_agreement"] = round(sum(1 for i in items if i["in_lxx"]) / n, 4) if n else None
    bridgeable = [i for i in items if i["category"] != AGREE_UNBRIDGEABLE and i["category"] != AGREE_LXX_UNBRIDGEABLE]
    out["mt_agreement"] = (round(sum(1 for i in bridgeable if i["mt_partners_present"]) / len(bridgeable), 4)
                           if bridgeable and hebrew_available else None)
    # --- MT lemmas against the NT and the LXX
    mt_items: List[Dict[str, Any]] = []
    for h in sorted(mt_set):
        gp = ctx.bridge.partners("hebrew", h, "greek") if ctx.bridge is not None else frozenset()
        in_nt, in_lxx = sorted(gp & nt_set), sorted(gp & lxx_set)
        if not gp:
            cat = "unbridgeable"
        elif in_nt and in_lxx:
            cat = "nt_and_lxx"
        elif in_nt:
            cat = "nt_only"
        elif in_lxx:
            cat = "lxx_only"
        else:
            cat = "neither"
        info = _lemma_view(ctx, "hebrew", h)
        info.update({"category": cat, "greek_partners": [_lemma_view(ctx, "greek", g)["lemma"] for g in sorted(gp)][:6]})
        mt_items.append(info)
    out["mt_lemmas"] = mt_items
    out["mt"] = {"available": hebrew_available, "refs": mt_refs,
                 "reason": None if hebrew_available else ("no Hebrew pack lemmas for these Saints verses"
                                                          if ctx.pack.lang("hebrew").postings_status == PRESENT
                                                          else "pack_" + ctx.pack.lang("hebrew").postings_reason)}
    # --- Latin: Clementine NT against Clementine OT (pack lemma sets of the Saints verses)
    lat_nt: Set[int] = set()
    for b, sc, sv in nt_saints:
        lat_nt |= _pack_set(ctx, "latin", b, sc, sv)
    out["latin_lemmas"] = {
        "shared": [_lemma_view(ctx, "latin", i)["lemma"] for i in sorted(lat_nt & lat_ot)],
        "nt_only": [_lemma_view(ctx, "latin", i)["lemma"] for i in sorted(lat_nt - lat_ot)],
        "ot_only": [_lemma_view(ctx, "latin", i)["lemma"] for i in sorted(lat_ot - lat_nt)],
        "basis": "Concordance-pack Latin lemmas of the whole Saints verses (Saints Latin Critical Text)",
    }
    out["basis"].update({"lxx_lemmas": "pack lemmas of the OT Saints verses + lemmatizer lemmas of the Greek text",
                         "mt_lemmas": "Hebrew pack lemmas of the same Saints verses (MT verses per mapping)",
                         "mt_agreement": "an NT lemma agrees with the MT when one of its bridge partners "
                                         "(bridge.Bridge.partners) is in the MT set"})
    return out


# ---------------------------------------------------------------------------------------------------
# The quotation index: NT passages with 0 / 1 / many candidates
# ---------------------------------------------------------------------------------------------------

SOURCE_NGRAM = "ngram"
SOURCE_SWETE = "swete"
OT_CLUSTER_GAP = 3       # OT verses of one chapter this close belong to one candidate passage
NT_LINK_GAP = 3          # consecutive NT verses join a passage when their OT verses are this close


class QuotationRecord:
    """One NT passage (``kind`` 'nt_quotation_passage') with its candidates.  ``to_dict`` gives plain JSON."""

    def __init__(self, data: Dict[str, Any]) -> None:
        self.data = data

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    @property
    def nt(self) -> Dict[str, Any]:
        return self.data["nt"]

    @property
    def candidates(self) -> List[Dict[str, Any]]:
        return self.data["candidates"]

    def candidate(self, book: str, chapter: int, verse: int) -> Optional[Dict[str, Any]]:
        """The candidate whose OT verses include ``book chapter:verse`` (Studio Greek numbering), if any."""
        for c in self.candidates:
            if c["ot"]["book"] == book and [chapter, verse] in c["ot"]["refs"]:
                return c
        return None

    def to_dict(self) -> Dict[str, Any]:
        return json.loads(json.dumps(self.data, ensure_ascii=False))

    def to_json(self, **kw: Any) -> str:
        return json.dumps(self.data, ensure_ascii=False, **kw)


def _label_refs(book: str, refs: Sequence[Tuple[int, int]]) -> str:
    refs = sorted(refs)
    if not refs:
        return book
    parts: List[str] = []
    i = 0
    while i < len(refs):
        c, v = refs[i]
        j = i
        while j + 1 < len(refs) and refs[j + 1][0] == c and refs[j + 1][1] == refs[j][1] + 1:
            j += 1
        parts.append("%d:%d" % (c, v) if j == i else "%d:%d-%d" % (c, v, refs[j][1]))
        i = j + 1
    out: List[str] = []
    last_c = None
    for p in parts:
        c = p.split(":")[0]
        out.append(p if c != last_c else p.split(":", 1)[1])
        last_c = c
    return "%s %s" % (book, ", ".join(out))


def _swete_view(p: SwetePair, row: Mapping[str, Any], check: Mapping[str, Any]) -> Dict[str, Any]:
    return {"row": p.row, "group": p.group, "role": p.role, "page": row.get("page"),
            "table_id": row.get("table_id"), "section": row.get("section"),
            "printed": dict(row.get("printed", {})), "nt": p.nt.label(), "ot": p.ot.label(),
            "query": p.query, "composite": p.composite, "pairing": p.pairing, "numbering_check": dict(check)}


def _cluster(refs: Iterable[Tuple[str, int, int]], gap: int = OT_CLUSTER_GAP) -> List[List[Tuple[str, int, int]]]:
    by_chapter: Dict[Tuple[str, int], List[int]] = defaultdict(list)
    for b, c, v in set(refs):
        by_chapter[(b, c)].append(v)
    out: List[List[Tuple[str, int, int]]] = []
    for (b, c) in sorted(by_chapter, key=lambda k: (book_info(k[0]).order if is_canon_book(k[0]) else 999, k[1])):
        vs = sorted(by_chapter[(b, c)])
        cur = [vs[0]]
        for v in vs[1:]:
            if v - cur[-1] <= gap:
                cur.append(v)
            else:
                out.append([(b, c, x) for x in cur])
                cur = [v]
        out.append([(b, c, x) for x in cur])
    return out


def _latin_columns(ctx: Any, book: str, refs: Sequence[Tuple[int, int]]) -> List[Dict[str, Any]]:
    out = []
    for c, v in refs:
        m = map_ref(book, c, v)
        for s in m.get("saints", []):
            lat = s["latin"]
            out.append({"saints": s["ref"], "latin_refs": lat["refs"], "status": lat["status"], "reason": lat["reason"],
                        "texts": _texts(ctx, "latin", m["book"], lat["refs"]),
                        "licence": TEXT_LICENCES["latin"],
                        "source": "committed chapter export (Saints Latin Critical Text, Clementine numbering)"})
    return out


def _hebps_columns(ctx: Any, book: str, refs: Sequence[Tuple[int, int]]) -> List[Dict[str, Any]]:
    """Jerome's Psalter iuxta Hebraeos for Psalms (a registry record shown under the context's licence gate),
    else a missing_data row (``compare.version_columns``: version_not_loaded, version_does_not_cover_book or,
    in open output, excluded_from_open_output for a local-only record)."""
    if book != "psalms":
        return []
    from .compare import version_columns
    out: List[Dict[str, Any]] = []
    for c, v in refs:
        m = map_ref(book, c, v)
        for s in m.get("saints", []):
            got = version_columns(ctx, "psalms", s["ref"][0], s["ref"][1], families=["vulgate_hebps"])
            for x in got:
                y = dict(x)
                y["saints"] = s["ref"]
                out.append(y)
    return out


def _hebrew_columns(ctx: Any, book: str, refs: Sequence[Tuple[int, int]]) -> List[Dict[str, Any]]:
    out = []
    for c, v in refs:
        m = map_ref(book, c, v)
        for s in m.get("saints", []):
            h = s["hebrew"]
            out.append({"saints": s["ref"], "hebrew_refs": h["refs"], "status": h["status"], "reason": h["reason"],
                        "texts": _texts(ctx, "hebrew", m["book"], h["refs"]) if h["refs"] else []})
    return out


#: Analysis bases of a candidate (``analysis_bases``), in the order the primary one is chosen.
BASIS_CITED = "cited"                       # Swete's printed span (NT verses of the passage it covers, OT verses)
BASIS_DETECTED = "detected"                 # the n-gram channel's verses (NT verses with a hit, OT verses hit)
BASIS_SUGGESTED = "numbering_suggestion"    # the numbering check's nearby verse for a Swete pair (heuristic)
BASES = (BASIS_CITED, BASIS_DETECTED, BASIS_SUGGESTED)
_BASIS_WHY = {
    BASIS_CITED: "Swete's cited span: the OT verses his table prints (Studio Greek numbering; an open 'ff.' "
                 "covers FF_SPAN more verses) against the NT verses of the passage his NT span covers; never "
                 "narrowed to the verses the n-gram channel found",
    BASIS_DETECTED: "the detected span: the OT verses the n-gram channel found against the NT verses where it "
                    "found them (heuristic)",
    BASIS_SUGGESTED: "the numbering check's suggestion for a Swete pair: a nearby verse whose text the NT passage "
                     "shares more than the printed verse (heuristic; never substituted for the cited span)",
}


def _analysis_bases(nt_refs: Sequence[Tuple[str, int, int]], dverses: Sequence["VerseCandidate"],
                    pairs: Sequence[SwetePair], checks: Mapping[int, Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """The distinct analysis bases of one candidate (``BASES`` order; the first is the primary one).

    ``cited``: every printed OT verse of the candidate's Swete pairs that the Studio Greek has, against the
    passage's NT verses their NT spans cover -- a single n-gram hit inside a two-verse citation never shrinks
    it (Codex QA, second batch).  ``detected``: the OT verses the n-gram channel found, against the NT verses
    it found them for.  ``numbering_suggestion``: the numbering check's nearby verse (``check_numbering``
    outcome ``nearby_verse_shares_more`` / ``printed_ref_not_in_studio_greek``).  A basis whose NT and OT
    verses equal an earlier one's is listed with ``same_as`` (analysed once)."""
    in_passage = set(nt_refs)
    out: List[Dict[str, Any]] = []

    def add(name: str, nt: Iterable[Tuple[str, int, int]], ot: Iterable[Tuple[str, int, int]],
            rows: Sequence[str] = ()) -> None:
        nt_l, ot_l = sorted(set(nt)), sorted(set(ot))
        if not nt_l or not ot_l:
            return
        same = next((b["basis"] for b in out if b["nt"] == nt_l and b["ot"] == ot_l), None)
        out.append({"basis": name, "nt": nt_l, "ot": ot_l, "rows": sorted(set(rows)), "same_as": same})

    cited_nt: Set[Tuple[str, int, int]] = set()
    cited_ot: Set[Tuple[str, int, int]] = set()
    sug_nt: Set[Tuple[str, int, int]] = set()
    sug_ot: Set[Tuple[str, int, int]] = set()
    rows: List[str] = []
    sug_rows: List[str] = []
    for p in pairs:
        nts = {(p.nt.book, c, v) for c, v in p.nt.verses()} & in_passage if p.nt.book else set()
        ots = {(p.ot.book, c, v) for c, v in p.ot.verses() if p.ot.book and vf.studio_greek_has(p.ot.book, c, v)}
        if nts and ots:
            cited_nt |= nts
            cited_ot |= ots
            rows.append(p.row)
        chk = checks.get(id(p), {})
        if nts and p.ot.book and chk.get("suggested") and chk.get("outcome") in (CHECK_NEARBY, CHECK_ABSENT):
            sc, sv = chk["suggested"]["ref"]
            sug_nt |= nts
            sug_ot.add((p.ot.book, int(sc), int(sv)))
            sug_rows.append(p.row)
    add(BASIS_CITED, cited_nt, cited_ot, rows)
    add(BASIS_DETECTED, (c.nt for c in dverses), (c.ot for c in dverses))
    add(BASIS_SUGGESTED, sug_nt, sug_ot, sug_rows)
    return out


def _basis_view(b: Mapping[str, Any]) -> Dict[str, Any]:
    ob = b["ot"][0][0]
    nb = b["nt"][0][0]
    return {"basis": b["basis"], "ot_refs": [[x[1], x[2]] for x in b["ot"]],
            "ot_label": _label_refs(ob, [(x[1], x[2]) for x in b["ot"]]),
            "nt_refs": [[x[1], x[2]] for x in b["nt"]], "nt_label": _label_refs(nb, [(x[1], x[2]) for x in b["nt"]]),
            "swete_rows": list(b["rows"]), "same_as": b["same_as"], "why": _BASIS_WHY[b["basis"]],
            "label": HEURISTIC if b["basis"] != BASIS_CITED else "printed (Swete)"}


def _ot_basis(b: Mapping[str, Any], bases: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """``analysis['ot_basis']``: which basis this analysis uses (``basis``), its OT / NT verses and why, and the
    other bases of the candidate (their analyses are in ``alternative_analyses`` unless ``same_as``)."""
    v = _basis_view(b)
    return {"basis": b["basis"], "primary": b is bases[0], "refs": v["ot_refs"], "label": v["ot_label"],
            "nt_refs": v["nt_refs"], "nt_label": v["nt_label"], "why": v["why"],
            "other_bases": [{"basis": x["basis"], "ot_label": _basis_view(x)["ot_label"],
                             "nt_label": _basis_view(x)["nt_label"], "same_as": x["same_as"]}
                            for x in bases if x is not b]}


def _formula_view(text: str) -> List[Dict[str, Any]]:
    return [{k: f[k] for k in ("kind", "matched", "segment_text", "label")} for f in find_formulas(text)]


def quotation_index(ctx: Any, nt_books: Optional[Iterable[str]] = None, swete: Any = None,
                    params: Optional[Mapping[str, Any]] = None, index: Optional[ShingleIndex] = None,
                    ot_books: Optional[Iterable[str]] = None, analyse: bool = True,
                    formula_only: bool = True) -> List[QuotationRecord]:
    """NT passages that quote (or may quote) the Greek Old Testament, each with every candidate.

    Passages come from three sources: the n-gram channel (``detect_candidates``), Swete's table (``swete``: a
    ``SweteTable``, a path for ``load_swete_table``, None for the vendored table, False for none) and, with
    ``formula_only``, NT verses with a scripture formula (γέγραπται, πληρωθῇ, ...) and no candidate (0 candidates).
    Consecutive NT verses join one passage when they lie in one Swete span or their candidates lie in one OT
    chapter within ``NT_LINK_GAP`` verses.  A passage's OT verses are grouped into candidate passages (one OT
    chapter, verses within ``OT_CLUSTER_GAP``); every candidate is listed with its sources (``ngram`` and / or
    ``swete``), detection scores, Swete rows (with the numbering check), mapping (Saints / MT / Latin refs and
    statuses), its analysis bases (``analysis_bases``: ``cited`` / ``detected`` / ``numbering_suggestion``,
    each with its NT and OT verses, ``same_as`` when identical to an earlier one) and, with ``analyse``, the LXX
    / MT / Latin comparison of the primary basis (``analysis``, whose ``ot_basis`` names the basis) and of every
    other distinct basis (``alternative_analyses``); ``texts`` show the OT verses of all bases.  Nothing is
    chosen."""
    t0 = time.perf_counter()
    idx = index if index is not None else shingle_index(ctx, ot_books, params)
    table: Optional[SweteTable]
    if swete is False:
        table = None
    elif isinstance(swete, SweteTable):
        table = swete
    else:
        table = load_swete_table(swete)
    nt_list = _nt_verses(ctx, nt_books)
    nt_by_ref = {(g.book, g.chapter, g.verse): g for g in nt_list}
    rows_by_id = {r["row"]: r for r in (table.rows if table else [])}

    # per NT verse: detected candidates, Swete pairs, formulas
    det: Dict[Tuple[str, int, int], List[VerseCandidate]] = {}
    formulas: Dict[Tuple[str, int, int], List[Dict[str, Any]]] = {}
    swete_at: Dict[Tuple[str, int, int], List[SwetePair]] = defaultdict(list)
    for ref, g in nt_by_ref.items():
        det[ref] = match_verse(idx, ref, g.tokens)
        formulas[ref] = find_formulas(g.text)
    checks: Dict[int, Dict[str, Any]] = {}
    pair_ot: Dict[int, List[Tuple[str, int, int]]] = {}
    if table is not None:
        for p in table.pairs:
            if p.nt.book is None:
                continue
            hit = False
            for c, v in p.nt.verses():
                if (p.nt.book, c, v) in nt_by_ref:
                    swete_at[(p.nt.book, c, v)].append(p)
                    hit = True
            if hit and id(p) not in checks:
                chk = check_numbering(ctx, p, idx)
                checks[id(p)] = chk
                ots = [(p.ot.book, c, v) for c, v in p.ot.verses() if p.ot.book and vf.studio_greek_has(p.ot.book, c, v)]
                if chk.get("suggested") and chk["outcome"] in (CHECK_NEARBY, CHECK_ABSENT):
                    sc, sv = chk["suggested"]["ref"]
                    ots.append((p.ot.book, sc, sv))
                if not ots and p.ot.book:
                    ots = [(p.ot.book, p.ot.chapter, p.ot.verse)]
                pair_ot[id(p)] = ots

    def interesting(ref: Tuple[str, int, int]) -> bool:
        if det[ref] or swete_at.get(ref):
            return True
        return formula_only and any(f["kind"] == FORMULA_SCRIPTURE for f in formulas[ref])

    def ot_keys(ref: Tuple[str, int, int]) -> Set[Tuple[str, int, int]]:
        keys = {c.ot for c in det[ref]}
        for p in swete_at.get(ref, []):
            keys.update(pair_ot.get(id(p), []))
        return keys

    # passages
    passages: List[List[Tuple[str, int, int]]] = []
    prev: Optional[Tuple[str, int, int]] = None
    for g in nt_list:
        ref = (g.book, g.chapter, g.verse)
        if not interesting(ref):
            prev = None
            continue
        joined = False
        if prev is not None and prev[0] == ref[0] and prev[1] == ref[1] and ref[2] == prev[2] + 1:
            spans_prev = {p.row + "|" + p.nt.label() for p in swete_at.get(prev, [])}
            spans_now = {p.row + "|" + p.nt.label() for p in swete_at.get(ref, [])}
            if spans_prev & spans_now:
                joined = True
            else:
                a, b = ot_keys(prev), ot_keys(ref)
                joined = any(x[0] == y[0] and x[1] == y[1] and abs(x[2] - y[2]) <= NT_LINK_GAP for x in a for y in b)
        if joined:
            passages[-1].append(ref)
        else:
            passages.append([ref])
        prev = ref

    records: List[QuotationRecord] = []
    for nt_refs in passages:
        book, chap = nt_refs[0][0], nt_refs[0][1]
        all_ot: Set[Tuple[str, int, int]] = set()
        for r in nt_refs:
            all_ot |= ot_keys(r)
        cands: List[Dict[str, Any]] = []
        for cluster in _cluster(all_ot):
            cset = set(cluster)
            ob, oc = cluster[0][0], cluster[0][1]
            dverses = [c for r in nt_refs for c in det[r] if c.ot in cset]
            spairs = [p for r in nt_refs for p in swete_at.get(r, []) if set(pair_ot.get(id(p), [])) & cset]
            uniq: List[SwetePair] = []
            for p in spairs:
                if all(p is not q for q in uniq):
                    uniq.append(p)
            sources = ([SOURCE_NGRAM] if dverses else []) + ([SOURCE_SWETE] if uniq else [])
            bases = _analysis_bases(nt_refs, dverses, uniq, checks)
            cand: Dict[str, Any] = {
                "ot": {"book": ob, "chapter": oc, "refs": [[x[1], x[2]] for x in sorted(cset)],
                       "label": _label_refs(ob, [(x[1], x[2]) for x in sorted(cset)]), "numbering": "Studio Greek"},
                "sources": sources,
                "in_swete": bool(uniq),
                "detection": None,
                "swete": [_swete_view(p, rows_by_id.get(p.row, {}), checks.get(id(p), {})) for p in uniq],
                "mapping": [map_ref(ob, x[1], x[2]) for x in sorted(cset)],
            }
            if dverses:
                cand["detection"] = {
                    "verses": [dict(c.to_dict(), nt={"book": c.nt[0], "chapter": c.nt[1], "verse": c.nt[2]}) for c in dverses],
                    "covered": sum(c.covered for c in dverses),
                    "best_coverage": max(c.coverage for c in dverses),
                    "longest_run": max(c.longest_run for c in dverses),
                    "params": dict(idx.params), "label": HEURISTIC,
                }
            cand["analysis_bases"] = [_basis_view(b) for b in bases]
            if analyse and bases:
                texts = {r: nt_by_ref[r].text for r in nt_refs}
                done: Dict[str, Dict[str, Any]] = {}
                for b in bases:
                    if b["same_as"] is not None:
                        continue
                    a = analyse_candidate(ctx, b["nt"], b["ot"], texts)
                    a["ot_basis"] = _ot_basis(b, bases)
                    done[b["basis"]] = a
                primary = bases[0]["basis"]
                cand["analysis"] = done[primary]
                cand["alternative_analyses"] = {k: v for k, v in done.items() if k != primary}
                shown = sorted({(x[1], x[2]) for b in bases for x in b["ot"]})
                cand["texts"] = {"greek": _texts(ctx, "greek", ob, shown),
                                 "hebrew": _hebrew_columns(ctx, ob, shown),
                                 "latin": _latin_columns(ctx, ob, shown),
                                 "latin_iuxta_hebraeos": _hebps_columns(ctx, ob, shown)}
                if ob == "psalms" and not cand["texts"]["latin_iuxta_hebraeos"]:
                    cand["texts"]["latin_iuxta_hebraeos"] = [{"family": "vulgate_hebps", "status": STATUS_MISSING_DATA,
                                                              "reason": "version_not_loaded", "voting": False}]
            cands.append(cand)
        cands.sort(key=lambda c: (-(c["detection"]["covered"] if c["detection"] else 0), not c["in_swete"],
                                  book_info(c["ot"]["book"]).order if is_canon_book(c["ot"]["book"]) else 999,
                                  c["ot"]["refs"]))
        nt_refs_cv = [(r[1], r[2]) for r in nt_refs]
        rec = {
            "kind": "nt_quotation_passage",
            "label": LABEL,
            "nt": {"book": book, "chapter": chap, "refs": [list(x) for x in nt_refs_cv],
                   "label": _label_refs(book, nt_refs_cv), "numbering": "Studio Greek NT"},
            "nt_mapping": [map_ref(*r) for r in nt_refs],
            "texts": {"greek": [{"ref": [r[1], r[2]], "text": nt_by_ref[r].text} for r in nt_refs],
                      "latin": _latin_columns(ctx, book, nt_refs_cv)},
            "formulas": [{"ref": [r[1], r[2]], "formulas": _formula_view(nt_by_ref[r].text)} for r in nt_refs],
            "candidates": cands,
            "n_candidates": len(cands),
            "cardinality": "0" if not cands else ("1" if len(cands) == 1 else "many"),
            "note": "every candidate is listed; none is chosen (order: n-gram coverage, then Swete, then canon)",
            "licences": dict(TEXT_LICENCES),
        }
        records.append(QuotationRecord(rec))
    log_seconds = round(time.perf_counter() - t0, 2)
    for r in records:
        r.data["index"] = {"seconds_for_whole_run": log_seconds}
    return records


def measure_recall(ctx: Any, table: Optional[SweteTable] = None, detected: Optional[Mapping[Tuple[str, int, int],
                   Sequence[VerseCandidate]]] = None, index: Optional[ShingleIndex] = None,
                   groups: Sequence[str] = ("ot_order", "nt_order"),
                   roles: Sequence[str] = (ROLE_PRIMARY,)) -> Dict[str, Any]:
    """Recall of the n-gram channel on Swete's pairs: a pair counts as found when some verse of its NT span has a
    detected candidate among the OT span's verses (``strict``), or among them plus the numbering check's suggested
    verse (``with_numbering_check``).  Pairs whose NT span is absent from the Studio Greek are counted apart.
    Row recall: a Swete row counts as found when at least one of its measured pairs is.  The default thresholds
    were tuned on these same pairs (in-sample), so this is not an out-of-sample estimate."""
    tab = table if table is not None else load_swete_table()
    idx = index if index is not None else shingle_index(ctx)
    det = detected if detected is not None else detect_candidates(ctx, index=idx)
    out: Dict[str, Any] = {"label": HEURISTIC, "params": dict(idx.params), "groups": {}}
    for g in groups:
        ps = [p for p in tab.pairs if p.group == g and p.role in roles]
        n = strict = loose = absent = 0
        misses: List[str] = []
        rows_measured: Set[str] = set()
        rows_strict: Set[str] = set()
        rows_loose: Set[str] = set()
        for p in ps:
            if p.nt.book is None or p.ot.book is None:
                absent += 1
                continue
            nts = [(p.nt.book, c, v) for c, v in p.nt.verses() if (p.nt.book, c, v) in det]
            if not nts:
                absent += 1
                continue
            n += 1
            rows_measured.add(p.row)
            ots = {(p.ot.book, c, v) for c, v in p.ot.verses()}
            found = any(c.ot in ots for r in nts for c in det[r])
            if found:
                strict += 1
                loose += 1
                rows_strict.add(p.row)
                rows_loose.add(p.row)
                continue
            chk = check_numbering(ctx, p, idx)
            if chk.get("suggested"):
                sc, sv = chk["suggested"]["ref"]
                if any(c.ot == (p.ot.book, sc, sv) for r in nts for c in det[r]):
                    loose += 1
                    rows_loose.add(p.row)
                    continue
            misses.append("%s %s <- %s (%s)" % (p.row, p.nt.label(), p.ot.label(), chk.get("outcome")))
        nr = len(rows_measured)
        out["groups"][g] = {"pairs": len(ps), "measured": n, "nt_span_not_in_studio": absent,
                            "found_strict": strict, "recall_strict": round(strict / n, 4) if n else None,
                            "found_with_numbering_check": loose,
                            "recall_with_numbering_check": round(loose / n, 4) if n else None,
                            "rows_measured": nr, "rows_with_a_pair_found_strict": len(rows_strict),
                            "row_recall_strict": round(len(rows_strict) / nr, 4) if nr else None,
                            "rows_with_a_pair_found_with_numbering_check": len(rows_loose),
                            "row_recall_with_numbering_check": round(len(rows_loose) / nr, 4) if nr else None,
                            "missed": misses}
    out["roles"] = list(roles)
    return out
