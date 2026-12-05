"""SWORD versification tables (KJV, Vulg) and the book-name bridges between SWORD, Vulgate/LXX naming
and the Studio's book slugs.

What a SWORD versification is for
---------------------------------
A SWORD Bible module (``zText``, ``rawText``) does not store verse references.  Its index files hold one
fixed-size record per *slot*, and the slot of a reference is computed from the module's versification
system (``Versification=`` in the ``.conf``; KJV when the key is absent).  The slot layout was measured
against the real CrossWire modules (``Peshitta.zip`` v2.0, ``Vulgate_HebPs.zip`` v1.1, see
``tests/test_trilingual_versions.py``) and is, per testament file (``ot.*`` and ``nt.*`` each start
at 0)::

    0                       module heading
    1                       testament heading
    then for every book of the testament, in versification order:
        +1                  book heading (introduction)
        then for every chapter:
            +1              chapter heading (introduction)
            +1 .. +N        verses 1..N  (N = verses of the chapter in that versification)

so in KJV ``Matt 1:1`` is NT slot 4 and ``Ps 1:1`` is OT slot 14440; a full KJV OT index has 24,115
records and a full NT index 8,246.  (Peshitta's NT index has exactly 8,246 records, slot 4 opens the
genealogy of Matthew; Vulgate_HebPs's OT index has 24,114, one short of a full table: the reader
tolerates short indexes and treats the missing slots as empty.)

The *versification* says only where a slot lives.  It does not say which numbering tradition the text
stored in the slots follows: a module importer writes each source verse at its own number when the
versification has that number, so a KJV-indexed module can hold Vulgate-numbered text (it does:
``Vulgate_HebPs``; see ``registry.KNOWN_MODULES``).  That question belongs to ``registry``.

Data
----
Book order (OSIS ids) and verses-per-chapter numbers are transcribed from CrossWire JSword
``SystemDefault.java`` / ``SystemKJV.java`` / ``SystemVulg.java`` (LGPL-2.1-or-later) into
``vendored/sword_v11n_kjv_vulg.json``: only those factual numbers are kept (attribution and the
source hashes are in the file), no JSword code.  KJV: 39 + 27 books, 929 + 260 chapters,
23,145 + 7,957 verses.  Vulg: 46 + 32 books (the NT list ends with PrMan, 1Esd, 2Esd, AddPs, EpLao),
1,074 + 288 chapters, 27,863 + 9,392 verses.

Book names
----------
OSIS ids are unambiguous (``1Sam`` is 1 Samuel = 1 Kingdoms = 1 Regum in every tradition), so SWORD
books map to Studio slugs through ``OSIS_TO_SLUG`` alone.  Plain-text book *names* are not: "1 Kings"
is 1 Samuel in the Douay/Vulgate tradition and 1 Kings in the English one, "2 Esdras" is Nehemiah in
the Vulgate, Ezra-Nehemiah in the Septuagint and the Apocalypse of Ezra in the English Apocrypha.
``slug_for_book_name(name, tradition)`` therefore takes the naming tradition explicitly
('english', 'vulgate', 'lxx') and never guesses across traditions.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

_DATA_FILE = Path(__file__).resolve().parent / "vendored" / "sword_v11n_kjv_vulg.json"

TESTAMENTS = ("ot", "nt")

#: Slot numbers of the two headings that open every testament index file.
MODULE_HEADING_SLOT = 0
TESTAMENT_HEADING_SLOT = 1

# ---------------------------------------------------------------------------------------------------
# OSIS ids <-> Studio book slugs
# ---------------------------------------------------------------------------------------------------

#: SWORD / OSIS book id -> Studio book slug (``studio.catalog.BOOKS``).  ``None``: a book the Studio's
#: 70-book canon does not hold (Tobit, Judith, Baruch, Prayer of Manasseh, 1-2 Esdras, Psalm 151 as a
#: separate book, Laodiceans) - lookups there are ``missing_data`` for the Studio, never re-filed.
OSIS_TO_SLUG: Dict[str, Optional[str]] = {
    "Gen": "genesis", "Exod": "exodus", "Lev": "leviticus", "Num": "numbers", "Deut": "deuteronomy",
    "Josh": "joshua", "Judg": "judges", "Ruth": "ruth",
    "1Sam": "1-samuel", "2Sam": "2-samuel", "1Kgs": "1-kings", "2Kgs": "2-kings",
    "1Chr": "1-chronicles", "2Chr": "2-chronicles", "Ezra": "ezra", "Neh": "nehemiah",
    "Tob": None, "Jdt": None, "Esth": "esther",
    "1Macc": "1-maccabees", "2Macc": "2-maccabees",
    "Job": "job", "Ps": "psalms", "Prov": "proverbs", "Eccl": "ecclesiastes", "Song": "song-of-songs",
    "Wis": "wisdom-of-solomon", "Sir": "sirach",
    "Isa": "isaiah", "Jer": "jeremiah", "Lam": "lamentations", "Bar": None, "Ezek": "ezekiel",
    "Dan": "daniel", "Hos": "hosea", "Joel": "joel", "Amos": "amos", "Obad": "obadiah",
    "Jonah": "jonah", "Mic": "micah", "Nah": "nahum", "Hab": "habakkuk", "Zeph": "zephaniah",
    "Hag": "haggai", "Zech": "zechariah", "Mal": "malachi",
    "Matt": "matthew", "Mark": "mark", "Luke": "luke", "John": "john", "Acts": "acts",
    "Rom": "romans", "1Cor": "1-corinthians", "2Cor": "2-corinthians", "Gal": "galatians",
    "Eph": "ephesians", "Phil": "philippians", "Col": "colossians",
    "1Thess": "1-thessalonians", "2Thess": "2-thessalonians", "1Tim": "1-timothy", "2Tim": "2-timothy",
    "Titus": "titus", "Phlm": "philemon", "Heb": "hebrews", "Jas": "james",
    "1Pet": "1-peter", "2Pet": "2-peter", "1John": "1-john", "2John": "2-john", "3John": "3-john",
    "Jude": "jude", "Rev": "revelation",
    "PrMan": None, "1Esd": None, "2Esd": None, "AddPs": None, "EpLao": None,
}

SLUG_TO_OSIS: Dict[str, str] = {slug: osis for osis, slug in OSIS_TO_SLUG.items() if slug}


def osis_to_slug(osis: str) -> Optional[str]:
    """Studio slug of an OSIS book id (``None`` for books outside the Studio canon or unknown ids)."""
    return OSIS_TO_SLUG.get(osis)


def slug_to_osis(slug: str) -> Optional[str]:
    """OSIS id of a Studio slug (``None`` when unknown)."""
    return SLUG_TO_OSIS.get(slug)


# ---------------------------------------------------------------------------------------------------
# Book names by naming tradition
# ---------------------------------------------------------------------------------------------------

_ENGLISH_NAMES: Dict[str, str] = {
    "genesis": "genesis", "exodus": "exodus", "leviticus": "leviticus", "numbers": "numbers",
    "deuteronomy": "deuteronomy", "joshua": "joshua", "judges": "judges", "ruth": "ruth",
    "1 samuel": "1-samuel", "2 samuel": "2-samuel", "1 kings": "1-kings", "2 kings": "2-kings",
    "1 chronicles": "1-chronicles", "2 chronicles": "2-chronicles", "ezra": "ezra", "nehemiah": "nehemiah",
    "esther": "esther", "job": "job", "psalms": "psalms", "psalm": "psalms", "proverbs": "proverbs",
    "ecclesiastes": "ecclesiastes", "song of songs": "song-of-songs", "song of solomon": "song-of-songs",
    "canticles": "song-of-songs", "isaiah": "isaiah", "jeremiah": "jeremiah", "lamentations": "lamentations",
    "ezekiel": "ezekiel", "daniel": "daniel", "hosea": "hosea", "joel": "joel", "amos": "amos",
    "obadiah": "obadiah", "jonah": "jonah", "micah": "micah", "nahum": "nahum", "habakkuk": "habakkuk",
    "zephaniah": "zephaniah", "haggai": "haggai", "zechariah": "zechariah", "malachi": "malachi",
    "1 maccabees": "1-maccabees", "2 maccabees": "2-maccabees", "wisdom": "wisdom-of-solomon",
    "wisdom of solomon": "wisdom-of-solomon", "sirach": "sirach", "ecclesiasticus": "sirach",
    "ben sira": "sirach",
    "matthew": "matthew", "mark": "mark", "luke": "luke", "john": "john", "acts": "acts", "romans": "romans",
    "1 corinthians": "1-corinthians", "2 corinthians": "2-corinthians", "galatians": "galatians",
    "ephesians": "ephesians", "philippians": "philippians", "colossians": "colossians",
    "1 thessalonians": "1-thessalonians", "2 thessalonians": "2-thessalonians", "1 timothy": "1-timothy",
    "2 timothy": "2-timothy", "titus": "titus", "philemon": "philemon", "hebrews": "hebrews",
    "james": "james", "1 peter": "1-peter", "2 peter": "2-peter", "1 john": "1-john", "2 john": "2-john",
    "3 john": "3-john", "jude": "jude", "revelation": "revelation",
}

# Douay-Rheims / Vulgate naming: 1-4 Kings (Regum) are 1-2 Samuel and 1-2 Kings; 1-2 Paralipomenon are
# Chronicles; 1 Esdras is Ezra and 2 Esdras is Nehemiah (3-4 Esdras are apocrypha the Studio lacks).
_VULGATE_NAMES: Dict[str, Optional[str]] = {
    "1 regum": "1-samuel", "2 regum": "2-samuel", "3 regum": "1-kings", "4 regum": "2-kings",
    "1 kings": "1-samuel", "2 kings": "2-samuel", "3 kings": "1-kings", "4 kings": "2-kings",
    "1 samuel": "1-samuel", "2 samuel": "2-samuel",
    "1 paralipomenon": "1-chronicles", "2 paralipomenon": "2-chronicles",
    "1 esdrae": "ezra", "2 esdrae": "nehemiah", "1 esdras": "ezra", "2 esdras": "nehemiah",
    "3 esdrae": None, "4 esdrae": None, "3 esdras": None, "4 esdras": None,
    "nehemias": "nehemiah", "esdras": "ezra",
    "josue": "joshua", "judices": "judges", "numeri": "numbers", "deuteronomium": "deuteronomy",
    "psalmi": "psalms", "psalmus": "psalms", "proverbia": "proverbs", "canticum canticorum": "song-of-songs",
    "canticum": "song-of-songs", "sapientia": "wisdom-of-solomon", "ecclesiasticus": "sirach",
    "isaias": "isaiah", "jeremias": "jeremiah", "threni": "lamentations", "lamentationes": "lamentations",
    "ezechiel": "ezekiel", "osee": "hosea", "abdias": "obadiah", "jonas": "jonah", "michaeas": "micah",
    "habacuc": "habakkuk", "sophonias": "zephaniah", "aggaeus": "haggai", "zacharias": "zechariah",
    "malachias": "malachi", "1 machabaeorum": "1-maccabees", "2 machabaeorum": "2-maccabees",
    "1 machabees": "1-maccabees", "2 machabees": "2-maccabees", "tobias": None, "judith": None,
    "baruch": None, "apocalypsis": "revelation", "apocalypse": "revelation",
}

# Septuagint naming: 1-4 Kingdoms / Reigns; 1-2 Paralipomenon; Esdras A (1 Esdras) is a different book;
# Esdras B ('2 Esdras') is Ezra + Nehemiah in one book and cannot be resolved to one slug by name.
_LXX_NAMES: Dict[str, Optional[str]] = {
    "1 kingdoms": "1-samuel", "2 kingdoms": "2-samuel", "3 kingdoms": "1-kings", "4 kingdoms": "2-kings",
    "1 reigns": "1-samuel", "2 reigns": "2-samuel", "3 reigns": "1-kings", "4 reigns": "2-kings",
    "1 kings": "1-samuel", "2 kings": "2-samuel", "3 kings": "1-kings", "4 kings": "2-kings",
    "1 paralipomenon": "1-chronicles", "2 paralipomenon": "2-chronicles",
    "1 esdras": None, "esdras a": None,
    "odes": None, "psalms of solomon": None, "tobit": None, "judith": None, "baruch": None,
}

# ETCBC (BHSA / Text-Fabric) book names: Latin forms in MT order.  Note 'Reges_I' is 1 *Kings* here,
# whereas the Vulgate's '1 Regum' is 1 *Samuel*: the two Latin namings are kept apart on purpose.
_ETCBC_NAMES: Dict[str, Optional[str]] = {
    "1 samuel": "1-samuel", "2 samuel": "2-samuel", "1 reges": "1-kings", "2 reges": "2-kings",
    "1 kings": "1-kings", "2 kings": "2-kings",
    "1 chronica": "1-chronicles", "2 chronica": "2-chronicles", "esra": "ezra", "nehemia": "nehemiah",
    "josua": "joshua", "judices": "judges", "numeri": "numbers", "deuteronomium": "deuteronomy",
    "psalmi": "psalms", "iob": "job", "proverbia": "proverbs", "canticum": "song-of-songs",
    "threni": "lamentations", "jesaia": "isaiah", "jeremia": "jeremiah", "ezechiel": "ezekiel",
    "obadia": "obadiah", "jona": "jonah", "micha": "micah", "habakuk": "habakkuk",
    "zephania": "zephaniah", "sacharia": "zechariah", "maleachi": "malachi",
}

#: Names that are ambiguous whatever the tradition: callers must resolve them by content.
AMBIGUOUS_NAMES = frozenset({"2 esdras", "esdras b"})

NAMING_TRADITIONS = ("english", "vulgate", "lxx", "etcbc")

_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}


def _norm_name(name: str) -> str:
    s = re.sub(r"[_.]+", " ", str(name)).strip().lower()
    s = re.sub(r"\s+", " ", s)
    m = re.match(r"^(i{1,3}|iv|[1-4])\s*(?:st|nd|rd|th)?\s+(.*)$", s)
    if m:
        s = "%s %s" % (_ROMAN.get(m.group(1), m.group(1)), m.group(2))
    m = re.match(r"^(.*\D)\s+(i{1,3}|iv|[1-4])$", s)  # 'Samuel_I', 'Reges II' (ETCBC style)
    if m:
        s = "%s %s" % (_ROMAN.get(m.group(2), m.group(2)), m.group(1).strip())
    return s


def slug_for_book_name(name: str, tradition: str = "english") -> Optional[str]:
    """Studio slug for a book *name* read in an explicit naming ``tradition``.

    ``tradition`` is 'english' (KJV/NRSV names), 'vulgate' (Douay/Clementine names: 1-4 Kings =
    1-2 Samuel + 1-2 Kings, 1-2 Esdras = Ezra, Nehemiah), 'lxx' (1-4 Kingdoms/Reigns) or 'etcbc'
    (BHSA / Text-Fabric Latin names in MT order: 'Reges_I' = 1 Kings, 'Samuel_I' = 1 Samuel).  OSIS ids and
    Studio slugs are accepted in every tradition.  Returns ``None`` for books outside the Studio canon
    and raises ``ValueError`` for names that cannot be resolved (unknown, or ambiguous like '2 Esdras'
    in the LXX).
    """
    if tradition not in NAMING_TRADITIONS:
        raise ValueError("unknown naming tradition %r (expected %s)" % (tradition, ", ".join(NAMING_TRADITIONS)))
    raw = str(name).strip()
    if raw in OSIS_TO_SLUG:
        return OSIS_TO_SLUG[raw]
    if raw in SLUG_TO_OSIS:
        return raw
    key = _norm_name(raw)
    if tradition == "lxx" and key in AMBIGUOUS_NAMES:
        raise ValueError("book name %r is ambiguous in the %s tradition (Ezra or Nehemiah?)" % (name, tradition))
    table = _name_table(tradition)
    if key in table:
        return table[key]
    slug = key.replace(" ", "-")
    if slug in SLUG_TO_OSIS:
        return slug
    raise ValueError("unknown book name %r (%s naming)" % (name, tradition))


_ENGLISH_NON_STUDIO = {k: None for k in ("tobit", "judith", "baruch", "1 esdras", "2 esdras",
                                          "prayer of manasseh", "laodiceans")}


@lru_cache(maxsize=None)
def _name_table(tradition: str) -> Dict[str, Optional[str]]:
    """English names, overridden by the tradition's own names (Vulgate '1 Kings' = 1 Samuel ...)."""
    if tradition == "english":
        return {**_ENGLISH_NAMES, **_ENGLISH_NON_STUDIO}
    own = {"vulgate": _VULGATE_NAMES, "lxx": _LXX_NAMES, "etcbc": _ETCBC_NAMES}[tradition]
    return {**_ENGLISH_NAMES, **own}


# ---------------------------------------------------------------------------------------------------
# Versification systems
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Versification:
    """One SWORD versification system: book order per testament and verses per chapter."""

    name: str
    ot: Tuple[Tuple[str, Tuple[int, ...]], ...]
    nt: Tuple[Tuple[str, Tuple[int, ...]], ...]

    def books(self, testament: Optional[str] = None) -> List[str]:
        """OSIS ids in versification order (one testament, or OT then NT)."""
        parts = [self.ot, self.nt] if testament is None else [self._part(testament)]
        return [b for part in parts for b, _ in part]

    def _part(self, testament: str):
        if testament not in TESTAMENTS:
            raise ValueError("testament must be 'ot' or 'nt', not %r" % (testament,))
        return self.ot if testament == "ot" else self.nt

    def testament_of(self, osis: str) -> Optional[str]:
        for t in TESTAMENTS:
            if any(b == osis for b, _ in self._part(t)):
                return t
        return None

    def chapters(self, osis: str) -> Tuple[int, ...]:
        """Verses per chapter of a book (empty tuple when the versification lacks the book)."""
        for part in (self.ot, self.nt):
            for b, counts in part:
                if b == osis:
                    return counts
        return ()

    def has_verse(self, osis: str, chapter: int, verse: int) -> bool:
        counts = self.chapters(osis)
        return 1 <= chapter <= len(counts) and 1 <= verse <= counts[chapter - 1]

    def verse_count(self, testament: Optional[str] = None) -> int:
        parts = [self.ot, self.nt] if testament is None else [self._part(testament)]
        return sum(sum(c) for part in parts for _, c in part)

    def index_size(self, testament: str) -> int:
        """Number of index records of a complete testament file (headings included)."""
        part = self._part(testament)
        return 2 + sum(1 + len(c) + sum(c) for _, c in part)

    def slot(self, osis: str, chapter: int, verse: int) -> Tuple[str, int]:
        """(testament, slot index) of a reference.  ``verse=0`` is the chapter heading slot,
        ``chapter=0, verse=0`` the book heading slot.  ``KeyError`` when the reference does not exist."""
        hit = _slot_table(self.name).get((osis, int(chapter), int(verse)))
        if hit is None:
            raise KeyError("%s has no slot for %s %d:%d" % (self.name, osis, chapter, verse))
        return hit

    def iter_slots(self, testament: str) -> Iterator[Tuple[str, int, int, int]]:
        """(osis, chapter, verse, slot) for every heading and verse slot of a testament, in index order.
        Book headings are (osis, 0, 0), chapter headings (osis, c, 0)."""
        idx = TESTAMENT_HEADING_SLOT
        for osis, counts in self._part(testament):
            idx += 1
            yield osis, 0, 0, idx
            for c, n in enumerate(counts, 1):
                idx += 1
                yield osis, c, 0, idx
                for v in range(1, n + 1):
                    idx += 1
                    yield osis, c, v, idx


@lru_cache(maxsize=None)
def _raw_data() -> dict:
    with open(_DATA_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def attribution() -> str:
    """Attribution line of the vendored verse counts (JSword, LGPL-2.1-or-later)."""
    return _raw_data()["_attribution"]


#: Versification names this module carries data for.
SUPPORTED = ("KJV", "Vulg")
_ALIASES = {"kjv": "KJV", "kjva": "KJV", "": "KJV", "vulg": "Vulg", "vulgate": "Vulg"}


def normalise_name(name: Optional[str]) -> str:
    """Canonical versification name ('KJV' when ``name`` is empty: the SWORD default)."""
    key = (name or "").strip().lower()
    if key in _ALIASES:
        return _ALIASES[key]
    raise KeyError("versification %r is not supported (have %s)" % (name, ", ".join(SUPPORTED)))


@lru_cache(maxsize=None)
def get(name: Optional[str] = "KJV") -> Versification:
    """The named versification ('KJV' or 'Vulg'; empty name = 'KJV', SWORD's default).

    Raises ``KeyError`` for other systems (e.g. 'NRSV', 'Synodal'): their tables are not vendored, and
    reading a module with a guessed table would put every verse in the wrong slot.
    """
    canon = normalise_name(name)
    raw = _raw_data()[canon]

    def part(rows):
        return tuple((str(b), tuple(int(n) for n in counts)) for b, counts in rows)

    return Versification(canon, part(raw["ot"]), part(raw["nt"]))


@lru_cache(maxsize=None)
def _slot_table(name: str) -> Dict[Tuple[str, int, int], Tuple[str, int]]:
    v11n = get(name)
    table: Dict[Tuple[str, int, int], Tuple[str, int]] = {}
    for t in TESTAMENTS:
        for osis, c, v, idx in v11n.iter_slots(t):
            table[(osis, c, v)] = (t, idx)
    return table


def ref_for_slot(name: str, testament: str, slot: int) -> Optional[Tuple[str, int, int]]:
    """Inverse of ``Versification.slot``: (osis, chapter, verse) of a slot, ``None`` for the two
    testament headings or slots beyond the table."""
    return _inverse_slot_table(normalise_name(name)).get((testament, int(slot)))


@lru_cache(maxsize=None)
def _inverse_slot_table(name: str) -> Dict[Tuple[str, int], Tuple[str, int, int]]:
    return {v: k for k, v in _slot_table(name).items()}
