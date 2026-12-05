"""STEPBible TVTMS (Translators Versification Traditions with Methodology for Standardisation) reader.

TVTMS is data by Tyndale House Cambridge / STEPBible.org, licensed CC BY 4.0
(https://github.com/STEPBible/STEPBible-Data, folder ``Versification``; attribution: "Data created by
www.STEPBible.org based on work at Tyndale House Cambridge (CC BY 4.0)").  The file asks that copies
of it are not posted elsewhere: only a small derived subset is vendored (see *Compact form*).

What is read
------------
The file's *expanded* section (``#DataStart(Expanded)`` .. ``#DataEnd(Expanded)``) lists, verse by
verse, how a verse numbered in one tradition (``SourceType``: 'Eng-KJV', 'Hebrew', 'Latin', 'Greek',
and many edition-specific variants) maps onto the *standard* reference (``StandardRef``, KJV-based),
with the ``Action`` that converts it ('Keep verse', 'Renumber verse', 'Renumber title', 'Concatenation',
'MergedPrev verse', 'DividedPrev verse', 'IfEmpty verse', ...).  Verses absent from every row are
numbered alike in all traditions.  The four traditions and the ``Greek2`` column (Swete/Brenton-style
Greek numbering, needed for the Studio Greek stream, see *Streams*) are kept, with each row's *Tests*
(the conditions under which a Bible follows that row); the other edition-specific variants
('GrkTitleSeparate', 'Bulgarian', 'AllBibles' notes, ...) are dropped.

Two traditions are related through the standard: ``convert('Hebrew', 'Greek', 'psalms', 40, 7)`` takes
Hebrew Ps 40:7 to standard Ps 40:6 and finds the Greek verse(s) whose standard is 40:6 (Greek 39:7).
The answer is a ``Correspondence`` with every target (0 / 1 / many), subverse markers ('!a' parts,
titles as verse 0) and the TVTMS actions used, so that callers can flag ``uncertain_alignment``
instead of assuming 1:1.  It is TVTMS's *opinion* about the traditional editions; the Studio's own
streams can differ, and that difference is exactly what a second-source check is for
(``crosscheck_versification``).

Rules used to read the rows (for one tradition T):

* ``to_standard(T, ref)``: the standard refs of the T rows whose source is ``ref`` (any of its
  subverses); identity when T has no row for ``ref``.
* ``from_standard(T, std)``: the sources of the T rows whose standard is ``std`` (any subverse).  Only
  when no T row has that standard: ``std`` itself if T has the book and no row whose *source* is ``std``
  (the number is not used for other text); for a psalm title (verse 0) in a tradition that numbers no
  title there, the T verse holding standard verse 1 of that psalm, marked ``'title'`` (the title is
  printed inside it: KJV Ps 11 title -> Greek 10:1).
* ``IfEmpty verse`` rows are *not* mappings.  TVTMS uses them for a verse number that some Bibles leave
  empty, and the row's 'Ancient Versions' column says which tradition lacks the text (``Greek= --``).
  For the tradition that lacks it the row means *missing material*: it is never a target, and a source
  verse that has only such rows maps to nothing (``Correspondence.absent_in_source``).  For a tradition
  that has the text (MT Jer 33:14, whose Greek is absent) the row is read as 'Keep verse'.  Example:
  Greek (LXX order) Jer 33:14 has a 'Renumber verse' row (= standard / MT 26:14) and an 'IfEmpty' row
  at standard 33:14: the answer is MT 26:14 only, and MT Jer 33:14 -> Greek is empty (missing material).
* Alternative rows for one source in one tradition (TVTMS lists e.g. two Latin numberings of Song 1:1
  under different tests) are all returned; ``Correspondence.alternatives`` is then True.

Errata
------
``ERRATA`` lists expanded rows that contradict the file's own condensed tables and the Studio's verified
versification (``studio.lexica.versification``); each entry keeps BOTH the upstream anchor as printed in
the pinned file (``standard_was`` / ``upstream_anchor``, commit 5de0a47f, with the TVTMS.txt line numbers
of the expanded row and of the condensed block) and the corrected anchor (``standard``), the reason, the
evidence, who verified it and the review (``reviewed_by``: "Codex agent, checked against primary editions
(Rahlfs-Hanhart LXX, BHS) on 5 Dec 2026; no human sign-off recorded", with ``review_sources``).  They are
applied when the tables are built (the vendored compact file keeps the rows exactly as printed) and
reported in ``Tvtms.errata_report``; an erratum whose row is not found (a corrected upstream file) is
reported as not applied, never forced.

``UNCERTAIN_ROWS`` marks rows that are kept as printed but must not be trusted as clause equivalences
(Codex review, 5 Dec 2026): the bare 'Greek' column of Malachi 4:4-6 (consistent with its condensed column,
but not confirmed: left uncorrected) and the Greek2 anchors Dan 4:33!0/a/b/c (TVTMS anchors only; the
subverse level stays uncertain).  A ``Correspondence`` that uses such a row has ``uncertain`` True with the
reasons; whole-verse routes are unaffected (Studio Theodotion Dan 4:33, numbered like the KJV, is one
whole verse = MT / Latin 4:30).

Streams
-------
A *stream* is the numbering of one Studio text expressed as a choice of TVTMS column per book, chapter
or verse (``STREAMS``).  ``Studio-Greek`` (Swete / Codex B numbering) is the 'Greek' column, with
explicit choices for Malachi (three chapters, Swete's 3:22-24 = KJV 4:5, 4:6, 4:4: the 'Greek2'
column), Daniel 4 (Theodotion, numbered like the KJV: 4:1-3 = MT 3:31-33; TVTMS's 'Greek' column is the
Old Greek, whose chapter 4 has 34 verses) and the Psalms ('Greek').  ``Studio-Hebrew`` is the 'Hebrew'
column, ``Studio-Latin`` the 'Latin' column.  Elsewhere TVTMS's own method decides: its row tests
('Exo.7:29=Last', 'Jer.33:14=Exist' ...) are run on the Studio verse inventory of the stream
(``studio.lexica.versification.inventory``; only verse existence and chapter ends are decidable,
verse-length comparisons are not) and a chapter or verse whose base rows do not fit while another
column's rows do is read in that column (Swete keeps the Hebrew chapter division in Exod 7-8, Lev 5-6,
Num 16-17, Deut 12-13 ..., where TVTMS's 'Greek' column follows the English one; Swete's Exod 25 leaves
25:6 empty like 'Greek2').  ``Tvtms.stream_report()`` lists every such choice.  The Studio-Latin stream
reads Psalms 42, 125 and 135 (Vulgate numbering) in the 'Greek' column: TVTMS's 'Latin' column divides
their last verse (42:5-6, 125:6-7, 135:26-27 = MT 43:5, 126:6, 136:26 as a/b parts), while the
Clementine export prints it undivided (42:5, 125:6, 135:26, last verse of the chapter), as the 'Greek'
column numbers it.  Checked on 5 Dec 2026 against the committed exports (Saints-Latin / -Greek /
-Hebrew-Critical-Text ``21_Psalms_{42,43,125,126,135,136}_Critical_Text.json``): the Latin verse holds
the whole MT verse (Ps 42:5 'Quare tristis es ... Spera in Deo ... et Deus meus' = MT 43:5); every
conversion of those chapters equals ``studio.lexica.versification`` (vendored and original TVTMS file
alike).  Clementine Ps 135:26 also carries a plus ('Confitemini Domino dominorum ...') that MT 136:26
and the Studio Greek 135:26 lack: content, not numbering (the colon the Stuttgart division numbers 27).  Use a stream name
wherever a tradition is expected: ``convert('Studio-Greek', 'Hebrew', 'daniel', 4, 1)`` gives MT 3:31
only.

Compact form
------------
The full file is ~5.8 MB and is not vendored.  ``build_compact`` keeps only the rows of the kept
traditions and the columns used (source, standard, action, tests) plus, for 'IfEmpty' rows, the
traditions the 'Ancient Versions' column marks absent; ``vendored/tvtms_compact.json.gz`` (format 2,
18,854 rows, 94 KB) holds that
derivation (``write_compact`` regenerates it from an original file), with attribution, the source
commit and SHA-256, and a note of the changes made (CC BY 4.0 asks for one).  ``load_tvtms(path)``
reads the vendored file by default, or a compact file, or the original TVTMS ``.txt`` (opt-in local
input).

Measured on the original file (commit 5de0a47f, sha256 c42cdfec...c5e8d5c78, ``file_statistics``):
22,874 expanded data rows (rows with a SourceRef); 428 condensed blocks (429 lines starting with '$',
the first being the column-header line '$Section (in Eng refs)'); SourceType tokens Eng-KJV 7,141,
Hebrew 5,031, Latin 8,240 (8,276 counting the 36 rows typed 'Latin='), Greek 7,729, Greek2 895;
18,854 rows name at least one kept tradition.  The build notes' figures differ and are not forced: 22,875
rows counts the comment line '# ALL BIBLES:' (no SourceRef) as a row; '429 blocks' counts the '$Section'
header line; Greek 7,576 / Latin 7,854 / Hebrew 5,023 match no counting tried (whole SourceType, first
token, rows other than 'Keep verse', rows other than 'IfEmpty verse': 7,628 / 8,159 / 4,988 for the last).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from . import sword_versification as v11n_mod

VENDORED_COMPACT = Path(__file__).resolve().parent / "vendored" / "tvtms_compact.json.gz"

ATTRIBUTION = ("TVTMS versification data created by www.STEPBible.org based on work at Tyndale House "
               "Cambridge (CC BY 4.0), https://github.com/STEPBible/STEPBible-Data (STEPBible.github.io/"
               "STEPBible-Data)")

#: The four main traditions (the TVTMS columns 'English KJV', 'Hebrew', 'Latin', 'Greek').
TRADITIONS: Tuple[str, ...] = ("Eng-KJV", "Hebrew", "Latin", "Greek")
#: Traditions kept from the file: the four plus 'Greek2' (Swete/Brenton-style Greek numbering).
KEPT_TRADITIONS: Tuple[str, ...] = TRADITIONS + ("Greek2",)
_CODE = {"Eng-KJV": "K", "Hebrew": "H", "Latin": "L", "Greek": "G", "Greek2": "2"}
_UNCODE = {v: k for k, v in _CODE.items()}
_TRAD_ALIASES = {
    "eng-kjv": "Eng-KJV", "kjv": "Eng-KJV", "english": "Eng-KJV", "eng": "Eng-KJV",
    "hebrew": "Hebrew", "mt": "Hebrew", "heb": "Hebrew",
    "latin": "Latin", "vulg": "Latin", "vulgate": "Latin", "lat": "Latin",
    "greek": "Greek", "lxx": "Greek", "grc": "Greek",
    "greek2": "Greek2",
    "studio-greek": "Studio-Greek", "studio_greek": "Studio-Greek", "swete": "Studio-Greek",
    "studio-hebrew": "Studio-Hebrew", "studio_hebrew": "Studio-Hebrew",
    "studio-latin": "Studio-Latin", "studio_latin": "Studio-Latin", "clementine": "Studio-Latin",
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
IFEMPTY = "IfEmpty verse"


def norm_tradition(name: str) -> str:
    """'Eng-KJV', 'Hebrew', 'Latin', 'Greek', 'Greek2' or a stream name ('Studio-Greek' ...) for an
    accepted alias ('KJV', 'MT', 'Vulg', 'LXX', 'swete' ...)."""
    key = str(name).strip().lower()
    if key in _TRAD_ALIASES:
        return _TRAD_ALIASES[key]
    raise ValueError("unknown TVTMS tradition %r (expected one of %s or a stream: %s)"
                     % (name, ", ".join(KEPT_TRADITIONS), ", ".join(STREAMS)))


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
# Rows, errata, streams
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Row:
    """One expanded row for the kept traditions.  ``absent``: the traditions whose text the row's
    'Ancient Versions' column marks absent ('--'); recorded for 'IfEmpty verse' rows only.  ``tests``:
    the conditions under which a Bible follows this row (TVTMS's own way of telling which tradition a
    given Bible follows in a passage; see ``evaluate_tests``)."""

    traditions: Tuple[str, ...]
    source: str          # SourceRef cell as written
    standard: str        # StandardRef cell as written
    action: str
    absent: Tuple[str, ...] = ()
    tests: str = ""      # the row's 'Tests' cell as written ('Exo.8:1=Exist & Exo.7:25=Last')


@dataclass(frozen=True)
class Erratum:
    """A correction of one expanded row (``standard=''`` drops the row for that tradition)."""

    id: str
    tradition: str
    source: str
    standard_was: str
    standard: str
    reason: str
    evidence: str
    verified_by: str
    action: str = ""            # corrected action ('' keeps the printed one)
    #: Review of the correction (who, against what, when) and the sources consulted.
    reviewed_by: str = ""
    review_sources: Tuple[str, ...] = ()
    #: Where the upstream anchor is printed in the pinned TVTMS.txt (commit ``upstream_commit``): the
    #: expanded row's line and the condensed block's line(s).
    upstream_commit: str = ""
    expanded_line: Optional[int] = None
    condensed_lines: str = ""
    #: What the correction does NOT establish (kept with the erratum; '' when nothing).
    uncertainty: str = ""

    @property
    def upstream_anchor(self) -> str:
        """The standard ref as printed upstream (= ``standard_was``)."""
        return self.standard_was

    @property
    def corrected_anchor(self) -> str:
        """The standard ref used after the correction (= ``standard``)."""
        return self.standard

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "tradition": self.tradition, "source": self.source,
                "standard_was": self.standard_was, "standard": self.standard, "action": self.action,
                "upstream_anchor": {"standard": self.standard_was, "commit": self.upstream_commit,
                                    "file": "TVTMS.txt", "expanded_line": self.expanded_line,
                                    "condensed_lines": self.condensed_lines},
                "corrected_anchor": self.standard,
                "reason": self.reason, "evidence": self.evidence, "verified_by": self.verified_by,
                "reviewed_by": self.reviewed_by, "review_sources": list(self.review_sources),
                "uncertainty": self.uncertainty}


_VERIFIED_BY = ("build agent 'versions-fix' (5 Dec 2026), checked against studio.lexica.versification "
                "and the TVTMS condensed table; not yet reviewed by the owner")
#: The review of the seven errata (Codex, 5 Dec 2026), recorded as given.
REVIEWED_BY = ("Codex agent, checked against primary editions (Rahlfs\u2013Hanhart LXX, BHS) on 5 Dec 2026; "
               "no human sign-off recorded")
UPSTREAM_COMMIT = "5de0a47f"
MALACHI_SOURCES = ("https://www.die-bibel.de/en/bible/LXX%2CLXXA/MAL.3",
                   "https://www.die-bibel.de/en/bible/BHS/MAL.3")
DANIEL_SOURCES = ("https://ccat.sas.upenn.edu/nets/edition/40-daniel-nets.pdf#page=16",
                  "https://www.die-bibel.de/bibel/LXX/DAG.4")
_DAN_UNCERTAINTY = ("TVTMS anchors only: they do not establish clause equivalence across editions; the comparison "
                    "stays uncertain at subverse level (one whole Studio Theodotion 4:33 = MT / Latin 4:30)")

#: Expanded rows of the TVTMS file (commit 5de0a47f) that contradict the file's own condensed table.
ERRATA: Tuple[Erratum, ...] = (
    Erratum("mal-greek2-3:22", "Greek2", "Mal.3:22", "Mal.4:6", "Mal.4:5",
            "Greek2 (3-chapter Greek) Mal 3:22 is the Elijah verse, KJV 4:5 / MT 3:23; the three expanded "
            "Greek2 rows Mal 3:22-24 are rotated by one",
            "TVTMS condensed block $Mal.4:1-4:6, Greek2 column: KJV 4:4 = 3:24, 4:5 = 3:22, 4:6 = 3:23; "
            "studio.lexica.versification: MT 3:23 -> Studio Greek (Swete) 3:22; Rahlfs-Hanhart LXX 3:22 "
            "(Elijah) = BHS 3:23", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=MALACHI_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=21413, condensed_lines="2836 (header), 2842-2844"),
    Erratum("mal-greek2-3:23", "Greek2", "Mal.3:23", "Mal.4:4", "Mal.4:6",
            "Greek2 Mal 3:23 ('he shall turn the heart') is KJV 4:6 / MT 3:24 (rotated expanded rows)",
            "TVTMS condensed block $Mal.4:1-4:6, Greek2 column; studio.lexica.versification: MT 3:24 -> "
            "Studio Greek 3:23; Rahlfs-Hanhart LXX 3:23 (hearts) = BHS 3:24", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=MALACHI_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=21414, condensed_lines="2836 (header), 2842-2844"),
    Erratum("mal-greek2-3:24", "Greek2", "Mal.3:24", "Mal.4:5", "Mal.4:4",
            "Greek2 Mal 3:24 ('remember the law of Moses') is KJV 4:4 / MT 3:22 (rotated expanded rows)",
            "TVTMS condensed block $Mal.4:1-4:6, Greek2 column; studio.lexica.versification: MT 3:22 -> "
            "Studio Greek 3:24; Rahlfs-Hanhart LXX 3:24 (Moses) = BHS 3:22", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=MALACHI_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=21415, condensed_lines="2836 (header), 2842-2844"),
    Erratum("dan-greek2-4:33!0", "Greek2", "Dan.4:33!0", "Dan.4:30!0", "Dan.4:33!0",
            "Greek2 (37-verse) Dan 4:33 is KJV 4:33; the expanded rows give the Old Greek's 4:30",
            "TVTMS condensed block $Dan.4:4-37: KJV 4:33 = Greek2 4:33.0-3 (and the 'Greek' rows map "
            "Greek 4:30!0-c to standard 4:33!0-c)", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=DANIEL_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=20455, condensed_lines="2723 (header), 2728", uncertainty=_DAN_UNCERTAINTY),
    Erratum("dan-greek2-4:33!a", "Greek2", "Dan.4:33!a", "Dan.4:30!a", "Dan.4:33!a",
            "as dan-greek2-4:33!0 (subverse a)", "TVTMS condensed block $Dan.4:4-37", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=DANIEL_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=20456, condensed_lines="2723 (header), 2728", uncertainty=_DAN_UNCERTAINTY),
    Erratum("dan-greek2-4:33!b", "Greek2", "Dan.4:33!b", "Dan.4:30!b", "Dan.4:33!b",
            "as dan-greek2-4:33!0 (subverse b)", "TVTMS condensed block $Dan.4:4-37", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=DANIEL_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=20457, condensed_lines="2723 (header), 2728", uncertainty=_DAN_UNCERTAINTY),
    Erratum("dan-greek2-4:33!c", "Greek2", "Dan.4:33!c", "Dan.4:30!c", "Dan.4:33!c",
            "as dan-greek2-4:33!0 (subverse c)", "TVTMS condensed block $Dan.4:4-37", _VERIFIED_BY,
            reviewed_by=REVIEWED_BY, review_sources=DANIEL_SOURCES, upstream_commit=UPSTREAM_COMMIT,
            expanded_line=20458, condensed_lines="2723 (header), 2728", uncertainty=_DAN_UNCERTAINTY),
)

#: Rows kept as printed whose use makes a conversion ``uncertain`` (Codex review of 5 Dec 2026):
#: ``(tradition column, source ref as printed) -> reason``.
_MAL_GREEK_UNCERTAIN = ("bare 'Greek' column, Malachi 4:4-6 (TVTMS.txt expanded lines 21401-21403, condensed "
                        "block line 2836 'Greek*'): left UNCERTAIN by the Codex review of 5 Dec 2026, not "
                        "corrected; the Studio Greek stream reads Malachi in the corrected 'Greek2' column")
UNCERTAIN_ROWS: Dict[Tuple[str, str], str] = {
    ("Greek", "Mal.4:4"): _MAL_GREEK_UNCERTAIN,
    ("Greek", "Mal.4:5"): _MAL_GREEK_UNCERTAIN,
    ("Greek", "Mal.4:6"): _MAL_GREEK_UNCERTAIN,
    ("Greek2", "Dan.4:33!0"): "Greek2 Dan 4:33!0 (corrected anchor): " + _DAN_UNCERTAINTY,
    ("Greek2", "Dan.4:33!a"): "Greek2 Dan 4:33!a (corrected anchor): " + _DAN_UNCERTAINTY,
    ("Greek2", "Dan.4:33!b"): "Greek2 Dan 4:33!b (corrected anchor): " + _DAN_UNCERTAINTY,
    ("Greek2", "Dan.4:33!c"): "Greek2 Dan 4:33!c (corrected anchor): " + _DAN_UNCERTAINTY,
}


@dataclass(frozen=True)
class Stream:
    """The numbering of one Studio text as a choice of TVTMS column per book / chapter / verse.

    ``columns``: explicit choices ``(book code, chapter or None for the whole book, column, reason)``,
    used as they stand.  Elsewhere the ``base`` column is used, unless ``inventory`` names a Studio
    verse inventory ('greek' | 'hebrew' | 'latin'): then TVTMS's own row tests are run against that
    inventory (``evaluate_tests``) and, for a verse whose base rows fail their tests (or that the base
    column has no row for although the Studio text has the verse), the first column of ``prefer`` whose
    rows pass is used instead.  Base rows that fail while another base row for the same verse passes
    (edition variants) are dropped."""

    name: str
    base: str
    columns: Tuple[Tuple[str, Optional[int], str, str], ...] = ()
    description: str = ""
    inventory: Optional[str] = None
    prefer: Tuple[str, ...] = ()

    def forced_column(self, code: str, chapter: Union[int, str, None]) -> Optional[str]:
        """The explicit column for a book / chapter, or None."""
        for c_code, c_ch, col, _why in self.columns:
            if c_code == code and (c_ch is None or c_ch == chapter):
                return col
        return None

    def column_for(self, code: str, chapter: Union[int, str, None]) -> str:
        """The explicit column for a book / chapter, else the base column (tests not considered)."""
        return self.forced_column(code, chapter) or self.base

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "base": self.base, "description": self.description,
                "inventory": self.inventory, "prefer": list(self.prefer),
                "columns": [{"book": b, "chapter": c, "column": col, "reason": why}
                            for b, c, col, why in self.columns]}


STREAMS: Dict[str, Stream] = {
    "Studio-Greek": Stream(
        "Studio-Greek", "Greek",
        (("Mal", None, "Greek2",
          "Swete prints Malachi in 3 chapters: 3:19-24 = KJV 4:1-6 with 3:22-24 = KJV 4:5, 4:6, 4:4 "
          "(studio.lexica.versification: MT 3:22/23/24 -> Studio Greek 3:24/22/23), the Greek2 column"),
         ("Dan", 4, "Eng-KJV",
          "Studio Greek Daniel is Theodotion, chapter 4 numbered like the KJV (37 verses; 4:1-3 = MT "
          "3:31-33, 4:4-37 = MT 4:1-34); TVTMS's 'Greek' column is the Old Greek (34 verses), whose "
          "'IfEmpty' rows at 4:1-3 would add a wrong target"),
         ("Psa", None, "Greek",
          "Swete numbers the Psalms in the LXX tradition (Ps 9-10 one psalm, titles as verse 1 where "
          "the LXX has one): the 'Greek' column, without test-based switching")),
        "Studio Greek (Swete / Codex B numbering): TVTMS 'Greek' column (LXX numbering; Psalms with the "
        "title as verse 1) except where noted, and except where TVTMS's own tests, run on the Studio Greek "
        "verse inventory, show that Swete follows another column (Swete keeps the Hebrew chapter division "
        "in e.g. Exod 7-8, Lev 5-6, Num 16-17, Deut 12-13, where TVTMS's 'Greek' column has the English one)",
        inventory="greek", prefer=("Greek2", "Hebrew", "Eng-KJV", "Latin")),
    "Studio-Hebrew": Stream("Studio-Hebrew", "Hebrew", (),
                            "Studio Hebrew (MT numbering): TVTMS 'Hebrew' column, checked by TVTMS's tests on "
                            "the Studio Hebrew verse inventory",
                            inventory="hebrew", prefer=("Eng-KJV", "Greek", "Latin")),
    "Studio-Latin": Stream("Studio-Latin", "Latin", (),
                           "Studio Latin (Sixto-Clementine numbering): TVTMS 'Latin' column (Vulgate numbering), "
                           "checked by TVTMS's tests on the Studio Latin verse inventory",
                           inventory="latin", prefer=("Eng-KJV", "Greek", "Hebrew")),
}

#: The stream of each Studio language.
STUDIO_STREAM = {"greek": "Studio-Greek", "hebrew": "Studio-Hebrew", "latin": "Studio-Latin"}


@dataclass(frozen=True)
class Correspondence:
    """TVTMS's answer for one source verse.

    ``refs``: target refs (TRef, book as TVTMS code) in TVTMS order; ``pairs``: their (chapter, verse)
    in the source's book, duplicates and subverse markers folded (``other_book_refs`` keeps targets in
    another TVTMS book, e.g. the KJVA 'S3Y' for the Greek Song of the Three); ``partial``: some target
    or the route is only part of a verse (subverse, merged/divided action, title); ``identity``: no
    TVTMS row was involved (the verse is numbered alike); ``alternatives``: TVTMS lists more than one
    row for a step (edition variants); ``maybe_empty``: an 'IfEmpty verse' row was met on the target
    side; ``absent_in_target``: TVTMS says the target tradition lacks this text (missing material: no
    target is given, e.g. MT Jer 33:14 -> Greek); ``absent_in_source``: the source tradition itself
    lacks text at this number; ``via``: the standard refs the conversion went through; ``uncertain``: a
    row used is in ``UNCERTAIN_ROWS`` (kept as printed but not trusted as a clause equivalence), with
    ``uncertain_reasons``.  A title is verse 0; a title that a tradition prints inside verse 1 comes back
    as ``(c, 1, 'title')``."""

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
    absent_in_target: bool = False
    absent_in_source: bool = False
    uncertain: bool = False
    uncertain_reasons: Tuple[str, ...] = ()

    @property
    def pairs(self) -> List[Tuple[int, int]]:
        out: List[Tuple[int, int]] = []
        for b, c, v, _s in self.refs:
            if b == self.source[0] and isinstance(c, int) and (c, v) not in out:
                out.append((c, v))
        return out

    @property
    def other_book_refs(self) -> List[TRef]:
        return [r for r in self.refs if r[0] != self.source[0]]

    @property
    def missing(self) -> bool:
        """True when TVTMS says there is no counterpart text (missing material), not merely no row."""
        return not self.refs and (self.absent_in_target or self.absent_in_source)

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
        flags = "".join([", partial" if self.partial else "", ", maybe empty" if self.maybe_empty else "",
                         ", uncertain anchor" if self.uncertain else "",
                         ", absent in %s" % self.dst_tradition if self.absent_in_target else "",
                         ", absent in %s" % self.src_tradition if self.absent_in_source else ""])
        return "%s %s -> %s %s [%s%s]" % (self.src_tradition, format_ref(self.source), self.dst_tradition,
                                          tgt, how, flags)


_PROTO = ("Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer "
          "Lam Ezk Dan Hos Jol Amo Oba Jon Mic Nam Hab Zep Hag Zec Mal").split()
_NT = ("Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe 1Jn 2Jn 3Jn "
       "Jud Rev").split()
#: Books in which a verse without any TVTMS row may be taken as numbered like the standard.  The KJVA-style
#: standard books S3Y, Sus, Bel, Esg, Ade ... are *not* books of the Hebrew, Latin or Greek editions
#: (their text is Dan 3, Dan 13-14, Esther 10-16 there), so they never map by identity.
_GREEK_BOOKS = frozenset(_PROTO + _NT + "Tob Jdt Wis Sir Bar LJe 1Ma 2Ma 3Ma 4Ma 1Es".split())
_TRADITION_BOOKS = {
    "Eng-KJV": frozenset(TVTMS_BOOKS),
    "Hebrew": frozenset(_PROTO),
    "Latin": frozenset(_PROTO + _NT + "Tob Jdt Wis Sir Bar 1Ma 2Ma".split()),
    "Greek": _GREEK_BOOKS,
    "Greek2": _GREEK_BOOKS,
}
for _s in STREAMS.values():
    _TRADITION_BOOKS[_s.name] = _TRADITION_BOOKS[_s.base]

_PARTIAL_ACTIONS = {"Concatenation", "MergedPrev verse", "MergedNext verse", "DividedPrev verse",
                    "DividedNext verse", "Renumber title", "Psalm title"}

# One table entry: (source TRef, standard TRefs, action, absent: the tradition lacks this text, tests,
# the tradition column the row was read from).
_Entry = Tuple[TRef, Tuple[TRef, ...], str, bool, str, str]


def _entry_uncertainty(entry: _Entry) -> Optional[str]:
    """The ``UNCERTAIN_ROWS`` reason for a table entry, or None."""
    return UNCERTAIN_ROWS.get((entry[5], format_ref(entry[0])))


# -- TVTMS row tests --------------------------------------------------------------------------------

_CLAUSE_RE = re.compile(r"^([1-4]?[A-Za-z][A-Za-z0-9]*)\.(\d+):(\d+)=(Exist|NotExist|Last)$", re.I)


@lru_cache(maxsize=None)
def _clauses(tests: str) -> Tuple[Tuple[str, Optional[str], int, int, str], ...]:
    """(clause, book code or None, chapter, verse, kind) for each '&'-separated clause; ``kind`` is
    'exist' | 'notexist' | 'last', or '' for a clause that a verse inventory cannot decide (verse-length
    comparisons 'A<B', 'A*2>B', part refs 'Gen.6:1.2', 'TextBeforeV1', letter chapters ...)."""
    out = []
    for cl in (c.strip() for c in tests.split("&")):
        if not cl:
            continue
        m = _CLAUSE_RE.match(cl)
        if not m:
            out.append((cl, None, 0, 0, ""))
            continue
        out.append((cl, _CODE_ALIASES.get(m.group(1).lower()), int(m.group(2)), int(m.group(3)),
                    m.group(4).lower()))
    return tuple(out)


def evaluate_tests(tests: str, inventory: Mapping[str, Mapping[int, Iterable[int]]],
                   own: Optional[TRef] = None) -> Optional[bool]:
    """Run a TVTMS 'Tests' cell against a verse inventory ``{slug: {chapter: verses}}``.

    False: some clause that the inventory can decide fails.  True: every decidable clause passes and at
    least one of them says more than that the row's own source verse (``own``) exists.  None: nothing
    decidable beyond that (length comparisons, part refs and books outside the inventory are not
    decidable from verse numbers)."""
    strong = False
    for _cl, code, ch, v, kind in _clauses(tests):
        if not kind or not code:
            continue
        slug = TVTMS_BOOKS.get(code)
        if not slug or slug not in inventory:
            continue
        verses = inventory[slug].get(ch) or ()
        if kind == "exist":
            ok = v in verses
        elif kind == "notexist":
            ok = v not in verses
        else:
            ok = bool(verses) and max(verses) == v
        if not ok:
            return False
        if not (kind == "exist" and own is not None and (code, ch, v) == tuple(own[:3])):
            strong = True
    return True if strong else None


def _is_absent(entry: _Entry) -> bool:
    return entry[3]


def _entry_verdict(entry: _Entry, inventory: Mapping) -> Optional[bool]:
    return evaluate_tests(entry[4], inventory, own=entry[0]) if entry[4] else None


def _row_check(entry: _Entry, inventory: Mapping) -> Optional[bool]:
    """Does a Studio text with this verse inventory follow this row?  An 'IfEmpty' row whose tradition
    lacks the text: True when the inventory lacks the verse too, False when it has it.  Any other row:
    False when the inventory lacks the row's own source verse, else ``evaluate_tests``."""
    code, ch, v = entry[0][:3]
    slug = TVTMS_BOOKS.get(code)
    if not slug or slug not in inventory or not isinstance(ch, int) or v == 0:
        return _entry_verdict(entry, inventory)
    has = v in (inventory[slug].get(ch) or ())
    if _is_absent(entry):
        return not has
    if not has:
        return False
    return _entry_verdict(entry, inventory)


def _identity_action(action: str) -> bool:
    a = action.rstrip("*")
    return a == "Keep verse" or a == IFEMPTY


class Tvtms:
    """The kept tradition tables plus the stream tables.  Build with ``load_tvtms``."""

    def __init__(self, rows: Iterable[Row], meta: Optional[dict] = None,
                 errata: Optional[Sequence[Erratum]] = None, streams: Optional[Mapping[str, Stream]] = None,
                 inventories: Union[None, bool, Mapping[str, Mapping], Callable[[str], Mapping]] = None):
        """``inventories``: where a stream's verse inventory comes from: None (default) reads
        ``studio.lexica.versification.inventory`` when a stream is first used; a mapping
        ``{lang: {slug: {chapter: verses}}}`` or a callable ``lang -> inventory``; False: no inventory
        (streams use their base and explicit columns only)."""
        self.meta = dict(meta or {})
        self.rows: List[Row] = list(rows)
        self.errata: Tuple[Erratum, ...] = tuple(ERRATA if errata is None else errata)
        self.streams: Dict[str, Stream] = dict(STREAMS if streams is None else streams)
        self._inventories = inventories
        self._stream_reports: Dict[str, Dict[str, Any]] = {}
        rows_used, self.errata_report = _apply_errata(self.rows, self.errata)
        self._by_src: Dict[str, Dict[Tuple, List[_Entry]]] = {t: defaultdict(list) for t in KEPT_TRADITIONS}
        self._by_std: Dict[str, Dict[Tuple, List[_Entry]]] = {t: defaultdict(list) for t in KEPT_TRADITIONS}
        self.unparsed: List[Row] = []
        for row in rows_used:
            srcs = parse_refs(row.source)
            stds = tuple(parse_refs(row.standard))
            if not srcs or not stds:
                self.unparsed.append(row)
                continue
            for src in srcs:
                for t in row.traditions:
                    if t not in self._by_src:
                        continue
                    entry: _Entry = (src, stds, row.action,
                                     row.action.rstrip("*") == IFEMPTY and t in row.absent, row.tests, t)
                    self._by_src[t][src[:3]].append(entry)
                    for std in stds:
                        self._by_std[t][std[:3]].append(entry)
        for s in self.streams.values():
            _TRADITION_BOOKS.setdefault(s.name, _TRADITION_BOOKS[s.base])

    # -- streams ------------------------------------------------------------------------------------

    def _inventory(self, lang: Optional[str]) -> Optional[Mapping]:
        if not lang or self._inventories is False:
            return None
        src = self._inventories
        try:
            if src is None:
                return _studio_inventory(lang)
            if callable(src):
                return src(lang)
            return src.get(lang)
        except Exception:  # an inventory that cannot be read: base and explicit columns only
            return None

    def _table(self, t: str, which: str) -> Dict[Tuple, List[_Entry]]:
        if t not in self._by_src and t in self.streams:
            self._build_stream(self.streams[t])
        return (self._by_src if which == "src" else self._by_std)[t]

    def _build_stream(self, stream: Stream) -> None:
        inv = self._inventory(stream.inventory)
        by_src: Dict[Tuple, List[_Entry]] = defaultdict(list)
        by_std: Dict[Tuple, List[_Entry]] = defaultdict(list)
        report: Dict[str, Any] = {"inventory": stream.inventory if inv is not None else None,
                                  "forced": Counter(), "switched": defaultdict(Counter),
                                  "base_failed_no_alternative": Counter(), "variants_dropped": Counter()}
        report["chapter_columns"] = {}
        report["chapter_switched"] = defaultdict(Counter)
        alts = tuple(c for c in stream.prefer if c in self._by_src and c != stream.base)
        keys = set(self._by_src[stream.base])
        for col in alts + tuple(col for _b, _c, col, _w in stream.columns):
            keys |= set(self._by_src[col])
        chapter_col = self._chapter_columns(stream, keys, inv, alts) if inv is not None else {}
        for (code, ch), col in sorted(chapter_col.items(), key=lambda x: (x[0][0], str(x[0][1]).zfill(4))):
            report["chapter_columns"]["%s %s" % (code, ch)] = col
        for key in sorted(keys, key=lambda k: (k[0], str(k[1]).zfill(4), k[2])):
            code, ch, v = key
            col = stream.forced_column(code, ch)
            if col is not None:
                chosen = list(self._by_src[col].get(key, []))
                if chosen:
                    report["forced"][code] += 1
            elif (code, ch) in chapter_col:
                col = chapter_col[(code, ch)]
                entries = self._by_src[col].get(key, [])
                chosen = [e for e in entries if _row_check(e, inv) is not False] or list(entries)
                if chosen:
                    report["chapter_switched"][code][col] += 1
            else:
                chosen = self._choose(stream, key, inv, alts, report)
            for e in chosen:
                by_src[key].append(e)
                for std in e[1]:
                    by_std[std[:3]].append(e)
        self._by_src[stream.name] = by_src
        self._by_std[stream.name] = by_std
        report["switched"] = {b: dict(c) for b, c in sorted(report["switched"].items())}
        report["chapter_switched"] = {b: dict(c) for b, c in sorted(report["chapter_switched"].items())}
        for k in ("forced", "base_failed_no_alternative", "variants_dropped"):
            report[k] = dict(sorted(report[k].items()))
        report["switched_total"] = sum(sum(c.values()) for c in report["switched"].values())
        self._stream_reports[stream.name] = report

    def _chapter_columns(self, stream: Stream, keys: Iterable[Tuple], inv: Mapping,
                         alts: Tuple[str, ...]) -> Dict[Tuple[str, Any], str]:
        """Chapters in which the base column does not describe the Studio text and one alternative
        column describes it throughout: some base row that gives text (not an 'IfEmpty' row of a
        tradition that lacks it) fails ``_row_check`` (the Studio text lacks the verse that row
        numbers, or a decidable test fails), while no such row of the alternative fails and at least
        one of its rows positively fits (a decidable test passes, or it says a verse is empty that the
        Studio text lacks)."""
        by_ch: Dict[Tuple[str, Any], List[Tuple]] = defaultdict(list)
        for k in keys:
            if stream.forced_column(k[0], k[1]) is None:
                by_ch[(k[0], k[1])].append(k)

        def verdict(col: str, ks: List[Tuple]) -> Tuple[bool, bool]:
            failed = strong = False
            for k in ks:
                for e in self._by_src[col].get(k, []):
                    c = _row_check(e, inv)
                    if c is False and not _is_absent(e):
                        failed = True
                    elif c is True:
                        strong = True
            return failed, strong

        out: Dict[Tuple[str, Any], str] = {}
        for chap, ks in by_ch.items():
            failed, _strong = verdict(stream.base, ks)
            if not failed:
                continue
            for alt in alts:
                if not any(self._by_src[alt].get(k) for k in ks):
                    continue
                a_failed, a_strong = verdict(alt, ks)
                if not a_failed and a_strong:
                    out[chap] = alt
                    break
        return out

    def _choose(self, stream: Stream, key: Tuple, inv: Optional[Mapping], alts: Tuple[str, ...],
                report: Dict[str, Any]) -> List[_Entry]:
        base = list(self._by_src[stream.base].get(key, []))
        if inv is None:
            return base
        code, ch, v = key
        present = [e for e in base if not _is_absent(e)]
        absent = [e for e in base if _is_absent(e)]
        good = [e for e in present if _row_check(e, inv) is not False]
        if good or (base and not present):
            if len(good) < len(present):
                report["variants_dropped"][code] += len(present) - len(good)
            return good + absent
        if not base:
            slug = TVTMS_BOOKS.get(code)
            if not (slug and isinstance(ch, int) and v in (inv.get(slug, {}).get(ch) or ())):
                return []
        for alt in alts:
            entries = self._by_src[alt].get(key, [])
            checks = [(e, _row_check(e, inv)) for e in entries if not _is_absent(e)]
            a_good = [e for e, r in checks if r is not False]
            if a_good and any(r is True for _e, r in checks):
                report["switched"][code][alt] += 1
                return a_good + [e for e in entries if _is_absent(e)]
        if base:
            report["base_failed_no_alternative"][code] += 1
        return base

    def stream_report(self, name: Optional[str] = None) -> Dict[str, Any]:
        """How each stream (or the named one) chose its columns: verses taken from an explicit column
        (``forced``, by book), switched to another column by the tests (``switched``: book -> column ->
        verses), base rows kept although their tests failed and nothing else passed, edition-variant
        base rows dropped because their tests failed."""
        names = [norm_tradition(name)] if name else list(self.streams)
        for n in names:
            self._table(n, "src")
        return {n: self._stream_reports[n] for n in names}

    # -- primitive steps ----------------------------------------------------------------------------

    def _src_entries(self, t: str, code: str, ch, verse: int, sub: str) -> List[_Entry]:
        hits = self._table(t, "src").get((code, ch, int(verse)), [])
        if sub:
            hits = [h for h in hits if h[0][3] == sub] or hits
        return hits

    def to_standard(self, tradition: str, book: Union[str, TRef], chapter=None, verse: Optional[int] = None,
                    sub: str = "") -> Tuple[List[TRef], List[str], bool]:
        """(standard refs, non-identity actions, alternatives) for a verse numbered in ``tradition``.
        ``book`` may be a whole ``TRef`` (``('Dan', 4, 33, 'a')``: book, chapter, verse, subverse; the
        subverse marker is kept in the answer, which ``Correspondence.pairs`` folds away).
        Identity when the tradition has no row for the verse (callers ask only for verses the
        tradition has: TVTMS cannot say that Hebrew lacks Mal 4:1).  A verse whose only rows say the
        tradition lacks its text ('IfEmpty', absent) gives no standard ref."""
        if isinstance(book, tuple):
            book, chapter, verse, sub = (tuple(book) + ("",))[:4]
        if chapter is None or verse is None:
            raise TypeError("to_standard needs a TRef or book, chapter and verse")
        stds, actions, alternatives, _absent = self._to_standard(tradition, book, chapter, verse, sub)
        return stds, actions, alternatives

    def uncertainty(self, tradition: str, ref: TRef) -> List[str]:
        """The ``UNCERTAIN_ROWS`` reasons of the rows a verse of ``tradition`` (a TRef) is read through."""
        code, ch, v, sub = (tuple(ref) + ("",))[:4]
        hits = self._src_entries(norm_tradition(tradition), book_code(code), _chapter(str(ch)), int(v), sub)
        out: List[str] = []
        for h in hits:
            why = _entry_uncertainty(h)
            if why and why not in out:
                out.append(why)
        return out

    def _to_standard(self, tradition: str, book: str, chapter, verse: int,
                     sub: str = "", notes: Optional[List[str]] = None) -> Tuple[List[TRef], List[str], bool, bool]:
        t = norm_tradition(tradition)
        code = book_code(book)
        ch = _chapter(str(chapter))
        hits = self._src_entries(t, code, ch, verse, sub)
        if not hits:
            return [(code, ch, int(verse), sub)], [], False, False
        present = [h for h in hits if not _is_absent(h)]
        if not present:
            return [], [IFEMPTY], False, True
        out: List[TRef] = []
        actions: List[str] = []
        for h in present:
            src, stds, action = h[0], h[1], h[2]
            for st in stds:
                if st not in out:
                    out.append(st)
            if not (_identity_action(action) and list(stds) == [src]) and action not in actions:
                actions.append(action)
            why = _entry_uncertainty(h)
            if notes is not None and why and why not in notes:
                notes.append(why)
        alternatives = len(present) > len({h[0] for h in present})
        return out, actions, alternatives, False

    def from_standard(self, tradition: str, std: TRef) -> Tuple[List[TRef], List[str], bool, bool]:
        """(refs of ``tradition``, non-identity actions, alternatives, maybe_empty) holding standard ``std``.

        The rows whose standard is ``std`` (any subverse) answer; an 'IfEmpty' row whose tradition lacks
        the text is no answer (``maybe_empty`` is then True and, when it was the only row, the result is
        empty: missing material).  Without any row: the identity when the tradition does not use that
        number for other text and has the book; a psalm title (verse 0) lies inside the tradition's
        verse that holds standard verse 1 of the psalm (marked 'title') in a tradition that does not number
        titles; otherwise nothing."""
        out, actions, alternatives, maybe_empty, _absent = self._from_standard(tradition, std)
        return out, actions, alternatives, maybe_empty

    def _from_standard(self, tradition: str, std: TRef,
                       notes: Optional[List[str]] = None) -> Tuple[List[TRef], List[str], bool, bool, bool]:
        t = norm_tradition(tradition)
        code, ch, v, sub = std
        by_src = self._table(t, "src")
        hits = self._table(t, "std").get((code, ch, v), [])
        if sub:
            hits = [h for h in hits if any(s[:3] == std[:3] and s[3] in (sub, "") for s in h[1])] or hits
        absent = [h for h in hits if _is_absent(h)]
        present = [h for h in hits if not _is_absent(h)]
        out: List[TRef] = []
        actions: List[str] = []
        for h in present:
            src, stds, action = h[0], h[1], h[2]
            why = _entry_uncertainty(h)
            if notes is not None and why and why not in notes:
                notes.append(why)
            if src not in out:
                out.append(src)
            same = any(s[:3] == src[:3] for s in stds)
            if not (_identity_action(action) and same) and action not in actions:
                actions.append(action)
        maybe_empty = bool(absent) or any(h[2].rstrip("*") == IFEMPTY for h in present)
        if absent and IFEMPTY not in actions:
            actions.append(IFEMPTY)
        if not hits and code in _TRADITION_BOOKS[t]:
            if v == 0 and not t.startswith("Eng"):
                # the title lies inside the tradition's verse that holds standard verse 1 of the psalm
                # (Greek 10:1 for standard Ps 11, not '11:1')
                first, a1, _alt, _e, _g = self._from_standard(t, (code, ch, 1, ""))
                for r in first or [(code, ch, 1, "")]:
                    if (r[0], r[1], r[2], "title") not in out:
                        out.append((r[0], r[1], r[2], "title"))
                actions.extend(a for a in a1 if a not in actions)
                actions.append("title in verse 1")
            elif (code, ch, v) not in by_src:
                out.append((code, ch, v, sub))
        alternatives = any(len(by_src.get(src[:3], [])) > len({h[0] for h in by_src.get(src[:3], [])})
                           for src in out)
        return out, actions, alternatives, maybe_empty, bool(absent) and not present

    # -- conversions --------------------------------------------------------------------------------

    def convert(self, src_tradition: str, dst_tradition: str, book: str, chapter, verse: int,
                sub: str = "") -> Correspondence:
        """TVTMS's correspondence from a verse numbered in one tradition (or stream) to another."""
        st, dt = norm_tradition(src_tradition), norm_tradition(dst_tradition)
        code = book_code(book)
        source: TRef = (code, _chapter(str(chapter)), int(verse), sub)
        notes: List[str] = []
        stds, a1, alt, absent_src = self._to_standard(st, code, chapter, verse, sub, notes)
        refs: List[TRef] = []
        actions: List[str] = list(a1)
        maybe_empty = absent_src
        absent_dst = False
        for std in stds:
            got, a2, alt2, empty, gone = self._from_standard(dt, std, notes)
            alt = alt or alt2
            maybe_empty = maybe_empty or empty
            absent_dst = absent_dst or gone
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
                              alt, maybe_empty, absent_dst and not refs, absent_src,
                              uncertain=bool(notes), uncertain_reasons=tuple(notes))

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

    def studio_refs(self, src_lang: str, dst_lang: str, book_slug: str, chapter: int, verse: int,
                    inventory_filter: bool = True) -> Optional[List[Tuple[int, int]]]:
        """TVTMS's refs in the Studio stream of ``dst_lang`` for a verse of the Studio stream of
        ``src_lang`` ('hebrew' | 'latin' | 'greek'); None when TVTMS has no table for the book in either
        stream.  With ``inventory_filter`` only refs the Studio ``dst_lang`` inventory has are kept."""
        src_s, dst_s = STUDIO_STREAM[src_lang], STUDIO_STREAM[dst_lang]
        try:
            code = book_code(book_slug)
        except ValueError:
            return None
        if code not in _TRADITION_BOOKS[src_s] or code not in _TRADITION_BOOKS[dst_s]:
            return None
        corr = self.convert(src_s, dst_s, code, chapter, verse)
        out = corr.pairs
        if inventory_filter:
            inv = _studio_inventory(dst_lang).get(book_slug, {})
            out = [p for p in out if p[1] in inv.get(p[0], ())]
        return out

    def stream_summary(self) -> Dict[str, Any]:
        """The definition of each stream (base, explicit columns, inventory, preferred alternatives)."""
        return {name: s.to_dict() for name, s in self.streams.items()}


def _apply_errata(rows: Sequence[Row], errata: Sequence[Erratum]) -> Tuple[List[Row], List[Dict[str, Any]]]:
    """Rows with the errata applied, and a report per erratum (applied: True / False)."""
    out: List[Row] = []
    report: Dict[str, Dict[str, Any]] = {e.id: dict(e.to_dict(), applied=False, rows=0) for e in errata}
    for row in rows:
        hit = [e for e in errata if e.tradition in row.traditions and e.source == row.source
               and e.standard_was == row.standard]
        if not hit:
            out.append(row)
            continue
        rest = tuple(t for t in row.traditions if t not in {e.tradition for e in hit})
        if rest:
            out.append(Row(rest, row.source, row.standard, row.action, tuple(a for a in row.absent if a in rest),
                           row.tests))
        for e in hit:
            report[e.id]["applied"] = True
            report[e.id]["rows"] += 1
            if e.standard:
                out.append(Row((e.tradition,), row.source, e.standard, e.action or row.action,
                               tuple(a for a in row.absent if a == e.tradition), row.tests))
    return out, list(report.values())


# ---------------------------------------------------------------------------------------------------
# Reading the original file and the compact form
# ---------------------------------------------------------------------------------------------------

def _tokens(source_type: str) -> Tuple[str, ...]:
    toks = {t.strip().rstrip("=").strip() for t in source_type.split("+")}
    return tuple(t for t in KEPT_TRADITIONS if t in toks)


_AV_RE = re.compile(r"(Hebrew|Latin|Greek)\s*=\s*([^•)]*)")


def _absent_traditions(av_cell: str, traditions: Sequence[str]) -> Tuple[str, ...]:
    """Traditions (of ``traditions``) that an 'Ancient Versions' cell marks absent ('Greek= --')."""
    vals = {m.group(1): m.group(2).strip() for m in _AV_RE.finditer(av_cell or "")}
    out = []
    for t in traditions:
        key = "Greek" if t == "Greek2" else t
        if key in vals and vals[key].startswith("--"):
            out.append(t)
    return tuple(out)


def _section(lines: List[str], name: str) -> Tuple[int, int]:
    start = next((i for i, l in enumerate(lines) if l.startswith("#DataStart(%s)" % name)), None)
    end = next((i for i, l in enumerate(lines) if l.startswith("#DataEnd(%s)" % name)), None)
    if start is None or end is None or end <= start:
        raise ValueError("not a TVTMS file: no #DataStart(%s) .. #DataEnd(%s) section" % (name, name))
    return start, end


def _expanded_cells(text: str) -> Iterable[List[str]]:
    lines = text.lstrip("﻿").split("\n")
    start, end = _section(lines, "Expanded")
    for line in lines[start + 1:end]:
        cells = [c.strip() for c in line.rstrip("\r").split("\t")]
        if len(cells) < 4 or not cells[1] or cells[0].startswith(("'", "#")) or cells[0] == "SourceType":
            continue
        yield cells


def parse_tvtms_text(text: str) -> List[Row]:
    """Rows of the kept traditions from the expanded section of an original TVTMS file."""
    rows: List[Row] = []
    for cells in _expanded_cells(text):
        trads = _tokens(cells[0])
        if not trads:
            continue
        absent: Tuple[str, ...] = ()
        if cells[3].rstrip("*") == IFEMPTY:
            absent = _absent_traditions(cells[7] if len(cells) > 7 else "", trads)
        rows.append(Row(trads, cells[1], cells[2], cells[3], absent, cells[8] if len(cells) > 8 else ""))
    return rows


def file_statistics(text: str) -> Dict[str, Any]:
    """Counts of an original TVTMS file: expanded data rows (rows with a SourceRef), condensed blocks
    ('$' lines other than the '$Section' column-header line), rows per SourceType token (split on '+';
    'Latin=' counted as Latin) and per action."""
    lines = text.lstrip("﻿").split("\n")
    cs, ce = _section(lines, "Condensed")
    dollar = [l for l in lines[cs + 1:ce] if l.startswith("$")]
    header = [l for l in dollar if l.startswith("$Section")]
    rows = list(_expanded_cells(text))
    tokens: Counter = Counter()
    tokens_exact: Counter = Counter()
    for c in rows:
        for tok in {t.strip() for t in c[0].split("+")}:
            tokens_exact[tok] += 1
        for tok in {t.strip().rstrip("=").strip() for t in c[0].split("+")}:
            tokens[tok] += 1
    return {
        "expanded_rows": len(rows),
        "condensed_dollar_lines": len(dollar),
        "condensed_blocks": len(dollar) - len(header),
        "tokens": {t: tokens[t] for t in sorted(tokens)},
        "tokens_exact": {t: tokens_exact[t] for t in sorted(tokens_exact)},
        "actions": dict(Counter(c[3] for c in rows)),
        "kept_rows": sum(1 for c in rows if _tokens(c[0])),
    }


COMPACT_FORMAT = 2


def _split_tests(source: str, tests: str) -> Tuple[bool, str]:
    """(starts with '<source>=Exist', the rest): most rows' tests begin with their own source verse."""
    head = source + "=Exist"
    if tests == head:
        return True, ""
    if tests.startswith(head + " & "):
        return True, tests[len(head) + 3:]
    return False, tests


def build_compact(rows: Sequence[Row], meta: dict) -> dict:
    """Compact, attributable derivation of the kept-tradition rows (see module docstring)."""
    kept = []
    tests: List[str] = []
    tindex: Dict[str, int] = {}
    for r in rows:
        code = "".join(_CODE[t] for t in r.traditions)
        act = r.action.rstrip("*")
        acode = ACTION_CODES.get(act, act) + ("*" if r.action.endswith("*") else "")
        item: List[Any] = [code, r.source, r.standard, acode]
        absent = "".join(_CODE[t] for t in r.absent)
        if r.tests:
            own, rest = _split_tests(r.source, r.tests)
            if rest not in tindex:
                tindex[rest] = len(tests)
                tests.append(rest)
            item += [absent, tindex[rest] * 2 + (1 if own else 0)]
        elif absent:
            item.append(absent)
        kept.append(item)
    return {
        "_attribution": ATTRIBUTION,
        "_source": meta,
        "_changes": ("Derived by studio.trilingual.versions.tvtms.build_compact from the expanded section of "
                     "the TVTMS file named in _source: only rows whose SourceType names one of the traditions "
                     "Eng-KJV, Hebrew, Latin, Greek, Greek2 are kept, with only those tradition names (other "
                     "edition-specific variants such as GrkTitleSeparate, Bulgarian, AllBibles are dropped); the "
                     "NoteMarker, Reversification Note and Versification Note columns are dropped; the "
                     "Ancient Versions column is reduced, for 'IfEmpty verse' rows only, to the kept traditions "
                     "it marks absent ('--'), stored as a fifth field; the Tests column is stored once per "
                     "distinct text in 'tests' and referenced by a sixth field n (tests[n // 2], preceded by "
                     "'<SourceRef>=Exist & ' when n is odd); actions are abbreviated (%s). No "
                     "reference was changed here: the corrections in studio.trilingual.versions.tvtms.ERRATA "
                     "are applied when the tables are loaded, not stored in this file. Please use the "
                     "single up-to-date source named in _source rather than this derivation."
                     % ", ".join("%s=%s" % (v, k) for k, v in ACTION_CODES.items())),
        "format": COMPACT_FORMAT,
        "traditions": {v: k for k, v in _CODE.items()},
        "tests": tests,
        "rows": kept,
    }


def _rows_from_compact(data: dict) -> List[Row]:
    rows = []
    table = data.get("tests") or []
    for item in data["rows"]:
        code, src, std, acode = item[:4]
        absent = tuple(_UNCODE[c] for c in item[4]) if len(item) > 4 else ()
        tests = ""
        if len(item) > 5:
            n = int(item[5])
            rest = table[n // 2]
            tests = (src + "=Exist" + (" & " + rest if rest else "")) if n % 2 else rest
        star = acode.endswith("*")
        base = acode.rstrip("*")
        action = _ACTION_NAMES.get(base, base) + ("*" if star else "")
        rows.append(Row(tuple(_UNCODE[c] for c in code), src, std, action, absent, tests))
    return rows


def compact_from_original(raw: bytes, commit: str = "", repo_path: str = "") -> dict:
    """The compact dictionary for the bytes of an original TVTMS file."""
    rows = parse_tvtms_text(raw.decode("utf-8-sig"))
    meta = {"repository": "https://github.com/STEPBible/STEPBible-Data", "commit": commit,
            "path": repo_path, "sha256": hashlib.sha256(raw).hexdigest(), "licence": "CC BY 4.0"}
    return build_compact(rows, meta)


def write_compact(tvtms_txt: Union[str, Path], out: Union[str, Path], commit: str = "",
                  repo_path: str = "") -> Path:
    """Regenerate a compact file from an original TVTMS ``.txt`` (writes only ``out``; gzip when the
    name ends in ``.gz``, with a zero mtime so the bytes depend only on the input)."""
    raw = Path(tvtms_txt).read_bytes()
    data = json.dumps(compact_from_original(raw, commit, repo_path), ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    o = Path(out)
    o.write_bytes(gzip.compress(data, compresslevel=9, mtime=0) if o.suffix == ".gz" else data)
    return o


def load_tvtms(path: Optional[Union[str, Path]] = None, errata: Optional[Sequence[Erratum]] = None,
               inventories: Union[None, bool, Mapping[str, Mapping], Callable[[str], Mapping]] = None) -> Tvtms:
    """TVTMS tables from the vendored compact file (default), a compact ``.json``/``.json.gz`` or an
    original TVTMS ``.txt`` file (read in place; never copied).  ``errata=()`` loads the rows as printed;
    ``inventories`` as for ``Tvtms`` (False: streams without test-based column choice)."""
    p = Path(path) if path is not None else VENDORED_COMPACT
    raw = p.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8-sig")
    if text.lstrip().startswith("{"):
        data = json.loads(text)
        return Tvtms(_rows_from_compact(data), meta={**data.get("_source", {}), "path": str(p), "form": "compact",
                                                     "format": data.get("format", 1)},
                     errata=errata, inventories=inventories)
    rows = parse_tvtms_text(text)
    return Tvtms(rows, meta={"path": str(p), "sha256": hashlib.sha256(raw).hexdigest(), "form": "original"},
                 errata=errata, inventories=inventories)


@lru_cache(maxsize=1)
def default() -> Tvtms:
    """The vendored tables (cached)."""
    return load_tvtms(None)


def kjv_to_hebrew(book: str, chapter, verse: int) -> Correspondence:
    """MT verse(s) for a KJV-numbered verse, from the vendored TVTMS tables."""
    return default().kjv_to_hebrew(book, chapter, verse)


def opinion(src_tradition: str, dst_tradition: str, book: str, chapter, verse: int) -> Correspondence:
    """TVTMS's correspondence between two traditions or streams (vendored tables)."""
    return default().opinion(src_tradition, dst_tradition, book, chapter, verse)


# ---------------------------------------------------------------------------------------------------
# Second-source check against studio.lexica.versification
# ---------------------------------------------------------------------------------------------------

def _versification():
    from ...lexica import versification
    return versification


@lru_cache(maxsize=4)
def _studio_inventory(lang: str) -> Dict[str, Dict[int, frozenset]]:
    return _versification().inventory(lang)


#: What ``mapping_opinion``'s answers are about (``studio.trilingual.mapping.OPINION_SCOPE_GREEK_SOURCE``; a test
#: checks the two strings are equal).
OPINION_SCOPE = "whole_studio_greek_source_verses"


def mapping_opinion(tv: Optional[Tvtms] = None) -> Callable[[str, str, int, int], Optional[List[Tuple[int, int]]]]:
    """A second mapping opinion for ``studio.trilingual.mapping`` (``opinions={'tvtms': mapping_opinion()}``;
    ``studio.trilingual.compare`` uses it by default).  Public API: keep the signature.

    Returns ``fn(lang, book_slug, saints_chapter, saints_verse) -> Optional[List[(chapter, verse)]]``:

    * for 'hebrew' / 'latin': the Saints verse is taken to its Studio Greek verse(s) (the Studio's own
      site alignment, ``from_saints('greek')``) and TVTMS converts each from the Studio-Greek stream to
      the language's Studio stream (``Tvtms.studio_refs``); the union, sorted, with refs the Studio
      inventory of that language lacks dropped.  ``[]`` means TVTMS gives no counterpart there (e.g.
      missing material, or only refs the Studio text does not have);
    * ``None`` means *no opinion*: 'greek' (the hub itself), a book TVTMS does not cover in both streams,
      a book the language lacks, a Saints verse without a Studio Greek verse.

    ``tv``: the TVTMS tables (default: the vendored compact file, ``default()``; pass ``load_tvtms(path)``
    for an original TVTMS file).  The streams are built on first use and cached on ``tv``.  It is an opinion about traditional numberings (STEPBible, CC BY 4.0), never a correction:
    callers mark a disagreement with the Studio's mapping ``uncertain_alignment``.

    Scope: each Studio Greek verse is converted WHOLE, so when it is shared by several Saints verses (Swete's
    Lev 8:18 = Saints 8:18-19) the answer is a statement about that whole span, not about the one Saints verse.
    ``fn.opinion_scope`` declares this (``'whole_studio_greek_source_verses'`` =
    ``mapping.OPINION_SCOPE_GREEK_SOURCE``): ``studio.trilingual.mapping`` then compares it at span level
    (module docstring of ``mapping``, rule 5) and keeps that provenance apart from the verse-level opinions.
    ``fn.by_greek_ref(lang, book, ch, v)`` (``mapping.OPINION_BY_GREEK_ATTR``) gives the conversion of one whole
    Studio Greek verse, so that each Greek verse of a span is also checked on its own (an unshared one at verse
    level, a shared one against the Studio's refs of its own Saints targets: ``mapping`` rule 5).
    ``fn.source_greek_refs(lang, book, ch, v)`` (``mapping.OPINION_SOURCE_GREEK_ATTR``) is the reverse, unfiltered:
    a Studio ref of a span that ``fn`` names at no Saints verse because its TVTMS counterpart is a Greek ref the
    Studio Greek lacks (MT Jer 23:7-8 = TVTMS Greek 23:7-8, inside Swete's 23:40) is then not comparable
    (``incomplete``), not a disagreement."""
    t = tv if tv is not None else default()
    V = _versification()

    def fn(lang: str, book: str, chapter: int, verse: int) -> Optional[List[Tuple[int, int]]]:
        if lang not in ("hebrew", "latin"):
            return None
        if book not in _studio_inventory(lang):
            return None
        greek = V.from_saints("greek", book, chapter, verse)
        if not greek:
            return None
        out: List[Tuple[int, int]] = []
        for g in greek:
            got = t.studio_refs("greek", lang, book, g[0], g[1])
            if got is None:
                return None
            for r in got:
                if r not in out:
                    out.append(r)
        return sorted(out)

    def by_greek_ref(lang: str, book: str, chapter: int, verse: int) -> Optional[List[Tuple[int, int]]]:
        """TVTMS's refs for ONE whole Studio Greek verse (``chapter``, ``verse``) in ``lang``'s Studio stream (the
        conversion ``fn`` unites over a Saints verse's Greek verses); None: no opinion."""
        if lang not in ("hebrew", "latin") or book not in _studio_inventory(lang):
            return None
        got = t.studio_refs("greek", lang, book, int(chapter), int(verse))
        return None if got is None else sorted(set(got))

    def source_greek_refs(lang: str, book: str, chapter: int, verse: int) -> Optional[List[Tuple[int, int]]]:
        """The reverse: TVTMS's Studio-Greek refs for ONE verse (``chapter``, ``verse``) of ``lang``'s Studio stream,
        UNfiltered -- Greek refs the Studio Greek inventory lacks are kept, because ``fn`` and ``by_greek_ref``
        convert only the Greek refs the Studio has (``mapping.OPINION_SOURCE_GREEK_ATTR``); None: no opinion."""
        if lang not in ("hebrew", "latin") or book not in _studio_inventory(lang):
            return None
        got = t.studio_refs(lang, "greek", book, int(chapter), int(verse), inventory_filter=False)
        return None if got is None else sorted(set(got))

    fn.opinion_scope = OPINION_SCOPE  # type: ignore[attr-defined]
    fn.by_greek_ref = by_greek_ref  # type: ignore[attr-defined]
    fn.source_greek_refs = source_greek_refs  # type: ignore[attr-defined]
    return fn


def crosscheck_versification(tv: Optional[Tvtms] = None, langs: Sequence[str] = ("hebrew", "latin"),
                             books: Optional[Iterable[str]] = None, saints_level: bool = True,
                             examples: int = 5) -> Dict[str, Any]:
    """Compare TVTMS with ``studio.lexica.versification`` wherever both apply.

    * ``pairwise[lang][book]``: every verse of the Studio ``lang`` stream mapped to the Studio Greek
      stream by ``to_studio_greek`` and by TVTMS (``convert(Studio-<lang>, Studio-Greek)``, refs the
      Studio Greek lacks dropped and counted as ``tvtms_ref_not_in_studio``): counts ``compared``,
      ``agree``, ``disagree`` (``both`` / ``studio_only`` / ``tvtms_only`` sub-counts) and examples;
    * ``saints[lang][book]``: every Saints verse, ``from_saints(lang)`` against ``mapping_opinion``, compared the
      way ``studio.trilingual.mapping`` compares them (verse level; span level when a Studio Greek verse of the
      Saints verse is shared: ``mapping.span_opinion``): the disagreements it turns into ``uncertain_alignment``.
      ``span_level`` counts the verses compared at span level, ``span_covers_part`` those whose span opinion
      covers part of the span and names the rest outside it (not a disagreement), ``span_unshared_conflict``
      those flagged by the verse-level check of an unshared Greek verse of the span only, and
      ``span_incomplete`` the span verses not compared because the span verdict is ``incomplete`` (TVTMS gives no
      opinion for some verse of the span, or converts a Studio ref of the span to Greek refs the Studio Greek
      lacks: ``SpanOpinion.not_in_studio_stream``; also counted in ``no_opinion``).

    Measured, not asserted: the numbers depend on the TVTMS file, the errata and the streams."""
    t = tv if tv is not None else default()
    V = _versification()
    wanted = set(books) if books is not None else None
    report: Dict[str, Any] = {"tvtms": {k: t.meta.get(k) for k in ("form", "commit", "sha256", "path")},
                              "errata_applied": sum(1 for e in t.errata_report if e["applied"]),
                              "errata": len(t.errata_report), "streams": t.stream_summary(),
                              "pairwise": {}, "saints": {}, "totals": {}}
    greek_inv = _studio_inventory("greek")
    for lang in langs:
        inv = _studio_inventory(lang)
        per: Dict[str, Dict[str, Any]] = {}
        for slug, chapters in inv.items():
            if wanted is not None and slug not in wanted:
                continue
            if slug not in greek_inv:
                continue
            try:
                code = book_code(slug)
            except ValueError:
                continue
            if code not in _TRADITION_BOOKS[STUDIO_STREAM[lang]]:
                continue
            st = {"compared": 0, "agree": 0, "disagree": 0, "both": 0, "studio_only": 0, "tvtms_only": 0,
                  "tvtms_ref_not_in_studio": 0, "examples": []}
            for c in sorted(chapters):
                for v in sorted(chapters[c]):
                    studio = sorted(set(V.to_studio_greek(lang, slug, c, v)))
                    raw = t.studio_refs(lang, "greek", slug, c, v, inventory_filter=False)
                    if raw is None:
                        continue
                    got = sorted({p for p in raw if p[1] in greek_inv[slug].get(p[0], ())})
                    st["tvtms_ref_not_in_studio"] += len(set(raw) - set(got))
                    st["compared"] += 1
                    if got == studio:
                        st["agree"] += 1
                        continue
                    st["disagree"] += 1
                    kind = "both" if (got and studio) else ("studio_only" if studio else "tvtms_only")
                    st[kind] += 1
                    if len(st["examples"]) < examples:
                        st["examples"].append({"ref": "%d:%d" % (c, v), "studio": ["%d:%d" % r for r in studio],
                                               "tvtms": ["%d:%d" % r for r in got], "kind": kind})
            if st["compared"]:
                per[slug] = st
        report["pairwise"][lang] = per
        tot = Counter()
        for st in per.values():
            for k in ("compared", "agree", "disagree", "both", "studio_only", "tvtms_only", "tvtms_ref_not_in_studio"):
                tot[k] += st[k]
        report["totals"]["pairwise_" + lang] = dict(tot)
    if saints_level:
        from .. import mapping as M
        fn = mapping_opinion(t)
        sinv = V.inventory("saints")
        for lang in langs:
            per = {}
            for slug, chapters in sinv.items():
                if wanted is not None and slug not in wanted:
                    continue
                st = {"compared": 0, "agree": 0, "disagree": 0, "no_opinion": 0, "span_level": 0,
                      "span_covers_part": 0, "span_incomplete": 0, "span_unshared_conflict": 0, "examples": []}
                for c in sorted(chapters):
                    for v in sorted(chapters[c]):
                        op = fn(lang, slug, c, v)
                        sp = M.span_opinion("tvtms", fn, lang, slug, c, v) if M.greek_span(slug, c, v)[1] else None
                        if sp is not None:
                            flagged = sp.flags((c, v))
                            if sp.verdict == M.SPAN_INCOMPLETE and not flagged:
                                # no answer for some verse of the span: not compared (as mapping records it)
                                st["no_opinion"] += 1
                                st["span_incomplete"] += 1
                                continue
                        elif op is None:
                            st["no_opinion"] += 1
                            continue
                        studio = sorted(set(V.from_saints(lang, slug, c, v)))
                        st["compared"] += 1
                        if sp is not None:
                            st["span_level"] += 1
                            if sp.verdict == M.SPAN_COVERS_PART:
                                st["span_covers_part"] += 1
                            if flagged and sp.verdict != M.SPAN_DISAGREE:
                                st["span_unshared_conflict"] += 1
                            ok = not flagged
                        else:
                            ok = sorted(set(op)) == studio
                        if ok:
                            st["agree"] += 1
                        else:
                            st["disagree"] += 1
                            if len(st["examples"]) < examples:
                                ex = {"saints": "%d:%d" % (c, v), "studio": ["%d:%d" % r for r in studio],
                                      "tvtms": ["%d:%d" % r for r in (op or [])]}
                                if sp is not None:
                                    ex["span"] = sp.label
                                st["examples"].append(ex)
                if st["compared"]:
                    per[slug] = st
            report["saints"][lang] = per
            tot = Counter()
            for st in per.values():
                for k in ("compared", "agree", "disagree", "no_opinion", "span_level", "span_covers_part",
                          "span_incomplete", "span_unshared_conflict"):
                    tot[k] += st[k]
            report["totals"]["saints_" + lang] = dict(tot)
    return report


def disagreement_counts(report: Mapping[str, Any], level: str = "saints") -> Dict[str, Dict[str, int]]:
    """``{lang: {book: disagreements}}`` (books with at least one) from a ``crosscheck_versification``
    report."""
    out: Dict[str, Dict[str, int]] = {}
    for lang, per in report.get(level, {}).items():
        out[lang] = {b: st["disagree"] for b, st in per.items() if st["disagree"]}
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:  # pragma: no cover - maintenance command
    ap = argparse.ArgumentParser(description="Derive the compact TVTMS file from an original TVTMS .txt "
                                             "(writes only to --out), or report its statistics.")
    ap.add_argument("tvtms_txt")
    ap.add_argument("--out", help="compact file to write (.json or .json.gz)")
    ap.add_argument("--commit", default="", help="STEPBible-Data commit the file was taken from")
    ap.add_argument("--repo-path", default="", help="path of the file inside STEPBible-Data")
    ap.add_argument("--stats", action="store_true", help="print file_statistics as JSON")
    a = ap.parse_args(argv)
    if a.stats:
        print(json.dumps(file_statistics(Path(a.tvtms_txt).read_bytes().decode("utf-8-sig")), indent=1))
    if a.out:
        out = write_compact(a.tvtms_txt, a.out, a.commit, a.repo_path)
        print("%s (%d bytes)" % (out, out.stat().st_size))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
