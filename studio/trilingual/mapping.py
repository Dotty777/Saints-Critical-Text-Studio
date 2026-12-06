"""The explicit cross-language verse map of the trilingual layer, keyed by Saints.Bible verses.

Built ONLY from the public functions of ``studio.lexica.versification`` (``from_saints``, ``to_saints``,
``inventory``, ``saints_has``, ``to_extra_site_anchor``, ``is_duplicate_or_placeholder``); no numbering is
re-derived here and no verse is ever paired with another by raw number.  The one addition is the reviewed
table ``PARTIAL_SOURCES`` (rule 6 below: Sirach 1:1, which holds the Prologue, split with the Concordance
site's own ``studio.concordance_site.split_sirach_prologue``).  Read that module's docstring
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
   Scope gate (Codex QA on 0ba6960): an opinion that declares ``opinion_scope`` =
   ``OPINION_SCOPE_GREEK_SOURCE`` (the TVTMS opinion, ``versions.tvtms.mapping_opinion``) is a statement about
   WHOLE Studio Greek source verses.  When a Greek ref of this Saints verse is shared (it maps onto several
   Saints verses), its answer is about the whole span, not about this verse, so it is compared at span level
   (``span_opinion``): the span is every Saints verse linked to this one through shared Studio Greek verses;
   the opinion's union over the span is compared with the Studio's union of refs over the span.  ``agree``:
   equal; ``covers_part``: the opinion names only refs the Studio also maps into the span, and every Studio
   ref of the span that it leaves out it names at a Saints verse OUTSIDE the span that the Studio does not give
   that ref -- for a landing verse inside another span: not over that span, or flagged at that verse by that
   span's own verse-level checks below -- (where the placement is compared, and flagged, in turn); anything else is ``disagree``: a ref the
   Studio maps elsewhere, a left-out Studio ref of the span that the opinion names only at Saints verses the
   Studio also gives it (``elsewhere_held``: no comparison anywhere would show the difference -- Latin Sir 51:15,
   Saints 51:10 and 51:11 in the Studio, Greek 51:11 = Saints 51:10 only in TVTMS), a left-out Studio ref the
   opinion names at no Saints verse and converts (reverse, ``source_greek_refs``) to nothing or to a Greek ref
   the Studio has (``unplaced``), one side empty, or (opinions exposing ``by_greek_ref``,
   below) a shared Greek verse of the span whose own whole-verse answer names a ref that none of ITS Saints
   targets has in the Studio (``SpanOpinion.via_conflicts``: a span chained by several shared Greek verses --
   Saints Jer 10:4, 10:5, 10:9 via Greek 10:5 and 10:9 -- can match as a union while TVTMS puts Greek 10:5 at MT
   10:5, which the Studio gives only Saints 10:5, a verse Greek 10:5 does not reach).  ``disagree`` makes every
   verse of the span ``uncertain_alignment`` / ``mapping_sources_disagree``, with the span named in the note.
   ``incomplete`` (recorded with a note, no flag) when the comparison cannot be completed and nothing above
   disagrees: the opinion gives no opinion for some (not all) verses of the span, so the union is unknown (then
   only a ref the Studio maps outside the span or a shared Greek verse conflicting as above is a ``disagree``),
   or a left-out Studio ref of the span is one the opinion converts to Greek refs the Studio Greek stream lacks
   (``not_in_studio_stream``, ``OPINION_SOURCE_GREEK_ATTR``): its forward conversion of the Studio Greek drops
   such refs, so it names that Studio ref at no Saints verse for want of a Greek ref to convert, not because it
   places it nowhere (MT / Latin Jer 23:7-8 = TVTMS Greek 23:7-8, which Swete has inside Studio Greek 23:40;
   Latin Sir 6:1 = TVTMS Greek 6:1; the Studio Greek's chapter 6 starts at 6:2).  No opinion for any verse of
   the span is no opinion (nothing recorded).
   The span's UNshared Greek verses (each wholly one Saints verse) are also checked at verse level when the
   opinion exposes ``by_greek_ref`` (``OPINION_BY_GREEK_ATTR``; the TVTMS opinion does): the opinion's refs for
   such a Greek verse must be among that Saints verse's Studio refs, else that verse (only) is
   ``mapping_sources_disagree`` (``SpanOpinion.unshared``).  The span-level record is kept in
   ``span_opinions`` and notes (``'tvtms (span Saints 8:18-19 via Greek 8:18): hebrew 8:18 ...'``, plus, per
   verse, where the opinion places this verse's refs instead); ``opinions[name]`` is then None (no verse-level
   opinion).  Verses whose Greek refs are all unshared, and opinions without a declared scope (tables, plain
   callables), are compared at verse level as before.
6. Partial source verses (``PARTIAL_SOURCES``, reviewed): the Studio Greek and the native Clementine Latin
   Sirach 1:1 hold the translator's Prologue followed by verse 1:1, and the pinned versification places that
   source verse nowhere (``from_saints`` gives ``[]`` for Saints 1:1, ``to_saints`` ``[]`` for source 1:1).
   ``studio.concordance_site.split_sirach_prologue`` (the verified split the Concordance site uses) divides
   it at the opening of 1:1.  The row of Saints Sir 1:1 then has ``refs`` ((1, 1),) with ``partial`` naming
   the part, status ``uncertain_alignment`` / ``source_verse_holds_prologue`` (no text at mapping level, so
   the split cannot be checked); ``row_texts`` checks the export text: an exact split (the marker once, after
   some Prologue text) attaches ONLY the 1:1 part and makes it ``aligned`` / ``prologue_split_exact`` with a
   note; otherwise it stays ``uncertain_alignment`` with the whole source verse and a note.  Never a silent
   1:1: the entry applies only while the pinned versification leaves source 1:1 unmapped or maps it to Saints
   1:1 alone (in both cases the Prologue part stays listed by ``unmapped_source_verses``, as
   ``studio.concordance_site.critical_text_rows`` keeps its unplaced Prologue row in both), and a test pins
   that; any other mapping of it leaves the entry unapplied, with a note.

``unmapped_source_verses(lang, book)`` lists the other direction: source verses with no Saints
counterpart (``to_saints == []``), e.g. MT Jer 33:14-26, the Theodotion-only Daniel verses, the Studio
Greek's duplicate verses.  Each is placed after the Saints verse of the nearest preceding mapped source
verse (its FIRST target, ``(0, 0)`` before the first verse of the book) — the same placement rule as
``studio.concordance_layer`` uses for the site's "unplaced" verses.  Their status is ``missing_material``
on the Saints side (the Saints.Bible numbering has no slot for that text).  The source verse of a
``PARTIAL_SOURCES`` entry stays listed, as its left-out part only: ``kind`` ``prologue``, reason
``unnumbered_prologue`` (Saints.Bible prints the Sirach Prologue without verse numbers), placed before the
first verse of the book like the Concordance site's unplaced "Prologue" row (also if the versification comes to
map that source verse to its Saints verse alone; it then has no extra-site anchor); ``source_only_text`` gives
its text (the Prologue alone when the split is exact, else the whole verse, ``uncertain_alignment``).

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

import dataclasses
import weakref
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from types import MappingProxyType
from typing import Any, Callable, Dict, FrozenSet, Iterable, Iterator, List, Mapping, Optional, Sequence, Tuple, Union

from ..concordance_site import SIRACH_SPLIT_BY_LANG, split_sirach_prologue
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
REASON_HOLDS_PROLOGUE = "source_verse_holds_prologue"  # PARTIAL_SOURCES: the ref holds the Prologue + this verse
REASON_PROLOGUE_SPLIT = "prologue_split_exact"         # row_texts: the export text split exactly (this verse only)
REASON_UNNUMBERED_PROLOGUE = "unnumbered_prologue"     # source-only row: the Prologue part (no Saints verse)

#: ``UnmappedSourceVerse.kind`` values.
KIND_SOURCE_ONLY = "source_only"
KIND_DUPLICATE = "duplicate_or_placeholder"
KIND_NOT_IN_PINNED = "not_in_pinned_versification"
KIND_PROLOGUE = "prologue"                    # the left-out part (Prologue) of a PARTIAL_SOURCES source verse

#: Name under which the Studio's own mapping appears in ``LangMapping.opinions``.
PRIMARY_OPINION = "versification"

#: Scope an opinion callable may declare in its attribute ``opinion_scope`` (rule 5 of the module docstring).
#: Absent (tables, plain callables) = ``OPINION_SCOPE_VERSE``: the answer is about this Saints verse.
OPINION_SCOPE_ATTR = "opinion_scope"
OPINION_SCOPE_VERSE = "saints_verse"
OPINION_SCOPE_GREEK_SOURCE = "whole_studio_greek_source_verses"   # versions.tvtms.mapping_opinion
#: Optional attribute of an ``OPINION_SCOPE_GREEK_SOURCE`` opinion: ``fn.by_greek_ref(lang, book, ch, v)`` -> the
#: opinion's refs for ONE whole Studio Greek verse (None: no opinion).  With it, each Greek verse of a span is also
#: checked on its own (rule 5): an unshared one at verse level, a shared one against the Studio's refs of its own
#: Saints targets; without it the span is compared as a whole only.
OPINION_BY_GREEK_ATTR = "by_greek_ref"
#: Optional attribute of an ``OPINION_SCOPE_GREEK_SOURCE`` opinion: ``fn.source_greek_refs(lang, book, ch, v)`` -> the
#: opinion's Greek refs for ONE verse of ``lang``'s Studio stream, reverse direction, UNfiltered (Greek refs the Studio
#: Greek stream lacks included; None: no opinion).  With it, a Studio ref of a span that the opinion names at no
#: Saints verse because its counterpart is a Greek ref the Studio Greek stream does not have (the opinion's forward
#: conversion drops such refs) is recorded apart (``SpanOpinion.not_in_studio_stream``): not comparable, so the span
#: verdict is ``incomplete``, never ``disagree`` on that ground (rule 5).
OPINION_SOURCE_GREEK_ATTR = "source_greek_refs"

#: ``SpanOpinion.verdict`` values.
SPAN_AGREE = "agree"
SPAN_COVERS_PART = "covers_part"
SPAN_DISAGREE = "disagree"
#: no opinion for some verse of the span, or a Studio ref of the span whose counterpart in the opinion is a Greek ref
#: the Studio Greek stream lacks: the comparison cannot be completed (recorded, no flag)
SPAN_INCOMPLETE = "incomplete"

#: Shared source verses whose division between Saints verses the versification docstring documents
#: clause by clause.  (lang, book, chapter, verse) -> where it is documented.  A test checks that every
#: entry is still a one-to-several verse of ``to_saints``, so the table cannot drift silently.
REVIEWED_SHARED: Mapping[Tuple[str, str, int, int], str] = MappingProxyType({
    ("latin", "sirach", 42, 1): (
        "studio.lexica.versification docstring, follow-up reconciliation 25 Nov 2026: Latin Sirach 42:1 "
        "> Saints 41:27, 41:26, 42:1 (Studio Greek 41:24, 41:23, 42:1), 'preserving all three Vulgate clauses: "
        "41:26 + 41:27 + 42:1' (Saints numbering)"
    ),
})

@dataclass(frozen=True)
class PartialSource:
    """A source verse that holds text with no Saints verse (``left_out``) followed by this Saints verse's text.

    ``split(text)`` -> ``(left_out, part)`` or None when the split is not exact (the marker not found once after
    some left-out text: ``studio.concordance_site.split_sirach_prologue``)."""

    lang: str
    book: str
    saints: Ref
    source: Ref
    code: str                    # concordance_site language code of the split ('grc' / 'lat')
    left_out: str                # what precedes the part: 'Prologue'
    documented: str

    @property
    def marker(self) -> str:
        return SIRACH_SPLIT_BY_LANG[self.code]

    def split(self, text: str) -> Optional[Tuple[str, str]]:
        got = split_sirach_prologue(text or "", self.code)
        return (got[0], got[1]) if got else None

    def describe(self) -> str:
        return ("%s %s %s holds the translator's %s followed by Saints %s; only the part from %r on (the opening of "
                "%s) is Saints %s, split by studio.concordance_site.split_sirach_prologue; the %s has no Saints verse "
                "(Saints.Bible prints it unnumbered)" % (self.lang, self.book, cv(self.source), self.left_out,
                                                         cv(self.saints), self.marker, cv(self.saints),
                                                         cv(self.saints), self.left_out))

    def to_dict(self) -> Dict[str, Any]:
        return {"source": list(self.source), "saints": list(self.saints), "part": "after_" + self.left_out.lower(),
                "left_out": self.left_out, "marker": self.marker, "split_by": "studio.concordance_site.split_sirach_prologue",
                "documented": self.documented}


_SIRACH_PROLOGUE_DOC = (
    "studio/concordance_site.py SIRACH_SPLIT_BY_LANG / split_sirach_prologue (the verified split the Concordance "
    "site uses: the Prologue unplaced, the rest site 1:1); studio.lexica.versification gives no Saints verse for "
    "this source verse (from_saints Saints 1:1 = [], to_saints source 1:1 = []); reviewed 5 Dec 2026 (Codex QA on "
    "0ba6960: the Greek and Latin of Saints Sir 1:1 were reported missing although the export holds them)"
)

#: Reviewed partial-source mappings (rule 6 of the module docstring), keyed ``(lang, book, saints ch, saints v)``.
#: A test checks that the pinned versification still leaves each source verse unmapped (drift guard).
PARTIAL_SOURCES: Mapping[Tuple[str, str, int, int], PartialSource] = MappingProxyType({
    ("greek", "sirach", 1, 1): PartialSource("greek", "sirach", (1, 1), (1, 1), "grc", "Prologue", _SIRACH_PROLOGUE_DOC),
    ("latin", "sirach", 1, 1): PartialSource("latin", "sirach", (1, 1), (1, 1), "lat", "Prologue", _SIRACH_PROLOGUE_DOC),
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
class UnsharedConflict:
    """A verse-level disagreement inside a span (rule 5): the opinion converts an UNshared Studio Greek verse of a
    span verse (a Greek verse that maps wholly onto that one Saints verse) to refs the Studio does not give that
    Saints verse."""

    saints: Ref                              # the Saints verse the unshared Greek verse maps wholly onto
    greek: Ref                               # the unshared Studio Greek verse
    opinion: Tuple[Ref, ...]                 # the opinion's refs for that Greek verse
    studio: Tuple[Ref, ...]                  # the Studio's refs of the Saints verse
    extra: Tuple[Ref, ...]                   # opinion refs not among them

    def to_dict(self) -> Dict[str, Any]:
        return {"saints": list(self.saints), "greek": list(self.greek), "opinion": [list(r) for r in self.opinion],
                "studio": [list(r) for r in self.studio], "extra": [list(r) for r in self.extra]}


@dataclass(frozen=True)
class ViaConflict:
    """A disagreement on ONE shared Studio Greek verse of a span (rule 5): the opinion converts that whole Greek
    verse to refs the Studio gives none of its own Saints targets.  A span linked by several shared Greek verses
    (Jer 10:4, 10:5, 10:9 via Greek 10:5 and 10:9) can agree as a whole while one Greek verse's conversion lands
    on a span verse that verse does not reach: the union hides it, this check does not."""

    greek: Ref                               # the shared Studio Greek verse
    targets: Tuple[Ref, ...]                 # its Saints targets (``to_saints``, in order)
    opinion: Tuple[Ref, ...]                 # the opinion's refs for that whole Greek verse
    studio: Tuple[Ref, ...]                  # the Studio's refs of those Saints targets (union, sorted)
    extra: Tuple[Ref, ...]                   # opinion refs not among them
    #: each extra ref -> the Saints verses the Studio's versification gives it
    extra_at: Mapping[Ref, Tuple[Ref, ...]] = field(default_factory=lambda: MappingProxyType({}))

    def describe(self, lang: str) -> str:
        rs = lambda xs: ", ".join(cv(r) for r in xs) or "nothing"
        at = "; ".join("%s %s is Saints %s" % (lang, cv(r), rs(self.extra_at.get(r, ()))) if self.extra_at.get(r)
                       else "%s %s is at no Saints verse" % (lang, cv(r)) for r in self.extra)
        return ("it converts the shared Greek %s (Saints %s) to %s %s, but the Studio gives those Saints verses %s %s, "
                "without %s (%s in the Studio's versification)" % (cv(self.greek), rs(self.targets), lang,
                                                                  rs(self.opinion), lang, rs(self.studio),
                                                                  rs(self.extra), at))

    def to_dict(self) -> Dict[str, Any]:
        return {"greek": list(self.greek), "targets": [list(t) for t in self.targets],
                "opinion": [list(r) for r in self.opinion], "studio": [list(r) for r in self.studio],
                "extra": [list(r) for r in self.extra],
                "extra_at": [{"ref": list(r), "saints": [list(t) for t in ts]} for r, ts in self.extra_at.items()]}


def span_label(saints: Sequence[Ref], via: Sequence[Ref]) -> str:
    """'Saints 8:18-19 via Greek 8:18' (a run of consecutive verses of one chapter as a range)."""
    s = list(saints)
    if len(s) > 1 and all(r[0] == s[0][0] for r in s) and [r[1] for r in s] == list(range(s[0][1], s[0][1] + len(s))):
        span = "%s-%d" % (cv(s[0]), s[-1][1])
    else:
        span = ", ".join(cv(r) for r in s)
    return "Saints %s via Greek %s" % (span, ", ".join(cv(r) for r in via))


@dataclass(frozen=True)
class SpanOpinion:
    """A second opinion compared at span level (rule 5 of the module docstring)."""

    name: str
    lang: str
    saints: Tuple[Ref, ...]                  # the Saints verses of the span, in order
    via: Tuple[Ref, ...]                     # the shared Studio Greek source verses that link them
    opinion: Tuple[Ref, ...]                 # the opinion's refs over the span (union, sorted)
    studio: Tuple[Ref, ...]                  # the Studio's refs over the span (union, sorted)
    verdict: str                             # 'agree' | 'covers_part' | 'disagree' | 'incomplete'
    outside: Tuple[Ref, ...] = ()            # opinion refs the Studio maps outside the span
    #: Studio refs of the span the opinion names only outside it -> those Saints verses, at least one of which the
    #: Studio does not give the ref (so the placement is compared, and flagged, there)
    elsewhere: Mapping[Ref, Tuple[Ref, ...]] = field(default_factory=lambda: MappingProxyType({}))
    #: Studio refs of the span the opinion names at no Saints verse of the book, and whose counterpart in it (reverse,
    #: ``source_greek_refs``) is no Greek ref the Studio Greek stream lacks (none, or no such helper): a disagreement
    unplaced: Tuple[Ref, ...] = ()
    no_answer: Tuple[Ref, ...] = ()          # Saints verses of the span the opinion gives no opinion for
    unshared: Tuple[UnsharedConflict, ...] = ()   # verse-level conflicts on unshared Greek verses of the span
    via_conflicts: Tuple[ViaConflict, ...] = ()   # shared Greek verses converted to refs none of its targets has
    #: Studio refs of the span the opinion names at no Saints verse because it converts them to Greek refs the Studio
    #: Greek stream does not have (dropped from its forward conversion) -> those Greek refs: not comparable
    not_in_studio_stream: Mapping[Ref, Tuple[Ref, ...]] = field(default_factory=lambda: MappingProxyType({}))
    #: Studio refs of the span the opinion names only outside it, at Saints verses the Studio ALSO gives them -> those
    #: verses: no comparison there can show the difference, so it is a disagreement of the span
    elsewhere_held: Mapping[Ref, Tuple[Ref, ...]] = field(default_factory=lambda: MappingProxyType({}))
    #: for each ``elsewhere_held`` ref: how the Studio gives it at each of those verses, in the same order ('to Saints
    #: 41:24' -- the verse itself -- or 'to the span Saints 41:24-25 via Greek 41:22, compared as a whole')
    held_how: Mapping[Ref, Tuple[str, ...]] = field(default_factory=lambda: MappingProxyType({}))

    def _held_text(self, r: Ref) -> str:
        how = self.held_how.get(r) or ()
        return " (%s)" % "; ".join(how) if how else ""

    def flags(self, saints: Sequence[int]) -> bool:
        """True when this Saints verse of the span is ``mapping_sources_disagree``: the span disagrees, or the
        opinion contradicts the Studio on an unshared Greek verse of this very verse."""
        s = (int(saints[0]), int(saints[1]))
        return self.verdict == SPAN_DISAGREE or any(u.saints == s for u in self.unshared)

    def verse_notes(self, saints: Sequence[int], refs: Iterable[Sequence[int]]) -> List[str]:
        """Notes for one verse of the span (its Studio ``refs``): its unshared-Greek conflicts, and where the
        opinion places refs of this verse instead (at another span verse's unshared Greek verse, or outside)."""
        s = (int(saints[0]), int(saints[1]))
        mine = set(_refs_list(refs))
        rs = lambda xs: ", ".join(cv(r) for r in xs) or "nothing"
        out: List[str] = []
        for u in self.unshared:
            if u.saints == s:
                out.append("%s converts the unshared Greek %s (wholly Saints %s) to %s %s; the Studio's versification "
                           "gives Saints %s %s %s, without %s: a verse-level disagreement"
                           % (self.name, cv(u.greek), cv(s), self.lang, rs(u.opinion), cv(s), self.lang,
                              rs(u.studio), rs(u.extra)))
            elif mine & set(u.extra):
                out.append("%s converts the unshared Greek %s (wholly Saints %s) to %s %s, which includes this "
                           "verse's %s (flagged at Saints %s)" % (self.name, cv(u.greek), cv(u.saints), self.lang,
                                                                  rs(u.opinion), rs(sorted(mine & set(u.extra))),
                                                                  cv(u.saints)))
        for r, ts in self.elsewhere.items():
            if r in mine:
                out.append("%s names this verse's %s %s at Saints %s only, outside the span (compared there)"
                           % (self.name, self.lang, cv(r), rs(ts)))
        for r, ts in self.elsewhere_held.items():
            if r in mine:
                out.append("%s names this verse's %s %s at Saints %s only, outside the span, where the Studio's "
                           "versification gives it too%s: no comparison there shows the difference (a disagreement "
                           "of the span)" % (self.name, self.lang, cv(r), rs(ts), self._held_text(r)))
        for r, gs in self.not_in_studio_stream.items():
            if r in mine:
                out.append("%s converts this verse's %s %s to Greek %s, which the Studio Greek stream does not have, "
                           "so its conversion of the Studio Greek drops it: not compared" % (self.name, self.lang, cv(r),
                                                                                            rs(gs)))
        return out

    @property
    def label(self) -> str:
        """'Saints 8:18-19 via Greek 8:18'."""
        return span_label(self.saints, self.via)

    def note(self) -> str:
        refs = lambda rs: ", ".join(cv(r) for r in rs) or "nothing"
        head = "%s (span %s): %s %s; the Studio's versification over the span: %s %s" % (
            self.name, self.label, self.lang, refs(self.opinion), self.lang, refs(self.studio))
        if self.verdict == SPAN_AGREE:
            return head + " -- agree (a statement about the whole span, compared at span level, not per verse)"
        if self.verdict == SPAN_COVERS_PART:
            where = "; ".join("%s %s at Saints %s" % (self.lang, cv(r), refs(ts)) for r, ts in self.elsewhere.items())
            return head + (" -- consistent: it covers part of the span and names the rest outside it (%s), where it "
                           "is compared" % where)
        if self.verdict == SPAN_INCOMPLETE:
            if self.no_answer:
                return head + (" -- no span-level comparison: %s gives no opinion for Saints %s of the span (only refs "
                               "the Studio maps outside the span would count as a disagreement; none)"
                               % (self.name, refs(self.no_answer)))
            rest = ("; it names %s outside the span, where it is compared" % "; ".join(
                "%s %s at Saints %s" % (self.lang, cv(r), refs(ts)) for r, ts in self.elsewhere.items())
                    if self.elsewhere else "")
            return head + (" -- no complete span-level comparison: %s; every ref it names is the Studio's for the "
                           "span%s" % (self._not_in_stream_text(), rest))
        why = [c.describe(self.lang) for c in self.via_conflicts]
        if self.no_answer:
            why.append("no opinion for Saints %s of the span" % refs(self.no_answer))
        if self.outside:
            why.append("it names %s, which the Studio maps outside the span" % refs(self.outside))
        if self.unplaced:
            why.append("it names %s %s, which the Studio maps into the span, at no Saints verse of the book (and "
                       "converts %s to no Greek ref the Studio Greek stream lacks)"
                       % (self.lang, refs(self.unplaced), "it" if len(self.unplaced) == 1 else "them"))
        if self.elsewhere_held:
            why.append("it names %s only outside the span, where the Studio's versification gives %s too, so no "
                       "comparison there shows the difference" % (
                           "; ".join("%s %s at Saints %s%s" % (self.lang, cv(r), refs(ts), self._held_text(r))
                                     for r, ts in self.elsewhere_held.items()),
                           "it" if len(self.elsewhere_held) == 1 else "them"))
        if not self.opinion or not self.studio:
            why.append("one side gives no counterpart (%s: %s %s; the Studio: %s %s)"
                       % (self.name, self.lang, refs(self.opinion), self.lang, refs(self.studio)))
        if self.not_in_studio_stream:
            why.append(self._not_in_stream_text())
        return head + " -- disagree at span level: " + "; ".join(why)

    def _not_in_stream_text(self) -> str:
        refs = lambda rs: ", ".join(cv(r) for r in rs) or "nothing"
        n = len(self.not_in_studio_stream)
        return "%s converts %s %s (%s of the span) to Greek %s, which the Studio Greek stream does not have, so its " \
               "conversion of the Studio Greek drops %s: not compared (where the Studio Greek holds that text is not " \
               "checked)" % (
                   self.name, self.lang, refs(self.not_in_studio_stream), "a Studio ref" if n == 1 else "Studio refs",
                   refs(sorted({g for gs in self.not_in_studio_stream.values() for g in gs})),
                   "it" if n == 1 else "them")

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "level": "span", "saints": [list(r) for r in self.saints],
                "via_greek": [list(r) for r in self.via], "opinion": [list(r) for r in self.opinion],
                "studio": [list(r) for r in self.studio], "verdict": self.verdict,
                "outside": [list(r) for r in self.outside],
                "elsewhere": [{"ref": list(r), "saints": [list(t) for t in ts]} for r, ts in self.elsewhere.items()],
                "unplaced": [list(r) for r in self.unplaced], "no_answer": [list(r) for r in self.no_answer],
                "unshared": [u.to_dict() for u in self.unshared],
                "via_conflicts": [c.to_dict() for c in self.via_conflicts],
                "not_in_studio_stream": [{"ref": list(r), "greek": [list(g) for g in gs]}
                                         for r, gs in self.not_in_studio_stream.items()],
                "elsewhere_held": [{"ref": list(r), "saints": [list(t) for t in ts],
                                    "how": list(self.held_how.get(r) or ())}
                                   for r, ts in self.elsewhere_held.items()],
                "label": self.label}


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
    partial: Mapping[Ref, PartialSource] = field(default_factory=lambda: MappingProxyType({}))  # PARTIAL_SOURCES refs
    span_opinions: Mapping[str, SpanOpinion] = field(default_factory=lambda: MappingProxyType({}))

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
            "span_opinions": {k: v.to_dict() for k, v in self.span_opinions.items()},
            "partial": [p.to_dict() for p in self.partial.values()],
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
    before_saints: Optional[Ref] = None    # first Saints target of the next mapped source verse (None: book end);
                                           # source order: may equal or precede after_saints (not an interval end)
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


def opinion_scope(fn: Any) -> str:
    """The scope an opinion declares (``opinion_scope`` attribute), ``OPINION_SCOPE_VERSE`` when none."""
    return getattr(fn, OPINION_SCOPE_ATTR, None) or OPINION_SCOPE_VERSE


@lru_cache(maxsize=65536)
def _landing_refs(lang: str, slug: str, saints: Ref) -> List[Ref]:
    """The Studio's ``lang`` refs as the comparison at Saints verse ``saints`` sees them: its own refs, or the union
    over its span when it is part of one (spans are compared as a whole)."""
    span, via = greek_span(slug, saints[0], saints[1])
    if not via:
        return _refs_list(vf.from_saints(lang, slug, saints[0], saints[1]))
    return [q for x in span for q in _refs_list(vf.from_saints(lang, slug, x[0], x[1]))]


def _compared_at(fn: Callable, lang: str, slug: str, ref: Ref, saints: Ref) -> bool:
    """True when the opinion's placement of ``ref`` at the landing verse ``saints`` (outside the span being
    compared) is compared, and flagged, there: the Studio's refs as the comparison at that verse sees them
    (``_landing_refs``: the verse's own, or its span's union) lack ``ref``; or that verse lies in a span whose own
    verse-level checks flag ``ref`` at it (an unshared Greek verse of ``saints`` converted to ``ref``, or a shared
    Greek verse reaching ``saints`` converted to ``ref`` while none of its own targets has it)."""
    if ref not in _landing_refs(lang, slug, saints):
        return True
    span, via = greek_span(slug, saints[0], saints[1])
    if not via:
        return False
    return (any(u.saints == saints and ref in u.extra for u in _unshared_conflicts(fn, lang, slug, span))
            or any(saints in c.targets and ref in c.extra for c in _via_conflicts(fn, lang, slug, via)))


def _held_how(lang: str, slug: str, ref: Ref, saints: Ref) -> str:
    """How the Studio gives ``ref`` at a landing verse that holds it: to the verse itself, or only to the span it
    is part of (compared as a whole there)."""
    if ref in _refs_list(vf.from_saints(lang, slug, saints[0], saints[1])):
        return "to Saints %s" % cv(saints)
    span, via = greek_span(slug, saints[0], saints[1])
    return "to the span %s, compared as a whole" % span_label(span, via)


def greek_span(book_slug: str, chapter: int, verse: int) -> Tuple[Tuple[Ref, ...], Tuple[Ref, ...]]:
    """(Saints verses of the span, shared Studio Greek verses linking them) of a Saints verse: the Saints verses
    reached from it through Studio Greek source verses that map onto several Saints verses (closure).  A verse
    whose Greek refs are all unshared gives ``(((chapter, verse),), ())``."""
    start = (int(chapter), int(verse))
    if not language_has_book("greek", book_slug):
        return (start,), ()
    span = {start}
    via = set()
    todo = [start]
    while todo:
        s = todo.pop()
        for g in _refs_list(vf.from_saints("greek", book_slug, s[0], s[1])):
            targets = _refs_list(vf.to_saints("greek", book_slug, g[0], g[1]))
            if len(targets) < 2:
                continue
            via.add(g)
            for t in targets:
                if t not in span:
                    span.add(t)
                    todo.append(t)
    return tuple(sorted(span)), tuple(sorted(via))


#: Per opinion callable: {(lang, book): {source ref: Saints verses whose opinion names it}}.  Built once per
#: callable, language and book (one call per Saints verse of the book); weakly keyed so it goes with the callable.
_PLACEMENTS: "weakref.WeakKeyDictionary[Any, Dict[Tuple[str, str], Dict[Ref, FrozenSet[Ref]]]]" = weakref.WeakKeyDictionary()


def _placements(fn: Callable, lang: str, slug: str) -> Dict[Ref, FrozenSet[Ref]]:
    try:
        per_fn = _PLACEMENTS.setdefault(fn, {})
    except TypeError:                         # not weak-referenceable: computed each time
        per_fn = {}
    key = (lang, slug)
    if key not in per_fn:
        out: Dict[Ref, set] = {}
        for c, vs in sorted(vf.inventory(vf.SAINTS).get(slug, {}).items()):
            for v in sorted(vs):
                got = fn(lang, slug, c, v)
                for r in _refs_list(got or ()):
                    out.setdefault(r, set()).add((c, v))
        per_fn[key] = {r: frozenset(s) for r, s in out.items()}
    return per_fn[key]


def _unshared_conflicts(fn: Callable, lang: str, slug: str, span: Tuple[Ref, ...]) -> Tuple[UnsharedConflict, ...]:
    """Verse-level check of the UNshared Studio Greek verses of a span (rule 5): each maps wholly onto one Saints
    verse, so the opinion's refs for it (``fn.by_greek_ref``) must be among that Saints verse's Studio refs.
    Empty when the opinion does not expose ``by_greek_ref``."""
    by = getattr(fn, OPINION_BY_GREEK_ATTR, None)
    if by is None:
        return ()
    out: List[UnsharedConflict] = []
    for s in span:
        own = tuple(sorted(set(_refs_list(vf.from_saints(lang, slug, s[0], s[1])))))
        for g in _refs_list(vf.from_saints("greek", slug, s[0], s[1])):
            if len(vf.to_saints("greek", slug, g[0], g[1])) > 1:
                continue                      # shared: compared at span level
            got = by(lang, slug, g[0], g[1])
            if got is None:
                continue
            conv = tuple(sorted(set(_refs_list(got))))
            extra = tuple(r for r in conv if r not in own)
            if extra:
                out.append(UnsharedConflict(s, g, conv, own, extra))
    return tuple(out)


def _via_conflicts(fn: Callable, lang: str, slug: str, via: Tuple[Ref, ...]) -> Tuple[ViaConflict, ...]:
    """Check of each SHARED Studio Greek verse of a span on its own (rule 5): the opinion's refs for that whole
    verse (``fn.by_greek_ref``) must be among the Studio's refs of its own Saints targets.  For a span linked by
    one shared Greek verse this is implied by the span comparison; for a chained span (several shared Greek
    verses) it is not.  Empty when the opinion does not expose ``by_greek_ref``."""
    by = getattr(fn, OPINION_BY_GREEK_ATTR, None)
    if by is None:
        return ()
    out: List[ViaConflict] = []
    for g in via:
        got = by(lang, slug, g[0], g[1])
        if got is None:
            continue
        targets = _refs_list(vf.to_saints("greek", slug, g[0], g[1]))
        allowed = tuple(sorted({r for t in targets for r in _refs_list(vf.from_saints(lang, slug, t[0], t[1]))}))
        conv = tuple(sorted(set(_refs_list(got))))
        extra = tuple(r for r in conv if r not in allowed)
        if extra:
            at = {r: _refs_list(vf.to_saints(lang, slug, r[0], r[1])) for r in extra}
            out.append(ViaConflict(g, targets, conv, allowed, extra, MappingProxyType(at)))
    return tuple(out)


def span_opinion(name: str, fn: Callable, lang: str, book_slug: str, chapter: int, verse: int) -> Optional[SpanOpinion]:
    """The span-level comparison of an opinion of scope ``OPINION_SCOPE_GREEK_SOURCE`` for a Saints verse with a
    shared Studio Greek ref (module docstring, rule 5); None when no Greek ref of the verse is shared or the
    opinion gives no opinion for any verse of the span (e.g. TVTMS for the Greek hub itself).  When it gives no
    opinion for SOME verse of the span, the verdict is ``incomplete`` (recorded, no flag) unless it names a ref
    the Studio maps outside the span (``disagree``).  ``unshared`` lists the verse-level conflicts on the span's
    unshared Greek verses, ``via_conflicts`` the shared Greek verses whose own conversion names a ref none of
    their Saints targets has (a ``disagree`` of the span whatever the union says); both need ``by_greek_ref``.
    A Studio ref of the span the opinion leaves out is ``elsewhere`` when the opinion names it at a Saints verse
    outside the span that the Studio does not give it (compared there; for a landing verse inside another span: not
    over that span, or flagged at it by that span's verse-level checks, ``_compared_at``), ``elsewhere_held`` when
    every such verse has it in the Studio too (``held_how``: given to the verse itself, or only to its span) (a ``disagree``: nowhere would the difference show), ``not_in_studio_stream`` when the
    opinion names it at no Saints verse because it converts it to Greek refs the Studio Greek stream lacks
    (``source_greek_refs``: not comparable, ``incomplete``), else ``unplaced`` (``disagree``).  One side empty is
    a ``disagree``."""
    slug = book_info(book_slug).slug
    span, via = greek_span(slug, int(chapter), int(verse))
    if not via:
        return None
    got: set = set()
    no_answer: List[Ref] = []
    for s in span:
        o = fn(lang, slug, s[0], s[1])
        if o is None:
            no_answer.append(s)
            continue
        got.update(_refs_list(o))
    if len(no_answer) == len(span):
        return None                           # no opinion at all over the span
    studio: set = set()
    for s in span:
        studio.update(_refs_list(vf.from_saints(lang, slug, s[0], s[1])))
    unshared = _unshared_conflicts(fn, lang, slug, span)
    vias = _via_conflicts(fn, lang, slug, via)
    opinion, mine = tuple(sorted(got)), tuple(sorted(studio))
    outside = tuple(r for r in opinion if r not in studio)
    if no_answer:
        # the union is not known: only a ref the Studio maps outside the span, or a shared Greek verse converted
        # to refs none of its own targets has, is a definite disagreement
        return SpanOpinion(name, lang, span, via, opinion, mine,
                           SPAN_DISAGREE if outside or vias else SPAN_INCOMPLETE,
                           outside=outside, no_answer=tuple(no_answer), unshared=unshared, via_conflicts=vias)
    if opinion == mine:
        return SpanOpinion(name, lang, span, via, opinion, mine, SPAN_DISAGREE if vias else SPAN_AGREE,
                           unshared=unshared, via_conflicts=vias)
    missing = [r for r in mine if r not in got]
    elsewhere: Dict[Ref, Tuple[Ref, ...]] = {}
    held: Dict[Ref, Tuple[Ref, ...]] = {}
    held_how: Dict[Ref, Tuple[str, ...]] = {}
    dropped: Dict[Ref, Tuple[Ref, ...]] = {}
    unplaced: List[Ref] = []
    if missing:
        placed = _placements(fn, lang, slug)
        for r in missing:
            others = tuple(sorted(placed.get(r, frozenset()) - set(span)))
            if others:
                # compared at a landing verse only if the Studio does not give that verse the ref too (a landing
                # verse inside a span is compared at span level -- the Studio's refs over that whole span -- unless
                # that span's own verse-level checks flag the ref at it)
                if any(_compared_at(fn, lang, slug, r, x) for x in others):
                    elsewhere[r] = others
                else:
                    held[r] = others
                    held_how[r] = tuple(_held_how(lang, slug, r, x) for x in others)
                continue
            gone = _greek_refs_not_in_stream(fn, lang, slug, r)
            if gone:
                dropped[r] = gone
            else:
                unplaced.append(r)
    if not opinion or not mine or outside or unplaced or held or vias:
        verdict = SPAN_DISAGREE
    elif dropped:
        verdict = SPAN_INCOMPLETE
    else:
        verdict = SPAN_COVERS_PART
    return SpanOpinion(name, lang, span, via, opinion, mine, verdict,
                       outside=outside, elsewhere=MappingProxyType(elsewhere), unplaced=tuple(unplaced),
                       unshared=unshared, via_conflicts=vias, not_in_studio_stream=MappingProxyType(dropped),
                       elsewhere_held=MappingProxyType(held), held_how=MappingProxyType(held_how))


def _greek_refs_not_in_stream(fn: Callable, lang: str, slug: str, ref: Ref) -> Tuple[Ref, ...]:
    """The opinion's Greek counterparts of ``lang`` ``ref`` (``fn.source_greek_refs``, unfiltered) when there are
    some and the Studio Greek inventory has none of them: the opinion's forward conversion of the Studio Greek
    drops them, which is why it names ``ref`` at no Saints verse.  Empty otherwise (no such helper, no counterpart,
    or a counterpart the Studio Greek has)."""
    rev = getattr(fn, OPINION_SOURCE_GREEK_ATTR, None)
    if rev is None:
        return ()
    got = rev(lang, slug, ref[0], ref[1])
    gs = tuple(sorted(set(_refs_list(got or ()))))
    inv = vf.inventory("greek").get(slug, {})
    if not gs or any(g[1] in inv.get(g[0], ()) for g in gs):
        return ()
    return gs


# ---------------------------------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------------------------------

def _lang_mapping(lang: str, slug: str, chapter: int, verse: int, opinions: Dict[str, Callable],
                  reviewed: Mapping[Tuple[str, str, int, int], str]) -> LangMapping:
    saints = (chapter, verse)
    notes: List[str] = []
    if (lang, slug) in BOOK_NOTES:
        notes.append(BOOK_NOTES[(lang, slug)])

    partial: Dict[Ref, PartialSource] = {}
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
        part = _partial_source(lang, slug, saints, refs, notes)
        if part is not None:
            refs = (part.source,)
            partial[part.source] = part
            status, reason = STATUS_UNCERTAIN, REASON_HOLDS_PROLOGUE
            notes.append(part.describe() + "; the export text is checked by row_texts (mapping level: unchecked)")
        elif not refs:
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
    spans: Dict[str, SpanOpinion] = {}
    for name, fn in opinions.items():
        if status != STATUS_MISSING_DATA and opinion_scope(fn) == OPINION_SCOPE_GREEK_SOURCE \
                and greek_span(slug, chapter, verse)[1]:
            # a statement about whole shared Greek verses: compared at span level, plus the span's unshared Greek
            # verses at verse level (rule 5)
            ops[name] = None
            sp = span_opinion(name, fn, lang, slug, chapter, verse)
            if sp is None:
                continue
            spans[name] = sp
            notes.append(sp.note())
            notes.extend(sp.verse_notes(saints, refs))
            if sp.flags(saints):
                where = ("over the span %s" % sp.label if sp.verdict == SPAN_DISAGREE else
                         "on an unshared Greek verse of Saints %s (span %s)" % (cv(saints), sp.label))
                notes.append("%s disagrees with the Studio's versification %s (was %s / %s)"
                             % (name, where, status, reason))
                status, reason = STATUS_UNCERTAIN, REASON_SOURCES_DISAGREE
            continue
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
                       reason=reason, notes=tuple(notes), opinions=MappingProxyType(ops), saints=saints,
                       partial=MappingProxyType(partial), span_opinions=MappingProxyType(spans))


def _partial_source(lang: str, slug: str, saints: Ref, refs: Tuple[Ref, ...], notes: List[str]) -> Optional[PartialSource]:
    """The ``PARTIAL_SOURCES`` entry of this Saints verse when it applies: the pinned versification leaves its
    source verse unmapped (or maps it to this Saints verse alone) and gives this verse no other ref.  An entry
    the versification has overtaken is not applied, and a note says so (never a silent pairing)."""
    part = PARTIAL_SOURCES.get((lang, slug, saints[0], saints[1]))
    if part is None:
        return None
    src = part.source
    in_inventory = src[1] in vf.inventory(lang).get(slug, {}).get(src[0], ())
    targets = _refs_list(vf.to_saints(lang, slug, src[0], src[1])) if in_inventory else ()
    if in_inventory and refs in ((), (src,)) and targets in ((), (saints,)):
        return part
    notes.append("PARTIAL_SOURCES entry for %s %s %s not applied: the pinned versification now gives Saints %s "
                 "the refs %s and source %s the targets %s (entry to be reviewed)"
                 % (lang, slug, cv(saints), cv(saints), ", ".join(cv(r) for r in refs) or "none", cv(src),
                    ", ".join(cv(t) for t in targets) or ("none" if in_inventory else "not in the inventory")))
    return None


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
    in ``studio.concordance_layer``; ``before_saints`` is the first Saints target of the nearest following
    mapped source verse (None after the last one), as for ``export_only_source_verses`` (for the ``prologue``
    row of a ``PARTIAL_SOURCES`` verse, the Saints verse that holds the rest of it).  Both follow the SOURCE order,
    so where it differs from the Saints order ``before_saints`` can equal ``after_saints`` or precede it (MT Prov
    20:14 lies after Saints 20:13 and before Saints 20:9; MT Exod 28:26 after and before Saints 28:29): a reference
    point, not the end of an interval; placement uses ``after_saints``.  ``extra_site_anchor`` is where
    ``studio.db`` files the verse's words (subverse 9), ``None`` for confirmed duplicates / placeholders, which
    are never indexed.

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
    before: Dict[int, Ref] = {}        # index in ``out`` -> first Saints target of the next mapped source verse
    pending = 0                        # rows of ``out`` from this index on still wait for that verse
    partial_here = {p.source for p in PARTIAL_SOURCES.values() if (p.lang, p.book) == (lang, slug)}
    for c in sorted(chapters):
        for v in sorted(chapters[c]):
            targets = vf.to_saints(lang, slug, c, v)
            if targets:
                # a PARTIAL_SOURCES verse that the versification maps to its Saints verse alone (rule 6): its
                # left-out part (the Prologue) is still listed, before that verse (as concordance_site does)
                part = partial_source_of(lang, slug, (c, v)) if (c, v) in partial_here else None
                if part is not None:
                    out.append(_prologue_row(lang, slug, (c, v), part, last_saints, last_source, None))
                last_saints = (int(targets[0][0]), int(targets[0][1]))
                last_source = (c, v)
                for i in range(pending, len(out)):
                    before[i] = last_saints
                pending = len(out)
                continue
            dup = vf.is_duplicate_or_placeholder(lang, slug, c, v)
            anchor = vf.to_extra_site_anchor(lang, slug, c, v)
            part = None if dup or (c, v) not in partial_here else partial_source_of(lang, slug, (c, v))
            if part is not None:
                # the left-out part (Prologue) of a PARTIAL_SOURCES verse: the rest is the Saints verse's
                out.append(_prologue_row(lang, slug, (c, v), part, last_saints, last_source,
                                         (int(anchor[0]), int(anchor[1])) if anchor else None))
                continue
            out.append(UnmappedSourceVerse(
                lang=lang, book=slug, ref=(c, v), after_saints=last_saints, after_source=last_source,
                kind=KIND_DUPLICATE if dup else KIND_SOURCE_ONLY,
                extra_site_anchor=(int(anchor[0]), int(anchor[1])) if anchor else None,
                reason=REASON_DUPLICATE if dup else REASON_NO_SAINTS_COUNTERPART,
            ))
    # ``before_saints`` as ``_export_only`` sets it (None after the last mapped source verse of the book); a
    # prologue row already has its own (``_prologue_row``)
    return [dataclasses.replace(u, before_saints=before[i]) if i in before and u.before_saints is None else u
            for i, u in enumerate(out)]


def _prologue_row(lang: str, slug: str, ref: Ref, part: PartialSource, after_saints: Ref,
                  after_source: Optional[Ref], anchor: Optional[Ref]) -> UnmappedSourceVerse:
    mapped = bool(vf.to_saints(lang, slug, ref[0], ref[1]))
    return UnmappedSourceVerse(
        lang=lang, book=slug, ref=ref, after_saints=after_saints, after_source=after_source, kind=KIND_PROLOGUE,
        extra_site_anchor=anchor, reason=REASON_UNNUMBERED_PROLOGUE, before_saints=part.saints,
        notes=("the %s part of %s %s %s only (the text before %r); the rest of the verse is Saints %s "
               "(mapping.PARTIAL_SOURCES); Saints.Bible prints the %s without verse numbers%s"
               % (part.left_out, lang, slug, cv(ref), part.marker, cv(part.saints), part.left_out,
                  "; the pinned versification maps the whole source verse to Saints %s, so it has no extra-site "
                  "anchor (where the pack files the %s's words is not checked)" % (cv(part.saints), part.left_out)
                  if mapped else ""),),
    )


def partial_source_of(lang: str, book_slug: str, ref: Sequence[int]) -> Optional[PartialSource]:
    """The applying ``PARTIAL_SOURCES`` entry whose source verse is ``ref`` (source-native), else None."""
    lang = norm_lang(lang)
    r = (int(ref[0]), int(ref[1]))
    for (l, b, sc, sv), part in PARTIAL_SOURCES.items():
        if l == lang and b == book_slug and part.source == r:
            refs = _refs_list(vf.from_saints(lang, b, sc, sv))
            return part if _partial_source(lang, b, (sc, sv), refs, []) is not None else None
    return None


def source_only_text(u: UnmappedSourceVerse, lookup: Any) -> Tuple[str, str, str, Tuple[str, ...]]:
    """(text, status, reason, notes) of a source-only row from its export ``lookup`` (``exports.VerseLookup``).

    For the ``prologue`` row of a ``PARTIAL_SOURCES`` verse the text is the left-out part (the Prologue) when the
    split is exact (status / reason as listed), else the whole verse with ``uncertain_alignment`` /
    ``source_verse_holds_prologue`` (the same text is then shown at the Saints verse).  Other rows: the export
    text unchanged."""
    text = lookup.text if lookup.status == PRESENT else ""
    if u.kind != KIND_PROLOGUE or not text:
        return text, u.status, u.reason, tuple(u.notes)
    part = partial_source_of(u.lang, u.book, u.ref)
    got = part.split(text) if part is not None else None
    if got is None:
        return text, STATUS_UNCERTAIN, REASON_HOLDS_PROLOGUE, tuple(u.notes) + (
            "the split marker %r was not found exactly once after some %s text: the text is the whole source verse "
            "(also shown at Saints %s)" % (part.marker if part else "", part.left_out if part else "Prologue",
                                           cv(part.saints) if part else "?"),)
    return got[0], u.status, u.reason, tuple(u.notes) + (
        "split exact: %d of the verse's %d words are the %s; the remaining %d words are Saints %s"
        % (len(got[0].split()), len(text.split()), part.left_out, len(got[1].split()), cv(part.saints)),)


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
    notes: Tuple[str, ...] = ()       # why the status differs from the mapping's (local mode; partial sources)
    #: PARTIAL_SOURCES refs: ref -> {'split': 'exact' | 'not_exact', counts}.  With an exact split the ref's lookup
    #: carries a record whose ``critical_text`` is this verse's part only (apparatus units of the left-out part
    #: dropped; a kept unit's ``word_index`` re-indexed into the part, its ``slot_index`` -- a collation slot of the
    #: whole source verse -- set to -1, the originals kept as ``source_word_index`` / ``source_slot_index``); its
    #: other fields (witness readings, rationale ...) describe the whole verse.
    parts: Mapping[Ref, Mapping[str, Any]] = field(default_factory=lambda: MappingProxyType({}))

    @property
    def texts(self) -> List[Tuple[Ref, str]]:
        """(source ref, critical text) of every ref whose verse is present (a partial source: its part only, when
        the split is exact)."""
        return [((l.chapter, l.verse), l.text) for l in self.lookups if l.status == PRESENT]

    def to_dict(self) -> Dict[str, Any]:
        return {"lang": self.lang, "status": self.status, "reason": self.reason, "notes": list(self.notes),
                "mapping": self.mapping.to_dict(), "lookups": [l.to_dict() for l in self.lookups],
                "parts": [dict(v, ref=list(r)) for r, v in self.parts.items()]}


def _part_lookup(lookup: Any, part: PartialSource) -> Tuple[Any, Dict[str, Any], str]:
    """(lookup, part info, note) of a present lookup of a PARTIAL_SOURCES ref: with an exact split the lookup's
    record carries only this verse's part; otherwise the lookup is returned unchanged."""
    rec = lookup.record
    text = rec.critical_text
    got = part.split(text)
    words = text.split()
    if got is None:
        info = {"split": "not_exact", "marker": part.marker, "left_out": part.left_out, "source_words": len(words)}
        note = ("%s %s %s holds the %s followed by Saints %s, but the split marker %r was not found exactly once after "
                "some %s text: the text shown is the whole source verse (%d words), a span larger than this Saints "
                "verse" % (lookup.lang, lookup.book, cv(part.source), part.left_out, cv(part.saints), part.marker,
                           part.left_out, len(words)))
        return lookup, info, note
    left, keep = got
    k = len(words) - len(keep.split())
    aligned_tokens = words[k:] == keep.split()
    kept, dropped = [], 0
    for unit in rec.apparatus:
        wi = unit.get("word_index") if hasattr(unit, "get") else None
        if aligned_tokens and isinstance(wi, int) and wi >= k:
            u = dict(unit)
            # word_index: a word offset, re-indexed into the part.  slot_index: a collation slot of the WHOLE source
            # verse (not a word offset: it differs from word_index in about 1 Greek unit in 6), which has no exact
            # counterpart in the part: -1 (no slot here); both originals are kept as source_* provenance
            u["source_word_index"] = wi
            u["word_index"] = wi - k
            if "slot_index" in u:
                u["source_slot_index"] = u["slot_index"]
                u["slot_index"] = -1
            kept.append(MappingProxyType(u))
        else:
            dropped += 1
    stripped = keep.strip()
    new_rec = dataclasses.replace(rec, critical_text=keep, apparatus=tuple(kept),
                                  bracketed=stripped.startswith("⟦") and stripped.endswith("⟧"),
                                  has_bracketed_text=("⟦" in keep or "⟧" in keep))
    info = {"split": "exact", "marker": part.marker, "left_out": part.left_out, "source_words": len(words),
            "left_out_words": len(left.split()), "part_words": len(keep.split()),
            "apparatus_units_left_out": dropped, "apparatus_units_kept": len(kept)}
    note = ("split exact (studio.concordance_site.split_sirach_prologue, marker %r): the text is Saints %s only (%d "
            "words); the %s (%d words) has no Saints verse and is shown as the source-only row %s %s (prologue)%s"
            % (part.marker, cv(part.saints), len(keep.split()), part.left_out, len(left.split()), lookup.lang,
               cv(part.source), "; %d apparatus unit(s) of the %s left out" % (dropped, part.left_out) if dropped else ""))
    return dataclasses.replace(lookup, record=new_rec), info, note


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

    Partial source verses (``PARTIAL_SOURCES``, module docstring rule 6): when every such ref is present, its text
    is split; an exact split attaches only this verse's part (``parts`` says so, with a note) and a mapping that
    was ``uncertain_alignment`` / ``source_verse_holds_prologue`` becomes ``aligned`` / ``prologue_split_exact``;
    a split that is not exact keeps the whole source verse and the mapping's status, with a note.  Any other
    reason of the mapping (e.g. ``mapping_sources_disagree``) stands; the part is attached all the same.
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
        notes: List[str] = []
        parts: Dict[Ref, Mapping[str, Any]] = {}
        if m.partial and not data_gap and not absent:
            new_lookups = []
            for l in lookups:
                part = m.partial.get((l.chapter, l.verse))
                if part is not None and l.record is not None:
                    l, info, note = _part_lookup(l, part)
                    parts[(l.chapter, l.verse)] = MappingProxyType(info)
                    notes.append(note)
                new_lookups.append(l)
            lookups = tuple(new_lookups)
            if parts and all(p["split"] == "exact" for p in parts.values()) and reason == REASON_HOLDS_PROLOGUE:
                status, reason = STATUS_ALIGNED, REASON_PROLOGUE_SPLIT
        out[lang] = LangTexts(lang, m, lookups, status, reason, tuple(notes), MappingProxyType(parts))
    return out


__all__ = [
    "REASON_BOOK_NOT_IN_STUDIO", "REASON_LANGUAGE_LACKS_BOOK", "REASON_NO_COUNTERPART", "REASON_ONE_TO_ONE",
    "REASON_WHOLE_VERSES", "REASON_SHARED", "REASON_SHARED_REVIEWED", "REASON_SOURCES_DISAGREE",
    "REASON_NO_SAINTS_COUNTERPART", "REASON_DUPLICATE", "REASON_EXPORT_PARTIAL", "REASON_NOT_IN_PINNED",
    "REASON_HOLDS_PROLOGUE", "REASON_PROLOGUE_SPLIT", "REASON_UNNUMBERED_PROLOGUE",
    "KIND_SOURCE_ONLY", "KIND_DUPLICATE", "KIND_NOT_IN_PINNED", "KIND_PROLOGUE", "PRIMARY_OPINION",
    "OPINION_SCOPE_ATTR", "OPINION_SCOPE_VERSE", "OPINION_SCOPE_GREEK_SOURCE", "OPINION_BY_GREEK_ATTR",
    "OPINION_SOURCE_GREEK_ATTR", "SPAN_AGREE",
    "SPAN_COVERS_PART", "SPAN_DISAGREE", "SPAN_INCOMPLETE", "PARTIAL_SOURCES", "PartialSource", "SpanOpinion",
    "UnsharedConflict", "opinion_scope", "greek_span", "span_label",
    "span_opinion", "partial_source_of", "source_only_text",
    "REVIEWED_SHARED", "BOOK_NOTES", "LangMapping", "SaintsRow", "UnmappedSourceVerse", "LangTexts",
    "language_has_book", "language_book_status", "saints_row", "chapter_rows", "book_rows", "iter_rows",
    "status_counts", "unmapped_source_verses", "export_only_source_verses", "row_texts",
]
