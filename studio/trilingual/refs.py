"""Book table, verse anchors and reference strings shared by the trilingual comparison layer.

Everything here is a read-only view of definitions that already exist elsewhere in the Studio:

* the 70-book Saints.Bible canon, its order, slugs, titles, divisions and the per-language availability
  flags come from ``studio.catalog.BOOKS`` (``BookSpec``);
* the anchor arithmetic (``book*10000000 + chapter*10000 + verse*10 + subverse``) is the one used by
  ``studio.concordance`` and the Concordance pack (``saints-concordance-decoder.js``);
* which language stream actually holds a book is cross-checked against the verse inventories of
  ``studio.lexica.versification`` (the Studio streams the mapping is built from) and, when it is given,
  against the ``books`` list of a Concordance pack (``cross_check_pack_books``).

The module also holds the small shared vocabulary of the layer (language names, the four alignment
statuses of the build spec §5) so every other module spells them the same way.

Nothing in this module reads or writes data files; it never opens ``studio.db``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple, Union

from .. import catalog

# ---------------------------------------------------------------------------------------------------
# Shared vocabulary
# ---------------------------------------------------------------------------------------------------

#: The three critical-text languages, in the order the layer prints them.
LANGS: Tuple[str, ...] = ("greek", "hebrew", "latin")

#: Concordance-pack language codes (file names ``saints-concordance-<code>.json.gz``).
PACK_CODES: Dict[str, str] = {"greek": "grc", "hebrew": "heb", "latin": "lat"}

_LANG_ALIASES: Dict[str, str] = {
    "greek": "greek", "grc": "greek", "gr": "greek", "el": "greek",
    "hebrew": "hebrew", "heb": "hebrew", "he": "hebrew", "hbo": "hebrew", "arc": "hebrew",
    "latin": "latin", "lat": "latin", "la": "latin",
}

#: What "source-native numbering" means for each language stream (the numbering of the committed
#: chapter exports and of ``studio.lexica.versification``).
SOURCE_NUMBERING: Dict[str, str] = {
    "greek": "Studio Greek (Swete numbering; Theodotion Daniel; B text of Judges)",
    "hebrew": "Masoretic (MT) numbering",
    "latin": "native Sixto-Clementine Vulgate numbering",
}

# The four states of build spec §5.  Every per-language correspondence carries exactly one of them.
STATUS_ALIGNED = "aligned"
STATUS_MISSING_MATERIAL = "missing_material"     # the source covers the book but has no text here
STATUS_MISSING_DATA = "missing_data"             # we hold no data for this language / witness here
STATUS_UNCERTAIN = "uncertain_alignment"         # a mapping exists but is doubtful
STATUSES: Tuple[str, ...] = (STATUS_ALIGNED, STATUS_MISSING_MATERIAL, STATUS_MISSING_DATA, STATUS_UNCERTAIN)

#: Loader-level state of a requested source verse that was found (not an alignment status).
PRESENT = "present"

Ref = Tuple[int, int]  # (chapter, verse) in some numbering; which one is always said by the caller


def norm_lang(lang: str) -> str:
    """'greek' / 'hebrew' / 'latin' for any accepted alias ('grc', 'heb', 'lat', ...)."""
    try:
        return _LANG_ALIASES[str(lang).strip().lower()]
    except KeyError:
        raise ValueError("unknown language %r (expected one of %s)" % (lang, ", ".join(LANGS))) from None


def pack_code(lang: str) -> str:
    """Concordance-pack code ('grc', 'heb', 'lat') of a language."""
    return PACK_CODES[norm_lang(lang)]


# ---------------------------------------------------------------------------------------------------
# Book table
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class BookInfo:
    """One book of the Saints.Bible canon (from ``studio.catalog.BookSpec``).

    ``greek`` / ``hebrew`` / ``latin`` are the catalogue's availability flags (``has_greek`` ...):
    whether the Studio holds a critical text of the book in that language.  ``chapters`` is the
    Saints.Bible (Septuagint) chapter count; ``catalog.chapters_for_language`` gives native counts.
    """

    order: int
    slug: str
    title: str
    usfm: str
    folder_name: str
    division: str
    testament: str
    chapters: int
    greek: bool
    hebrew: bool
    latin: bool

    def has(self, lang: str) -> bool:
        return bool(getattr(self, norm_lang(lang)))

    def languages(self) -> Tuple[str, ...]:
        return tuple(lang for lang in LANGS if self.has(lang))

    def native_chapters(self, lang: str) -> int:
        """Chapter count of the book in ``lang``'s own edition (e.g. Latin Daniel has 14)."""
        spec = catalog.BOOKS_BY_SLUG[self.slug]
        return catalog.chapters_for_language(spec, norm_lang(lang))


@lru_cache(maxsize=1)
def _table() -> Tuple[BookInfo, ...]:
    out: List[BookInfo] = []
    for b in catalog.BOOKS:
        out.append(BookInfo(
            order=int(b.order), slug=b.slug, title=b.title, usfm=b.usfm_code, folder_name=b.folder_name,
            division=b.division, testament=b.testament, chapters=int(b.chapters),
            greek=bool(b.has_greek), hebrew=bool(b.has_hebrew), latin=bool(b.has_latin),
        ))
    return tuple(sorted(out, key=lambda x: x.order))


def books() -> Tuple[BookInfo, ...]:
    """All 70 books in canonical order."""
    return _table()


def _alias_keys(b: BookInfo) -> List[str]:
    keys = [b.slug, b.usfm, b.title, b.folder_name, b.slug.replace("-", " "), b.folder_name.split("_", 1)[1]]
    short = b.title.split(" (", 1)[0]          # "1 Samuel (1 Kingdoms)" -> "1 Samuel"
    keys.append(short)
    if "(" in b.title:
        keys.append(b.title.split("(", 1)[1].rstrip(")"))   # "1 Kingdoms"
    return keys


def _norm_key(s: str) -> str:
    return re.sub(r"[\s_\-.]+", " ", str(s).strip().lower())


@lru_cache(maxsize=1)
def _aliases() -> Dict[str, BookInfo]:
    table: Dict[str, BookInfo] = {}
    for b in _table():
        for k in _alias_keys(b):
            nk = _norm_key(k)
            other = table.get(nk)
            if other is not None and other.slug != b.slug:
                raise ValueError("ambiguous book alias %r (%s / %s)" % (k, other.slug, b.slug))
            table[nk] = b
    return table


def book(key: Union[str, int]) -> BookInfo:
    """The book for a slug, USFM code, title, folder name or canonical order number.

    Raises ``KeyError`` for anything outside the 70-book canon (e.g. 'tobit': the Studio has no
    Tobit in any language).
    """
    if isinstance(key, int):
        for b in _table():
            if b.order == key:
                return b
        raise KeyError("no book with order %r in the Saints.Bible canon" % key)
    hit = _aliases().get(_norm_key(key))
    if hit is None:
        raise KeyError("%r is not a book of the 70-book Saints.Bible canon" % key)
    return hit


def is_canon_book(key: Union[str, int]) -> bool:
    try:
        book(key)
        return True
    except KeyError:
        return False


def book_order(slug: str) -> int:
    return book(slug).order


def stream_has_book(lang: str, slug: str) -> bool:
    """Whether the Studio stream of ``lang`` holds ``slug`` according to the versification inventory.

    This is what ``studio.lexica.versification.to_saints`` consults; ``availability_problems`` checks
    that it agrees with the catalogue flags.
    """
    from ..lexica import versification as vf
    return slug in vf.inventory(norm_lang(lang))


def availability_problems() -> List[str]:
    """Disagreements between the catalogue availability flags and the versification inventories.

    Empty when the book table is consistent (as on 4 Dec 2026, commit 8cba0d5).
    """
    from ..lexica import versification as vf
    problems: List[str] = []
    saints = vf.inventory(vf.SAINTS)
    for b in _table():
        if b.slug not in saints:
            problems.append("%s: not in the Saints.Bible inventory" % b.slug)
        for lang in LANGS:
            inv = stream_has_book(lang, b.slug)
            if inv != b.has(lang):
                problems.append("%s/%s: catalogue says %s, versification inventory says %s"
                                % (b.slug, lang, b.has(lang), inv))
    extra = sorted(set(saints) - {b.slug for b in _table()})
    problems.extend("%s: in the Saints.Bible inventory but not in the catalogue" % s for s in extra)
    return problems


def cross_check_pack_books(pack_books: Iterable[Sequence]) -> List[str]:
    """Compare a Concordance pack ``books`` list (``[order, slug, usfm, title]`` rows) with the table.

    Returns a list of human-readable discrepancies (empty when they agree).
    """
    problems: List[str] = []
    seen = set()
    for row in pack_books:
        if len(row) < 4:
            problems.append("malformed pack book row %r" % (list(row),))
            continue
        order, slug, usfm, title = int(row[0]), str(row[1]), str(row[2]), str(row[3])
        seen.add(slug)
        try:
            b = book(slug)
        except KeyError:
            problems.append("pack book %r is not in the catalogue" % slug)
            continue
        if b.order != order:
            problems.append("%s: pack order %d, catalogue %d" % (slug, order, b.order))
        if b.usfm != usfm:
            problems.append("%s: pack USFM %s, catalogue %s" % (slug, usfm, b.usfm))
        if b.title != title:
            problems.append("%s: pack title %r, catalogue %r" % (slug, title, b.title))
    missing = [b.slug for b in _table() if b.slug not in seen]
    if missing:
        problems.append("catalogue books absent from the pack: %s" % ", ".join(missing))
    return problems


# ---------------------------------------------------------------------------------------------------
# Anchors (studio.concordance / Concordance pack): book*10000000 + chapter*10000 + verse*10 + subverse
# ---------------------------------------------------------------------------------------------------

ANCHOR_BOOK = 10_000_000
ANCHOR_CHAPTER = 10_000
ANCHOR_VERSE = 10
#: Subverse slot studio.db uses for genuine source verses with no Saints.Bible counterpart
#: (``studio.lexica.versification.EXTRA_SITE_SUBVERSE``).  Packs carry subverse 0 only.
EXTRA_SITE_SUBVERSE = 9


class Anchor(NamedTuple):
    book_order: int
    chapter: int
    verse: int
    subverse: int = 0

    @property
    def slug(self) -> str:
        return book(self.book_order).slug


def encode_anchor(book_key: Union[str, int], chapter: int, verse: int, subverse: int = 0) -> int:
    """Anchor id of a Saints.Bible verse.  ``book_key`` is a slug/title/code or the canonical order."""
    order = book_key if isinstance(book_key, int) else book(book_key).order
    chapter, verse, subverse = int(chapter), int(verse), int(subverse)
    if not 1 <= order < 1000:
        raise ValueError("book order out of range: %r" % order)
    if not 0 <= chapter < 1000:
        raise ValueError("chapter out of range: %r" % chapter)
    if not 0 <= verse < 1000:
        raise ValueError("verse out of range: %r" % verse)
    if not 0 <= subverse < 10:
        raise ValueError("subverse out of range: %r" % subverse)
    return order * ANCHOR_BOOK + chapter * ANCHOR_CHAPTER + verse * ANCHOR_VERSE + subverse


def decode_anchor(anchor: int) -> Anchor:
    """Inverse of ``encode_anchor`` (same arithmetic as ``decodeAnchorVerseId`` in the pack decoder,
    which drops the subverse; it is kept here)."""
    anchor = int(anchor)
    if anchor < ANCHOR_BOOK:
        raise ValueError("not an anchor id: %r" % anchor)
    order, rem = divmod(anchor, ANCHOR_BOOK)
    chapter, rem = divmod(rem, ANCHOR_CHAPTER)
    verse, subverse = divmod(rem, ANCHOR_VERSE)
    return Anchor(order, chapter, verse, subverse)


def anchor_ref(anchor: int) -> Tuple[str, int, int]:
    """(slug, chapter, verse) of an anchor id (subverse dropped)."""
    a = decode_anchor(anchor)
    return (book(a.book_order).slug, a.chapter, a.verse)


# ---------------------------------------------------------------------------------------------------
# Reference strings
# ---------------------------------------------------------------------------------------------------

_REF_RE = re.compile(r"^\s*(?P<book>.+?)\s+(?P<ch>\d{1,3})\s*[:.]\s*(?P<v>\d{1,3})\s*$")
_CV_RE = re.compile(r"^\s*(\d{1,3})\s*[:.]\s*(\d{1,3})\s*$")


def parse_cv(text: str) -> Ref:
    """'9:22' -> (9, 22)."""
    m = _CV_RE.match(str(text))
    if not m:
        raise ValueError("not a chapter:verse reference: %r" % text)
    return (int(m.group(1)), int(m.group(2)))


def cv(ref: Sequence[int]) -> str:
    """(9, 22) -> '9:22'."""
    return "%d:%d" % (int(ref[0]), int(ref[1]))


def parse_ref(text: str) -> Tuple[str, int, int]:
    """'psalms 9:22' / 'Psalms 9:22' / 'PSA 9.22' / '1 Kingdoms 2:3' -> (slug, chapter, verse).

    Lettered verses ('4:37c') are rejected rather than folded silently: Saints.Bible folds lettered
    verses into their base verse (see ``studio.lexica.versification``), and a caller that wants that
    should fold explicitly.
    """
    m = _REF_RE.match(str(text))
    if not m:
        raise ValueError("not a book chapter:verse reference: %r" % text)
    return (book(m.group("book")).slug, int(m.group("ch")), int(m.group("v")))


def format_ref(book_key: Union[str, int], chapter: int, verse: int, style: str = "slug") -> str:
    """'psalms 9:22' (style 'slug'), 'Psalms 9:22' ('title'), 'PSA 9:22' ('usfm')."""
    b = book(book_key)
    name = {"slug": b.slug, "title": b.title, "usfm": b.usfm}.get(style)
    if name is None:
        raise ValueError("unknown style %r" % style)
    return "%s %d:%d" % (name, int(chapter), int(verse))


def format_source_ref(lang: str, book_key: Union[str, int], ref: Sequence[int]) -> str:
    """'hebrew psalms 10:1': a reference in a language's own (source-native) numbering."""
    return "%s %s" % (norm_lang(lang), format_ref(book_key, ref[0], ref[1]))


def sort_refs(refs: Iterable[Sequence[int]]) -> List[Ref]:
    return sorted((int(r[0]), int(r[1])) for r in refs)


def saints_verses(book_key: Union[str, int], chapter: Optional[int] = None) -> List[Ref]:
    """The Saints.Bible verses of a book (or one chapter) in order, from the versification inventory.

    Empty for a book outside the canon is impossible (``book`` raises); empty for a chapter the site
    does not have.
    """
    from ..lexica import versification as vf
    b = book(book_key)
    chapters = vf.inventory(vf.SAINTS).get(b.slug, {})
    keys = [chapter] if chapter is not None else sorted(chapters)
    return [(c, v) for c in keys for v in sorted(chapters.get(c, ()))]
