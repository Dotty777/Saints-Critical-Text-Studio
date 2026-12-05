"""The explicit cross-language verse map of the trilingual layer, keyed by Saints.Bible verses.

Built ONLY from the public functions of ``studio.lexica.versification`` (``from_saints``, ``to_saints``,
``inventory``, ``saints_has``, ``to_extra_site_anchor``, ``is_duplicate_or_placeholder``); no numbering is
re-derived here and no verse is ever paired with another by raw number.  Read that module's docstring
for what the numbers mean: Saints.Bible numbering (the hub) is the live site's; the source-native
numbering is Studio Greek (Swete; Theodotion Daniel), MT for the Hebrew and the native Sixto-Clementine
Vulgate for the Latin — the numbering of the committed chapter exports (``exports.py``).

For each Saints verse and each language the row gives

``refs``         the source verses (source-native ``(chapter, verse)``, in source order) whose counterpart
                 includes this Saints verse (``from_saints``);
``cardinality``  ``'0'``, ``'1'`` or ``'many'`` (``len(refs)``) — never a silent 1:1 assumption;
``shared``       for every ref that maps onto SEVERAL Saints verses: its full ordered Saints target list
                 (``to_saints``).  The first target holds most of the source verse's text (versification
                 docstring, second review) and is where the Concordance pack files its words;
``status``       one of the four states of build spec §5, with a machine-readable ``reason``.

Status rules (decided in this order):

1. ``missing_data`` / ``language_lacks_book`` — the language's Studio stream has no such book at all
   (``to_saints`` / ``from_saints`` answer ``[]`` for every verse): Hebrew 1-2 Maccabees, Wisdom, Sirach
   and the whole NT.  The Greek and Latin streams hold all 70 books.
2. ``missing_material`` / ``no_counterpart`` — the language has the book but no source verse maps to this
   Saints verse (e.g. MT has no counterpart of the Greek Dan 3:24-90; the Studio Greek, which is
   Theodotion, has none of the Old Greek Dan 6:16).
3. ``uncertain_alignment`` / ``shared_source_verse`` — at least one ref is shared, i.e. it maps onto several
   Saints verses (one-to-several, which also makes the row many-to-many when other refs are present).
   The versification module records which Saints verse holds MOST of such a verse (the order of its
   targets, re-read twice), but not where the text divides: a word-level split "the filing does not
   support".  So this Saints verse's text in that language is a partial span of unknown extent.
   Exception — ``aligned`` / ``shared_source_verse_reviewed`` with a note: when every shared ref of the
   row is in ``REVIEWED_SHARED``, a table of the shared verses whose division between the Saints verses
   the versification docstring documents clause by clause (only Latin Sirach 42:1 on 4 Dec 2026).  The
   general statement that every first target was re-read documents the ORDER, not the split, and does
   not qualify; it is recorded as a note on every shared row instead.
4. ``aligned`` — every ref maps wholly onto this Saints verse: ``one_to_one`` (one ref) or
   ``several_whole_source_verses`` (many to one: the Saints verse joins whole source verses, e.g. Saints
   Ps 10:1 = Latin 10:1 + 10:2, Saints Dan 4:37 = Theodotion 4:37 + 4:1-3).
5. A second mapping opinion (``opinions=`` — e.g. a TVTMS table supplied by another module) that gives a
   different set of refs turns any status except ``missing_data`` into ``uncertain_alignment`` /
   ``mapping_sources_disagree``; both opinions are kept in ``opinions`` and the Studio's own refs stay in
   ``refs``.  Agreement changes nothing (it is recorded).  An opinion of ``None`` means "no opinion".

``unmapped_source_verses(lang, book)`` lists the other direction: source verses with no Saints
counterpart (``to_saints == []``), e.g. MT Jer 33:14-26, the Theodotion-only Daniel verses, the Studio
Greek's duplicate verses.  Each is placed after the Saints verse of the nearest preceding mapped source
verse (its FIRST target, ``(0, 0)`` before the first verse of the book) — the same placement rule as
``studio.concordance_layer`` uses for the site's "unplaced" verses.  Their status is ``missing_material``
on the Saints side (the Saints.Bible numbering has no slot for that text).

``row_texts(row, reader)`` attaches the export texts of each ref (``exports.ExportsReader``) and refines
the status with what the files say: an absent chapter file is ``missing_data`` (``export_chapter_absent``
...), an absent verse in a present file ``missing_material`` (``verse_absent_in_export``).

Exports newer than the pinned versification (local mode).  ``studio.lexica.versification`` is a pinned
snapshot: its inventories list the verses of the Studio streams on 18 Nov 2026.  What it does with the books
newer exports add, checked on 5 Dec 2026 (commit 8cba0d5 tables):

* Latin Daniel 13:1-65 (Susanna) and 14:1-42 (Bel) ARE in the pinned Latin inventory; ``to_saints`` gives ``[]``
  for all 107 (the Saints.Bible inventory has Daniel 1-12 only: no Susanna, no Bel), so they are ordinary
  source-only verses (``no_saints_counterpart``, extra-site anchors (13, v) / (14, v)), placed after Saints 12:13;
* the pinned Greek and Hebrew inventories stop at Daniel 12 (Studio Greek Daniel = Theodotion 1-12), and no
  inventory (Saints.Bible included) has Tobit, which is not one of the 70 books (``refs.book('tobit')`` raises).

A verse that a language's export holds but its pinned inventory does not know (a Greek Daniel 13-14 in a newer
local export, any verse of a non-canon book such as Tobit, a verse added inside a known chapter) is never mapped
by its number and never dropped silently: ``export_only_source_verses(lang, book, reader)`` lists it as a
source-only row with ``kind`` / ``reason`` ``not_in_pinned_versification`` and status ``uncertain_alignment``
(``extra_site_anchor`` None: versification's own fallback would file it at the same chapter:verse, which is a
pairing by number), placed like the other source-only verses (``after_saints``; ``before_saints`` is the first
Saints target of the next mapped source verse, None at the end of the book).  ``unmapped_source_verses(...,
reader=reader)`` merges them in source order.  ``row_texts`` then marks a Saints verse that the pinned map
leaves without counterpart (``missing_material`` / ``no_counterpart``) as ``uncertain_alignment`` /
``not_in_pinned_versification`` when such a verse lies in the source gap around it (between its
``after_saints`` and ``before_saints``), and a language the pinned map lacks the book for (``missing_data`` /
``language_lacks_book``) likewise when the export does hold the book.  ``language_book_status(lang, book,
reader=reader)`` reports a book the export holds but the pinned tables lack (e.g. Tobit) as
``uncertain_alignment`` / ``not_in_pinned_versification``, and ``missing_data`` only when the export lacks it.
With the public exports (8cba0d5) none of this fires: their verse sets equal the pinned inventories.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from types import MappingProxyType
from typing import Any, Callable, Dict, FrozenSet, Iterable, Iterator, List, Mapping, Optional, Sequence, Tuple, Union

from ..lexica import versification as vf
from .refs import (
    LANGS,
    PRESENT,
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    Ref,
    book as book_info,
    cv,
    encode_anchor,
    is_canon_book,
    norm_lang,
)
from .exports import norm_book_key

# Machine-readable reasons ------------------------------------------------------------------------
REASON_BOOK_NOT_IN_STUDIO = "book_not_in_studio"            # not one of the 70 books (e.g. Tobit)
REASON_LANGUAGE_LACKS_BOOK = "language_lacks_book"
REASON_NO_COUNTERPART = "no_counterpart"
REASON_ONE_TO_ONE = "one_to_one"
REASON_WHOLE_VERSES = "several_whole_source_verses"
REASON_SHARED = "shared_source_verse"
REASON_SHARED_REVIEWED = "shared_source_verse_reviewed"
REASON_SOURCES_DISAGREE = "mapping_sources_disagree"
REASON_NO_SAINTS_COUNTERPART = "no_saints_counterpart"
REASON_DUPLICATE = "duplicate_or_placeholder"
REASON_EXPORT_PARTIAL = "some_source_verses_absent_in_export"
REASON_NOT_IN_PINNED = "not_in_pinned_versification"   # the export holds verses the pinned inventory lacks

#: ``UnmappedSourceVerse.kind`` values.
KIND_SOURCE_ONLY = "source_only"
KIND_DUPLICATE = "duplicate_or_placeholder"
KIND_NOT_IN_PINNED = "not_in_pinned_versification"

#: Name under which the Studio's own mapping appears in ``LangMapping.opinions``.
PRIMARY_OPINION = "versification"

#: Shared source verses whose division between Saints verses the versification docstring documents
#: clause by clause.  (lang, book, chapter, verse) -> where it is documented.  A test checks that every
#: entry is still a one-to-several verse of ``to_saints``, so the table cannot drift silently.
REVIEWED_SHARED: Mapping[Tuple[str, str, int, int], str] = MappingProxyType({
    ("latin", "sirach", 42, 1): (
        "studio.lexica.versification docstring, follow-up reconciliation 25 Nov 2026: Latin Sirach 42:1 "
        "> 41:24,41:23,42:1 'preserving all three Vulgate clauses: 41:26 + 41:27 + 42:1' (Saints numbering)"
    ),
})

#: Book-level facts from the versification docstring that every row of the book should carry.
BOOK_NOTES: Mapping[Tuple[str, str], str] = MappingProxyType({
    ("greek", "daniel"): (
        "Studio Greek Daniel is Theodotion; Saints.Bible translates the Old Greek. Paired by Rahlfs' common "
        "verse numbers, confirmed by reading for every verse except 5:25 (= Old Greek 5:17) and 6:16 (no "
        "counterpart); Theodotion 4:1-3 is the Old Greek 4:37c (versification docstring)."
    ),
    ("greek", "judges"): (
        "Studio Greek Judges is the B text; Saints.Bible translates the A text. Their verse divisions agree "
        "(versification docstring)."
    ),
})

OpinionSource = Union[Callable[[str, str, int, int], Optional[Sequence[Sequence[int]]]],
                      Mapping[Tuple[str, str, int, int], Optional[Sequence[Sequence[int]]]]]


# ---------------------------------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------------------------------

def _refs_list(refs: Iterable[Sequence[int]]) -> Tuple[Ref, ...]:
    return tuple((int(r[0]), int(r[1])) for r in refs)


@dataclass(frozen=True)
class LangMapping:
    """One language's correspondence for one Saints verse."""

    lang: str
    refs: Tuple[Ref, ...]
    cardinality: str                                  # '0' | '1' | 'many'
    shared: Mapping[Ref, Tuple[Ref, ...]]             # ref -> full ordered Saints targets (only shared refs)
    status: str
    reason: str
    notes: Tuple[str, ...] = ()
    opinions: Mapping[str, Optional[Tuple[Ref, ...]]] = field(default_factory=lambda: MappingProxyType({}))
    saints: Ref = (0, 0)                              # the Saints verse this mapping belongs to

    def is_primary(self, ref: Sequence[int]) -> bool:
        """True when this Saints verse is the first target of ``ref`` (holds most of its text)."""
        r = (int(ref[0]), int(ref[1]))
        targets = self.shared.get(r)
        return True if targets is None else targets[0] == self.saints

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lang": self.lang,
            "refs": [list(r) for r in self.refs],
            "cardinality": self.cardinality,
            "shared": [{"ref": list(r), "targets": [list(t) for t in ts], "primary": ts[0] == self.saints}
                       for r, ts in self.shared.items()],
            "status": self.status,
            "reason": self.reason,
            "notes": list(self.notes),
            "opinions": {k: (None if v is None else [list(r) for r in v]) for k, v in self.opinions.items()},
        }


@dataclass(frozen=True)
class SaintsRow:
    """The three-language correspondence of one Saints.Bible verse."""

    book: str
    chapter: int
    verse: int
    anchor: int
    langs: Mapping[str, LangMapping]

    def __getitem__(self, lang: str) -> LangMapping:
        return self.langs[norm_lang(lang)]

    @property
    def ref(self) -> Ref:
        return (self.chapter, self.verse)

    def to_dict(self) -> Dict[str, Any]:
        return {"book": self.book, "chapter": self.chapter, "verse": self.verse, "anchor": self.anchor,
                "langs": {l: m.to_dict() for l, m in self.langs.items()}}


@dataclass(frozen=True)
class UnmappedSourceVerse:
    """A source verse with no Saints.Bible counterpart, placed after a Saints verse."""

    lang: str
    book: str
    ref: Ref                               # source-native
    after_saints: Ref                      # (0, 0) = before the first verse of the book
    after_source: Optional[Ref]            # the nearest preceding mapped source verse
    kind: str                              # 'source_only' | 'duplicate_or_placeholder' | 'not_in_pinned_versification'
    extra_site_anchor: Optional[Ref]       # studio.db extra-site anchor (subverse 9), None for duplicates
    status: str = STATUS_MISSING_MATERIAL
    reason: str = REASON_NO_SAINTS_COUNTERPART
    before_saints: Optional[Ref] = None    # first Saints target of the next mapped source verse (None: book end)
    notes: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {"lang": self.lang, "book": self.book, "ref": list(self.ref), "after_saints": list(self.after_saints),
                "after_source": list(self.after_source) if self.after_source else None, "kind": self.kind,
                "extra_site_anchor": list(self.extra_site_anchor) if self.extra_site_anchor else None,
                "status": self.status, "reason": self.reason,
                "before_saints": list(self.before_saints) if self.before_saints else None, "notes": list(self.notes)}


# ---------------------------------------------------------------------------------------------------
# Book level
# ---------------------------------------------------------------------------------------------------

def language_has_book(lang: str, book_slug: str) -> bool:
    """Whether the language's Studio stream holds the book (the versification inventory)."""
    return book_slug in vf.inventory(norm_lang(lang))


def language_book_status(lang: str, book_slug: str, *, reader: Any = None) -> Tuple[str, str]:
    """('present', 'ok') or ('missing_data', reason) for a language and book.

    A book outside the 70-book canon (e.g. 'tobit') is ``missing_data`` / ``book_not_in_studio`` in every
    language: the public Studio exports hold no Tobit, Judith or Baruch at all.  With a ``reader``
    (``exports.ExportsReader``) the export's real coverage decides: a book the export holds but the pinned
    versification lacks (a local Tobit, or a language the pinned tables lack the book for) is
    ``('uncertain_alignment', 'not_in_pinned_versification')``; ``missing_data`` only when the export lacks it.
    """
    lang = norm_lang(lang)
    canon = is_canon_book(book_slug)
    slug = book_info(book_slug).slug if canon else norm_book_key(book_slug)
    if canon and language_has_book(lang, slug):
        return PRESENT, "ok"
    if reader is not None and reader.chapter_files(lang, slug):
        return STATUS_UNCERTAIN, REASON_NOT_IN_PINNED
    return STATUS_MISSING_DATA, (REASON_LANGUAGE_LACKS_BOOK if canon else REASON_BOOK_NOT_IN_STUDIO)


# ---------------------------------------------------------------------------------------------------
# Opinions
# ---------------------------------------------------------------------------------------------------

def _as_callable(source: OpinionSource) -> Callable[[str, str, int, int], Optional[Sequence[Sequence[int]]]]:
    if callable(source):
        return source  # type: ignore[return-value]
    table = source

    def lookup(lang: str, book: str, chapter: int, verse: int):
        return table.get((lang, book, int(chapter), int(verse)))
    return lookup


def _normalise_opinions(opinions: Optional[Mapping[str, OpinionSource]]) -> Dict[str, Callable]:
    out: Dict[str, Callable] = {}
    for name, src in (opinions or {}).items():
        if name == PRIMARY_OPINION:
            raise ValueError("%r is reserved for the Studio's own mapping" % PRIMARY_OPINION)
        out[str(name)] = _as_callable(src)
    return out


# ---------------------------------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------------------------------

def _lang_mapping(lang: str, slug: str, chapter: int, verse: int, opinions: Dict[str, Callable],
                  reviewed: Mapping[Tuple[str, str, int, int], str]) -> LangMapping:
    saints = (chapter, verse)
    notes: List[str] = []
    if (lang, slug) in BOOK_NOTES:
        notes.append(BOOK_NOTES[(lang, slug)])

    if not language_has_book(lang, slug):
        refs: Tuple[Ref, ...] = ()
        status, reason = STATUS_MISSING_DATA, REASON_LANGUAGE_LACKS_BOOK
        shared: Dict[Ref, Tuple[Ref, ...]] = {}
    else:
        refs = _refs_list(vf.from_saints(lang, slug, chapter, verse))
        shared = {}
        for r in refs:
            targets = _refs_list(vf.to_saints(lang, slug, r[0], r[1]))
            if len(targets) > 1:
                shared[r] = targets
        if not refs:
            status, reason = STATUS_MISSING_MATERIAL, REASON_NO_COUNTERPART
        elif shared:
            unreviewed = [r for r in shared if (lang, slug, r[0], r[1]) not in reviewed]
            for r, targets in shared.items():
                where = "holds most of it" if targets[0] == saints else "holds a part of it (%s holds most)" % cv(targets[0])
                notes.append("%s %s is shared by Saints %s; this verse %s; the split point is not recorded"
                             % (lang, cv(r), ", ".join(cv(t) for t in targets), where))
            if unreviewed:
                status, reason = STATUS_UNCERTAIN, REASON_SHARED
            else:
                status, reason = STATUS_ALIGNED, REASON_SHARED_REVIEWED
                for r in shared:
                    notes.append("reviewed division: " + reviewed[(lang, slug, r[0], r[1])])
        elif len(refs) == 1:
            status, reason = STATUS_ALIGNED, REASON_ONE_TO_ONE
        else:
            status, reason = STATUS_ALIGNED, REASON_WHOLE_VERSES
            notes.append("Saints %s joins %d whole %s verses (%s), listed in source order"
                         % (cv(saints), len(refs), lang, ", ".join(cv(r) for r in refs)))

    ops: Dict[str, Optional[Tuple[Ref, ...]]] = {PRIMARY_OPINION: refs if status != STATUS_MISSING_DATA else None}
    for name, fn in opinions.items():
        got = fn(lang, slug, chapter, verse)
        other = None if got is None else _refs_list(got)
        ops[name] = other
        if other is None:
            continue
        if status == STATUS_MISSING_DATA:
            if other:
                notes.append("%s gives %s %s but the Studio holds no %s data for this book"
                             % (name, lang, ", ".join(cv(r) for r in other), lang))
            continue
        if sorted(other) != sorted(refs):
            notes.append("%s maps Saints %s to %s %s; the Studio's versification gives %s (was %s / %s)"
                         % (name, cv(saints), lang, ", ".join(cv(r) for r in other) or "nothing",
                            ", ".join(cv(r) for r in refs) or "nothing", status, reason))
            status, reason = STATUS_UNCERTAIN, REASON_SOURCES_DISAGREE

    card = "0" if not refs else ("1" if len(refs) == 1 else "many")
    return LangMapping(lang=lang, refs=refs, cardinality=card, shared=MappingProxyType(shared), status=status,
                       reason=reason, notes=tuple(notes), opinions=MappingProxyType(ops), saints=saints)


def saints_row(book_slug: str, chapter: int, verse: int, *, opinions: Optional[Mapping[str, OpinionSource]] = None,
               reviewed: Optional[Mapping[Tuple[str, str, int, int], str]] = None) -> SaintsRow:
    """The row of one Saints.Bible verse.

    Raises ``KeyError`` when the book is outside the canon or the site has no such verse (lettered
    site verses are folded into their base verse by the versification module).  ``opinions`` maps a
    source name to a second mapping opinion (callable ``(lang, book, ch, v) -> refs | None`` or a table
    keyed ``(lang, book, ch, v)``); ``reviewed`` replaces ``REVIEWED_SHARED``.
    """
    slug = book_info(book_slug).slug
    chapter, verse = int(chapter), int(verse)
    if not vf.saints_has(slug, chapter, verse):
        raise KeyError("Saints.Bible has no %s %d:%d" % (slug, chapter, verse))
    ops = _normalise_opinions(opinions)
    rev = REVIEWED_SHARED if reviewed is None else reviewed
    langs = {lang: _lang_mapping(lang, slug, chapter, verse, ops, rev) for lang in LANGS}
    return SaintsRow(slug, chapter, verse, encode_anchor(slug, chapter, verse), MappingProxyType(langs))


def chapter_rows(book_slug: str, chapter: int, **kw: Any) -> List[SaintsRow]:
    """Rows of every Saints verse of one chapter, in order (empty when the site has no such chapter)."""
    slug = book_info(book_slug).slug
    verses = sorted(vf.inventory(vf.SAINTS).get(slug, {}).get(int(chapter), ()))
    return [saints_row(slug, int(chapter), v, **kw) for v in verses]


def book_rows(book_slug: str, **kw: Any) -> List[SaintsRow]:
    """Rows of every Saints verse of a book, in order."""
    slug = book_info(book_slug).slug
    out: List[SaintsRow] = []
    for c in sorted(vf.inventory(vf.SAINTS).get(slug, {})):
        out.extend(chapter_rows(slug, c, **kw))
    return out


def iter_rows(books: Optional[Iterable[str]] = None, **kw: Any) -> Iterator[SaintsRow]:
    """Rows of every Saints verse of the given books (default: all 70, canonical order)."""
    from .refs import books as all_books
    slugs = [book_info(b).slug for b in books] if books is not None else [b.slug for b in all_books()]
    for slug in slugs:
        yield from book_rows(slug, **kw)


def status_counts(books: Optional[Iterable[str]] = None, **kw: Any) -> Dict[str, Dict[str, int]]:
    """{lang: {status: n, 'reason:<reason>': n}} over the Saints verses of the given books."""
    out: Dict[str, Counter] = {lang: Counter() for lang in LANGS}
    for row in iter_rows(books, **kw):
        for lang, m in row.langs.items():
            out[lang][m.status] += 1
            out[lang]["reason:" + m.reason] += 1
    return {lang: dict(c) for lang, c in out.items()}


# ---------------------------------------------------------------------------------------------------
# Source verses without a Saints counterpart
# ---------------------------------------------------------------------------------------------------

def unmapped_source_verses(lang: str, book_slug: str, *, reader: Any = None) -> List[UnmappedSourceVerse]:
    """Source verses of ``lang`` with no Saints.Bible counterpart, in source order.

    Empty when the language has no such book (see ``language_book_status``).  ``after_saints`` is the
    first Saints target of the nearest preceding mapped source verse ((0, 0) before the first one), as
    in ``studio.concordance_layer``; ``extra_site_anchor`` is where ``studio.db`` files the verse's words
    (subverse 9), ``None`` for confirmed duplicates / placeholders, which are never indexed.

    With ``reader`` (``exports.ExportsReader``), the verses the export holds but the pinned inventory lacks
    (``export_only_source_verses``) are merged in, in source order; a book outside the canon is then accepted
    (its verses are all of that kind).  Without a reader a non-canon book raises ``KeyError`` as before.
    """
    lang = norm_lang(lang)
    if reader is not None:
        canon = is_canon_book(book_slug)
        slug = book_info(book_slug).slug if canon else norm_book_key(book_slug)
        pinned = unmapped_source_verses(lang, slug) if canon else []
        extra = export_only_source_verses(lang, slug, reader)
        return sorted(pinned + extra, key=lambda u: u.ref) if extra else pinned
    slug = book_info(book_slug).slug
    if not language_has_book(lang, slug):
        return []
    chapters = vf.inventory(lang)[slug]
    out: List[UnmappedSourceVerse] = []
    last_saints: Ref = (0, 0)
    last_source: Optional[Ref] = None
    for c in sorted(chapters):
        for v in sorted(chapters[c]):
            targets = vf.to_saints(lang, slug, c, v)
            if targets:
                last_saints = (int(targets[0][0]), int(targets[0][1]))
                last_source = (c, v)
                continue
            dup = vf.is_duplicate_or_placeholder(lang, slug, c, v)
            anchor = vf.to_extra_site_anchor(lang, slug, c, v)
            out.append(UnmappedSourceVerse(
                lang=lang, book=slug, ref=(c, v), after_saints=last_saints, after_source=last_source,
                kind=KIND_DUPLICATE if dup else KIND_SOURCE_ONLY,
                extra_site_anchor=(int(anchor[0]), int(anchor[1])) if anchor else None,
                reason=REASON_DUPLICATE if dup else REASON_NO_SAINTS_COUNTERPART,
            ))
    return out


def _pinned_chapters(lang: str, slug: str) -> Mapping[int, frozenset]:
    return vf.inventory(lang).get(slug, {})


@lru_cache(maxsize=512)
def _export_only(lang: str, slug: str, held: Tuple[Tuple[int, FrozenSet[int]], ...]) -> Tuple[UnmappedSourceVerse, ...]:
    pinned = _pinned_chapters(lang, slug)
    extra = sorted((c, v) for c, vs in held for v in vs if v not in pinned.get(c, ()))
    if not extra:
        return ()
    extra_set = set(extra)
    canon = is_canon_book(slug)
    mapped = canon and language_has_book(lang, slug)
    keys = sorted({(c, v) for c, vs in pinned.items() for v in vs} | extra_set)
    rows: List[Dict[str, Any]] = []
    pending: List[int] = []
    last_saints: Ref = (0, 0)
    last_source: Optional[Ref] = None
    for c, v in keys:
        if (c, v) in extra_set:
            rows.append({"ref": (c, v), "after_saints": last_saints, "after_source": last_source, "before": None})
            pending.append(len(rows) - 1)
            continue
        targets = vf.to_saints(lang, slug, c, v) if mapped else []
        if targets:
            first = (int(targets[0][0]), int(targets[0][1]))
            for i in pending:
                rows[i]["before"] = first
            pending = []
            last_saints, last_source = first, (c, v)
    out: List[UnmappedSourceVerse] = []
    for r in rows:
        c, v = r["ref"]
        if not canon:
            why = "%s is not one of the 70 books of this checkout's canon: no pinned versification" % slug
        elif not pinned:
            why = "the pinned %s inventory has no %s" % (lang, slug)
        elif c not in pinned:
            why = "the pinned %s inventory of %s has no chapter %d" % (lang, slug, c)
        else:
            why = "the pinned %s inventory of %s %d has no verse %d" % (lang, slug, c, v)
        note = ("the export holds %s %s %d:%d but %s; no Saints.Bible counterpart is assumed and it is never "
                "paired by its number" % (lang, slug, c, v, why))
        out.append(UnmappedSourceVerse(
            lang=lang, book=slug, ref=(c, v), after_saints=r["after_saints"], after_source=r["after_source"],
            kind=KIND_NOT_IN_PINNED, extra_site_anchor=None, status=STATUS_UNCERTAIN, reason=REASON_NOT_IN_PINNED,
            before_saints=r["before"], notes=(note,),
        ))
    return tuple(out)


def export_only_source_verses(lang: str, book_slug: str, reader: Any) -> List[UnmappedSourceVerse]:
    """Verses ``reader``'s export of ``book_slug`` in ``lang`` holds that the pinned versification inventory
    does not know, as source-only rows (kind / reason ``not_in_pinned_versification``, status
    ``uncertain_alignment``, no extra-site anchor), in source order.  Works for books outside the canon (all
    their verses).  Empty for the public exports (their verse sets equal the inventories).
    """
    lang = norm_lang(lang)
    slug = book_info(book_slug).slug if is_canon_book(book_slug) else norm_book_key(book_slug)
    held = reader.verse_inventory(lang, slug)
    if not held:
        return []
    return list(_export_only(lang, slug, tuple(sorted(held.items()))))


# ---------------------------------------------------------------------------------------------------
# Texts from the chapter exports
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LangTexts:
    """A language's source verses for one Saints verse, with the status refined by the export files."""

    lang: str
    mapping: LangMapping
    lookups: Tuple[Any, ...]          # exports.VerseLookup per ref, in ref order
    status: str
    reason: str
    notes: Tuple[str, ...] = ()       # why the status differs from the mapping's (local mode)

    @property
    def texts(self) -> List[Tuple[Ref, str]]:
        """(source ref, critical text) of every ref whose verse is present."""
        return [((l.chapter, l.verse), l.text) for l in self.lookups if l.status == PRESENT]

    def to_dict(self) -> Dict[str, Any]:
        return {"lang": self.lang, "status": self.status, "reason": self.reason, "notes": list(self.notes),
                "mapping": self.mapping.to_dict(), "lookups": [l.to_dict() for l in self.lookups]}


def _unpinned_refinement(lang: str, row: SaintsRow, m: LangMapping, reader: Any) -> Optional[Tuple[str, str, Tuple[str, ...]]]:
    """(status, reason, notes) when export verses the pinned inventory lacks could be this verse's counterpart."""
    if m.status == STATUS_MISSING_DATA and m.reason == REASON_LANGUAGE_LACKS_BOOK:
        files = reader.chapter_files(lang, row.book)
        if files:
            return (STATUS_UNCERTAIN, REASON_NOT_IN_PINNED,
                    ("the export holds %s %s (%d chapter files) but the pinned versification has no %s %s; none of "
                     "its verses is paired with Saints %s" % (lang, row.book, len(files), lang, row.book, cv(row.ref)),))
        return None
    if m.status == STATUS_MISSING_MATERIAL and m.reason == REASON_NO_COUNTERPART:
        cands = [u for u in export_only_source_verses(lang, row.book, reader)
                 if u.after_saints < row.ref and (u.before_saints is None or row.ref < u.before_saints)]
        if cands:
            return (STATUS_UNCERTAIN, REASON_NOT_IN_PINNED,
                    ("the pinned versification gives no %s counterpart, but the export holds %s %s, which the "
                     "pinned inventory lacks, in the source gap around Saints %s; it may be the counterpart"
                     % (lang, lang, ", ".join(cv(u.ref) for u in cands), cv(row.ref)),))
    return None


def row_texts(row: SaintsRow, reader: Any, *, pinned_check: bool = True) -> Dict[str, LangTexts]:
    """Attach the export texts (``reader`` is an ``exports.ExportsReader``) to every language of a row.

    Status refinement: the mapping's ``missing_data`` and ``missing_material`` stand; otherwise any ref
    whose chapter file is absent / unreadable / excluded makes the language ``missing_data`` (reason
    from the loader); refs all absent from present files make it ``missing_material``
    (``verse_absent_in_export``); some absent make it ``uncertain_alignment``
    (``some_source_verses_absent_in_export``); else the mapping's status is kept.

    Local mode (``pinned_check``, on by default): a ``missing_material`` / ``no_counterpart`` language becomes
    ``uncertain_alignment`` / ``not_in_pinned_versification`` when the export holds verses the pinned inventory
    lacks in the source gap around this Saints verse, and a ``missing_data`` / ``language_lacks_book`` language
    when the export holds the book (module docstring).  Never fires on the public exports.
    """
    out: Dict[str, LangTexts] = {}
    for lang, m in row.langs.items():
        if m.status == STATUS_MISSING_DATA or not m.refs:
            refined = _unpinned_refinement(lang, row, m, reader) if pinned_check else None
            if refined is not None:
                out[lang] = LangTexts(lang, m, (), refined[0], refined[1], refined[2])
            else:
                out[lang] = LangTexts(lang, m, (), m.status, m.reason)
            continue
        lookups = tuple(reader.verses(lang, row.book, m.refs))
        data_gap = [l for l in lookups if l.status == STATUS_MISSING_DATA]
        absent = [l for l in lookups if l.status == STATUS_MISSING_MATERIAL]
        if data_gap:
            status, reason = STATUS_MISSING_DATA, data_gap[0].reason
        elif absent and len(absent) == len(lookups):
            status, reason = STATUS_MISSING_MATERIAL, absent[0].reason
        elif absent:
            status, reason = STATUS_UNCERTAIN, REASON_EXPORT_PARTIAL
        else:
            status, reason = m.status, m.reason
        out[lang] = LangTexts(lang, m, lookups, status, reason)
    return out


__all__ = [
    "REASON_BOOK_NOT_IN_STUDIO", "REASON_LANGUAGE_LACKS_BOOK", "REASON_NO_COUNTERPART", "REASON_ONE_TO_ONE",
    "REASON_WHOLE_VERSES", "REASON_SHARED", "REASON_SHARED_REVIEWED", "REASON_SOURCES_DISAGREE",
    "REASON_NO_SAINTS_COUNTERPART", "REASON_DUPLICATE", "REASON_EXPORT_PARTIAL", "REASON_NOT_IN_PINNED",
    "KIND_SOURCE_ONLY", "KIND_DUPLICATE", "KIND_NOT_IN_PINNED", "PRIMARY_OPINION",
    "REVIEWED_SHARED", "BOOK_NOTES", "LangMapping", "SaintsRow", "UnmappedSourceVerse", "LangTexts",
    "language_has_book", "language_book_status", "saints_row", "chapter_rows", "book_rows", "iter_rows",
    "status_counts", "unmapped_source_verses", "export_only_source_verses", "row_texts",
]
