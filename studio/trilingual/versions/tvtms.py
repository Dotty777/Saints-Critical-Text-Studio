"""STEPBible TVTMS (Translators Versification Traditions with Methodology for Standardisation) reader.

TVTMS is data by Tyndale House Cambridge / STEPBible.org, licensed CC BY 4.0
(https://github.com/STEPBible/STEPBible-Data, folder ``Versification``; attribution: "Data created by
www.STEPBible.org based on work at Tyndale House Cambridge (CC BY 4.0)").

What is read
------------
The file's *expanded* section (``#DataStart(Expanded)`` .. ``#DataEnd(Expanded)``) lists, verse by
verse, how a verse numbered in one tradition (``SourceType``: 'Eng-KJV', 'Hebrew', 'Latin', 'Greek',
and many edition-specific variants) maps onto the *standard* reference (``StandardRef``, KJV-based: the
'Eng-KJV' rows are the identity except for the KJVA Esther additions), with the ``Action`` that converts
it ('Keep verse', 'Renumber verse', 'Renumber title', 'Concatenation', 'MergedPrev verse',
'DividedPrev verse', 'IfEmpty verse', ...).  Verses absent from every row are numbered alike in all
traditions.  Only the four traditions named above are kept; the edition-specific variants
('GrkTitleSeparate', 'Bulgarian', 'Greek2', ...) and the row tests are dropped.

Two traditions are related through the standard: ``convert('Hebrew', 'Greek', 'psalms', 40, 7)`` takes
Hebrew Ps 40:7 to standard Ps 40:6 and finds the Greek verse(s) whose standard is 40:6 (Greek 39:7).
The answer is a ``Correspondence`` with every target (0 / 1 / many), subverse markers ('!a' parts,
titles as verse 0) and the TVTMS actions used, so that callers can flag ``uncertain_alignment``
instead of assuming 1:1.  It is TVTMS's *opinion* about the traditional editions (MT, Vulgate, LXX as
STEPBible models them); the Studio's own streams (Swete numbering, Clementine Vulgate) can differ, and
that difference is exactly what a second-source check is for.

Rules used to read the rows (for one tradition T):

* ``to_standard(T, ref)``: the standard refs of the T rows whose source is ``ref`` (any of its
  subverses); identity when T has no row for ``ref``.
* ``from_standard(T, std)``: the sources of the T rows whose standard is ``std`` (any subverse).  Only
  when no T row has that standard: ``std`` itself if T has the book and no row whose *source* is ``std``
  (the number is not used for other text); for a psalm title (verse 0) in a tradition that numbers no
  title there, verse 1 marked ``'title'`` (the title is printed inside verse 1).
* Alternative rows for one source in one tradition (TVTMS lists e.g. two Latin numberings of Song 1:1
  under different tests) are all returned; ``Correspondence.alternatives`` is then True.

Compact form
------------
The full file is ~5.8 MB and is not vendored.  ``build_compact`` keeps only the rows of the four
traditions and the three columns used (source, standard, action); ``vendored/tvtms_compact.json.gz``
holds that derivation, with attribution, the source commit and SHA-256, and a note of the changes made
(CC BY 4.0 asks for one).  ``load_tvtms(path)`` reads
the vendored file by default, or a compact file, or the original TVTMS ``.txt`` (opt-in local input).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

from . import sword_versification as v11n_mod

VENDORED_COMPACT = Path(__file__).resolve().parent / "vendored" / "tvtms_compact.json.gz"

ATTRIBUTION = ("TVTMS versification data created by www.STEPBible.org based on work at Tyndale House "
               "Cambridge (CC BY 4.0), https://github.com/STEPBible/STEPBible-Data (STEPBible.github.io/"
               "STEPBible-Data)")

#: The traditions kept, with the one-letter codes of the compact file.
TRADITIONS: Tuple[str, ...] = ("Eng-KJV", "Hebrew", "Latin", "Greek")
_CODE = {"Eng-KJV": "K", "Hebrew": "H", "Latin": "L", "Greek": "G"}
_UNCODE = {v: k for k, v in _CODE.items()}
_TRAD_ALIASES = {
    "eng-kjv": "Eng-KJV", "kjv": "Eng-KJV", "english": "Eng-KJV", "eng": "Eng-KJV",
    "hebrew": "Hebrew", "mt": "Hebrew", "heb": "Hebrew",
    "latin": "Latin", "vulg": "Latin", "vulgate": "Latin", "lat": "Latin",
    "greek": "Greek", "lxx": "Greek", "grc": "Greek",
}

#: TVTMS book codes (SIL/Paratext style) -> Studio slugs; ``None`` for books outside the Studio canon.
TVTMS_BOOKS: Dict[str, Optional[str]] = {
    "Gen": "genesis", "Exo": "exodus", "Lev": "leviticus", "Num": "numbers", "Deu": "deuteronomy",
    "Jos": "joshua", "Jdg": "judges", "Rut": "ruth", "1Sa": "1-samuel", "2Sa": "2-samuel",
    "1Ki": "1-kings", "2Ki": "2-kings", "1Ch": "1-chronicles", "2Ch": "2-chronicles", "Ezr": "ezra",
    "Neh": "nehemiah", "Est": "esther", "Job": "job", "Psa": "psalms", "Pro": "proverbs",
    "Ecc": "ecclesiastes", "Sng": "song-of-songs", "Isa": "isaiah", "Jer": "jeremiah",
    "Lam": "lamentations", "Ezk": "ezekiel", "Dan": "daniel", "Hos": "hosea", "Jol": "joel",
    "Amo": "amos", "Oba": "obadiah", "Jon": "jonah", "Mic": "micah", "Nam": "nahum", "Hab": "habakkuk",
    "Zep": "zephaniah", "Hag": "haggai", "Zec": "zechariah", "Mal": "malachi",
    "Mat": "matthew", "Mrk": "mark", "Luk": "luke", "Jhn": "john", "Act": "acts", "Rom": "romans",
    "1Co": "1-corinthians", "2Co": "2-corinthians", "Gal": "galatians", "Eph": "ephesians",
    "Php": "philippians", "Col": "colossians", "1Th": "1-thessalonians", "2Th": "2-thessalonians",
    "1Ti": "1-timothy", "2Ti": "2-timothy", "Tit": "titus", "Phm": "philemon", "Heb": "hebrews",
    "Jas": "james", "1Pe": "1-peter", "2Pe": "2-peter", "1Jn": "1-john", "2Jn": "2-john",
    "3Jn": "3-john", "Jud": "jude", "Rev": "revelation",
    "Wis": "wisdom-of-solomon", "Sir": "sirach", "1Ma": "1-maccabees", "2Ma": "2-maccabees",
    # outside the Studio canon (kept under their code)
    "Tob": None, "Jdt": None, "Bar": None, "LJe": None, "S3Y": None, "Sus": None, "Bel": None,
    "Esg": None, "Ade": None, "Man": None, "Ps2": None, "1Es": None, "2Es": None, "4Es": None,
    "3Ma": None, "4Ma": None, "Oda": None, "Lao": None,
}
_SLUG_TO_CODE = {s: c for c, s in TVTMS_BOOKS.items() if s}
_CODE_ALIASES = {c.lower(): c for c in TVTMS_BOOKS}
_CODE_ALIASES.update({"1sam": "1Sa", "2sam": "2Sa", "luke": "Luk", "mark": "Mrk", "psalm": "Psa"})

ACTION_CODES = {
    "Keep verse": "K", "Renumber verse": "R", "Renumber title": "T", "Psalm title": "P",
    "Concatenation": "C", "MergedPrev verse": "M", "MergedNext verse": "N", "DividedPrev verse": "D",
    "DividedNext verse": "E", "IfEmpty verse": "I", "CopiedFrom verse": "Y", "MovedFrom verse": "V",
}
_ACTION_NAMES = {v: k for k, v in ACTION_CODES.items()}


def norm_tradition(name: str) -> str:
    """'Eng-KJV', 'Hebrew', 'Latin' or 'Greek' for an accepted alias ('KJV', 'MT', 'Vulg', 'LXX' ...)."""
    key = str(name).strip().lower()
    if key in _TRAD_ALIASES:
        return _TRAD_ALIASES[key]
    raise ValueError("unknown TVTMS tradition %r (expected one of %s)" % (name, ", ".join(TRADITIONS)))


def book_code(book: str) -> str:
    """TVTMS code for a Studio slug, OSIS id or TVTMS code ('psalms', 'Ps', 'Psa' -> 'Psa')."""
    b = str(book).strip()
    if b in TVTMS_BOOKS:
        return b
    if b in _SLUG_TO_CODE:
        return _SLUG_TO_CODE[b]
    slug = v11n_mod.osis_to_slug(b)
    if slug and slug in _SLUG_TO_CODE:
        return _SLUG_TO_CODE[slug]
    if b.lower() in _CODE_ALIASES:
        return _CODE_ALIASES[b.lower()]
    raise ValueError("unknown book %r for TVTMS" % (book,))


def book_slug(code: str) -> Optional[str]:
    return TVTMS_BOOKS.get(code)


# ---------------------------------------------------------------------------------------------------
# References
# ---------------------------------------------------------------------------------------------------

#: (book code, chapter, verse, subverse).  verse 0 = psalm title; chapter is a str for Greek Esther's
#: lettered chapters ('A'..'F'); subverse '' for the whole verse, else TVTMS's marker ('a', '0', 'a1',
#: 'a-c' for a lettered part range).
TRef = Tuple[str, Union[int, str], int, str]

_REF_HEAD_RE = re.compile(r"^\s*([1-4]?[A-Za-z][A-Za-z0-9]*)\.\s*(.*)$")
_GROUP_CH_RE = re.compile(r"^(\d+|[A-F])\s*:\s*(.*)$")
_ITEM_SINGLE_RE = re.compile(r"^(\d+|Title)(?:[!*.]([0-9a-z]+(?:-[0-9a-z]+)?)|([a-z]+(?:-[a-z]+)?))?$")
_ITEM_RANGE_RE = re.compile(r"^(\d+)-(\d+)$")
_ITEM_XRANGE_RE = re.compile(r"^(\d+)-(\d+):(\d+)$")


def _chapter(c: str) -> Union[int, str]:
    return int(c) if c.isdigit() else c


def parse_refs(text: str) -> List[TRef]:
    """All refs in a TVTMS SourceRef/StandardRef cell ('Psa.40:7', 'Gen.3:1!a', 'Psa.3:Title',
    'Gen.5:32; 6:1', '1Ki.10:22; 9:15,17-22', 'Gen.2:25-3:1', 'Dan.4:34; 4:37a-c', '1Ki.2:35*a-n'),
    ranges expanded (a cross-chapter range with the KJV verse counts).  Pieces that cannot be read are
    skipped; an empty list means nothing could be read."""
    m = _REF_HEAD_RE.match(text or "")
    if not m:
        return []
    code = _CODE_ALIASES.get(m.group(1).lower(), m.group(1))
    rest = re.sub(r":\s+(?=\d+:)", "; ", m.group(2))   # 'Est.10:4-13: 11:1' (a typo in the data)
    out: List[TRef] = []
    chapter: Union[int, str, None] = None
    for group in rest.split(";"):
        group = group.strip()
        if not group:
            continue
        g = _REF_HEAD_RE.match(group)
        if g and not group[:1].isdigit():
            code = _CODE_ALIASES.get(g.group(1).lower(), g.group(1))
            group = g.group(2)
        gm = _GROUP_CH_RE.match(group)
        if gm:
            chapter, group = _chapter(gm.group(1)), gm.group(2)
        if chapter is None:
            continue
        for item in group.split(","):
            item = item.strip().replace(" ", "")
            if not item:
                continue
            sm = _ITEM_SINGLE_RE.match(item)
            if sm:
                v = 0 if sm.group(1) == "Title" else int(sm.group(1))
                out.append((code, chapter, v, sm.group(2) or sm.group(3) or ""))
                continue
            rm = _ITEM_RANGE_RE.match(item)
            if rm:
                out.extend((code, chapter, v, "") for v in range(int(rm.group(1)), int(rm.group(2)) + 1))
                continue
            xm = _ITEM_XRANGE_RE.match(item)
            if xm and isinstance(chapter, int):
                c2 = int(xm.group(2))
                out.extend(_expand_cross_chapter(code, chapter, int(xm.group(1)), c2, int(xm.group(3))))
                chapter = c2
    return out


def _expand_cross_chapter(code: str, c1: int, v1: int, c2: int, v2: int) -> List[TRef]:
    """Verses of a range that crosses chapters, chapter ends taken from the KJV table (the standard
    numbering).  Without a table only the two ends are returned."""
    slug = TVTMS_BOOKS.get(code)
    osis = v11n_mod.slug_to_osis(slug) if slug else None
    counts = v11n_mod.get("KJV").chapters(osis) if osis else ()
    if not counts or c2 > len(counts) or c2 < c1:
        return [(code, c1, v1, ""), (code, c2, v2, "")]
    out: List[TRef] = []
    for c in range(c1, c2 + 1):
        first = v1 if c == c1 else 1
        last = v2 if c == c2 else counts[c - 1]
        out.extend((code, c, v, "") for v in range(first, last + 1))
    return out


def format_ref(ref: TRef) -> str:
    code, c, v, sub = ref
    vs = "Title" if v == 0 else str(v)
    return "%s.%s:%s%s" % (code, c, vs, ("!" + sub) if sub else "")


# ---------------------------------------------------------------------------------------------------
# Rows and tables
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Row:
    traditions: Tuple[str, ...]
    source: str          # SourceRef cell as written
    standard: str        # StandardRef cell as written
    action: str


@dataclass(frozen=True)
class Correspondence:
    """TVTMS's answer for one source verse.

    ``refs``: target refs (TRef, book as TVTMS code) in TVTMS order; ``pairs``: their (chapter, verse)
    with duplicates and subverse markers folded; ``partial``: some target or the route is only part of
    a verse (subverse, merged/divided action, title); ``identity``: no TVTMS row was involved (the verse is
    numbered alike); ``alternatives``: TVTMS lists more than one row for a step (edition variants);
    ``maybe_empty``: the target exists only as an 'IfEmpty verse' (TVTMS: some editions leave it empty,
    e.g. Greek Jer 33:14-26); ``via``: the standard refs the conversion went through.  A title is
    verse 0; a title that a tradition prints inside verse 1 comes back as ``(c, 1, 'title')``."""

    source: TRef
    src_tradition: str
    dst_tradition: str
    refs: Tuple[TRef, ...]
    actions: Tuple[str, ...]
    via: Tuple[TRef, ...]
    identity: bool
    partial: bool
    alternatives: bool
    maybe_empty: bool = False

    @property
    def pairs(self) -> List[Tuple[int, int]]:
        out: List[Tuple[int, int]] = []
        for _b, c, v, _s in self.refs:
            if isinstance(c, int) and (c, v) not in out:
                out.append((c, v))
        return out

    @property
    def cardinality(self) -> int:
        return len(self.pairs)

    @property
    def book_slugs(self) -> List[Optional[str]]:
        return sorted({TVTMS_BOOKS.get(b) for b, _c, _v, _s in self.refs}, key=lambda s: s or "")

    def describe(self) -> str:
        tgt = ", ".join(format_ref(r) for r in self.refs) or "none"
        if self.identity:
            how = "identity (no TVTMS row)"
        elif self.actions:
            how = "TVTMS " + "/".join(self.actions)
        else:
            how = "no TVTMS row and the verse is outside the %s tradition's books" % self.dst_tradition
        return "%s %s -> %s %s [%s%s%s]" % (self.src_tradition, format_ref(self.source), self.dst_tradition,
                                            tgt, how, ", partial" if self.partial else "",
                                            ", maybe empty" if self.maybe_empty else "")


_PROTO = ("Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer "
          "Lam Ezk Dan Hos Jol Amo Oba Jon Mic Nam Hab Zep Hag Zec Mal").split()
_NT = ("Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe 1Jn 2Jn 3Jn "
       "Jud Rev").split()
#: Books in which a verse without any TVTMS row may be taken as numbered like the standard.  The KJVA-style
#: standard books S3Y, Sus, Bel, Esg, Ade ... are *not* books of the Hebrew, Latin or Greek editions
#: (their text is Dan 3, Dan 13-14, Esther 10-16 there), so they never map by identity.
_TRADITION_BOOKS = {
    "Eng-KJV": frozenset(TVTMS_BOOKS),
    "Hebrew": frozenset(_PROTO),
    "Latin": frozenset(_PROTO + _NT + "Tob Jdt Wis Sir Bar 1Ma 2Ma".split()),
    "Greek": frozenset(_PROTO + _NT + "Tob Jdt Wis Sir Bar LJe 1Ma 2Ma 3Ma 4Ma 1Es".split()),
}

_PARTIAL_ACTIONS = {"Concatenation", "MergedPrev verse", "MergedNext verse", "DividedPrev verse",
                    "DividedNext verse", "Renumber title", "Psalm title"}


class Tvtms:
    """The four-tradition tables.  Build with ``load_tvtms``."""

    def __init__(self, rows: Iterable[Row], meta: Optional[dict] = None):
        self.meta = dict(meta or {})
        self.rows: List[Row] = list(rows)
        # per tradition: source base (code, c, v) -> [(source TRef, [standard TRefs], action)]
        self._by_src: Dict[str, Dict[Tuple, List[Tuple[TRef, List[TRef], str]]]] = {t: defaultdict(list) for t in TRADITIONS}
        self._by_std: Dict[str, Dict[Tuple, List[Tuple[TRef, TRef, str]]]] = {t: defaultdict(list) for t in TRADITIONS}
        self.unparsed: List[Row] = []
        for row in self.rows:
            srcs = parse_refs(row.source)
            stds = parse_refs(row.standard)
            if len(srcs) != 1 or not stds:
                if not srcs or not stds:
                    self.unparsed.append(row)
                    continue
            for src in srcs:
                for t in row.traditions:
                    self._by_src[t][src[:3]].append((src, stds, row.action))
                    for std in stds:
                        self._by_std[t][std[:3]].append((src, std, row.action))

    # -- primitive steps ----------------------------------------------------------------------------

    @staticmethod
    def _is_identity(src: TRef, stds: Sequence[TRef], action: str) -> bool:
        return action.rstrip("*") == "Keep verse" and list(stds) == [src]

    def to_standard(self, tradition: str, book: str, chapter, verse: int,
                    sub: str = "") -> Tuple[List[TRef], List[str], bool]:
        """(standard refs, non-identity actions, alternatives) for a verse numbered in ``tradition``.
        Identity when the tradition has no row for the verse (callers ask only for verses the
        tradition has: TVTMS cannot say that Hebrew lacks Mal 4:1)."""
        t = norm_tradition(tradition)
        code = book_code(book)
        ch = _chapter(str(chapter))
        hits = self._by_src[t].get((code, ch, int(verse)), [])
        if sub:
            hits = [h for h in hits if h[0][3] == sub] or hits
        if not hits:
            return [(code, ch, int(verse), sub)], [], False
        out: List[TRef] = []
        actions: List[str] = []
        for src, stds, action in hits:
            for st in stds:
                if st not in out:
                    out.append(st)
            if not self._is_identity(src, stds, action) and action not in actions:
                actions.append(action)
        alternatives = len(hits) > len({h[0] for h in hits})
        return out, actions, alternatives

    def from_standard(self, tradition: str, std: TRef) -> Tuple[List[TRef], List[str], bool, bool]:
        """(refs of ``tradition``, non-identity actions, alternatives, maybe_empty) holding standard ``std``.

        The rows whose standard is ``std`` (any subverse) answer.  Without such a row: the identity when
        the tradition does not use that number for other text and has the book; a psalm title (verse 0)
        lies inside verse 1 in a tradition that does not number titles; otherwise nothing."""
        t = norm_tradition(tradition)
        code, ch, v, sub = std
        hits = self._by_std[t].get((code, ch, v), [])
        if sub:
            hits = [h for h in hits if h[1][3] in (sub, "")] or hits
        out: List[TRef] = []
        actions: List[str] = []
        empty_only = bool(hits)
        for src, st, action in hits:
            if src not in out:
                out.append(src)
            if not (action.rstrip("*") == "Keep verse" and src[:3] == st[:3]) and action not in actions:
                actions.append(action)
            if action.rstrip("*") != "IfEmpty verse":
                empty_only = False
        if not hits and code in _TRADITION_BOOKS[t]:
            if v == 0 and t != "Eng-KJV":
                out.append((code, ch, 1, "title"))
                actions.append("title in verse 1")
            elif (code, ch, v) not in self._by_src[t]:
                out.append((code, ch, v, sub))
        alternatives = any(len(self._by_src[t].get(src[:3], [])) > len({h[0] for h in self._by_src[t].get(src[:3], [])})
                           for src in out)
        return out, actions, alternatives, empty_only

    # -- conversions --------------------------------------------------------------------------------

    def convert(self, src_tradition: str, dst_tradition: str, book: str, chapter, verse: int,
                sub: str = "") -> Correspondence:
        """TVTMS's correspondence from a verse numbered in one tradition to the other tradition."""
        st, dt = norm_tradition(src_tradition), norm_tradition(dst_tradition)
        code = book_code(book)
        source: TRef = (code, _chapter(str(chapter)), int(verse), sub)
        stds, a1, alt = self.to_standard(st, code, chapter, verse, sub)
        refs: List[TRef] = []
        actions: List[str] = list(a1)
        maybe_empty = False
        for std in stds:
            got, a2, alt2, empty_only = self.from_standard(dt, std)
            alt = alt or alt2
            maybe_empty = maybe_empty or empty_only
            for r in got:
                if r not in refs:
                    refs.append(r)
            for a in a2:
                if a not in actions:
                    actions.append(a)
        identity = not actions and [r[:3] for r in refs] == [source[:3]]
        partial = (any(r[3] for r in refs) or bool(sub) or any(x[3] for x in stds) or len(stds) > 1
                   or any(a.rstrip("*") in _PARTIAL_ACTIONS for a in actions) or source[2] == 0)
        return Correspondence(source, st, dt, tuple(refs), tuple(actions), tuple(stds), identity, partial,
                              alt, maybe_empty)

    def kjv_to_hebrew(self, book: str, chapter, verse: int) -> Correspondence:
        """MT verse(s) holding a KJV-numbered verse (Psalm titles: ``verse=0``; Mal 4, Joel 2:28-3:21 ...)."""
        return self.convert("Eng-KJV", "Hebrew", book, chapter, verse)

    def hebrew_to_kjv(self, book: str, chapter, verse: int) -> Correspondence:
        return self.convert("Hebrew", "Eng-KJV", book, chapter, verse)

    def opinion(self, src_tradition: str, dst_tradition: str, book: str, chapter, verse: int) -> Correspondence:
        """Alias of ``convert`` named for its use as a second mapping source (Hebrew<->Greek,
        Latin<->Greek, Latin<->Hebrew): compare ``.pairs`` with another table and flag disagreements."""
        return self.convert(src_tradition, dst_tradition, book, chapter, verse)

    def differs(self, src_tradition: str, dst_tradition: str, book: str, chapter, verse: int) -> bool:
        """True when TVTMS numbers this verse differently in the two traditions (not the identity, or only
        partly the same verse)."""
        c = self.convert(src_tradition, dst_tradition, book, chapter, verse)
        return not (c.identity or (c.pairs == [(int(chapter), int(verse))] and not c.partial))


# ---------------------------------------------------------------------------------------------------
# Reading the original file and the compact form
# ---------------------------------------------------------------------------------------------------

def _tokens(source_type: str) -> Tuple[str, ...]:
    toks = {t.strip().rstrip("=").strip() for t in source_type.split("+")}
    return tuple(t for t in TRADITIONS if t in toks)


def parse_tvtms_text(text: str) -> List[Row]:
    """Rows of the four traditions from the expanded section of an original TVTMS file."""
    lines = text.lstrip("﻿").split("\n")
    start = next((i for i, l in enumerate(lines) if l.startswith("#DataStart(Expanded)")), None)
    end = next((i for i, l in enumerate(lines) if l.startswith("#DataEnd(Expanded)")), None)
    if start is None or end is None or end <= start:
        raise ValueError("not a TVTMS file: no #DataStart(Expanded) .. #DataEnd(Expanded) section")
    rows: List[Row] = []
    for line in lines[start + 1:end]:
        cells = [c.strip() for c in line.rstrip("\r").split("\t")]
        if len(cells) < 4 or not cells[1] or cells[0].startswith(("'", "#")) or cells[0] == "SourceType":
            continue
        trads = _tokens(cells[0])
        if not trads:
            continue
        rows.append(Row(trads, cells[1], cells[2], cells[3]))
    return rows


def build_compact(rows: Sequence[Row], meta: dict) -> dict:
    """Compact, attributable derivation of the four-tradition rows (see module docstring)."""
    kept = []
    for r in rows:
        code = "".join(_CODE[t] for t in r.traditions)
        act = r.action.rstrip("*")
        acode = ACTION_CODES.get(act, act) + ("*" if r.action.endswith("*") else "")
        kept.append([code, r.source, r.standard, acode])
    return {
        "_attribution": ATTRIBUTION,
        "_source": meta,
        "_changes": ("Derived by studio.trilingual.versions.tvtms.build_compact from the expanded section of "
                     "the TVTMS file named in _source: only rows whose SourceType names one of the traditions "
                     "Eng-KJV, Hebrew, Latin, Greek are kept, with only those tradition names (edition-specific "
                     "variants such as GrkTitleSeparate, Greek2, Bulgarian are dropped); the Tests, NoteMarker, "
                     "Reversification Note, Versification Note and Ancient Versions columns are dropped; actions "
                     "are abbreviated (%s). No reference was changed."
                     % ", ".join("%s=%s" % (v, k) for k, v in ACTION_CODES.items())),
        "traditions": {v: k for k, v in _CODE.items()},
        "rows": kept,
    }


def _rows_from_compact(data: dict) -> List[Row]:
    rows = []
    for code, src, std, acode in data["rows"]:
        star = acode.endswith("*")
        base = acode.rstrip("*")
        action = _ACTION_NAMES.get(base, base) + ("*" if star else "")
        rows.append(Row(tuple(_UNCODE[c] for c in code), src, std, action))
    return rows


def load_tvtms(path: Optional[Union[str, Path]] = None) -> Tvtms:
    """TVTMS tables from the vendored compact file (default), a compact ``.json``/``.json.gz`` or an
    original TVTMS ``.txt`` file (read in place; never copied)."""
    p = Path(path) if path is not None else VENDORED_COMPACT
    raw = p.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8-sig")
    if text.lstrip().startswith("{"):
        data = json.loads(text)
        return Tvtms(_rows_from_compact(data), meta={**data.get("_source", {}), "path": str(p), "form": "compact"})
    rows = parse_tvtms_text(text)
    return Tvtms(rows, meta={"path": str(p), "sha256": hashlib.sha256(raw).hexdigest(), "form": "original"})


@lru_cache(maxsize=1)
def default() -> Tvtms:
    """The vendored tables (cached)."""
    return load_tvtms(None)


def kjv_to_hebrew(book: str, chapter, verse: int) -> Correspondence:
    """MT verse(s) for a KJV-numbered verse, from the vendored TVTMS tables."""
    return default().kjv_to_hebrew(book, chapter, verse)


def opinion(src_tradition: str, dst_tradition: str, book: str, chapter, verse: int) -> Correspondence:
    """TVTMS's correspondence between two traditions (vendored tables)."""
    return default().opinion(src_tradition, dst_tradition, book, chapter, verse)


def main(argv: Optional[Sequence[str]] = None) -> int:  # pragma: no cover - maintenance command
    ap = argparse.ArgumentParser(description="Derive the compact four-tradition TVTMS file from an original "
                                             "TVTMS .txt (writes only to --out).")
    ap.add_argument("tvtms_txt")
    ap.add_argument("--out", required=True)
    ap.add_argument("--commit", default="", help="STEPBible-Data commit the file was taken from")
    ap.add_argument("--repo-path", default="", help="path of the file inside STEPBible-Data")
    a = ap.parse_args(argv)
    raw = Path(a.tvtms_txt).read_bytes()
    rows = parse_tvtms_text(raw.decode("utf-8-sig"))
    meta = {"repository": "https://github.com/STEPBible/STEPBible-Data", "commit": a.commit,
            "path": a.repo_path, "sha256": hashlib.sha256(raw).hexdigest(), "licence": "CC BY 4.0"}
    data = json.dumps(build_compact(rows, meta), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    out = Path(a.out)
    out.write_bytes(gzip.compress(data, mtime=0) if out.suffix == ".gz" else data)
    print("%d rows -> %s (%d bytes)" % (len(rows), out, out.stat().st_size))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
