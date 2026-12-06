"""Saints English fidelity check against the Studio Greek critical text.  Informational: it never edits,
weights or votes on anything, and it writes nothing (output only through return values).

The Saints English is the only official English of Saints.Bible (the retired ``Modern-English-*`` folders of
the same repository are never read or fetched).  Its per-book files live in the public repository
``Dotty777/Greek-Translation`` as ``<lowercase-slug>/<Book>.txt`` and ``<lowercase-slug>/verses.json``; the
commit, paths and git blob SHA-1 of every book file are pinned in ``vendored/english_sources.json``.

Sources (``load_english`` / ``find_english_file``)
    a file path (``.txt`` or ``verses.json``) or a directory in one of the layouts
    ``<dir>/<slug>/<Book>.txt``, ``<dir>/<Book>.txt``, ``<dir>/<slug>/verses.json`` (also
    ``<dir>/<slug>-verses.json``); the directory defaults to ``$CTS_TRILINGUAL_ENGLISH_DIR``.
    ``fetch_english`` downloads one pinned file into a caller-given cache directory, only with
    ``allow_network=True`` and only when the Studio's offline lock is off, and verifies its git blob SHA-1.

Parsers (``parse_txt`` / ``parse_verses_json``)
    keep every label verbatim (``4:17a``, ``5:preface``, ``5:26–28``, ``25:13; 32:13``, ``Susanna 1:7–8``,
    ``Prologue 1a``) and map it onto Saints.Bible verses (the site's numbering is the Saints numbering of
    ``studio.lexica.versification``) with cardinality 0 / 1 / many (``map_label``):

    * a lettered label (``4:17a``) attaches to its base verse (``4:17``), letter kept;
    * a range (``5:26–28``) gives every Saints verse it covers: the unit is ``shared`` by them (one English
      unit, several Saints verses, split point unknown -> ``uncertain_alignment``);
    * a compound label: its first part is the anchor; a later part adds anchors only when it is the next
      Saints verse(s) after the first part in the same chapter (Esth ``5:1d–1f; 5:2``); otherwise it is a
      second numbering kept verbatim in ``alt_refs`` and not anchored (Jer ``25:13; 32:13``,
      ``25:14;25:20``: the site's combined anchors count for their first verse, as the versification
      docstring records);
    * ``preface`` (Dan 5), the Sirach Prologue and the Susanna / Bel sections have no Saints.Bible verse
      number in ``studio.lexica.versification`` (0 anchors, with the reason).  The Studio Greek Sir 1:1 holds
      the Prologue followed by 1:1: Saints 1:1 gets only the part after the Prologue (``mapping.PARTIAL_SOURCES``;
      ``mapping.row_texts`` splits the export text), and the Prologue part is the Greek source-only row of kind
      ``prologue`` (``studio_greek_source_verse_without_saints_anchor``, reason ``unnumbered_prologue``).

    The stated English base is read from the header (``.txt``) or ``source_status`` (``verses.json``):
    Rahlfs–Hanhart 2006 (OT), Old Greek Daniel in Rahlfs–Hanhart 2006, NA28 (NT).

Checks (``check_book``), per Saints verse, against the Studio Greek critical text read through
``mapping.saints_row`` / ``mapping.row_texts`` and ``exports.ExportsReader`` (open-licence gate on by
default) and the Concordance pack (``pack.ConcordancePack``):

* presence both ways (``english_without_studio_greek``, ``studio_greek_without_english``,
  ``english_unit_without_saints_anchor``, ``studio_greek_source_verse_without_saints_anchor``), each with
  the Greek mapping status / reason / cardinality;
* bracketed ``⟦ ⟧`` text on either side (``bracketed_text``);
* numbers (``number_mismatch``, heuristic): English digits / number words / ordinals (``english_numbers``)
  against Greek number words composed within a run (``greek_numbers``, this module's stem table, by
  default: see "Numbers" below);
* proper names (``name_unmatched``, heuristic): English capitalised names against the Greek PROPN lemmas
  the pack files under the verse, by gloss or transliteration similarity (threshold ``NAME_THRESHOLD``);
* Greek apparatus units with translation impact (``apparatus_translation_impact``): a content variant
  (not only orthography -- accents, breathings, case, itacism, movable nu, elision, assimilation, doubled
  letters --, word order or function words) whose lexical relation to the adopted text is ``different``,
  with a DRAFT English note.  The relation is three-way (``lexical_diff``, the field contract shared with
  ``compare.py``): words spelt alike after orthographic normalisation are one word; then ``same`` = equal
  resolved pack-lemma sets and no unresolved content word, ``different`` = the resolved sets differ,
  ``undetermined`` = the sets agree but an unresolved word could hide a difference (finding
  ``apparatus_impact_undetermined``, reason ``unresolved_content_words``, never counted as same lemmas or as
  a translation impact; spelling similarity, ``SPELLING_SIMILARITY``, is listed as information only).  A
  transcription given with its expansion (``θυ̅ (= θεοῦ)``) is compared expanded; a reading of one
  apparatus-only witness is marked ``singular_apparatus_witness``;
* ``english_may_follow_rival_reading`` (heuristic, rule in ``RIVAL_RULE``; prepositions, particles,
  number words and the copula are no evidence);
* ``base_difference_lexical`` (heuristic, rule in ``LEXICAL_RULE``; OFF by default, see below): an English
  content word that no gloss of the Studio Greek verse covers but a gloss of a lemma of the Studio Greek
  apparatus, or of a Hebrew lemma's bridge partner absent from the Greek, does (Ps 39:7: English 'ears' =
  Rahlfs ὠτία / MT אֹזֶן, Studio Greek σῶμα);
* Psalms ``Diapsalma`` on one side only (``diapsalma_mismatch``).

A group whose Greek is a partial source verse that did not split exactly (``mapping.PARTIAL_SOURCES``: Sir 1:1
holds the Prologue followed by 1:1; ``LangTexts.parts`` ``split`` not ``exact``) gets none of the content checks
above: one ``content_checks_undetermined`` finding (``uncertain_alignment`` / ``partial_source_split_not_exact``)
says so, counted in ``summary['groups_content_undetermined']``, not in ``groups_compared`` (``compare.py`` likewise
leaves numbers, length and lexical findings undetermined for such a ``shared_span`` text).  The Prologue's
``studio_greek_source_verse_without_saints_anchor`` finding takes its status / reason from
``mapping.source_only_text`` (``uncertain_alignment`` / ``source_verse_holds_prologue`` then, as compare.py's row).

Greek word -> pack lemma (``EnglishCheckContext.resolve``): an explicit ``lemma_resolver`` if given, else the
statistical lemmatizer (``lemmatize.Lemmatizer``, built or loaded from a caller-given cache path, Greek
tables only) with the local prefix rule (``resolve_prefix``) for words the lemmatizer never saw in training
(``prefix_fallback='unseen'``), else -- no pack / exports to learn from, or ``use_lemmatizer=False`` -- the
prefix rule alone.  ``summary['resolver']`` counts the words by method.

Measured on the 14 sample books (Saints English ``<Book>.txt`` at the pinned commit 9bd952d7 of
``vendored/english_sources.json``: Genesis, Deuteronomy, Esther, Psalms, Sirach, Hosea, Joel, Malachi,
Jeremiah, Daniel, Matthew, Mark, John, Hebrews) against the committed exports and pack of branch commit
c365dbd, default parameters, 5 Dec 2026:

* adopted-text content words left unresolved in ``apparatus_translation_impact`` (``adopted_only`` items
  with no lemma): 3,835 of 12,971 with the prefix rule alone -> 1,592 of 12,966 with the statistical
  lemmatizer (ἦλθεν -> ἔρχομαι, ἐγένετο -> γίνομαι, ἐρρέθη -> εἶπον now resolve, and ἔλαβεν goes to
  λαμβάνω, not the prefix rule's ἐλαία); reading-only items 5,320 of 16,403 -> 4,357 of 16,398;
* ``english_may_follow_rival_reading``: 565 flags before this change (prefix rule, no evidence filter);
  503 with the prefix rule and the evidence filter; 677 with the statistical lemmatizer and the filter
  (193 flags new and 81 gone against the 565).  The filter was added because resolving prepositions and
  εἰμί made them spurious evidence (60 of 263 new flags in a first run); a hand check of 25 random new
  flags found about 15 where the English plausibly follows the rival reading (Gen 21:21, 47:19; Ps 70:21,
  120:4; Deut 11:7, 25:2; Matt 19:9; five Old Greek readings of Daniel) and about 10 gloss mismatches
  (εὐλογητός 'praiseworthy' / 'blessed'; γῆ 'earth' / 'land'), several of which ``EXTRA_GLOSSES`` now
  covers;
* resolving words the lemmatizer saw but left unresolved by the prefix rule as well
  (``prefix_fallback='all'``) would turn 1,161 apparatus tokens into mostly wrong lemmas (οὐκ -> Ουκαν
  178 times), so the default falls back for unseen words only.

Numbers: ``compare.extract_numbers`` (public) can supply the Greek side (``number_source=NUMBERS_COMPARE``,
or ``NUMBERS_BOTH`` = this module's items plus compare's other values), but measured on the same inputs it
is noisier for this check: ``number_mismatch`` 86 (local table) -> 143 (compare's items: its vendored
number_words.json has no δεκάτη 'tenth', εἰκάς 'twentieth', compound ordinals 13th-19th; it reads
δεκαδύο as 10 and the distributive ἓν τριάκοντα 'thirtyfold' as 31) and 89 with ``NUMBERS_BOTH`` (the
three extra flags, Esth 2:12 and Mark 4:8, 4:20, are those misreadings).  So the local table stays the
default (``NUMBERS_DEFAULT``); every ``number_mismatch`` names the extractor used (``implementation``).

``base_difference_lexical`` is off by default (``LEXICAL_CHECK_DEFAULT``): on the same inputs (with the
heb-grc bridge of the committed pack) it flags 1,335 of 11,461 compared verse groups (1,805 English words;
834 groups on Hebrew evidence only, 501 with apparatus evidence) -- mostly words a terse pack gloss does
not cover (ἄνθρωπος 'a human' / 'man', οἰκία 'home' / 'house'), with real cases among them (Ps 39:7
'ears'; Ps 91:6 'deep' = Rahlfs ἐβαθύνθησαν; Gen 24:32 'wash' = Rahlfs νίψασθαι).  Ask for it with
``EnglishCheckContext(lexical_check=True)`` or ``check_book(..., lexical_check=True)``.

Every finding of a book whose stated English base differs from the base of the Studio Greek critical text
carries ``base_difference`` naming both (Rahlfs–Hanhart vs the Swete-based OT text; Old Greek vs
Theodotion Daniel; NA28 vs the Studio NT text, an eclectic text with SBLGNT as orthographic base and
versification anchor in which NA28 is an apparatus-only witness).  A base difference is not an error.

Licence: the English repository states no licence, so ``EnglishBook.distribution`` is ``local_only`` by
rule 6 unless the owner declares it open (``owner_declares_open=True`` or ``$CTS_TRILINGUAL_ENGLISH_OPEN=1``).
In open-licence output (``open_only=True``, the default) of a ``local_only`` English,
``EnglishBookReport.to_dict()`` carries NO English words of the source: number words, unmatched and matched
names, matched gloss words, the stated-base sentence, title, header lines, headings and verse text are
withheld (``WITHHELD``; ``english_fragments: 'withheld'``), ``include_text`` is ignored; finding kinds,
statuses, labels, refs, values, Greek words and pack lemma data stay.  With the owner's declaration, or in a
local report (``open_only=False``), the fragments are included.  Open and local reports carry portable
paths only (the English file's pinned path or name; chapter exports relative to the exports root).  Greek
sigla come only through the open gate of ``ExportsReader``.  The English stays ``local_only`` by default
(owner decision: the repository states no licence); the CLI writes English reports only to local output
(``--include-local-only``) unless the owner declares it open.
"""

from __future__ import annotations

import dataclasses
import difflib
import hashlib
import json
import os
import re
import time
import unicodedata
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from . import mapping
from .exports import ExportsReader, distribution_for_path, gate_paths, label_is_local_only, thaw
from .lemmatize import (GREEK_FUNCTION_FORMS, GREEK_FUNCTION_HOMOGRAPHS, GREEK_NEGATION_FORMS,
                        GREEK_NEGATION_HOMOGRAPHS, GREEK_SHORT_LEMMA_RUN_ON, _has_greek_marks, greek_accented,
                        greek_bare, guard_key, is_greek_function_token, reading_for_compare)
from .pack import ConcordancePack
from .refs import (
    PRESENT,
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    Ref,
    book as book_info,
    cv,
    encode_anchor,
    saints_verses,
)

ENV_ENGLISH_DIR = "CTS_TRILINGUAL_ENGLISH_DIR"
ENV_ENGLISH_OPEN = "CTS_TRILINGUAL_ENGLISH_OPEN"
SOURCES_PATH = Path(__file__).resolve().parent / "vendored" / "english_sources.json"

LABEL = "informational fidelity check (never edits or votes)"
HEURISTIC = "heuristic"
RULE = "rule"

#: Similarity a Greek name must reach to count as the same name as an English one (heuristic).
NAME_THRESHOLD = 0.6

RIVAL_RULE = (
    "heuristic: in a unit with translation impact, the English (lower-cased, suffix-stripped words, a small "
    "irregular-verb table) contains a pack gloss word of a lemma found only in the rival reading and not "
    "filed under the verse, that gloss word is not a gloss word of any other lemma the pack files under the "
    "verse, and no gloss word of an adopted-only lemma filed under the verse occurs in the English (or the "
    "adopted text is an omission there).  For a rival omission: the adopted-only lemmas filed under the verse "
    "have gloss words, none occurs in the English, and at least %d%% of the verse's pack lemmas do have a "
    "gloss word in the English.  A reading of a single apparatus-only witness is not flagged unless that "
    "witness is the English's stated base (OG-Daniel for an Old Greek Daniel, NA28 for an NA28 NT).  "
    "Prepositions, particles, conjunctions, pronouns, interjections, number words and the copula (εἰμί) are "
    "no evidence on either side."
)
RIVAL_OMISSION_MIN_COVERAGE = 0.6
#: Pack lemmas that are no evidence for the rival heuristic: parts of speech an English rendering adds, drops
#: and varies freely, and the copula εἰμί (G1510).  Number words are left to ``number_mismatch``.
RIVAL_IGNORED_POS = frozenset({"PREP", "PART", "CONJ", "PRON", "ART", "DET", "INTERJ"})
RIVAL_IGNORED_KEYS = frozenset({"G1510"})

LEXICAL_RULE = (
    "heuristic: an English content word (not a function word, not a proper name, at least 3 letters) that no "
    "pack gloss word of any lemma of the Studio Greek verse matches (pack lemmas filed under the verse and the "
    "resolved words of its critical text; stem or prefix match), while it equals (same stem) a gloss word of a "
    "content lemma (not a proper noun) that is absent from the Studio Greek verse and that (a) a reading of the "
    "Studio Greek apparatus has, or (b) is a bridge partner (statistical heb-grc bridge) of a Hebrew lemma of "
    "the verse none of whose Greek partners is in the Studio Greek verse (Hebrew aligned 1:1 with the Saints "
    "verse).  The English may follow another Greek base there (e.g. Rahlfs ὠτία 'ears' where the Studio Greek "
    "has σῶμα, Ps 39:7)."
)
#: ``base_difference_lexical`` is computed only when this is True or the caller asks for it
#: (``EnglishCheckContext(lexical_check=True)`` / ``check_book(..., lexical_check=True)``).  Off by default:
#: see the module docstring for the count measured on the 14 sample books.
LEXICAL_CHECK_DEFAULT = False

DISTRIBUTION_OPEN = "open"
DISTRIBUTION_LOCAL = "local_only"

#: What replaces an English fragment (a number word, a name, a matched gloss word) in output whose English
#: source is ``local_only`` while the output is open (``EnglishBookReport.to_dict``).
WITHHELD = "[withheld: local_only English]"

# ---------------------------------------------------------------------------------------------------
# Bases
# ---------------------------------------------------------------------------------------------------

BASE_RAHLFS = "rahlfs_hanhart_2006"
BASE_OG_DANIEL = "old_greek_daniel_rahlfs_hanhart_2006"
BASE_NA28 = "na28"

BASE_LABELS: Mapping[str, str] = MappingProxyType({
    BASE_RAHLFS: "Rahlfs–Hanhart 2006 (Septuaginta, editio altera)",
    BASE_OG_DANIEL: "Old Greek Daniel in Rahlfs–Hanhart 2006",
    BASE_NA28: "Nestle–Aland 28th edition (NA28)",
})

_BASE_PATTERNS: Tuple[Tuple[str, "re.Pattern[str]"], ...] = (
    (BASE_OG_DANIEL, re.compile(r"Old\s+Greek\s+Daniel\s+in\s+Rahlfs\s*[–—-]\s*Hanhart\s+2006", re.I)),
    (BASE_RAHLFS, re.compile(r"Rahlfs\s*[–—-]\s*Hanhart\s+2006", re.I)),
    (BASE_NA28, re.compile(r"\bNA\s?28\b|Nestle\s*[–—-]\s*Aland\s*,?\s*28", re.I)),
)


def detect_stated_base(lines: Iterable[str]) -> Optional[Dict[str, str]]:
    """``{'id', 'label', 'line'}`` of the first base statement found in ``lines`` (header / source_status),
    ``None`` when the text names none of the known bases."""
    for line in lines:
        text = str(line or "")
        for base_id, rx in _BASE_PATTERNS:
            if rx.search(text):
                sentence = _sentence_with(text, rx)
                return {"id": base_id, "label": BASE_LABELS[base_id], "line": sentence}
    return None


def _sentence_with(text: str, rx: "re.Pattern[str]") -> str:
    m = rx.search(text)
    if not m:
        return text.strip()
    cuts = [i + 2 for i in (text.rfind(". ", 0, m.start()), text.rfind("; ", 0, m.start())) if i >= 0]
    start = max(cuts) if cuts else 0
    end_candidates = [i for i in (text.find(". ", m.end()), text.find("; ", m.end())) if i >= 0]
    end = min(end_candidates) + 1 if end_candidates else len(text)
    return text[start:end].strip()


# ---------------------------------------------------------------------------------------------------
# Pinned sources
# ---------------------------------------------------------------------------------------------------

_SOURCES_CACHE: Dict[str, Any] = {}


def pinned_sources(path: Optional[Path] = None) -> Dict[str, Any]:
    """The pinned metadata (``vendored/english_sources.json``)."""
    p = Path(path) if path is not None else SOURCES_PATH
    key = str(p)
    if key not in _SOURCES_CACHE:
        with open(p, "r", encoding="utf-8") as fh:
            _SOURCES_CACHE[key] = json.load(fh)
    return _SOURCES_CACHE[key]


def git_blob_sha1(data: bytes) -> str:
    """Git's blob id of ``data`` (SHA-1 of ``b'blob <len>\\0' + data``)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _is_retired_path(path: Union[str, Path]) -> bool:
    retired = pinned_sources().get("retired_folders") or ["Modern-English-NT", "Modern-English-OT",
                                                          "Modern-English-Pilot"]
    parts = Path(str(path).replace("\\", "/")).parts
    return any(p in retired or p.lower().startswith("modern-english") for p in parts)


def pinned_file(book: str, kind: str = "txt") -> Dict[str, Any]:
    """The pinned record ``{'path', 'git_blob_sha1', 'size'}`` of a book's ``txt`` or ``verses_json``."""
    slug = book_info(book).slug
    kind = {"txt": "txt", "verses_json": "verses_json", "verses.json": "verses_json", "json": "verses_json"}[kind]
    rec = (pinned_sources().get("books") or {}).get(slug, {}).get(kind)
    if not rec:
        raise KeyError("no pinned %s file for %s" % (kind, slug))
    return dict(rec)


def pinned_url(book: str, kind: str = "txt", commit: Optional[str] = None) -> str:
    """Raw URL of a book file at the pinned commit (or ``commit``)."""
    meta = pinned_sources()
    rec = pinned_file(book, kind)
    return meta["raw_url_template"].format(commit=commit or meta["commit"], path=rec["path"])


def fetch_english(book: str, cache_dir: Union[str, Path], *, kind: str = "txt", allow_network: bool = False,
                  settings_path: Optional[Union[str, Path]] = None, timeout: float = 60.0,
                  opener: Optional[Callable[..., Any]] = None) -> Path:
    """Download one pinned Saints English file into ``cache_dir/<slug>/<file>`` (the pinned path) and
    return its path; nothing is written outside ``cache_dir``.

    * an existing file whose git blob SHA-1 equals the pinned one is reused without any network access;
    * otherwise refuses unless ``allow_network`` is True (``PermissionError``) and the Studio's offline lock
      is off (``versions.sword.offline_locked``: ``settings.json`` with ``offline_locked`` true ->
      ``PermissionError``);
    * fetches only the raw URL at the pinned commit, writes ``<file>.part`` and renames it only when its
      blob SHA-1 matches (``ValueError`` otherwise, part file removed).  Never touches a retired
      ``Modern-English-*`` path.  ``opener`` replaces ``urllib.request.urlopen`` (tests).
    """
    rec = pinned_file(book, kind)
    if _is_retired_path(rec["path"]):
        raise PermissionError("retired Modern English path refused: %s" % rec["path"])
    root = Path(cache_dir).resolve()
    dest = (root / rec["path"]).resolve()
    if root not in dest.parents:
        raise PermissionError("pinned path %r would leave the cache dir" % rec["path"])
    if dest.is_file() and git_blob_sha1(dest.read_bytes()) == rec["git_blob_sha1"]:
        return dest
    if not allow_network:
        raise PermissionError("network access not allowed: pass allow_network=True (--allow-network)")
    from .versions.sword import offline_locked
    if offline_locked(settings_path):
        raise PermissionError("Strict Offline Mode is LOCKED in the Studio settings; unlock it to fetch")
    url = pinned_url(book, kind)
    if not url.startswith("https://raw.githubusercontent.com/Dotty777/Greek-Translation/"):
        raise PermissionError("refusing unexpected URL %s" % url)
    if opener is None:
        import urllib.request
        opener = urllib.request.urlopen
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    with opener(url, timeout=timeout) as resp:  # noqa: S310 (fixed https URL at a pinned commit)
        data = resp.read()
    part.write_bytes(data)
    got = git_blob_sha1(data)
    if got != rec["git_blob_sha1"]:
        part.unlink()
        raise ValueError("%s: git blob SHA-1 %s differs from the pinned %s" % (url, got, rec["git_blob_sha1"]))
    part.replace(dest)
    return dest


# ---------------------------------------------------------------------------------------------------
# Labels -> Saints anchors
# ---------------------------------------------------------------------------------------------------

SECTION_SUSANNA = "susanna"
SECTION_BEL = "bel"
SECTION_PROLOGUE = "prologue"

_DASH = "[–—-]"
_PART_SRC = (r"\d{1,3}:(?:preface|\d{1,3}[a-z]{0,2}(?:" + _DASH + r"(?:\d{1,3}:)?(?:\d{1,3}[a-z]{0,2}|[a-z]{1,2}))?)")
_SECTION_PREFIX_SRC = r"(?:Susanna|Bel\s+and\s+(?:the\s+)?Dragon)"
_LABEL_SRC = (r"(?:" + _SECTION_PREFIX_SRC + r"\s+)?" + _PART_SRC + r"(?:\s*;\s*" + _PART_SRC + r")*")
_PROLOGUE_SRC = r"Prologue\s+\d{1,3}[a-z]{0,2}(?:\s*" + _DASH + r"\s*[a-z0-9]{1,3})?"

_VERSE_LINE_RE = re.compile(r"^(?P<label>" + _LABEL_SRC + r"|" + _PROLOGUE_SRC + r")(?:\s+(?P<text>\S.*))?$")
_LABEL_RE = re.compile(r"^(?:" + _LABEL_SRC + r"|" + _PROLOGUE_SRC + r")$")
_PART_RE = re.compile(r"^(?P<c>\d{1,3}):(?:(?P<preface>preface)|(?P<v>\d{1,3})(?P<l>[a-z]{0,2})"
                      r"(?:" + _DASH + r"(?:(?P<c2>\d{1,3}):)?(?P<v2>\d{1,3})?(?P<l2>[a-z]{0,2}))?)$")


@dataclass(frozen=True)
class LabelMapping:
    """Where one English label sits in the Saints.Bible numbering."""

    label: str                               # verbatim
    section: str                             # '' | 'susanna' | 'bel' | 'prologue'
    anchors: Tuple[Ref, ...]                 # Saints (chapter, verse), in order
    cardinality: str                         # '0' | '1' | 'many'
    kind: str                                # 'verse' | 'subverse' | 'range' | 'compound' | 'unanchored'
    reason: str
    subverse: str = ""                       # the letter(s) of a lettered label ('a', 'd–f')
    alt_refs: Tuple[str, ...] = ()           # later parts of a compound label kept verbatim, not anchored
    unplaced: Tuple[Tuple[str, str], ...] = ()  # (part, reason) of label parts with no Saints verse
    notes: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {"label": self.label, "section": self.section, "anchors": [list(a) for a in self.anchors],
                "cardinality": self.cardinality, "kind": self.kind, "reason": self.reason,
                "subverse": self.subverse, "alt_refs": list(self.alt_refs),
                "unplaced": [list(u) for u in self.unplaced], "notes": list(self.notes)}


def _card(n: int) -> str:
    return "0" if n == 0 else ("1" if n == 1 else "many")


def _section_of(label: str, section: str = "") -> Tuple[str, str]:
    """(section, label without the section word)."""
    s = label.strip()
    if re.match(r"^Prologue\b", s):
        return SECTION_PROLOGUE, s
    m = re.match(r"^Susanna\s+(.*)$", s)
    if m:
        return SECTION_SUSANNA, m.group(1)
    m = re.match(r"^Bel\s+and\s+(?:the\s+)?Dragon\s+(.*)$", s)
    if m:
        return SECTION_BEL, m.group(1)
    return section or "", s


def _expand_part(slug: str, part: str) -> Tuple[List[Ref], str, str, str]:
    """(candidate Saints refs, kind, letters, problem) of one label part such as '4:17a', '5:26–28',
    '5:1d–1f', '7:27–8:2'.  Candidates are not yet filtered by the Saints inventory."""
    m = _PART_RE.match(part.strip())
    if not m:
        return [], "unparsed", "", "unparsed label part"
    c = int(m.group("c"))
    if m.group("preface"):
        return [], "preface", "", ""
    v = int(m.group("v"))
    letter = m.group("l") or ""
    c2, v2, l2 = m.group("c2"), m.group("v2"), m.group("l2") or ""
    spec = part.strip().split(":", 1)[1]           # verbatim verse spec: '17a', '1d–1f', '1–1c'
    if v2 is None and not l2:
        return [(c, v)], ("subverse" if letter else "verse"), (spec if letter else ""), ""
    if v2 is None:                                   # '1a–g': a letter range inside one verse
        return [(c, v)], "subverse", spec, ""
    end_c = int(c2) if c2 else c
    end_v = int(v2)
    if (end_c, end_v) == (c, v):                     # '5:1–1c', '5:1d–1f'
        lettered = bool(letter or l2)
        return [(c, v)], ("subverse" if lettered else "verse"), (spec if lettered else ""), ""
    if (end_c, end_v) < (c, v):
        return [(c, v)], "verse", letter, "range end before its start"
    if end_c == c:
        return [(c, x) for x in range(v, end_v + 1)], "range", "", ""
    # cross-chapter range: every Saints verse between the two ends (inventory order)
    out = [r for r in _saints_order(slug)[0] if (c, v) <= r <= (end_c, end_v)]
    return out, "range", "", ""


@lru_cache(maxsize=128)
def _saints_order(slug: str) -> Tuple[Tuple[Ref, ...], Mapping[Ref, int]]:
    order = tuple(saints_verses(slug))
    return order, MappingProxyType({r: i for i, r in enumerate(order)})


def map_label(book: str, label: str, section: str = "") -> LabelMapping:
    """Map an English label (verbatim) onto Saints.Bible verses (see the module docstring)."""
    from ..lexica import versification as vf

    slug = book_info(book).slug
    raw = str(label).strip()
    sec, rest = _section_of(raw, section)
    if sec == SECTION_PROLOGUE:
        return LabelMapping(raw, sec, (), "0", "unanchored", "unnumbered_prologue",
                            notes=("Saints.Bible prints the Prologue without verse numbers; the Studio Greek's "
                                   "Sir 1:1 holds the Prologue followed by 1:1: the part from 'Πᾶσα σοφία παρὰ "
                                   "Κυρίου' on is Saints 1:1 (mapping.PARTIAL_SOURCES, split by "
                                   "studio.concordance_site.split_sirach_prologue), the Prologue part has no "
                                   "Saints verse (the source-only row greek 1:1, kind 'prologue')",))
    if sec in (SECTION_SUSANNA, SECTION_BEL):
        name = "Susanna" if sec == SECTION_SUSANNA else "Bel and the Dragon"
        return LabelMapping(raw, sec, (), "0", "unanchored", "outside_saints_numbering",
                            notes=("%s has no Saints.Bible chapter in studio.lexica.versification (Daniel 1-12); "
                                   "the site's verses.json files it as a further Daniel chapter" % name,))
    parts = [p.strip() for p in rest.split(";") if p.strip()]
    if not parts:
        return LabelMapping(raw, sec, (), "0", "unanchored", "unparsed_label")
    _order, position = _saints_order(slug)
    anchors: List[Ref] = []
    unplaced: List[Tuple[str, str]] = []
    alt: List[str] = []
    notes: List[str] = []
    kinds: List[str] = []
    letters = ""
    for i, part in enumerate(parts):
        cands, kind, lets, problem = _expand_part(slug, part)
        if problem:
            notes.append("%s: %s" % (part, problem))
        if kind == "preface":
            unplaced.append((part, "unnumbered_preface"))
            notes.append("Saints.Bible gives the %s no verse number (studio.lexica.versification)" % part)
            continue
        if kind == "unparsed":
            unplaced.append((part, "unparsed_label"))
            continue
        present = [r for r in cands if vf.saints_has(slug, r[0], r[1])]
        missing = [r for r in cands if r not in present]
        if i == 0 or not anchors:
            for r in missing:
                unplaced.append(("%s (%s)" % (part, cv(r)) if len(cands) > 1 else part, "not_in_saints_numbering"))
            anchors.extend(r for r in present if r not in anchors)
            kinds.append(kind)
            if lets:
                letters = lets
            continue
        # later part of a compound label
        nxt = position.get(anchors[-1], -2) + 1
        contiguous = (bool(present) and not missing and present[0][0] == anchors[-1][0]
                      and position.get(present[0], -1) == nxt)
        if contiguous:
            anchors.extend(r for r in present if r not in anchors)
            kinds.append(kind)
            notes.append("compound label: '%s' is the next Saints verse in the same chapter and is anchored" % part)
        else:
            alt.append(part)
            why = ("not a Saints.Bible verse" if missing and not present else
                   "not the next Saints verse in the same chapter")
            notes.append("compound label: '%s' is kept as a second numbering (%s), not anchored; the site's "
                         "combined anchor counts for its first verse" % (part, why))
    n = len(anchors)
    if n == 0:
        kind_out = "unanchored"
        reason = unplaced[0][1] if unplaced else "no_saints_verse"
    elif len(parts) > 1 and n > 1:
        kind_out, reason = "compound", "english_unit_spans_several_saints_verses"
    elif n > 1:
        kind_out, reason = "range", "english_unit_spans_several_saints_verses"
    elif "subverse" in kinds:
        kind_out, reason = "subverse", "lettered_label_folded_into_base_verse"
    else:
        kind_out, reason = "verse", "one_to_one"
    return LabelMapping(raw, sec, tuple(anchors), _card(n), kind_out, reason, letters, tuple(alt), tuple(unplaced),
                        tuple(notes))


def is_label(text: str) -> bool:
    """True when ``text`` is a label in one of the recognised shapes."""
    return bool(_LABEL_RE.match(str(text).strip()))


# ---------------------------------------------------------------------------------------------------
# Parsed English
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class EnglishVerse:
    """One English verse unit (one label) in file order."""

    label: str
    mapping: LabelMapping
    text: str
    heading: str                    # the chapter / section heading it sits under, verbatim
    heading_chapter: Optional[int]
    line: int                       # 1-based line of the label (txt) or 1-based row (verses.json)
    source_id: str = ""             # verses.json id
    continuation_lines: int = 0
    diapsalma: bool = False
    bracket: str = ""               # '' | 'whole' | 'partial'
    notes: Tuple[str, ...] = ()

    @property
    def anchors(self) -> Tuple[Ref, ...]:
        return self.mapping.anchors

    @property
    def section(self) -> str:
        return self.mapping.section

    def to_dict(self, include_text: bool = False, redact: bool = False) -> Dict[str, Any]:
        """``redact``: no English words (the heading is left out; ``include_text`` is ignored)."""
        out = {"label": self.label, "mapping": self.mapping.to_dict(),
               "heading": None if redact else self.heading,
               "heading_chapter": self.heading_chapter, "line": self.line, "source_id": self.source_id,
               "continuation_lines": self.continuation_lines, "diapsalma": self.diapsalma,
               "bracket": self.bracket, "notes": list(self.notes)}
        if include_text and not redact:
            out["text"] = self.text
        return out


@dataclass(frozen=True)
class EnglishBook:
    """A parsed Saints English book."""

    book: str
    source: str
    source_format: str              # 'txt' | 'verses_json'
    sha256: str
    git_blob_sha1: str
    pinned_match: Optional[bool]    # equal to the pinned blob of this book/format (None: no pinned record)
    title_line: str
    header_lines: Tuple[str, ...]
    stated_base: Optional[Mapping[str, str]]
    date: str
    headings: Tuple[str, ...]
    verses: Tuple[EnglishVerse, ...]
    editorial_notes: Tuple[Tuple[str, str], ...] = ()   # (label of the unit it follows, note text)
    problems: Tuple[str, ...] = ()
    licence: str = "none stated"
    distribution: str = DISTRIBUTION_LOCAL

    def by_anchor(self) -> Dict[Ref, List[EnglishVerse]]:
        out: Dict[Ref, List[EnglishVerse]] = {}
        for u in self.verses:
            for a in u.anchors:
                out.setdefault(a, []).append(u)
        return out

    def labels(self) -> List[str]:
        return [u.label for u in self.verses]

    @property
    def source_name(self) -> str:
        """Portable name of the source: the pinned repository path when the file is the pinned one, else the
        file name (never an absolute path)."""
        if self.pinned_match:
            try:
                return pinned_file(self.book, self.source_format)["path"]
            except (KeyError, OSError, ValueError):
                pass
        return Path(str(self.source).replace("\\", "/")).name if self.source else ""

    def to_dict(self, include_text: bool = False, redact: bool = False, portable: bool = False) -> Dict[str, Any]:
        """``redact``: no English words of the source (title, header lines, headings, the stated-base sentence,
        quoted source fragments in ``problems`` and the verse text are left out; the stated base keeps its id
        and fixed label, the date is given as YYYY-MM-DD).  ``portable`` (implied by ``redact``): ``source`` is
        ``source_name`` instead of the path given."""
        portable = portable or redact
        base = dict(self.stated_base) if self.stated_base else None
        if base is not None and redact:
            base.pop("line", None)
        out = {"book": self.book, "source": self.source_name if portable else self.source,
               "source_format": self.source_format,
               "sha256": self.sha256, "git_blob_sha1": self.git_blob_sha1, "pinned_match": self.pinned_match,
               "title_line": None if redact else self.title_line,
               "header_lines": [] if redact else list(self.header_lines),
               "header_lines_count": len(self.header_lines),
               "stated_base": base, "date": _iso_date(self.date) if redact else self.date,
               "headings": [] if redact else list(self.headings), "headings_count": len(self.headings),
               "licence": self.licence, "distribution": self.distribution,
               "verses": [u.to_dict(include_text, redact) for u in self.verses],
               "problems": [_redact_fragments(p) for p in self.problems] if redact else list(self.problems),
               "editorial_notes_count": len(self.editorial_notes)}
        if redact:
            out["english_fragments"] = "withheld"
        if include_text and not redact:
            out["editorial_notes"] = [list(n) for n in self.editorial_notes]
        return out


_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"), start=1)}


def _iso_date(date: str) -> Optional[str]:
    """'15 October 2026' -> '2026-10-15' (an ISO date stays as it is; anything else -> None)."""
    d = str(date or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", d):
        return d
    m = re.match(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$", d)
    if m and m.group(2).lower() in _MONTHS:
        return "%s-%02d-%02d" % (m.group(3), _MONTHS[m.group(2).lower()], int(m.group(1)))
    return None


_FRAGMENT_RE = re.compile(r"«[^»]*»")


def _redact_fragments(text: str) -> str:
    """A message with every quoted source fragment («...») replaced by «withheld»."""
    return _FRAGMENT_RE.sub("«withheld»", str(text))


def _distribution(owner_declares_open: Optional[bool], sources: Any = None) -> str:
    """``open`` only when the owner declares the English open (the argument, else ``$CTS_TRILINGUAL_ENGLISH_OPEN``)
    AND the opt-in may apply: no source path (``sources``: one or several; each as supplied and resolved, a
    symlink or Windows junction included) lies under a quarantine folder and the stated licence is not
    restrictive (``exports.distribution_for_path``: the opt-in only replaces a missing licence, never quarantine,
    tier or a restriction)."""
    if owner_declares_open is None:
        owner_declares_open = os.environ.get(ENV_ENGLISH_OPEN, "").strip().lower() in ("1", "true", "yes")
    if not owner_declares_open:
        return DISTRIBUTION_LOCAL
    items = [sources] if isinstance(sources, (str, bytes, os.PathLike)) else list(sources or ())
    paths: List[str] = []
    for s in items:
        if s is None or not str(s):
            continue
        text = os.fspath(s) if isinstance(s, os.PathLike) else str(s)
        if os.path.isabs(text) or os.path.lexists(text):
            paths.extend(gate_paths(s))          # a path that is opened: as supplied and resolved
        elif label_is_local_only(text):          # a display label: judged on its own text, never on the cwd
            return DISTRIBUTION_LOCAL
    dec = distribution_for_path(paths, _licence_text(), owner_opt_in=True)
    return DISTRIBUTION_OPEN if dec["distribution"] == DISTRIBUTION_OPEN else DISTRIBUTION_LOCAL


def _licence_text() -> str:
    try:
        return str(pinned_sources().get("licence") or "none stated")
    except (OSError, ValueError):
        return "none stated"


def _pinned_match(slug: str, kind: str, blob: str) -> Optional[bool]:
    try:
        return pinned_file(slug, kind)["git_blob_sha1"] == blob
    except (KeyError, OSError, ValueError):
        return None


_DATE_RE = re.compile(r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|"
                      r"November|December)\s+\d{4}|\d{4}-\d{2}-\d{2})\b")
_HEADING_RE = re.compile(r"^(?P<name>[^:\n]+?)\s+(?:[—–-]\s*(?:CHAPTER\s+)?)?(?P<ch>\d{1,3})\s*$", re.I)
_SECTION_HEADING_RE = re.compile(r"^(?P<name>[^:\n]+?)\s+[—–-]\s+(?P<section>[^\d:\n]+?)\s*$")
_EDITORIAL_RE = re.compile(r"^Editorial\s+note\s*:\s*(?P<text>.*)$", re.I)
_DIAPSALMA_RE = re.compile(r"^\s*Diapsalma\.?\s*$", re.I)


def _norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).replace("’", "'")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _book_names(slug: str, title_line: str) -> Set[str]:
    b = book_info(slug)
    names = {_norm_name(b.slug), _norm_name(b.slug.replace("-", " ")), _norm_name(b.title),
             _norm_name(b.title.split(" (", 1)[0]), _norm_name(b.usfm)}
    if "(" in b.title:
        names.add(_norm_name(b.title.split("(", 1)[1].rstrip(")")))
    t = title_line or ""
    for piece in re.split(r"\s+[—–-]\s+", t):
        if "BESPOKE" not in piece.upper() and "SAINTS ENGLISH" not in piece.upper():
            names.add(_norm_name(piece))
    return {n for n in names if n}


def _section_from_heading(text: str) -> str:
    up = text.upper()
    if "SUSANNA" in up:
        return SECTION_SUSANNA
    if "BEL AND" in up:
        return SECTION_BEL
    if "PROLOGUE" in up:
        return SECTION_PROLOGUE
    return ""


def _bracket_states(texts: Sequence[str]) -> List[str]:
    """'whole' / 'partial' / '' per text, following ⟦ ... ⟧ spans across units."""
    out: List[str] = []
    inside = False
    for t in texts:
        if not t.strip():
            out.append("whole" if inside else "")
            continue
        chars_in = 0
        chars_out = 0
        for ch in t:
            if ch == "⟦":
                inside = True
                continue
            if ch == "⟧":
                inside = False
                continue
            if ch.isspace():
                continue
            if inside:
                chars_in += 1
            else:
                chars_out += 1
        out.append("whole" if chars_in and not chars_out else ("partial" if chars_in else ""))
    return out


def _finish_units(slug: str, raw_units: List[Dict[str, Any]]) -> Tuple[EnglishVerse, ...]:
    states = _bracket_states([u["text"] for u in raw_units])
    out = []
    for u, st in zip(raw_units, states):
        m = map_label(slug, u["label"], u.get("section", ""))
        notes = list(u.get("notes") or ())
        hc = u.get("heading_chapter")
        first = m.anchors[0] if m.anchors else None
        if hc is not None and first is not None and first[0] != hc and not m.section:
            notes.append("label chapter %d differs from heading chapter %d" % (first[0], hc))
        out.append(EnglishVerse(
            label=u["label"], mapping=m, text=u["text"], heading=u.get("heading", ""), heading_chapter=hc,
            line=int(u.get("line", 0)), source_id=str(u.get("source_id", "")),
            continuation_lines=int(u.get("continuation_lines", 0)),
            diapsalma=bool(u.get("diapsalma")) or bool(re.search(r"\bDiapsalma\b", u["text"])),
            bracket=st, notes=tuple(notes)))
    return tuple(out)


def parse_txt(text: str, book: str, *, source: str = "", owner_declares_open: Optional[bool] = None,
              data: Optional[bytes] = None) -> EnglishBook:
    """Parse a Saints English ``<Book>.txt`` (string).  Pure: reads nothing else."""
    slug = book_info(book).slug
    raw = data if data is not None else text.encode("utf-8")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [l.lstrip("\ufeff") if i == 0 else l for i, l in enumerate(lines)]
    title = next((l.strip() for l in lines if l.strip()), "")
    names = _book_names(slug, title)
    header: List[str] = []
    headings: List[str] = []
    units: List[Dict[str, Any]] = []
    notes: List[Tuple[str, str]] = []
    problems: List[str] = []
    in_header = True
    heading = ""
    heading_chapter: Optional[int] = None
    section = ""
    seen_title = False
    for i, line in enumerate(lines, start=1):
        s = line.strip()
        if not s:
            continue
        if not seen_title:
            seen_title = True
            continue  # the title line
        hm = _HEADING_RE.match(s)
        if hm and _norm_name(hm.group("name")) in names and ":" not in s:
            heading, heading_chapter, section = s, int(hm.group("ch")), ""
            headings.append(s)
            in_header = False
            continue
        sm = _SECTION_HEADING_RE.match(s)
        if sm and _norm_name(sm.group("name")) in names and _section_from_heading(s):
            heading, heading_chapter, section = s, None, _section_from_heading(s)
            headings.append(s)
            in_header = False
            continue
        vm = _VERSE_LINE_RE.match(s)
        if vm:
            in_header = False
            label = re.sub(r"\s+", " ", vm.group("label").strip())
            units.append({"label": label, "text": (vm.group("text") or "").strip(), "heading": heading,
                          "heading_chapter": heading_chapter, "section": section, "line": i,
                          "continuation_lines": 0, "diapsalma": False, "notes": []})
            continue
        em = _EDITORIAL_RE.match(s)
        if em:
            after = units[-1]["label"] if units else ""
            notes.append((after, em.group("text").strip()))
            if units:
                units[-1]["notes"].append("editorial note follows (kept apart from the text)")
            continue
        if in_header:
            header.append(s)
            continue
        if not units:
            problems.append("line %d: text before the first verse label ignored" % i)
            continue
        u = units[-1]
        u["text"] = (u["text"] + " " + s).strip() if u["text"] else s
        u["continuation_lines"] += 1
        if _DIAPSALMA_RE.match(s):
            u["diapsalma"] = True
    date_m = next((m for m in (_DATE_RE.search(h) for h in [title] + header) if m), None)
    sha = hashlib.sha256(raw).hexdigest()
    blob = git_blob_sha1(raw)
    return EnglishBook(
        book=slug, source=source, source_format="txt", sha256=sha, git_blob_sha1=blob,
        pinned_match=_pinned_match(slug, "txt", blob), title_line=title, header_lines=tuple(header),
        stated_base=MappingProxyType(dict(detect_stated_base([title] + header) or {})) or None,
        date=date_m.group(1) if date_m else "", headings=tuple(headings), verses=_finish_units(slug, units),
        editorial_notes=tuple(notes), problems=tuple(problems), licence=_licence_text(),
        distribution=_distribution(owner_declares_open, source))


_ID_RE = re.compile(r"^v(?P<c>[^-]+)-(?P<a>[0-9a-z]+)(?:-(?P<b>[0-9a-z]+))?(?:-(?P<c3>\d+)-(?P<v3>[0-9a-z]+))?$")


def label_from_id(verse_id: str) -> str:
    """A label from a verses.json id: 'v9-1' -> '9:1', 'v4-37a' -> '4:37a', 'v5-preface' -> '5:preface',
    'v5-26-28' -> '5:26–28', 'v25-13-32-13' -> '25:13; 32:13', 'vPrologue-1a' -> 'Prologue 1a'."""
    m = _ID_RE.match(str(verse_id))
    if not m:
        return str(verse_id)
    c, a, b = m.group("c"), m.group("a"), m.group("b")
    if c.lower() == "prologue":
        return "Prologue %s" % a
    if m.group("c3"):
        return "%s:%s; %s:%s" % (c, a, m.group("c3"), m.group("v3"))
    if b and m.group("c3") is None:
        # 'v25-14-25-20' has four groups and is caught above; three groups is a range
        return "%s:%s–%s" % (c, a, b)
    return "%s:%s" % (c, a)


def _label_from_reference(reference: str) -> str:
    ref = str(reference or "").strip()
    m = re.search(r"((?:Prologue|Susanna|Bel\s+and\s+(?:the\s+)?Dragon)\s+\S.*)$", ref)
    if m:
        return m.group(1)
    m = re.search(r"(\d{1,3}:\S.*)$", ref)
    return m.group(1) if m else ref


def parse_verses_json(obj: Any, book: str, *, source: str = "", data: Optional[bytes] = None,
                      owner_declares_open: Optional[bool] = None) -> EnglishBook:
    """Parse a Saints English ``verses.json`` (already-decoded JSON).  Two shapes are read: an object with
    ``chapters[*].verses[*]`` ({reference, id, text, display_text, continuation_paragraphs}) and a flat list
    of ``{chapter, ref, id, text}`` rows."""
    slug = book_info(book).slug
    rows: List[Tuple[Optional[int], str, Mapping[str, Any]]] = []
    header: List[str] = []
    title = ""
    date = ""
    problems: List[str] = []
    headings: List[str] = []
    if isinstance(obj, dict):
        title = " — ".join(str(obj.get(k) or "") for k in ("book", "edition") if obj.get(k))
        date = str(obj.get("date") or "")
        if obj.get("source_status"):
            header.append(str(obj["source_status"]))
        for ch in obj.get("chapters") or []:
            if not isinstance(ch, dict):
                problems.append("chapter entry that is not an object ignored")
                continue
            head = str(ch.get("title") or "chapter %s" % ch.get("chapter"))
            headings.append(head)
            for v in ch.get("verses") or []:
                rows.append((ch.get("chapter"), head, v))
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, dict):
                rows.append((v.get("chapter"), "chapter %s" % v.get("chapter"), v))
        headings = list(OrderedDict.fromkeys(h for _c, h, _v in rows))
    else:
        raise ValueError("verses.json: expected an object or a list")
    units: List[Dict[str, Any]] = []
    for i, (chap, head, v) in enumerate(rows, start=1):
        if not isinstance(v, dict):
            problems.append("row %d is not an object" % i)
            continue
        label = ""
        if v.get("reference"):
            label = _label_from_reference(v["reference"])
        elif v.get("ref"):
            label = str(v["ref"]).strip()
        if not label or not is_label(label):
            alt = label_from_id(str(v.get("id") or ""))
            if label and not is_label(label):
                problems.append("row %d: reference «%s» not a recognised label; id gives «%s»" % (i, label, alt))
            label = alt
        text = str(v.get("text") if v.get("text") is not None else v.get("display_text") or "").strip()
        cont = [str(p).strip() for p in (v.get("continuation_paragraphs") or []) if str(p).strip()]
        if cont:
            text = " ".join([text] + cont).strip()
        try:
            hc = int(chap) if chap is not None else None
        except (TypeError, ValueError):
            hc = None
        units.append({"label": re.sub(r"\s+", " ", label), "text": re.sub(r"\s+", " ", text), "heading": head,
                      "heading_chapter": hc, "section": _section_from_heading(head), "line": i,
                      "source_id": str(v.get("id") or ""), "continuation_lines": len(cont),
                      "diapsalma": bool(re.search(r"\bDiapsalma\b", text)), "notes": []})
    raw = data if data is not None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
    blob = git_blob_sha1(raw)
    return EnglishBook(
        book=slug, source=source, source_format="verses_json", sha256=hashlib.sha256(raw).hexdigest(),
        git_blob_sha1=blob, pinned_match=_pinned_match(slug, "verses_json", blob) if data is not None else None,
        title_line=title, header_lines=tuple(header),
        stated_base=MappingProxyType(dict(detect_stated_base(header) or {})) or None, date=date,
        headings=tuple(headings), verses=_finish_units(slug, units), problems=tuple(problems),
        licence=_licence_text(), distribution=_distribution(owner_declares_open, source))


def default_english_dir() -> Optional[Path]:
    env = os.environ.get(ENV_ENGLISH_DIR)
    return Path(env) if env else None


def _file_names(slug: str) -> List[str]:
    b = book_info(slug)
    names = []
    try:
        names.append(Path(pinned_file(slug, "txt")["path"]).name)
    except (KeyError, OSError, ValueError):
        pass
    names.append("-".join(w.capitalize() if not w[0].isdigit() else w for w in slug.split("-")) + ".txt")
    names.append(b.title.split(" (", 1)[0] + ".txt")
    names.append(slug + ".txt")
    return list(OrderedDict.fromkeys(names))


def find_english_file(directory: Union[str, Path], book: str, prefer: str = "txt") -> Optional[Path]:
    """The English file of ``book`` under ``directory`` (layouts in the module docstring) or ``None``.

    ``prefer='txt'`` (default) takes a ``.txt`` (it states the base in its header) before ``verses.json``.
    Retired ``Modern-English-*`` folders are never searched.
    """
    d = Path(directory)
    if not d.is_dir() or _is_retired_path(d):
        return None
    slug = book_info(book).slug
    names = {n.lower() for n in _file_names(slug)}
    txt: Optional[Path] = None
    for folder in (d / slug, d):
        if not folder.is_dir():
            continue
        for f in sorted(folder.iterdir()):
            if f.is_file() and f.suffix.lower() == ".txt" and f.name.lower() in names:
                txt = f
                break
        if txt:
            break
    js = None
    for cand in (d / slug / "verses.json", d / ("%s-verses.json" % slug)):
        if cand.is_file():
            js = cand
            break
    order = [txt, js] if prefer == "txt" else [js, txt]
    return next((p for p in order if p is not None), None)


class EnglishSourceMissing(FileNotFoundError):
    """No Saints English file for the book in the given source."""


def load_english(source: Optional[Union[str, Path]], book: str, *, prefer: str = "txt",
                 owner_declares_open: Optional[bool] = None) -> EnglishBook:
    """Load the Saints English of ``book`` from a file or a directory (default ``$CTS_TRILINGUAL_ENGLISH_DIR``).

    Raises ``EnglishSourceMissing`` when nothing is found.  Reads only; never fetches.
    """
    slug = book_info(book).slug
    src = Path(source) if source is not None else default_english_dir()
    if src is None:
        raise EnglishSourceMissing("no English source given and %s is not set" % ENV_ENGLISH_DIR)
    if _is_retired_path(src):
        raise PermissionError("retired Modern English path refused: %s" % src)
    path = src if src.is_file() else find_english_file(src, slug, prefer=prefer)
    if path is None or not path.is_file():
        raise EnglishSourceMissing("no Saints English file for %s under %s" % (slug, src))
    data = path.read_bytes()
    if path.suffix.lower() == ".json":
        eb = parse_verses_json(json.loads(data.decode("utf-8")), slug, source=str(path), data=data,
                               owner_declares_open=owner_declares_open)
    else:
        eb = parse_txt(data.decode("utf-8"), slug, source=str(path), data=data,
                       owner_declares_open=owner_declares_open)
    # the folder given decides too (a symlink or junction into quarantine): never open what it closes
    return dataclasses.replace(eb, distribution=_distribution(owner_declares_open, [src, path]))


# ---------------------------------------------------------------------------------------------------
# Greek normalisation, numbers, names
# ---------------------------------------------------------------------------------------------------

_ROUGH = "\u0314"
_APOSTROPHES = "’'ʼ᾽᾿\u0313\u02bc"
_GREEK_TOKEN_RE = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff\u0300-\u036f" + _APOSTROPHES + r"]+")


def _strip_marks(s: str, keep_rough: bool = False) -> str:
    out = []
    for ch in unicodedata.normalize("NFD", s):
        if unicodedata.combining(ch):
            if keep_rough and ch == _ROUGH:
                out.append("h")
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def gk_light(token: str, keep_rough: bool = False) -> str:
    """Lower case, no accents / breathings / iota subscripts / diaeresis, final sigma as σ, no punctuation.
    With ``keep_rough`` a rough breathing becomes a leading 'h' marker (ἑξ -> 'hεξ')."""
    t = _strip_marks(str(token), keep_rough=keep_rough).lower().replace("ς", "σ")
    t = "".join(ch for ch in t if ch.isalpha() or ch in _APOSTROPHES)
    if keep_rough and "h" in t:
        t = "h" + t.replace("h", "")
    return t


def greek_tokens(text: str) -> List[str]:
    """Greek word tokens of a text (punctuation dropped, apostrophes of elision kept)."""
    return [t for t in _GREEK_TOKEN_RE.findall(_strip_brackets(text)) if any(c.isalpha() for c in t)]


def _strip_brackets(text: str) -> str:
    return re.sub(r"[⟦⟧\[\]]", " ", str(text or ""))


_ELIDED = {"δ": "δε", "απ": "απο", "αφ": "απο", "επ": "επι", "εφ": "επι", "κατ": "κατα", "καθ": "κατα",
           "μετ": "μετα", "μεθ": "μετα", "παρ": "παρα", "υπ": "υπο", "υφ": "υπο", "αλλ": "αλλα", "αντ": "αντι",
           "ανθ": "αντι", "δι": "δια", "ουδ": "ουδε", "μηδ": "μηδε", "τ": "τε", "γ": "γε", "εστ": "εστι",
           "εφεστ": "εφεστι", "ουτ": "ουτε", "μητ": "μητε", "ιν": "ινα"}

_ASSIMILATION = (("νγ", "γγ"), ("νκ", "γκ"), ("νχ", "γχ"), ("νξ", "γξ"), ("νμ", "μμ"), ("νπ", "μπ"),
                 ("νβ", "μβ"), ("νφ", "μφ"), ("νψ", "μψ"), ("νλ", "λλ"), ("νρ", "ρρ"))


def gk_ortho(token: str) -> str:
    """Orthographic key of one Greek word: ``gk_light`` + elision restored, movable nu / final sigma of
    οὕτως dropped, assimilation, itacism (ει, η, οι, υ, υι -> i; αι, ε -> e; ο, ω -> o; ηυ -> ευ),
    doubled letters single.  Two words with the same key differ in spelling only."""
    t = gk_light(token)
    if t and t[-1] in _APOSTROPHES:
        stem = t.rstrip(_APOSTROPHES)
        t = _ELIDED.get(stem, stem)
    t = "".join(ch for ch in t if ch not in _APOSTROPHES)
    if t in ("ουκ", "ουχ"):
        t = "ου"
    if t in ("ουτωσ", "μεχρισ", "αχρισ"):
        t = t[:-1]
    for a, b in _ASSIMILATION:
        t = t.replace(a, b)
    t = t.replace("ηυ", "ευ").replace("ου", "U").replace("αυ", "A").replace("ευ", "E")
    for a in ("ει", "οι", "υι"):
        t = t.replace(a, "i")
    t = t.replace("αι", "e")
    t = t.translate(str.maketrans({"η": "i", "ι": "i", "υ": "i", "ε": "e", "ο": "o", "ω": "o"}))
    t = t.replace("U", "ου").replace("A", "αυ").replace("E", "ευ")
    if len(t) > 2 and t.endswith("ν") and t[-2] in "ei":
        t = t[:-1]
    t = re.sub(r"(.)\1+", r"\1", t)
    return t


#: Greek function words (light keys) that carry no content lemma in the Concordance pack: articles,
#: pronouns, conjunctions, particles.  Negations are deliberately NOT here (dropping one inverts a clause).
GREEK_FUNCTION_WORDS = frozenset("""
ο η το οι αι τα του τησ των τω τη τοισ ταισ τον την τουσ τασ
και δε τε γαρ ουν μεν αν εαν ει ωσ οτι ινα αρα γε δη μην περ ηδη
ωσει ωσπερ καθωσ καθαπερ καθο ωστε επει επειδη οταν οτε
αυτοσ αυτη αυτο αυτου αυτησ αυτω αυτην αυτον αυτοι αυται αυτα αυτων αυτοισ αυταισ αυτουσ αυτασ
εγω μου εμου μοι εμοι με εμε ημεισ ημων ημιν ημασ συ σου σοι σε υμεισ υμων υμιν υμασ
ουτοσ αυτη τουτο τουτου ταυτησ τουτω ταυτη τουτον ταυτην ουτοι αυται ταυτα τουτων τουτοισ ταυταισ τουτουσ ταυτασ
εκεινοσ εκεινη εκεινο εκεινου εκεινησ εκεινω εκεινη εκεινον εκεινην εκεινοι εκειναι εκεινα εκεινων εκεινοισ εκειναισ εκεινουσ εκεινασ
οσ ησ ω ον ην ων οισ αισ ουσ ασ α ου
τισ τι τινοσ τινι τινα τινεσ τινων τισι τισιν
εαυτου εαυτησ εαυτω εαυτον εαυτην εαυτων εαυτοισ εαυτουσ εαυτασ σεαυτον σεαυτου εμαυτον εμαυτου
""".split())

_NUM_INDECL: Dict[str, int] = {
    "δυο": 2, "δυσι": 2, "δυσιν": 2, "δυειν": 2, "δυοιν": 2,
    "τρεισ": 3, "τρια": 3, "τριων": 3, "τρισι": 3, "τρισιν": 3,
    "πεντε": 5, "επτα": 7, "οκτω": 8, "εννεα": 9, "δεκα": 10, "ενδεκα": 11, "δωδεκα": 12, "δεκαδυο": 12,
    "δεκατρεισ": 13, "δεκατρια": 13, "δεκατεσσαρεσ": 14, "δεκατεσσαρα": 14, "δεκαπεντε": 15,
    "πεντεκαιδεκα": 15, "δεκαεξ": 16, "εκκαιδεκα": 16, "δεκαεπτα": 17, "επτακαιδεκα": 17, "δεκαοκτω": 18,
    "οκτωκαιδεκα": 18, "εννεακαιδεκα": 19, "εικοσι": 20, "εικοσιν": 20, "τριακοντα": 30,
    "τεσσαρακοντα": 40, "τεσσερακοντα": 40, "πεντηκοντα": 50, "εξηκοντα": 60, "εβδομηκοντα": 70,
    "ογδοηκοντα": 80, "ενενηκοντα": 90, "εκατον": 100,
    "δισ": 2, "τρισ": 3, "τετρακισ": 4, "πεντακισ": 5, "εξακισ": 6, "επτακισ": 7, "δεκακισ": 10,
    "εκατονταπλασιονα": 100, "επταπλασιωσ": 7,
}
_NUM_ROUGH_ONLY: Dict[str, int] = {"εξ": 6}   # ἕξ (six), not ἐξ (out of)
_NUM_STEMS_ADJ: Tuple[Tuple[str, int, str], ...] = (
    ("τεσσαρ", 4, "card"), ("τεσσερ", 4, "card"), ("τετταρ", 4, "card"),
    ("διακοσι", 200, "card"), ("τριακοσι", 300, "card"), ("τετρακοσι", 400, "card"), ("πεντακοσι", 500, "card"),
    ("εξακοσι", 600, "card"), ("επτακοσι", 700, "card"), ("οκτακοσι", 800, "card"), ("ενακοσι", 900, "card"),
    ("εννακοσι", 900, "card"), ("χιλι", 1000, "card"), ("δισχιλι", 2000, "card"), ("τρισχιλι", 3000, "card"),
    ("τετρακισχιλι", 4000, "card"), ("πεντακισχιλι", 5000, "card"), ("εξακισχιλι", 6000, "card"),
    ("επτακισχιλι", 7000, "card"), ("οκτακισχιλι", 8000, "card"), ("ενακισχιλι", 9000, "card"),
    ("εννακισχιλι", 9000, "card"), ("μυρι", 10000, "card"),
    ("δευτερ", 2, "ord"), ("τριτ", 3, "ord"), ("τεταρτ", 4, "ord"), ("πεμπτ", 5, "ord"), ("εβδομ", 7, "ord"),
    ("ογδο", 8, "ord"), ("ενατ", 9, "ord"), ("εννατ", 9, "ord"), ("δεκατ", 10, "ord"), ("ενδεκατ", 11, "ord"),
    ("δωδεκατ", 12, "ord"), ("τρισκαιδεκατ", 13, "ord"), ("τεσσαρεσκαιδεκατ", 14, "ord"),
    ("πεντεκαιδεκατ", 15, "ord"), ("εκκαιδεκατ", 16, "ord"), ("επτακαιδεκατ", 17, "ord"),
    ("οκτωκαιδεκατ", 18, "ord"), ("οκτοκαιδεκατ", 18, "ord"), ("εννεακαιδεκατ", 19, "ord"),
    ("εικοστ", 20, "ord"), ("εικαδ", 20, "ord"), ("διακοσιοστ", 200, "ord"), ("τριακοσιοστ", 300, "ord"),
    ("τετρακοσιοστ", 400, "ord"), ("πεντακοσιοστ", 500, "ord"), ("εξακοσιοστ", 600, "ord"),
    ("επτακοσιοστ", 700, "ord"), ("οκτακοσιοστ", 800, "ord"), ("τριακοστ", 30, "ord"), ("τεσσαρακοστ", 40, "ord"), ("πεντηκοστ", 50, "ord"),
    ("εξηκοστ", 60, "ord"), ("εβδομηκοστ", 70, "ord"), ("ογδοηκοστ", 80, "ord"), ("εκατοστ", 100, "ord"),
)
_NUM_ROUGH_STEMS: Tuple[Tuple[str, int, str], ...] = (("εκτ", 6, "ord"),)   # ἕκτος, not ἐκτός
_NUM_NOUNS: Tuple[Tuple[str, int], ...] = (("χιλιαδ", 1000), ("χιλιασ", 1000), ("μυριαδ", 10000), ("μυριασ", 10000))
_ADJ_ENDINGS = ("οι", "αι", "α", "αν", "ων", "οισ", "αισ", "ουσ", "ασ", "οσ", "ον", "ου", "ω", "η", "ην", "ησ",
                "εσ", "ε", "σι", "σιν")
_NOUN_ENDINGS = ("", "εσ", "ων", "ασ", "α", "οσ", "ι", "ιν", "σι", "σιν")
#: number compounds (δεκάχορδος ten-stringed, ἑπταπλασίως sevenfold, τετράς fourth day, δίστομος two-edged)
_NUM_COMPOUND_PREFIXES: Tuple[Tuple[str, int], ...] = (
    ("δεκαχορδ", 10), ("επταπλασ", 7), ("τετραπλ", 4), ("τετραδ", 4), ("τετραπο", 4), ("τετραγων", 4),
    ("διστομ", 2), ("διπλασ", 2), ("διπλ", 2), ("τριπλ", 3), ("εκατονταπλασ", 100), ("μυριοπλασ", 10000),
    ("χιλιοπλασ", 1000), ("πενταπλασ", 5), ("τριετιζ", 3), ("τριμην", 3), ("τριημερ", 3),
    ("διωροφ", 2), ("τριωροφ", 3), ("εκατονταετ", 100), ("χιλιαρχ", 1000), ("εκατονταρχ", 100),
    ("πεντηκονταρχ", 50), ("δεκαδαρχ", 10), ("αποδεκατ", 10), ("εικοσαετ", 20), ("τριακονταετ", 30),
    ("πεντηκονταετ", 50), ("πενταετ", 5), ("δεκαετ", 10), ("εκατονταετ", 100), ("τεσσαρακονταετ", 40),
)
#: εἷς / μία / ἕν: value 1 (ignored alone, composes in a run: εἴκοσι καὶ ἑνός = 21); rough breathing needed
#: where the form is also a preposition (ἕν / ἐν, εἷς / εἰς)
_NUM_ONE_ROUGH = frozenset({"εισ", "ενοσ", "ενι", "ενα", "εν"})
_NUM_ONE = frozenset({"μια", "μιασ", "μιαν"})


def _accent_on_first_vowel(token: str) -> bool:
    d = unicodedata.normalize("NFD", token)
    seen_vowel = False
    for i, ch in enumerate(d):
        if unicodedata.combining(ch):
            continue
        if ch.lower() in "αεηιουω":
            seen_vowel = True
            j = i + 1
            while j < len(d) and unicodedata.combining(d[j]):
                if d[j] in "\u0301\u0300\u0342":
                    return True
                j += 1
            return False
    return False


def _greek_number_word(token: str) -> Optional[Tuple[int, str]]:
    """(value, kind) of a Greek number word; kind 'card' | 'ord' | 'mult' (χιλιάς / μυριάς nouns)."""
    light = gk_light(token)
    rough = gk_light(token, keep_rough=True).startswith("h")
    if light in ("δυσι", "δυσιν") and _accent_on_first_vowel(token):
        return None             # δύσιν (setting, west), not δυσίν (two)
    if light in _NUM_INDECL:
        return _NUM_INDECL[light], "card"
    if light in _NUM_ONE or (light in _NUM_ONE_ROUGH and rough):
        return 1, "card"
    if light.endswith("κισ") and light[:-3] in _NUM_INDECL:          # ἑβδομηκοντάκις: seventy times
        return _NUM_INDECL[light[:-3]], "card"
    if light.startswith("εικαδ") and light[5:] in _NOUN_ENDINGS:     # εἰκάς: the twentieth (day)
        return 20, "ord"
    for stem, value in _NUM_COMPOUND_PREFIXES:
        if light.startswith(stem) and len(light) > len(stem):
            return value, "compound"
    if light in _NUM_ROUGH_ONLY and rough:
        return _NUM_ROUGH_ONLY[light], "card"
    for stem, value in _NUM_NOUNS:
        if light.startswith(stem) and light[len(stem):] in _NOUN_ENDINGS:
            return value, "mult"
    best: Optional[Tuple[int, str, int]] = None
    for stems, need_rough in ((_NUM_STEMS_ADJ, False), (_NUM_ROUGH_STEMS, True)):
        for stem, value, kind in stems:
            if need_rough and not rough:
                continue
            if light.startswith(stem) and light[len(stem):] in _ADJ_ENDINGS:
                if best is None or len(stem) > best[2]:
                    best = (value, kind, len(stem))
    return (best[0], best[1]) if best else None


@dataclass(frozen=True)
class NumberItem:
    value: int
    kind: str                   # 'card' | 'ord' | 'mult' | 'digit'
    words: str
    atoms: Tuple[int, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {"value": self.value, "kind": self.kind, "words": self.words, "atoms": list(self.atoms)}


def _order(v: int) -> int:
    return 0 if v < 10 else (1 if v < 100 else (2 if v < 1000 else (3 if v < 10000 else 4)))


def greek_numbers(text: str) -> List[NumberItem]:
    """Numbers named in a Greek text: number words composed within a run (καί allowed between them);
    χιλιάς / μυριάς multiply the number before them.  Heuristic."""
    toks = greek_tokens(text)
    out: List[NumberItem] = []
    run: List[Tuple[str, int, str]] = []

    def flush() -> None:
        if not run:
            return
        if len(run) == 2 and run[0][1] == run[1][1] and run[0][2] == run[1][2] != "mult":
            run[1:] = []        # ἑπτὰ ἑπτά, δύο δύο: distributive ('by sevens'), one number
        total = 0
        current = 0
        for _w, v, k in run:
            if k == "mult":
                current = (current or 1) * v
                total += current
                current = 0
            else:
                current += v
        total += current
        kinds = {k for _w, _v, k in run}
        kind = "ord" if "ord" in kinds else ("compound" if kinds == {"compound"} else "card")
        out.append(NumberItem(total, kind, " ".join(w for w, _v, _k in run), tuple(v for _w, v, _k in run)))
        run.clear()

    def is_num(j: int) -> bool:
        return 0 <= j < len(toks) and _greek_number_word(toks[j]) is not None

    i = 0
    while i < len(toks):
        tok = toks[i]
        hit = _greek_number_word(tok)
        if hit and hit[0] == 1 and hit[1] == "card":
            # εἷς / ἕν composes only as 'εἴκοσι καὶ ἑνός' or 'ἓν καὶ εἴκοσι'; 'ἓν τριάκοντα καὶ ἓν ἑξήκοντα'
            # (one thirty, one sixty) is distributive
            after_kai = bool(run) and i >= 1 and gk_light(toks[i - 1]) == "και"
            before_kai = (i + 2 < len(toks) and gk_light(toks[i + 1]) == "και" and is_num(i + 2)
                          and (_greek_number_word(toks[i + 2]) or (0,))[0] != 1)
            if (after_kai and not is_num(i + 1)) or (not run and before_kai):
                run.append((tok, 1, "card"))
            else:
                flush()
            i += 1
            continue
        if hit:
            if hit[1] == "mult" and run and run[-1][2] == "mult":
                flush()             # χιλιάδες χιλιάδων: two numbers, not a product
            elif hit[1] != "mult" and run and run[-1][2] != "mult" and any(
                    _order(v) == _order(hit[0]) for _w, v, k in run if k != "mult"):
                flush()             # δύο τρεῖς (two or three): an order already used starts a new number
            run.append((tok, hit[0], hit[1]))
        elif gk_light(tok) == "και" and run and i + 1 < len(toks) and _greek_number_word(toks[i + 1]):
            pass
        else:
            flush()
        i += 1
    flush()
    return out


_EN_UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
             "seventeen": 17, "eighteen": 18, "nineteen": 19}
_EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
            "ninety": 90}
_EN_SCALES = {"hundred": 100, "hundreds": 100, "thousand": 1000, "thousands": 1000, "myriad": 10000,
              "myriads": 10000}
_EN_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
           "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
           "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
           "twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "seventieth": 70,
           "eightieth": 80, "ninetieth": 90, "hundredth": 100, "thousandth": 1000}
_EN_MULT = {"twice": 2, "thrice": 3, "twofold": 2, "threefold": 3, "fourfold": 4, "fivefold": 5,
            "sixfold": 6, "sevenfold": 7, "tenfold": 10, "thirtyfold": 30, "sixtyfold": 60, "hundredfold": 100}
#: words that may stand for a number but need not (matched when a number is there, never reported alone)
_EN_WEAK = {"both": 2, "pair": 2, "pairs": 2, "couple": 2, "double": 2, "twin": 2, "twins": 2,
            "dozen": 12, "score": 20}
_EN_WORD_RE = re.compile(r"\d[\d,]*|[A-Za-z]+")
_EN_MULT_SCALES = {"hundredfold": 100, "thousandfold": 1000}
#: Psalm 118 (119) stanza markers in the English ('One: Alph.', 'Twenty two: Thau.') -- not text numbers
_EN_STANZA_RE = re.compile(r"\b(?P<num>[A-Z][a-z]+(?:[ -][a-z]+)?):\s+[A-Z][a-z]{1,8}\.")


def english_numbers(text: str) -> List[NumberItem]:
    """Numbers named in an English text: digits, number words (composed: 'two hundred and thirty',
    'twenty-seven', 'ten thousand'), ordinals, 'twice'/'sevenfold'.  Verse markers like '[5]' are ignored.
    Heuristic."""
    clean = re.sub(r"\[\d+\]", " ", str(text or ""))

    def _stanza(m: "re.Match[str]") -> str:
        words = re.split(r"[ -]", m.group("num").lower())
        return " " if all(w in _EN_UNITS or w in _EN_TENS for w in words) else m.group(0)
    clean = _EN_STANZA_RE.sub(_stanza, clean)
    toks = [(m.group(0), m.start()) for m in _EN_WORD_RE.finditer(clean)]
    out: List[NumberItem] = []
    run: List[Tuple[str, int, str]] = []

    def flush() -> None:
        if not run:
            return
        total = 0
        current = 0
        kinds = set()
        for _w, v, k in run:
            kinds.add("mult" if k == "mscale" else k)
            if k in ("scale", "mscale"):
                if v == 100:
                    current = (current or 1) * 100
                else:
                    total += (current or 1) * v
                    current = 0
            else:
                current += v
        total += current
        kind = "ord" if "ord" in kinds else ("mult" if "mult" in kinds else ("digit" if "digit" in kinds else "card"))
        out.append(NumberItem(total, kind, " ".join(w for w, _v, _k in run), tuple(v for _w, v, _k in run)))
        run.clear()

    i = 0
    while i < len(toks):
        w, _pos = toks[i]
        lw = w.lower()
        if w[0].isdigit():
            flush()
            try:
                out.append(NumberItem(int(w.replace(",", "")), "digit", w, (int(w.replace(",", "")),)))
            except ValueError:
                pass
            i += 1
            continue
        if (lw in ("tens", "hundreds", "thousands") and i + 2 < len(toks) and toks[i + 1][0].lower() == "of"
                and toks[i + 2][0].lower() in _EN_SCALES):
            # 'tens of thousands' = myriads; 'thousands of thousands' (indefinite, by the larger unit)
            flush()
            base = {"tens": 10, "hundreds": 100, "thousands": 1000}[lw]
            val = base * _EN_SCALES[toks[i + 2][0].lower()]
            out.append(NumberItem(val, "card", " ".join(t for t, _p in toks[i:i + 3]), (val,)))
            i += 3
            continue
        nxt_hyphen = (clean[_pos + len(w): _pos + len(w) + 1] == "-" and i + 1 < len(toks)
                      and toks[i + 1][0].lower() not in _EN_UNITS and toks[i + 1][0].lower() not in _EN_ORD)
        if nxt_hyphen and not run and (lw in _EN_UNITS or lw in _EN_TENS):
            # 'four-footed', 'two-edged', 'ten-stringed': matched when the Greek has it, never reported alone
            v = _EN_UNITS.get(lw) or _EN_TENS[lw]
            out.append(NumberItem(v, "weak", w, (v,)))
            i += 1
            continue
        if lw in _EN_UNITS:
            run.append((w, _EN_UNITS[lw], "card"))
        elif lw in _EN_TENS:
            run.append((w, _EN_TENS[lw], "card"))
        elif lw in _EN_SCALES:
            run.append((w, _EN_SCALES[lw], "scale"))
        elif lw in _EN_ORD:
            run.append((w, _EN_ORD[lw], "ord"))
            flush()
        elif lw in _EN_MULT:
            run.append((w, _EN_MULT[lw], "mult"))
            flush()
        elif lw in _EN_MULT_SCALES:
            run.append((w, _EN_MULT_SCALES[lw], "mscale"))
            flush()
        elif lw == "and" and run and i + 1 < len(toks) and (toks[i + 1][0].lower() in _EN_UNITS or
                                                             toks[i + 1][0].lower() in _EN_TENS or
                                                             toks[i + 1][0].lower() in _EN_ORD):
            pass
        elif lw.endswith("s") and lw[:-1] in _EN_UNITS and lw not in ("ones",):
            flush()             # 'by sevens', 'in twos'
            out.append(NumberItem(_EN_UNITS[lw[:-1]], "card", w, (_EN_UNITS[lw[:-1]],)))
        elif lw.endswith("ies") and lw[:-3] + "y" in _EN_TENS:
            flush()             # 'by fifties'
            v = _EN_TENS[lw[:-3] + "y"]
            out.append(NumberItem(v, "card", w, (v,)))
        elif lw.endswith("s") and lw[:-1] in _EN_ORD and lw[:-1] not in ("first", "second"):
            flush()             # 'tenths'
            v = _EN_ORD[lw[:-1]]
            out.append(NumberItem(v, "ord", w, (v,)))
        elif lw in _EN_WEAK:
            flush()
            out.append(NumberItem(_EN_WEAK[lw], "weak", w, (_EN_WEAK[lw],)))
        elif lw in ("a", "an") and i + 1 < len(toks) and toks[i + 1][0].lower() in _EN_SCALES and not run:
            pass
        else:
            flush()
        i += 1
    flush()
    return out


#: number kinds never reported on their own (Greek compounds such as τετράπους; English 'both', 'double')
WEAK_NUMBER_KINDS = frozenset({"compound", "weak"})


def _explains(item: NumberItem, others: Sequence[NumberItem]) -> bool:
    pool: Set[int] = set()
    values = [o.value for o in others]
    for o in others:
        pool.add(o.value)
        pool.update(o.atoms)
    if item.value in pool:
        return True
    # a number split on the other side ('seventeen' / ἑπτὰ σίκλους καὶ δέκα)
    if any(values[i] + values[j] == item.value for i in range(len(values)) for j in range(i + 1, len(values))):
        return True
    return bool(item.atoms) and all(a in pool for a in item.atoms)


def _split_parts(items: Sequence[NumberItem], others: Sequence[NumberItem]) -> Set[int]:
    """Indexes of items that are two parts of one number on the other side (ἑπτὰ ... καὶ δέκα / 'seventeen')."""
    targets = {o.value for o in others}
    out: Set[int] = set()
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i].value + items[j].value in targets:
                out.update((i, j))
    return out


def compare_numbers(english: Sequence[NumberItem], greek: Sequence[NumberItem]) -> Dict[str, Any]:
    """English-only and Greek-only numbers (value 1 ignored: 'one', 'first', εἷς are pronouns /
    articles as often as numbers).  A number is explained by the other side when its value, or every one
    of its parts, occurs there (as a whole number or a part)."""
    e = [n for n in english if n.value > 1]
    g = [n for n in greek if n.value > 1]
    e_split = _split_parts(e, g)
    g_split = _split_parts(g, e)
    e_only = [n for i, n in enumerate(e) if n.kind not in WEAK_NUMBER_KINDS and i not in e_split
              and not _explains(n, g)]
    g_only = [n for i, n in enumerate(g) if n.kind not in WEAK_NUMBER_KINDS and i not in g_split
              and not _explains(n, e)]
    return {"english": [n.to_dict() for n in e], "greek": [n.to_dict() for n in g],
            "english_only": [n.to_dict() for n in e_only], "greek_only": [n.to_dict() for n in g_only],
            "agree": not e_only and not g_only}


#: Capitalised English words that are not names (pronouns and titles with divine capitals, common
#: nouns capitalised in place names / titles, interjections).
ENGLISH_NOT_NAMES = frozenset("""
I O Oh Lo Thou Thee Thy Thine He Him His Himself Me My Mine Myself You Your Yours We Us Our Ours They Them
Their She Her It Its Who Whom Whose Which What When Where Why How Who's
Lord God Gods Most High Almighty Spirit Holy Son Sons Father Word Majesty King Kings Queen Prince Mount
Mountain Sea River Gate Valley Book Song Law Prophets Ark Tent Testimony Sabbath Passover Christ Messiah
Savior Saviour Lamb Shepherd Amen Hallelujah Alleluia Diapsalma Selah Behold Look See Now And But For Then
So Yet Thus The A An In On At By To Of From With As If Not No Yes Therefore Because When While Let May
Great Living Mighty Creator Redeemer Judge Name Glory Wisdom Presence Kingdom Heaven Heavens Day Days
Tabernacle Temple Sanctuary House Court Feast Festival Unleavened Bread Atonement Booths Weeks Covenant
Commandments Scripture Scriptures Gospel Good News Church Synagogue Council Sanhedrin Twelve Seventy
Highest Ruler Master Teacher Rabbi Sir Lady Mistress Servant Chief Captain Governor Pharaoh Caesar
Spirit's Lord's God's Christ's Son's Father's Him's Hebrew Greek Latin Aramaic Syriac
""".split())

_EN_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z’'\-]*")
_SENTENCE_START_CHARS = set(".!?“‘\"([⟦—:")


def english_names(text: str) -> List[Tuple[str, bool]]:
    """(name, sentence_initial) of capitalised English words that may be proper names (``ENGLISH_NOT_NAMES``
    removed, possessive 's stripped)."""
    t = _strip_brackets(text)
    out: List[Tuple[str, bool]] = []
    for m in _EN_TOKEN_RE.finditer(t):
        w = m.group(0)
        if not w[0].isupper():
            continue
        base = re.sub(r"[’']s$", "", w).strip("’'-")
        if not base or base in ENGLISH_NOT_NAMES or base.upper() == base and len(base) > 1:
            continue
        j = m.start() - 1
        while j >= 0 and t[j].isspace():
            j -= 1
        k = j
        while k >= 0 and t[k] in "”’\"')]⟧":
            k -= 1                  # '… is God.” Daniel answered': the quote closes a sentence
        initial = j < 0 or t[j] in _SENTENCE_START_CHARS or (k < j and (k < 0 or t[k] in ".!?"))
        out.append((base, initial))
    return out


def english_common_words(eb: "EnglishBook") -> Set[str]:
    """Lower-case words of an English book (a capitalised 'One', 'Take', 'Light' found here is not a name)."""
    out: Set[str] = set()
    for u in eb.verses:
        out.update(re.findall(r"(?<![A-Za-z])[a-z][a-z’'\-]*", u.text))
    return {re.sub(r"[’']s$", "", w).strip("’'-") for w in out}


_NAME_SUBS = (("ph", "f"), ("th", "t"), ("ch", "k"), ("kh", "k"), ("sh", "s"), ("ts", "s"), ("tz", "s"),
              ("j", "i"), ("y", "i"), ("c", "k"), ("q", "k"), ("w", "u"), ("v", "b"), ("z", "s"), ("x", "ks"))


def name_key(name: str) -> str:
    """Comparison key of a transliterated or English name."""
    s = unicodedata.normalize("NFKD", str(name).lower())
    s = "".join(ch for ch in s if "a" <= ch <= "z")
    if s.startswith("h") and len(s) > 3:
        s = s[1:]
    for a, b in _NAME_SUBS:
        s = s.replace(a, b)
    s = re.sub(r"(.)\1+", r"\1", s)
    return s


def name_similarity(a: str, b: str) -> float:
    """0..1 similarity of two names (full key ratio, or consonant-skeleton ratio when higher)."""
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb:
        return 0.0
    r1 = difflib.SequenceMatcher(None, ka, kb).ratio()
    ca, cb = re.sub(r"[aeiou]", "", ka), re.sub(r"[aeiou]", "", kb)
    r2 = difflib.SequenceMatcher(None, ca, cb).ratio() if ca and cb else 0.0
    return max(r1, r2 * 0.95)


# ---------------------------------------------------------------------------------------------------
# English words vs pack glosses
# ---------------------------------------------------------------------------------------------------

_GLOSS_STOP = frozenset("to a an the of be one who which that in on for with by and or from as at it its "
                        "something someone oneself make do have give get go come put take set very much "
                        "out up down off over into about all".split())


def en_stem(word: str) -> str:
    w = word.lower().strip("’'")
    w = re.sub(r"[’']s$", "", w)
    for suf, rep in (("ies", "y"), ("ied", "y"), ("ing", ""), ("edst", ""), ("est", ""), ("eth", ""),
                     ("ed", ""), ("es", ""), ("ly", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)] + rep
    return w


#: Irregular English verb forms -> base form (so a gloss 'to eat' finds 'ate').  Small, local table.
_EN_IRREGULAR = {
    "ate": "eat", "eaten": "eat", "said": "say", "says": "say", "saith": "say", "went": "go", "gone": "go",
    "came": "come", "saw": "see", "seen": "see", "gave": "give", "given": "give", "took": "take",
    "taken": "take", "made": "make", "spoke": "speak", "spoken": "speak", "knew": "know", "known": "know",
    "brought": "bring", "sent": "send", "told": "tell", "found": "find", "heard": "hear", "stood": "stand",
    "sat": "sit", "fell": "fall", "fallen": "fall", "rose": "rise", "risen": "rise", "drank": "drink",
    "drunk": "drink", "wrote": "write", "written": "write", "bore": "bear", "born": "bear", "borne": "bear",
    "began": "begin", "begun": "begin", "left": "leave", "led": "lead", "struck": "strike", "slew": "slay",
    "slain": "slay", "built": "build", "held": "hold", "kept": "keep", "fought": "fight", "sought": "seek",
    "taught": "teach", "thought": "think", "fled": "flee", "threw": "throw", "thrown": "throw",
    "dwelt": "dwell", "lay": "lie", "lain": "lie", "became": "become", "chose": "choose", "chosen": "choose",
    "forgave": "forgive", "forgiven": "forgive", "hid": "hide", "hidden": "hide", "sold": "sell",
    "bought": "buy", "caught": "catch", "met": "meet", "paid": "pay", "sang": "sing", "sung": "sing",
    "swore": "swear", "sworn": "swear", "tore": "tear", "torn": "tear", "wept": "weep", "woke": "wake",
    "arose": "arise", "arisen": "arise", "men": "man", "women": "woman", "children": "child",
    "feet": "foot", "teeth": "tooth", "brethren": "brother", "oxen": "ox",
}


def english_stems(text: str) -> Set[str]:
    out = set()
    for w in re.findall(r"[A-Za-z]+", str(text or "")):
        if len(w) < 2:
            continue
        out.add(en_stem(w))
        base = _EN_IRREGULAR.get(w.lower())
        if base:
            out.add(en_stem(base))
    return out


#: Pack lemmas whose gloss misses a frequent sense (light key -> extra gloss).  Small, local table.
EXTRA_GLOSSES = {"ευθυσ": "immediately; at once", "ιδου": "behold; look; see", "λεγω": "say; speak; tell",
                 "ειπον": "say; speak; tell", "γη": "land; ground", "ευλογητοσ": "blessed", "πρωι": "morning",
                 "πορευω": "go; walk; proceed", "αρχω": "begin; rule", "φερω": "bring; carry"}


def lemma_gloss(lem: Any) -> str:
    """A pack lemma's gloss, plus the local EXTRA_GLOSSES entry for its key."""
    if lem is None:
        return ""
    extra = EXTRA_GLOSSES.get(gk_light(getattr(lem, "lemma", "") or ""))
    gl = str(getattr(lem, "gloss", "") or "")
    return "%s; %s" % (gl, extra) if extra and gl else (extra or gl)


def gloss_words(gloss: str) -> List[str]:
    words = []
    for w in re.findall(r"[A-Za-z]+", str(gloss or "").lower()):
        if len(w) >= 3 and w not in _GLOSS_STOP:
            words.append(w)
    return list(OrderedDict.fromkeys(words))


def _stem_hit(gloss_word: str, stems: Set[str]) -> bool:
    g = en_stem(gloss_word)
    if g in stems:
        return True
    if len(g) >= 4:
        return any(len(s) >= 4 and (s.startswith(g) or g.startswith(s)) for s in stems)
    return False


def gloss_hits(gloss: str, stems: Set[str]) -> List[str]:
    """Gloss words of ``gloss`` found in the English stems."""
    return [w for w in gloss_words(gloss) if _stem_hit(w, stems)]


# ---------------------------------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------------------------------

def _irregular_forms() -> Dict[str, str]:
    """Light-key forms whose stem is not a prefix of the lemma (πάντες -> πᾶς, ἀνδρός -> ἀνήρ), and forms of εἰμί the
    prefix rule would give a look-alike's lemma: εἰσί(ν) (εἷς 'one'), ἦσαν (Ἠσαῦ), ἦμεν (ἡμέρα 'day'), ὄντες / ὄντα ...
    (ὄντως 'really'), οὖσι(ν) / οὔσης ... (οὐσία 'estate')."""
    third = ("α", "οσ", "ι", "εσ", "ων", "ασ", "ασι", "ασιν", "σι", "σιν")
    out: Dict[str, str] = {}
    for f in ("πασ", "πασα", "πασαν", "πασησ", "παση", "πασαι", "πασαισ", "πασασ", "πασων", "πασι", "πασιν",
              "παν", "παντα", "παντεσ", "παντοσ", "παντι", "παντασ", "παντων", "απασ", "απαντεσ", "απαντα",
              "απασαν", "απαντασ", "απαντων"):
        out[f] = "απασ" if f.startswith("απ") else "πασ"
    for stem, lemma in (("ανδρ", "ανηρ"), ("γυναικ", "γυνη"), ("πατρ", "πατηρ"), ("μητρ", "μητηρ"),
                        ("θυγατρ", "θυγατηρ"), ("υδατ", "υδωρ"), ("νυκτ", "νυξ"), ("σαρκ", "σαρξ"),
                        ("χειρ", "χειρ"), ("ποδ", "πουσ"), ("ωτ", "ουσ"), ("γονατ", "γονυ"), ("κυν", "κυων"),
                        ("αστερ", "αστηρ"), ("ιχθυ", "ιχθυσ"), ("φωτ", "φωσ")):
        for e in third:
            out.setdefault(stem + e, lemma)
    out.update({"γυναιξι": "γυνη", "γυναιξιν": "γυνη", "ανδρασι": "ανηρ", "ανδρασιν": "ανηρ",
                "πατρασι": "πατηρ", "πατρασιν": "πατηρ", "ποσι": "πουσ", "ποσιν": "πουσ", "νυξι": "νυξ",
                "σαρξι": "σαρξ", "χερσι": "χειρ", "χερσιν": "χειρ", "ωσι": "ουσ", "ωσιν": "ουσ",
                "εισι": "ειμι", "εισιν": "ειμι", "ησαν": "ειμι", "ημεν": "ειμι", "ημεθα": "ειμι"})
    for f in ("οντοσ", "οντι", "οντα", "οντεσ", "οντων", "οντασ", "ουσι", "ουσιν", "ουσα", "ουσησ", "ουση", "ουσαν",
              "ουσαι", "ουσαισ", "ουσασ"):
        out[f] = "ειμι"
    return out


_IRREGULAR_FORMS = _irregular_forms()

#: Bare forms of the negations and of the particles and adverbs made on them, which the prefix rule resolves only to a
#: lemma spelt as they are (``EnglishCheckContext.resolve_prefix``): μήτι is not μήτηρ 'mother', οὐθέν not Ουθι.
_NEGATION_WORDS = GREEK_NEGATION_FORMS | frozenset(
    "μητι μητιγε μηπου μηποτε μηπω μηκετι μηθεν μηδεποτε μηδεπω ουπω ουδεποτε ουδεπω ουθεν".split())


#: How a Greek word was resolved to a pack lemma (``EnglishCheckContext.resolve_with_method``).
METHOD_STATISTICAL = "statistical"            # lemmatize.Lemmatizer (learned from the critical text + pack)
METHOD_PREFIX = "prefix_rule"                 # EnglishCheckContext.resolve_prefix (no lemmatizer available)
METHOD_PREFIX_FALLBACK = "prefix_rule_fallback"  # the lemmatizer left the word unresolved; prefix rule used
METHOD_RESOLVER = "lemma_resolver"            # an explicit callable given by the caller
METHOD_UNRESOLVED = "unresolved"

#: When the statistical lemmatizer leaves a word unresolved, the prefix rule is tried for: 'unseen' (default)
#: words the lemmatizer never saw in training (variant spellings); 'all' also words it saw and left unresolved
#: on purpose (no lemma, or ambiguous: measured on the apparatus of the 14 sample books, the prefix rule then
#: resolved 1,161 such tokens, mostly wrongly: οὐκ -> Ουκαν 178 times, ἀλλά -> ἀλλαχῆ, ὅπως -> ὀπώρα); 'none'.
PREFIX_FALLBACKS = ("unseen", "all", "none")

#: ``lemmatizer_status`` / ``bridge_status`` values that mean the component was used.  Which of them applied
#: (given to the context, built, loaded from a cache) is cache state: the report payload says ``STATUS_USED``
#: for all three (``lemmatizer_report`` / ``bridge_report``), so its bytes do not depend on the cache history.
USED_STATES = ("given", "built", "loaded")
STATUS_USED = "used"

#: Where the Greek numbers of ``number_mismatch`` come from.
NUMBERS_COMPARE = "compare.extract_numbers"   # compare.py's public extractor (vendored number_words.json)
NUMBERS_LOCAL = "english.greek_numbers"       # this module's stem table
NUMBERS_BOTH = "english.greek_numbers+compare.extract_numbers"   # local items plus compare's other values
#: Default: this module's table.  compare.extract_numbers was measured worse for this check (module docstring).
NUMBERS_DEFAULT = NUMBERS_LOCAL


class EnglishCheckContext:
    """Readers used by ``check_book``: the chapter exports (open gate by default), the Greek pack and the
    Greek word -> pack lemma resolver.

    Resolver (``resolve`` / ``resolve_with_method``), first that applies:

    1. ``lemma_resolver`` (a callable ``token -> lemma id or None``) when the caller gives one;
    2. the statistical lemmatizer (``lemmatize.Lemmatizer``, Greek): the ``lemmatizer`` given (e.g. the CLI's
       or a ``compare.CompareContext``'s), else -- with ``use_lemmatizer=True``, the default -- one built by
       ``Lemmatizer.build_or_load(reader, pack, lemmatizer_cache, langs=('greek',))`` the first time a word is
       resolved (about 17 s without a cache on the committed exports; nothing is written unless
       ``lemmatizer_cache`` names a file).  It resolves augmented and suppletive forms (εἶπον, ἦλθεν) that
       the prefix rule cannot;
    3. the local prefix rule (``resolve_prefix``): for every word the lemmatizer leaves unresolved, and for
       every word when no lemmatizer can be built (no Greek pack with postings, no Greek exports, or
       ``use_lemmatizer=False``).

    None applies to an unaccented word in the letters of both a function word and a content word (``ην``, ``ει``,
    ``εισ``, ``ου``: ``_unmarked_homograph``): it stays unresolved, whatever the resolver.  The prefix rule gives a
    function word, or a word spelt like one of the check's list (``ημειν``, ``σιν``, ``ἐκεῖνα``), only a lemma with
    its own orthographic key that is no proper name, and no lemma to a nomen sacrum (``resolve_prefix``): a
    translation impact never rests on a lemma that only looks like a misspelt function word (ἡμέρα 'day' for
    ημειν, ἐκεῖσε 'there' for ἐκεῖνα), unless the statistical lemmatizer resolved the word itself.

    ``lemmatizer_status`` says which applied and why, with the cache state (given / built / loaded, the cache
    name, the seconds) for a run manifest; ``lemmatizer_report`` is the same without the cache state, as the
    report payload carries it (``bridge_status`` / ``bridge_report`` likewise).

    Numbers (``number_source``): ``NUMBERS_LOCAL`` (the default, ``NUMBERS_DEFAULT``) uses this module's
    ``greek_numbers``; ``NUMBERS_COMPARE`` takes the Greek numbers from ``compare.extract_numbers`` (the
    vendored number-word table through the statistical lemmatizer) and ``NUMBERS_BOTH`` adds to the local
    items every compare item whose value and parts they do not already have.  The compare extractor needs the lemmatizer, so without one it falls back to the local
    one (the summary says so).  The English side is always ``english_numbers`` (compare.py has no English
    extractor).  ``compare_context``: an optional ``compare.CompareContext`` whose lemmatizer, bridge and
    number table are reused.

    ``prefix_fallback`` (default ``"unseen"``): when the statistical lemmatizer gives no lemma, the old prefix
    rule is tried only for forms it never saw (``"unseen"``), for every unresolved form (``"all"``) or never
    (``"none"``).

    ``bridge`` / ``bridge_cache``: the statistical Hebrew-Greek bridge (``bridge.Bridge``) used only by the
    optional ``base_difference_lexical`` check (``lexical_check``; default ``LEXICAL_CHECK_DEFAULT``); built
    from the pack the first time it is needed (heb-grc only, about 3 s) unless given or cached.
    """

    def __init__(self, reader: Optional[ExportsReader] = None, pack: Optional[ConcordancePack] = None, *,
                 exports_root: Optional[Union[str, Path]] = None, pack_dir: Optional[Union[str, Path]] = None,
                 open_only: Optional[bool] = None, lemma_resolver: Optional[Callable[[str], Optional[int]]] = None,
                 lemmatizer: Any = None, lemmatizer_cache: Optional[Union[str, Path]] = None,
                 use_lemmatizer: bool = True, number_source: Optional[str] = None, compare_context: Any = None,
                 bridge: Any = None, bridge_cache: Optional[Union[str, Path]] = None,
                 lexical_check: Optional[bool] = None, prefix_fallback: str = "unseen") -> None:
        # open_only: None = the reader's mode (open when no reader is given); True with a local reader reads
        # through the open gate (as compare.CompareContext: the gate is never weaker than the context)
        if reader is None:
            reader = ExportsReader(exports_root, open_only=True if open_only is None else bool(open_only))
        elif open_only and getattr(reader, "open_only", True) is False:
            reader = ExportsReader(reader.root, open_only=True)
        self.reader = reader
        self.open_only = bool(getattr(self.reader, "open_only", True if open_only is None else open_only))
        if pack is None:
            pack = ConcordancePack(pack_dir, langs=("greek",), open_only=self.open_only)
        elif self.open_only:
            # local-only pack streams are left out, and a bridge / lemmatizer given must not carry one
            from .compare import open_mode_pack
            pack = open_mode_pack(pack, (("bridge", bridge, "source"), ("lemmatizer", lemmatizer, "fingerprint")))
        self.pack = pack
        if self.open_only and compare_context is not None and getattr(compare_context, "open_only", None) is not True:
            raise ValueError("open-licence context: the compare_context given is not an open-licence context "
                             "(open_only=%r); its pack / lemmatizer may hold local-only streams"
                             % (getattr(compare_context, "open_only", None),))
        self.lemma_resolver = lemma_resolver
        self.lemmatizer_cache = Path(lemmatizer_cache) if lemmatizer_cache is not None else None
        self.use_lemmatizer = bool(use_lemmatizer)
        self._lemmatizer = lemmatizer
        self._lemmatizer_state: Optional[Dict[str, Any]] = None
        if number_source not in (None, NUMBERS_COMPARE, NUMBERS_LOCAL, NUMBERS_BOTH):
            raise ValueError("number_source must be one of %r, %r, %r" % (NUMBERS_BOTH, NUMBERS_COMPARE, NUMBERS_LOCAL))
        self.number_source = number_source or NUMBERS_DEFAULT
        self._compare_ctx = compare_context
        self._number_ctx: Any = None
        self._number_state: Optional[Dict[str, Any]] = None
        self._bridge = bridge
        self.bridge_cache = Path(bridge_cache) if bridge_cache is not None else None
        self._bridge_state: Optional[Dict[str, Any]] = None
        self.lexical_check = LEXICAL_CHECK_DEFAULT if lexical_check is None else bool(lexical_check)
        if prefix_fallback not in PREFIX_FALLBACKS:
            raise ValueError("prefix_fallback must be one of %r" % (PREFIX_FALLBACKS,))
        self.prefix_fallback = prefix_fallback
        self._index: Optional[Dict[str, List[Tuple[str, int]]]] = None
        self._prefix_memo: Dict[Tuple[str, Tuple[int, ...]], Optional[int]] = {}

    @classmethod
    def coerce(cls, obj: Any) -> "EnglishCheckContext":
        """A context from ``None``, a context, any object with ``reader`` and ``pack`` attributes (e.g. a
        ``compare.CompareContext``: its lemmatizer, number table and bridge are reused), a mapping
        ``{'exports_root', 'pack_dir', 'open_only', 'lemmatizer_cache', 'bridge_cache'}`` or a tuple
        ``(exports_root, pack_dir)``."""
        if obj is None:
            return cls()
        if isinstance(obj, cls):
            return obj
        if hasattr(obj, "reader") and hasattr(obj, "pack"):
            lem = getattr(obj, "lemmatizer", None)
            return cls(obj.reader, obj.pack, lemmatizer=lem,
                       compare_context=obj if hasattr(obj, "_numbers") and lem is not None else None,
                       bridge=getattr(obj, "bridge", None))
        if isinstance(obj, Mapping):
            return cls(exports_root=obj.get("exports_root"), pack_dir=obj.get("pack_dir"),
                       open_only=bool(obj.get("open_only", True)), lemmatizer_cache=obj.get("lemmatizer_cache"),
                       bridge_cache=obj.get("bridge_cache"))
        if isinstance(obj, (tuple, list)) and len(obj) == 2:
            return cls(exports_root=obj[0], pack_dir=obj[1])
        raise TypeError("cannot make an English-check context from %r" % (obj,))

    @property
    def greek(self):
        return self.pack.lang("greek")

    # -- statistical lemmatizer ----------------------------------------------------------------------
    @property
    def statistical(self) -> Any:
        """The Greek statistical lemmatizer (``lemmatize.Lemmatizer``) or ``None`` (see the class docstring)."""
        if self._lemmatizer_state is None:
            self._lemmatizer_state = self._load_lemmatizer()
        return self._lemmatizer if self._lemmatizer_state.get("status") in ("given", "built", "loaded") else None

    @property
    def lemmatizer_status(self) -> Dict[str, Any]:
        """``{'status': given | built | loaded | disabled | not_used | unavailable, 'reason', ...}``, with the
        cache state (``cache``, ``seconds``, and ``cache_unreadable``, the type of the error, when an existing
        cache could not be read and the lemmatizer was trained again and the cache rewritten) when built or
        loaded: for a run manifest, not for the report."""
        _ = self.statistical
        return dict(self._lemmatizer_state or {})

    @property
    def lemmatizer_report(self) -> Dict[str, Any]:
        """``lemmatizer_status`` without the cache state, as the report payload carries it: ``status``
        ``STATUS_USED`` (for given / built / loaded) with a fixed ``reason`` and the sorted ``params``, else the
        status that kept the lemmatizer out and its reason.  The same inputs give the same block whether the
        lemmatizer was given, trained or loaded from a cache."""
        st = self.lemmatizer_status
        if st.get("status") in USED_STATES:
            return {"status": STATUS_USED,
                    "reason": "statistical lemmatizer (lemmatize.Lemmatizer, Greek tables); whether it was given, "
                              "trained or loaded from a cache is cache state, not part of the report",
                    "params": dict(sorted((st.get("params") or {}).items()))}
        return {k: st[k] for k in ("status", "reason") if k in st}

    def _load_lemmatizer(self) -> Dict[str, Any]:
        if self.lemma_resolver is not None:
            return {"status": "not_used", "reason": "an explicit lemma_resolver replaces it"}
        if self._lemmatizer is not None:
            langs = list(getattr(self._lemmatizer, "languages", []) or [])
            if "greek" not in langs:
                self._lemmatizer = None
                return {"status": "unavailable", "reason": "the lemmatizer given has no Greek tables"}
            return {"status": "given", "reason": "lemmatizer given to the context",
                    "params": dict(sorted((getattr(self._lemmatizer, "params", {}) or {}).items()))}
        if not self.use_lemmatizer:
            return {"status": "disabled", "reason": "use_lemmatizer=False (prefix rule only)"}
        g = self.greek
        if not g.present or g.postings_status != PRESENT:
            return {"status": "unavailable", "reason": "no Greek Concordance pack with postings (prefix rule only)"}
        lang_dir = getattr(self.reader, "language_dir", None)
        if lang_dir is None or not Path(lang_dir("greek")).is_dir():
            return {"status": "unavailable", "reason": "no Greek chapter exports to learn from (prefix rule only)"}
        unreadable = None
        try:
            from .lemmatize import Lemmatizer
            cache = self.lemmatizer_cache
            before = cache.stat().st_mtime_ns if cache is not None and cache.is_file() else None
            t0 = time.perf_counter()
            try:
                self._lemmatizer = Lemmatizer.build_or_load(self.reader, self.pack, cache, langs=("greek",))
            except Exception as exc:                      # noqa: BLE001 - an unreadable cache, retried below
                if before is None:
                    raise
                # An existing cache that build_or_load could not read (a corrupt gzip stream raises zlib.error
                # there) must not change the findings by leaving the prefix rule only: train as a run without
                # a cache does, and rewrite the cache as build_or_load does for a stale one.  Only the type of
                # the error is kept (its message can hold an absolute path).
                kind = type(exc)
                unreadable = kind.__qualname__ if kind.__module__ == "builtins" else \
                    "%s.%s" % (kind.__module__, kind.__qualname__)
                self._lemmatizer = Lemmatizer.build_or_load(self.reader, self.pack, None, langs=("greek",))
                try:
                    self._lemmatizer.save(cache)
                except OSError:                           # the cache is an optimisation only
                    pass
            secs = round(time.perf_counter() - t0, 2)
        except Exception as exc:                          # noqa: BLE001 - reported, prefix rule used
            self._lemmatizer = None
            return {"status": "unavailable", "reason": "lemmatizer could not be built (%s: %s); prefix rule only"
                    % (type(exc).__name__, exc)}
        # what build_or_load did (lemmatize.Lemmatizer.cache_status): a model trained again whose cache could
        # not be written keeps the old file and its mtime, which is no proof of reuse
        status = getattr(self._lemmatizer, "cache_status", None)
        if unreadable is None and status is not None:
            reused = status == "loaded"
        else:
            reused = (unreadable is None and cache is not None and before is not None and cache.is_file()
                      and cache.stat().st_mtime_ns == before)
        # params sorted: a trained lemmatizer keeps DEFAULT_PARAMS order, a loaded one the cache's sorted order
        state = {"status": "loaded" if reused else "built", "cache": cache.name if cache is not None else None,
                 "seconds": secs, "params": dict(sorted(self._lemmatizer.params.items())),
                 "reason": "Lemmatizer.build_or_load(langs=('greek',))"}
        if unreadable is not None:                        # cache state, for a run manifest
            state["cache_unreadable"] = unreadable
        return state

    # -- numbers ----------------------------------------------------------------------------------------
    def number_context(self) -> Any:
        """The ``compare.CompareContext`` whose ``extract_numbers`` gives the Greek numbers, or ``None`` when
        this module's ``greek_numbers`` is used (``number_status`` says why)."""
        if self._number_state is None:
            self._number_state = self._load_number_context()
        return self._number_ctx

    @property
    def number_status(self) -> Dict[str, Any]:
        self.number_context()
        return dict(self._number_state or {})

    def _load_number_context(self) -> Dict[str, Any]:
        if self.number_source == NUMBERS_LOCAL:
            return {"greek": NUMBERS_LOCAL, "reason": "number_source=%s%s" % (
                self.number_source, " (default: compare.extract_numbers measured noisier for this check)"
                if self.number_source == NUMBERS_DEFAULT else "")}
        cc = self._compare_ctx
        if cc is not None and getattr(cc, "lemmatizer", None) is not None:
            self._number_ctx = cc
            return {"greek": self.number_source, "reason": "compare context given"}
        lem = self.statistical
        if lem is None:
            return {"greek": NUMBERS_LOCAL, "reason": "compare.extract_numbers needs the statistical lemmatizer (%s)"
                    % self.lemmatizer_status.get("reason", "")}
        try:
            from . import compare
            self._number_ctx = compare.CompareContext(self.reader, self.pack, None, lemmatizer=lem, keyed=[],
                                                      opinions={}, open_only=self.open_only)
        except Exception as exc:                          # noqa: BLE001 - reported, local extractor used
            self._number_ctx = None
            return {"greek": NUMBERS_LOCAL, "reason": "compare context could not be built (%s: %s)"
                    % (type(exc).__name__, exc)}
        return {"greek": self.number_source, "reason": "compare.CompareContext over this context's reader, pack "
                                                       "and lemmatizer (vendored number_words.json)"}

    def compare_number_items(self, text: str, confirm_lemmas: Optional[Iterable[int]] = None) -> List["NumberItem"]:
        """``compare.extract_numbers`` of a Greek text as ``NumberItem`` (``[]`` without a compare context)."""
        cc = self.number_context()
        if cc is None:
            return []
        from . import compare
        res = compare.extract_numbers(cc, "greek", text, confirm_lemmas=confirm_lemmas)
        out = []
        for item in res.get("items") or []:
            toks = [str(t) for t in item.get("tokens") or []]
            atoms: List[int] = []
            for t in toks:
                one = compare.extract_numbers(cc, "greek", t).get("values") or []
                atoms.extend(int(x) for x in one)
            kind = {"cardinal": "card", "ordinal": "ord", "multiplicative": "mult"}.get(str(item.get("kind")),
                                                                                       str(item.get("kind")))
            out.append(NumberItem(int(item["value"]), kind, " ".join(toks), tuple(atoms) or (int(item["value"]),)))
        return out

    def greek_number_items(self, text: str, confirm_lemmas: Optional[Iterable[int]] = None) -> List["NumberItem"]:
        """Greek numbers of ``text`` (heuristic) by ``number_status()['greek']``: ``NUMBERS_BOTH`` = this module's
        ``greek_numbers`` plus every ``compare.extract_numbers`` item whose value and parts it does not have;
        ``NUMBERS_COMPARE`` = compare's items only; ``NUMBERS_LOCAL`` = ``greek_numbers`` only.  ``confirm_lemmas``
        (the verse's pack lemmas; ``None`` for an apparatus reading) goes to ``compare.extract_numbers``."""
        cc = self.number_context()
        if cc is None:
            return greek_numbers(text)
        if self.number_source == NUMBERS_COMPARE:
            return self.compare_number_items(text, confirm_lemmas)
        local = greek_numbers(text)
        known = {n.value for n in local} | {a for n in local for a in n.atoms}
        extra = [n for n in self.compare_number_items(text, confirm_lemmas)
                 if n.value not in known and not all(a in known for a in n.atoms)]
        return local + extra

    # -- bridge (lexical check) ----------------------------------------------------------------------------
    @property
    def bridge(self) -> Any:
        """The Hebrew-Greek bridge for ``base_difference_lexical`` (``None`` when it cannot be built)."""
        if self._bridge_state is None:
            self._bridge_state = self._load_bridge()
        return self._bridge

    @property
    def bridge_status(self) -> Dict[str, Any]:
        """``{'status': given | built | loaded | unavailable, ...}`` with the cache state (``cache``,
        ``seconds``): for a run manifest, not for the report."""
        _ = self.bridge
        return dict(self._bridge_state or {})

    @property
    def bridge_report(self) -> Dict[str, Any]:
        """``bridge_status`` without the cache state, as the report payload carries it: ``status``
        ``STATUS_USED`` (for given / built / loaded) with a fixed ``reason``, else ``unavailable`` and its reason.
        No pair list either: without a cache the context builds the heb-grc pair only, with one it builds or
        loads all three, and the check reads heb-grc partners only (the same in both)."""
        st = self.bridge_status
        if st.get("status") in USED_STATES:
            return {"status": STATUS_USED, "reason": "statistical Hebrew-Greek bridge (bridge.Bridge, heb-grc "
                                                     "partners); whether it was given, built or loaded from a cache "
                                                     "is cache state, not part of the report"}
        return {k: st[k] for k in ("status", "reason") if k in st}

    def _load_bridge(self) -> Dict[str, Any]:
        if self._bridge is not None:
            return {"status": "given"}
        hp = self.pack.lang("hebrew")
        if not (hp.present and hp.postings_status == PRESENT and self.greek.present):
            return {"status": "unavailable", "reason": "no Hebrew + Greek Concordance pack with postings"}
        try:
            from .bridge import Bridge
            cache = self.bridge_cache
            before = cache.stat().st_mtime_ns if cache is not None and cache.is_file() else None
            t0 = time.perf_counter()
            if cache is not None:
                self._bridge = Bridge.build_or_load(self.pack, cache)
            else:
                self._bridge = Bridge.build(self.pack, pairs=(("hebrew", "greek"),))
            secs = round(time.perf_counter() - t0, 2)
        except Exception as exc:                          # noqa: BLE001 - reported, Hebrew evidence left out
            self._bridge = None
            return {"status": "unavailable", "reason": "%s: %s" % (type(exc).__name__, exc)}
        # what build_or_load did (bridge.Bridge.cache_status), as for the lemmatizer: a bridge built again whose
        # cache could not be written leaves the old file and its mtime, which is no proof of reuse
        status = getattr(self._bridge, "cache_status", None)
        if status is not None:
            reused = status == "loaded"
        else:
            reused = (cache is not None and before is not None and cache.is_file()
                      and cache.stat().st_mtime_ns == before)
        return {"status": "loaded" if reused else "built", "seconds": secs,
                "cache": cache.name if cache is not None else None}

    def _lemma_index(self) -> Dict[str, List[Tuple[str, int]]]:
        if self._index is None:
            idx: Dict[str, List[Tuple[str, int]]] = {}
            g = self.greek
            if g.present:
                for lem in g.lemmas.values():
                    key = gk_light(lem.lemma)
                    if len(key) >= 2:
                        idx.setdefault(key[:2], []).append((key, lem.id))
            self._index = idx
        return self._index

    def _by_key(self, key: str, prefer_set: Set[int]) -> Optional[int]:
        g = self.greek
        cands = [lid for k, lid in self._lemma_index().get(key[:2], ()) if k == key]
        if not cands:
            return None
        return max(cands, key=lambda lid: (lid in prefer_set, getattr(g.lemmas.get(lid), "verse_count", 0) or 0))

    def resolve(self, token: str, prefer: Iterable[int] = ()) -> Optional[int]:
        """Pack lemma id of a Greek word, or ``None`` (unresolved stays unresolved): see the class docstring
        for the order (explicit resolver, statistical lemmatizer, prefix rule)."""
        return self.resolve_with_method(token, prefer)[0]

    def resolve_with_method(self, token: str, prefer: Iterable[int] = ()) -> Tuple[Optional[int], str]:
        """``(lemma id or None, method)``; method is one of the ``METHOD_*`` constants.  An unaccented word in the
        letters of both a function word and a content word (``_unmarked_homograph``: ην, ει, εισ, ου ...) is never
        resolved, by any resolver: it may be either word (εισ is εἰς or εἷς 'one').  A lunate sigma is read as σ by
        the lemmatizer and the prefix rule (the ``lemma_resolver`` gets the word as written)."""
        if _unmarked_homograph(token):
            return None, METHOD_UNRESOLVED
        if self.lemma_resolver is not None:
            lid = self.lemma_resolver(token)
            return lid, (METHOD_RESOLVER if lid is not None else METHOD_UNRESOLVED)
        lem = self.statistical
        if lem is not None:
            res = lem.resolve_detail("greek", _lunate(token))
            if res.lemma_id is not None and self.greek.lemmas.get(res.lemma_id) is not None:
                return int(res.lemma_id), METHOD_STATISTICAL
            if self.prefix_fallback == "none" or (self.prefix_fallback == "unseen" and res.reason != "unseen"):
                return None, METHOD_UNRESOLVED
        lid = self.resolve_prefix(token, prefer)
        if lid is None:
            return None, METHOD_UNRESOLVED
        return lid, (METHOD_PREFIX if lem is None else METHOD_PREFIX_FALLBACK)

    def resolve_prefix(self, token: str, prefer: Iterable[int] = ()) -> Optional[int]:
        """Pack lemma id of a Greek word by the local prefix rule (heuristic; ``None`` when unresolved).

        A lemma matches when the word and the lemma's light key share a prefix of at least 3 letters that
        covers all of the lemma's key but its last two letters (or, for a lemma filed under the verse,
        at least 5 letters), and the word runs on past that prefix by at most 5 letters (and no more than the
        key's length) for a lemma filed under the verse (``prefer``), at most 3 (and less than the key's
        length) otherwise -- so εἰσελθών is not εἰς, πάντες not παντελῶς; a small table maps irregular
        stems (πάντες -> πᾶς, ἀνδρός -> ἀνήρ);
        lemmas filed under the verse win, then the longest prefix, then the most frequent lemma.  As the
        lemmatizer's guard does (``lemmatize.prefix_guard``), a word that is not a function word
        (``_is_function_word``) never takes a lemma whose headword is one (``lemmatize.is_greek_function_token``:
        προδοῖ is not πρό), and no word takes another preposition's (pos ``PREP``, a headword that is not a function
        word: ἔξω, ἐπάνω) when it runs on past the shared prefix by more than ``lemmatize.GREEK_SHORT_LEMMA_RUN_ON``
        letters.  An unaccented word in the letters of a function word and a content word (``_unmarked_homograph``:
        εισ, ου) is never resolved, nor a nomen sacrum (an overline, ``_OVERLINES``).  A function word, or a word
        whose orthographic key is that of a word of the check's list (``GREEK_FUNCTION_WORDS``: a function word
        misspelt, ημειν for ἡμῖν, σιν for σοί, ιδοι for ἤδη, or a pronoun the form rule lacks, ἐκεῖνα), takes only a
        lemma with its own orthographic key that is no proper name (``PROPN``): ἤδη, ὡσεί, διά and the prepositions
        keep their lemmas, but ἐκεῖνα is not ἐκεῖσε 'there', ημειν not ἡμέρα 'day', σιν not Σιν, ουκ not Ουκαν.  A
        negation (``_NEGATION_WORDS``: μή, μήτε, μήτι ...) or a word that begins with οὐκ / οὐχ takes only a lemma
        spelt as it is (μήτε, μήτι are not μήτηρ 'mother', οὐδέ not οὐδείς, οὐκέτι not Ουκαν), a word in οὐδ- / οὐθ- /
        μηδ- / μηθ- takes no proper name's lemma (ουδισ is not Ουδια), and no word takes a lemma in a function
        word's letters (``_HOMOGRAPH_BARE``: εἷς, οὖς) when it runs on past them (εἰσίν is not εἷς 'one': it is εἰμί
        by the irregular table, as ἦσαν, ἦμεν, ὄντες and οὔσης are, not Ἠσαῦ, ἡμέρα, ὄντως, οὐσία).  It cannot
        resolve augmented or suppletive forms (εἶπον, ἦλθεν): that is what the statistical lemmatizer adds."""
        token = _lunate(token)
        t = gk_light(token).strip(_APOSTROPHES)
        if len(t) < 3 or _unmarked_homograph(token) or _OVERLINES & set(unicodedata.normalize("NFD", token)):
            return None
        g = self.greek
        if not g.present:
            return None
        prefer_set = set(prefer)
        content_word = not _is_function_word(token)
        tkey = _pair_key(token)
        same_key = not content_word or tkey in _FUNCTION_ORTHO     # a function word, or spelt like one
        bare = greek_bare(token.rstrip(_APOSTROPHES))
        exact = bare in _NEGATION_WORDS or bare[:3] in ("ουκ", "ουχ")     # a negation: its own lemma or none
        irregular = None if (same_key or exact) else _IRREGULAR_FORMS.get(t)
        if irregular:
            hit = self._by_key(irregular, prefer_set)
            if hit is not None:
                return hit
        best: Optional[Tuple[int, int, int, int]] = None
        for key, lid in self._lemma_index().get(t[:2], ()):
            cp = 0
            for a, b in zip(t, key):
                if a != b:
                    break
                cp += 1
            preferred = lid in prefer_set
            if cp < 3:
                continue
            if preferred:
                if not (cp >= len(key) - 2 or cp >= 5) or len(t) - cp > min(5, len(key)):
                    continue
            elif cp < len(key) - 2 or len(t) - cp > min(3, len(key) - 1):
                continue
            if (exact and key != t) or (cp == len(key) < len(t) and key in _HOMOGRAPH_BARE):
                continue                    # μήτε not μήτηρ, οὐκέτι not Ουκαν; εἰσίν is not εἷς, οὐσία not οὖς
            lem = g.lemmas.get(lid)
            name = lem is not None and (lem.pos or "") == "PROPN"
            if same_key and (lem is None or name or gk_ortho(lem.lemma) != tkey):
                continue                    # ἐκεῖνα is not ἐκεῖσε, ημειν not ἡμέρα, σιν not Σιν
            if name and bare[:3] in ("ουδ", "μηδ", "ουθ", "μηθ"):
                continue                    # οὐδείς misspelt (ουδισ) is not Ουδια
            func_lemma = lem is not None and is_greek_function_token(lem.lemma)
            if (content_word and func_lemma) or (
                    lem is not None and (lem.pos or "") == "PREP" and not func_lemma
                    and len(guard_key("greek", token)) - cp > GREEK_SHORT_LEMMA_RUN_ON):
                continue                    # as lemmatize._decide: not a function word's, nor run on past ἔξω, ἐπάνω
            score = (1 if lid in prefer_set else 0, cp, -abs(len(key) - len(t)), lem.verse_count if lem else 0)
            if best is None or score > best[:4]:
                best = score + (lid,)  # type: ignore[assignment]
        return best[4] if best else None  # type: ignore[index]


# ---------------------------------------------------------------------------------------------------
# Report records
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Finding:
    kind: str
    saints: Tuple[Ref, ...]
    english_labels: Tuple[str, ...]
    greek_refs: Tuple[Ref, ...]
    status: str
    reason: str
    method: str = RULE                       # 'rule' | 'heuristic'
    detail: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    base_difference: Optional[Mapping[str, Any]] = None

    def to_dict(self, redact: bool = False) -> Dict[str, Any]:
        """``redact``: English fragments of the detail (number words, names, matched gloss words, the stated-
        base sentence) are replaced by ``WITHHELD``; kinds, labels, refs and Greek-side data stay."""
        detail = _plain(self.detail)
        bd = _plain(self.base_difference) if self.base_difference else None
        if redact:
            detail = redact_detail(self.kind, detail)
            bd = redact_base_difference(bd)
        return {"kind": self.kind, "saints": [list(r) for r in self.saints],
                "english_labels": list(self.english_labels), "greek_refs": [list(r) for r in self.greek_refs],
                "status": self.status, "reason": self.reason, "method": self.method,
                "detail": detail, "base_difference": bd}


def redact_base_difference(bd: Optional[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """A base-difference record without the English header sentence (``english_base_line``)."""
    if not bd:
        return None
    out = dict(bd)
    if out.get("english_base_line") is not None:
        out["english_base_line"] = WITHHELD
    return out


def _withheld_list(items: Any) -> List[str]:
    return [WITHHELD for _ in (items or [])]


def _withheld_numbers(items: Any) -> List[Dict[str, Any]]:
    out = []
    for n in items or []:
        d = dict(n)
        if "words" in d:
            d["words"] = WITHHELD
        out.append(d)
    return out


def redact_detail(kind: str, detail: Mapping[str, Any]) -> Dict[str, Any]:
    """A finding's detail with every English fragment replaced by ``WITHHELD`` (open output of a
    ``local_only`` English source).  Counts, values, Greek words, pack lemmas / glosses and labels stay."""
    d = dict(detail)
    if kind == "number_mismatch":
        for k in ("english_only", "english_numbers"):
            if k in d:
                d[k] = _withheld_numbers(d[k])
    elif kind == "name_unmatched":
        if "english_only" in d:
            d["english_only"] = _withheld_list(d["english_only"])
        if "matched" in d:
            d["matched"] = [dict(m, english=WITHHELD) for m in d["matched"] or []]
    elif kind == "english_may_follow_rival_reading":
        if "rival_gloss_hits" in d:
            d["rival_gloss_hits"] = {k: _withheld_list(v) for k, v in (d["rival_gloss_hits"] or {}).items()}
    elif kind == "base_difference_lexical":
        d["items"] = [dict(it, english_word=WITHHELD,
                           matches=[dict(m, gloss_word=WITHHELD) for m in it.get("matches") or []])
                      for it in d.get("items") or []]
    for k in list(d):
        if k.startswith("english_text") or k in ("english_words", "english_fragment"):
            d[k] = WITHHELD
    return d


def _plain(obj: Any) -> Any:
    if isinstance(obj, (MappingProxyType, dict)):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(x) for x in obj]
    if isinstance(obj, set):
        return sorted(_plain(x) for x in obj)
    return obj


@dataclass(frozen=True)
class VerseRow:
    """One Saints verse: which English units and which Studio Greek verses stand for it."""

    saints: Ref
    anchor: int
    english_labels: Tuple[str, ...]
    english_shared: bool
    greek_status: str
    greek_reason: str
    greek_refs: Tuple[Ref, ...]
    greek_cardinality: str
    mapping_status: str
    mapping_reason: str
    group: int

    def to_dict(self) -> Dict[str, Any]:
        return {"saints": list(self.saints), "anchor": self.anchor, "english_labels": list(self.english_labels),
                "english_shared": self.english_shared, "greek": {
                    "status": self.greek_status, "reason": self.greek_reason,
                    "refs": [list(r) for r in self.greek_refs], "cardinality": self.greek_cardinality,
                    "mapping_status": self.mapping_status, "mapping_reason": self.mapping_reason},
                "group": self.group}


@dataclass(frozen=True)
class EnglishBookReport:
    book: str
    english: Optional[EnglishBook]
    english_status: str                      # 'present' | 'missing_data'
    critical_text_base: Mapping[str, Any]
    base_difference: Optional[Mapping[str, Any]]
    rows: Tuple[VerseRow, ...]
    findings: Tuple[Finding, ...]
    summary: Mapping[str, Any]
    open_only: bool = True

    def findings_of(self, kind: str) -> List[Finding]:
        return [f for f in self.findings if f.kind == kind]

    def findings_at(self, chapter: int, verse: int) -> List[Finding]:
        return [f for f in self.findings if (chapter, verse) in f.saints]

    def row(self, chapter: int, verse: int) -> Optional[VerseRow]:
        for r in self.rows:
            if r.saints == (chapter, verse):
                return r
        return None

    @property
    def english_redacted(self) -> bool:
        """True when ``to_dict`` withholds every English fragment: the report is open-licence output
        (``open_only``) and the English source is not open (no stated licence -> ``local_only`` unless the owner
        declares it open: ``owner_declares_open=True`` / ``CTS_TRILINGUAL_ENGLISH_OPEN=1``)."""
        return bool(self.open_only and self.english is not None and self.english.distribution != DISTRIBUTION_OPEN)

    def to_dict(self, include_text: bool = False, redact_english: Optional[bool] = None) -> Dict[str, Any]:
        """Plain data.  ``redact_english`` (default ``english_redacted``): no English words of the source
        anywhere -- number words, names, matched gloss words, the stated-base sentence, headings and verse
        text are withheld (``WITHHELD``), ``include_text`` is ignored; finding kinds, statuses, labels, refs,
        values, Greek words and pack lemma data stay.  ``english_fragments`` says which applied.  Paths are
        always portable, in open and local reports alike: the English file's pinned path or its name, the
        chapter export relative to the exports root -- never an absolute path, drive letter or user name."""
        redact = self.english_redacted if redact_english is None else bool(redact_english)
        eng = (self.english.to_dict(include_text, redact=redact, portable=True)
               if self.english is not None else None)
        bd = _plain(self.base_difference) if self.base_difference else None
        if redact:
            bd = redact_base_difference(bd)
        if self.english is None:
            fragments = "none"
        elif redact:
            fragments = "withheld"
        else:
            fragments = "included"
        why = ("the English source is %s and this is open-licence output: English words are withheld; the owner "
               "can declare the English open (owner_declares_open=True / %s=1) or a local report "
               "(open_only=False) includes them" % (self.english.distribution, ENV_ENGLISH_OPEN)
               if redact and self.english is not None else
               ("the English source is open (owner declaration)" if self.english is not None
                and self.english.distribution == DISTRIBUTION_OPEN else
                ("local report (open_only=False)" if self.english is not None else "no English source")))
        out = {"schema": "saints-trilingual-english-check/v1", "label": LABEL, "book": self.book,
               "english_status": self.english_status, "english": eng,
               "english_distribution": self.english.distribution if self.english is not None else None,
               "english_fragments": fragments, "english_fragments_reason": why,
               "critical_text_base": _plain(self.critical_text_base),
               "base_difference": bd,
               "open_only": self.open_only, "rows": [r.to_dict() for r in self.rows],
               "findings": [f.to_dict(redact) for f in self.findings], "summary": _plain(self.summary),
               "rules": {"rival_reading": RIVAL_RULE % int(RIVAL_OMISSION_MIN_COVERAGE * 100),
                         "name_threshold": NAME_THRESHOLD,
                         "base_difference_lexical": LEXICAL_RULE,
                         "numbers": "heuristic: Greek numbers from %s, English numbers from english_numbers"
                                    % (self.summary.get("numbers") or {}).get("greek", NUMBERS_LOCAL)}}
        return out


# ---------------------------------------------------------------------------------------------------
# Critical-text base
# ---------------------------------------------------------------------------------------------------

def critical_text_base(ctx: EnglishCheckContext, book: str) -> Dict[str, Any]:
    """What the Studio Greek critical text of ``book`` is based on, read from its first chapter export
    (``orthographic_base``, ``versification_anchor``, voting and apparatus-only witnesses) with the fixed
    description of the stream (Swete-based OT; Theodotion Daniel; eclectic NT)."""
    b = book_info(book)
    nt = b.testament.upper().startswith("N") or b.order >= 44
    files = ctx.reader.chapter_files("greek", b.slug)
    meta: Dict[str, Any] = {}
    voting: List[str] = []
    app: List[str] = []
    src = None
    if files:
        first = min(files)
        ch = ctx.reader.chapter("greek", b.slug, first)
        if ch.present:
            meta = thaw(ch.meta)
            voting = [w.siglum for w in ch.admitted_witnesses]
            app = [w.siglum for w in ch.apparatus_witnesses]
            src = ch.path
    if nt:
        base_id = "studio_greek_nt"
        label = ("Studio Greek critical text (NT): eclectic, voted by %s; orthographic base %s, versification "
                 "anchor %s; NA28 enters only as an apparatus-only witness (STEPBible TAGNT)"
                 % (", ".join(voting) or "SRGNT, SBLGNT, BHP, Nestle1904, RP2018, TR, B, א",
                    meta.get("orthographic_base") or "SBLGNT", meta.get("versification_anchor") or "SBLGNT"))
    else:
        base_id = "studio_greek_ot_swete"
        label = ("Studio Greek critical text (OT): eclectic over the Swete family (Codex B; orthographic base %s) "
                 "and Sixtine/Brenton (versification anchor %s)"
                 % (meta.get("orthographic_base") or "Swete-Amicarelli",
                    meta.get("versification_anchor") or "Sixtine/Brenton"))
        if b.slug == "daniel":
            base_id = "studio_greek_theodotion_daniel"
            label += "; Daniel is Theodotion (the Old Greek is an apparatus-only witness, OG-Daniel)"
        if b.slug == "judges":
            label += "; Judges is the B text"
    return {"id": base_id, "label": label, "orthographic_base": meta.get("orthographic_base"),
            "versification_anchor": meta.get("versification_anchor"), "voting_witnesses": voting,
            "apparatus_witnesses": app, "source": src,
            "note": "read from the committed chapter export" if src else "no chapter export found; fixed description"}


def _base_difference(stated: Optional[Mapping[str, str]], ct: Mapping[str, Any], slug: str) -> Dict[str, Any]:
    if not stated:
        return {"kind": "base_unstated", "english_base": None, "critical_text_base": ct["label"],
                "note": "the English file states no base; Saints.Bible translates Rahlfs–Hanhart (versification "
                        "docstring), which is not asserted for this file"}
    note = "a difference of base, not a translation error"
    if stated.get("id") == BASE_OG_DANIEL:
        note = ("the English translates the Old Greek of Daniel; the Studio Greek Daniel is Theodotion (OG-Daniel "
                "is an apparatus-only witness there) — " + note)
    elif stated.get("id") == BASE_NA28:
        note = "NA28 against the Studio's eclectic NT text (NA28 is apparatus-only there) — " + note
    else:
        note = "Rahlfs–Hanhart against the Swete-based (Codex B) Studio text — " + note
        if slug == "daniel":
            note += " (the Studio Greek Daniel is Theodotion; which Greek Daniel the English follows is not stated)"
    sigla = list(ct.get("voting_witnesses") or []) + list(ct.get("apparatus_witnesses") or [])
    return {"kind": "base_difference", "english_base": stated.get("label"), "english_base_id": stated.get("id"),
            "english_base_line": stated.get("line"), "critical_text_base": ct["label"],
            "critical_text_base_id": ct["id"],
            "english_base_witness_sigla": english_base_witnesses(stated.get("id"), sigla), "note": note}


def english_base_witnesses(base_id: Optional[str], sigla: Iterable[str]) -> List[str]:
    """Sigla among ``sigla`` that stand for the English's stated base (OG Daniel -> 'OG-Daniel'; NA28 ->
    'NA28 (TAGNT)'; Rahlfs–Hanhart -> a 'Rahlfs' siglum, which the open gate never admits)."""
    probe = {BASE_OG_DANIEL: r"\bOG\b", BASE_NA28: r"NA28", BASE_RAHLFS: r"Rahlfs"}.get(base_id or "")
    if not probe:
        return []
    return sorted({str(s) for s in sigla if re.search(probe, str(s))})


# ---------------------------------------------------------------------------------------------------
# Apparatus
# ---------------------------------------------------------------------------------------------------

def _is_om(reading: str) -> bool:
    r = str(reading or "").strip().lower().rstrip(".")
    return r in ("", "om", "omit", "omits")


def classify_unit(lemma: str, reading: str) -> str:
    """'orthographic' | 'word_order' | 'function_words' | 'content' for an adopted text vs one variant.
    'function_words' when only function words of the check differ: the content words that ``lexical_diff``
    compares (``_compared_content``) have the same orthographic keys on both sides.  So a 'content' unit always has
    a content word that the other side lacks, and a unit that differs only by function words is never 'content'
    (nor counted as 'same lemmas')."""
    a = [_key(t) for t in greek_tokens("" if _is_om(lemma) else lemma)]
    b = [_key(t) for t in greek_tokens("" if _is_om(reading) else reading)]
    a = [x for x in a if x]
    b = [x for x in b if x]
    if a == b:
        return "orthographic"
    if sorted(a) == sorted(b):
        return "word_order"
    ca, cb = _compared_content(lemma, reading)
    if sorted(k for _t, k in ca) == sorted(k for _t, k in cb):
        return "function_words"
    return "content"


def gk_light_from_ortho(key: str) -> str:
    """Map an orthographic key back onto the function-word list's alphabet (approximate inverse)."""
    return _FUNCTION_ORTHO.get(key, key)


_FUNCTION_ORTHO = {gk_ortho(w): w for w in GREEK_FUNCTION_WORDS}


#: Bare forms (``lemmatize.greek_bare``) of the content words that share their letters with a function word
#: (``lemmatize.GREEK_FUNCTION_HOMOGRAPHS``: ην for ἦν and ἥν, ει for εἶ and εἰ, εν for ἕν and ἐν ...).
_HOMOGRAPH_BARE = frozenset(greek_bare(h) for h in GREEK_FUNCTION_HOMOGRAPHS)
#: Those of them written with an iota subscript (ᾖ, ᾖς): an unaccented ηι (iota adscript) may be ᾗ or ᾖ, but ωι
#: can only be ᾧ (ὦ and ὤ have no subscript).
_SUBSCRIPT_HOMOGRAPH_BARE = frozenset(greek_bare(h) for h in GREEK_FUNCTION_HOMOGRAPHS
                                      if "\u0345" in unicodedata.normalize("NFD", h))
#: Bare forms of the function words in a negation's letters (``lemmatize.GREEK_NEGATION_HOMOGRAPHS``): an
#: unaccented ου may be οὐ 'not' or οὗ 'where'.
_NEGATION_HOMOGRAPH_BARE = frozenset(greek_bare(h) for h in GREEK_NEGATION_HOMOGRAPHS)
#: Homograph letters read as the function word when written in lower case: an unaccented ``δια`` is the
#: preposition διά; only a capitalised ``Δια`` may be Δία, the accusative of Ζεύς (Acts 14:12).
_LOWER_CASE_FUNCTION_BARE = frozenset({"δια"})
#: Combining marks of a nomen sacrum's overline (``θυ̅``): the prefix rule never resolves such an abbreviation.
_OVERLINES = frozenset("\u0304\u0305\u033f")     # macron, overline, double overline (a nomen sacrum)


def _lunate(token: str) -> str:
    """``token`` with a lunate sigma (``ϲ``, ``Ϲ``, as some transcriptions write σ) read as σ."""
    return token.replace("ϲ", "σ").replace("Ϲ", "Σ")


def _adscript(token: str) -> str:
    """``token`` without a final iota written on the line after η or ω (iota adscript, as transcriptions write
    ``τῆι``, ``αυτωι``): it stands for the iota subscript, which ``greek_bare`` and ``gk_ortho`` drop."""
    if len(token) > 1 and token[-1] in "ιΙ" and greek_bare(token[:-1])[-1:] in ("η", "ω"):
        return token[:-1]
    return token


def _key(token: str) -> str:
    """The orthographic key (``gk_ortho``) of a word as this check compares it: a lunate sigma is read as σ."""
    return gk_ortho(_lunate(token))


def _pair_key(token: str) -> str:
    """``_key`` with an iota adscript read as the subscript (``ωι`` and ``ᾧ``, ``αυτωι`` and ``αὐτῷ`` agree)."""
    return gk_ortho(_adscript(_lunate(token)))


def _homograph_letters(core: str) -> bool:
    """Whether a word written without marks is in the letters of a function word and a content word
    (``_HOMOGRAPH_BARE``); lower-case ``δια`` is the preposition (``_LOWER_CASE_FUNCTION_BARE``)."""
    b = greek_bare(core)
    return b in _HOMOGRAPH_BARE and not (b in _LOWER_CASE_FUNCTION_BARE and core[:1].islower())


def _is_function_word(token: str) -> bool:
    """Whether a Greek word is a function word by its form, as ``compare.lexical_relation`` judges it
    (``lemmatize.is_greek_function_token``: the bare forms of ``lemmatize.GREEK_FUNCTION_FORMS``, the prepositions
    included; negations are content), not by its orthographic key, which also merges content words with function
    words (υἱοί, εἰμί, ἰδεῖν, δεῖ).  A content word with a function word's letters is not one: by its accent
    (``ἦν`` 'was', ``εἶ`` 'you are', ``ἕν`` 'one'; ``GREEK_FUNCTION_HOMOGRAPHS``), and, written without accent or
    breathing (an unaccented transcription's ``ην``, ``ει``, ``η``: ``_unmarked_homograph``), as a possible content
    word.  An elided word (``ἐπ’``, ``δ’``, ``τ’``, ``ἵν’``: a final apostrophe, which ``greek_tokens`` keeps) is
    judged by its form restored (``_ELIDED``); an elided negation (``οὐδ’``) and an elided content homograph
    (``ἄλλ’`` = ``ἄλλα`` 'other things', not ``ἀλλ’`` = ``ἀλλά``) are content.  A final iota written on the line
    after η or ω (iota adscript, as transcriptions write ``τῆι``, ``αυτωι``) is read as the iota subscript it
    stands for (``_adscript``): an unaccented ``ωι`` is ᾧ, an unaccented ``ηι`` may be ᾗ or ᾖ.  A lower-case
    unaccented ``δια`` is the preposition (``_homograph_letters``); a lunate sigma is read as σ.  The prefix rule's
    guard uses this form rule (``EnglishCheckContext.resolve_prefix``); the words the check leaves out of its
    comparison are ``_is_check_function_word``."""
    token = _lunate(token)
    core = token.rstrip(_APOSTROPHES)
    if core != token:
        bare = greek_bare(core)
        full = _ELIDED.get(bare, bare)
        if _has_greek_marks(core) and any(greek_bare(h) == full and h.startswith(greek_accented(core))
                                          for h in GREEK_FUNCTION_HOMOGRAPHS):
            return False                              # ἄλλ’ = ἄλλα 'other things' (ἀλλ’ = ἀλλά is one)
        return bool(bare) and (bare in GREEK_FUNCTION_FORMS or full in GREEK_FUNCTION_FORMS) \
            and bare not in GREEK_NEGATION_FORMS and full not in GREEK_NEGATION_FORMS
    read = _adscript(token)
    if read != token:                                 # iota adscript (τῆι = τῇ); greek_bare drops a subscript
        return is_greek_function_token(read) and (_has_greek_marks(read)
                                                  or greek_bare(read) not in _SUBSCRIPT_HOMOGRAPH_BARE)
    return is_greek_function_token(token) and (_has_greek_marks(token) or not _homograph_letters(token))


def _is_check_function_word(token: str) -> bool:
    """Whether the English check leaves a Greek word out of the words it compares: only when both rules call it a
    function word, this check's own list (``GREEK_FUNCTION_WORDS``, by orthographic key, as at 2bebbc3) and the form
    rule (``_is_function_word``).  A word written with iota adscript (``αυτωι``) is looked up as the subscript form it
    stands for (``αὐτῷ``).

    Against 2bebbc3's set (the list by key, with an exception for every word whose key was a negation's):
    - kept, as content words: the content words the key merged into the list (υἱοί, εἰμί, ἰδεῖν, δεῖ, ἦν 'was',
      εἶ 'you are', and an unaccented ην / ει / η, which may be either), the listed words that are not function
      forms (ὡσεί, ἤδη, δή, ἑαυτοῦ, and ἐκεῖνα, ἐκεῖναι, ἐκείναις, ἐκείνας, τινῶν, τισί(ν), which
      ``lemmatize.GREEK_FUNCTION_FORMS`` lacks), and the misspellings that only the key made function words (ημειν
      for ἡμῖν, σιν for σοί, δι for δεῖ): the resolver and the pairing of ``_compared_content`` take care of these;
    - left out, newly: μοι / μοί and οὗ, which 2bebbc3 compared only because their keys are those of μή and οὐ, and
      the words written with iota adscript (αυτωι, τωι, τουτωι, εκεινωι, ωι), whose keys were not the list's.
    Words outside the list stay content words as at 2bebbc3, the function forms among them included: the
    prepositions, ἔμπροσθεν, ἐνώπιον, ἰδού, ἀλλά, πλήν, ἕως, ὅπως ... (which of them count as function words for the
    English check is an owner decision, pending).  As at 2bebbc3, εἰς and ἐπί are left out: their keys are those
    of ἧς and ἐπεί."""
    return _is_function_word(token) and _pair_key(token) in _FUNCTION_ORTHO


def _unmarked_homograph(token: str) -> bool:
    """Whether a Greek word is written without accent, breathing or iota subscript (an unaccented transcription) in
    the letters of both a function word and a content word (``_HOMOGRAPH_BARE``: ην, ει, εισ, εν, η, ον ...; not a
    lower-case ``δια``), of a function word and a negation (``ου``: οὗ or οὐ), or, with iota adscript, ``ηι`` (ᾗ
    or ᾖ).  It may be either word, so the check never gives it a lemma
    (``EnglishCheckContext.resolve_with_method``)."""
    core = _lunate(token).rstrip(_APOSTROPHES)
    if not core or _has_greek_marks(core):
        return False
    read = _adscript(core)
    if read != core:
        return greek_bare(read) in _SUBSCRIPT_HOMOGRAPH_BARE
    return _homograph_letters(core) or greek_bare(core) in _NEGATION_HOMOGRAPH_BARE


def _content_tokens(text: str) -> List[Tuple[str, str]]:
    """(surface, ortho key) of the content words of a reading: every word but the function words of the check
    (``_is_check_function_word``)."""
    out = []
    for t in greek_tokens("" if _is_om(text) else text):
        k = _key(t)
        if not k or _is_check_function_word(t):
            continue
        out.append((t, k))
    return out


def _spelt_alike(kept: str, dropped: str) -> bool:
    """Whether a word that the check compares (``kept``) and a function word of the check on the other side
    (``dropped``) are one word written two ways: the same orthographic key (``_pair_key``: itacism, iota adscript,
    elision), not both accented (one is an unaccented transcription's spelling), and a negation only in its own
    letters (``ου`` and ``οὗ``, but ``μη`` is not ``μοι``, nor ``ουκ`` ``οὗ``)."""
    if _pair_key(kept) != _pair_key(dropped) or (_has_greek_marks(kept) and _has_greek_marks(dropped)):
        return False
    kb, db = (greek_bare(_lunate(w).rstrip(_APOSTROPHES)) for w in (kept, dropped))
    return kb == db or (kb not in GREEK_NEGATION_FORMS and db not in GREEK_NEGATION_FORMS)


#: Keys of ἐκ and ἐξ, one preposition (ἐξ before a vowel) in two spellings that ``gk_ortho`` keeps apart.
_EK_KEYS = frozenset({gk_ortho("ἐκ"), gk_ortho("ἐξ")})


def _ek_alike(a: str, b: str) -> bool:
    """Whether ``a`` and ``b`` are ἐκ and ἐξ, not both accented (an unaccented ``εξ`` may be ἕξ 'six' when alone;
    facing ἐκ it is the preposition), and neither the accented ἕξ."""
    ka, kb = _key(a), _key(b)
    if ka == kb or ka not in _EK_KEYS or kb not in _EK_KEYS or (_has_greek_marks(a) and _has_greek_marks(b)):
        return False
    return all(not _has_greek_marks(w) or greek_accented(w) not in GREEK_FUNCTION_HOMOGRAPHS for w in (a, b))


def _compared_content(adopted: str, reading: str) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """The content words (``_content_tokens``) of an adopted text and of a reading as ``lexical_diff`` and
    ``classify_unit`` compare them.  A content word is left out when the other side has a function word of the
    check that is the same word written two ways (``_spelt_alike``: ``εισ`` against ``εἰς``, ``η`` against ``ἡ``,
    ``ημειν`` against ``ἡμῖν``, ``ου`` against ``οὗ``, ``ηι`` against ``ᾗ``, ``δεῖ`` against an unaccented ``δι``),
    one for one, and only a function word that the first side does not have itself (``οἱ υἱοί`` against ``οι``
    still lacks υἱοί).  An unaccented ``εξ`` and ἐκ facing each other are left out together (``_ek_alike``).  A word
    facing no such word stays a content word; an unaccented homograph (``_unmarked_homograph``) among them is then
    a possible content word, which the check does not resolve."""
    def dropped(text: str) -> List[str]:
        return [t for t in greek_tokens("" if _is_om(text) else text) if _is_check_function_word(t)]

    def spare(mine: List[str], theirs: List[str]) -> List[str]:
        left = list(mine)                             # one side's function words the other side lacks
        for t in theirs:
            k = _pair_key(t)
            hit = next((i for i, u in enumerate(left) if _pair_key(u) == k), None)
            if hit is not None:
                del left[hit]
        return left

    def compared(tokens: List[Tuple[str, str]], other: List[str]) -> List[Tuple[str, str]]:
        out = []
        for t, k in tokens:
            hit = next((i for i, u in enumerate(other) if _spelt_alike(t, u)), None)
            if hit is not None:
                del other[hit]
                continue
            out.append((t, k))
        return out
    da, db = dropped(adopted), dropped(reading)
    ca = compared(_content_tokens(adopted), spare(db, da))
    cb = compared(_content_tokens(reading), spare(da, db))
    for i in range(len(ca) - 1, -1, -1):              # ἐκ / εξ
        j = next((j for j, (u, _k) in enumerate(cb) if _ek_alike(ca[i][0], u)), None)
        if j is not None:
            del ca[i], cb[j]
    return ca, cb


#: ortho keys at least this similar (difflib ratio) count as one word spelt two ways when the pack does
#: not tell them apart (manuscript spellings: καμηλου / καμελου, ικανοσ / κανοσ).  Heuristic.
SPELLING_SIMILARITY = 0.8


def _same_word(a: str, b: str, lid_a: Optional[int] = None, lid_b: Optional[int] = None) -> bool:
    if a == b:
        return True
    if lid_a is not None and lid_b is not None:
        return lid_a == lid_b
    cp = 0
    for x, y in zip(a, b):
        if x != y:
            break
        cp += 1
    if cp >= 4 and cp >= min(len(a), len(b)) - 3:
        return True
    return (min(len(a), len(b)) >= 4 and
            difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= SPELLING_SIMILARITY)


# ``reading_for_compare`` (a reading as compared: a transcription given with its expansion, ``θυ̅ (= θεοῦ)``, is
# compared expanded; the reading itself is reported verbatim) is ``lemmatize.reading_for_compare``, imported
# above, so that this check and ``compare`` read the same words; its expansion may hold parentheses (Mark 16:8).


def _rival_evidence(g_pack: Any, lemma_id: Optional[int]) -> bool:
    """True when a pack lemma may count as evidence in the rival heuristic (``RIVAL_IGNORED_POS`` /
    ``RIVAL_IGNORED_KEYS``)."""
    lem = g_pack.lemmas.get(lemma_id) if lemma_id is not None and g_pack.present else None
    if lem is None:
        return True
    if (lem.pos or "") in RIVAL_IGNORED_POS or lem.key in RIVAL_IGNORED_KEYS:
        return False
    return lem.pos != "NUM" and _greek_number_word(lem.lemma) is None     # numbers: number_mismatch


#: The three-way lexical relation of an adopted text and a variant (field contract shared with
#: ``compare.py`` and ``report.py``): ``same`` only when both resolved content-lemma sets are identical and no
#: content word is left unresolved (an unresolved word counts as matched only when the other side has the same
#: word after orthographic normalisation, ``gk_ortho``); ``different`` when the resolved sets differ (whatever
#: the unresolved words); ``undetermined`` otherwise (the sets agree so far, but an unresolved word could hide
#: a difference).  Spelling similarity (``SPELLING_SIMILARITY``) never decides sameness; it is only reported.
LEXICAL_SAME = "same"
LEXICAL_DIFFERENT = "different"
LEXICAL_UNDETERMINED = "undetermined"
LEXICAL_RELATIONS = (LEXICAL_SAME, LEXICAL_DIFFERENT, LEXICAL_UNDETERMINED)


def lexical_diff(ctx: EnglishCheckContext, adopted: str, reading: str, prefer: Iterable[int],
                 methods: Optional[Counter] = None) -> Dict[str, Any]:
    """The lexical relation of the content words of ``adopted`` and ``reading`` (``LEXICAL_RELATIONS``).

    The content words are ``_compared_content``'s (an unaccented ``εισ`` facing ``εἰς`` is that function word).
    Words with the same orthographic key (``gk_ortho``) pair off first and count as one word (resolved to the
    lemma either side resolved them to).  The relation is then read from the resolved lemma SETS of both sides
    and the unresolved words left over (see ``LEXICAL_SAME``).  Returns ``{relation, adopted_only,
    reading_only, unresolved_adopted, unresolved_reading, spelling_similar}``: ``*_only`` are the words whose
    lemma the other side lacks plus the unpaired unresolved words (lemma None), for the DRAFT note;
    ``spelling_similar`` lists unresolved pairs spelt alike (heuristic, ``SPELLING_SIMILARITY``; information
    only, never sameness).  ``methods`` (optional) counts how each word was resolved
    (``adopted:<method>`` / ``reading:<method>``)."""
    pref = list(prefer)

    def res(side: str, tokens: List[Tuple[str, str]]) -> List[List[Any]]:
        out = []
        for s, k in tokens:
            lid, how = ctx.resolve_with_method(s, pref)
            if methods is not None:
                methods["%s:%s" % (side, how)] += 1
            out.append([s, k, lid, False])            # surface, ortho key, lemma id, paired by spelling
        return out
    ca, cb = _compared_content(adopted, reading)
    a = res("adopted", ca)
    b = res("reading", cb)
    for x in a:                                       # orthographically identical words are one word
        for y in b:
            if not y[3] and y[1] == x[1]:
                lid = x[2] if x[2] is not None else y[2]
                x[2] = y[2] = lid
                x[3] = y[3] = True
                break
    sa = {x[2] for x in a if x[2] is not None}
    sb = {y[2] for y in b if y[2] is not None}
    ua = [x for x in a if x[2] is None and not x[3]]
    ub = [y for y in b if y[2] is None and not y[3]]
    if sa != sb:
        relation = LEXICAL_DIFFERENT
    elif ua or ub:
        relation = LEXICAL_UNDETERMINED
    else:
        relation = LEXICAL_SAME
    a_only = [x for x in a if not x[3] and (x[2] is None or x[2] not in sb)]
    b_only = [y for y in b if not y[3] and (y[2] is None or y[2] not in sa)]
    similar = [[x[0], y[0]] for x in ua for y in ub if _same_word(x[1], y[1])]
    g = ctx.greek

    def info(items):
        out = []
        for s, _k, lid, _p in items:
            lem = g.lemmas.get(lid) if (lid is not None and g.present) else None
            out.append({"word": s, "lemma_id": lid, "lemma": lem.lemma if lem else None,
                        "gloss": lemma_gloss(lem) if lem else None, "pos": lem.pos if lem else None})
        return out
    return {"relation": relation, "adopted_only": info(a_only), "reading_only": info(b_only),
            "unresolved_adopted": [x[0] for x in ua], "unresolved_reading": [y[0] for y in ub],
            "spelling_similar": similar}


def _diff_content(ctx: EnglishCheckContext, adopted: str, reading: str, prefer: Iterable[int],
                  methods: Optional[Counter] = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Content words only in the adopted text / only in the reading (``lexical_diff``)."""
    d = lexical_diff(ctx, adopted, reading, prefer, methods)
    return d["adopted_only"], d["reading_only"]


def _gloss_phrase(items: Sequence[Mapping[str, Any]]) -> str:
    gl = [str(i["gloss"]) for i in items if i.get("gloss")]
    return (" [gloss: %s]" % "; ".join(OrderedDict.fromkeys(gl))) if gl else ""


def draft_note(lemma: str, reading: str, sigla: Sequence[str], a_only: Sequence[Mapping[str, Any]],
               b_only: Sequence[Mapping[str, Any]], apparatus_only: Sequence[str] = ()) -> str:
    """DRAFT English apparatus note ('Some Greek witnesses read X (sigla) for Y')."""
    sig = ", ".join(sigla) or "unnamed witnesses"
    if apparatus_only:
        sig += "; apparatus-only: %s" % ", ".join(apparatus_only)
    lem = str(lemma or "").strip()
    rd = str(reading or "").strip()
    if _is_om(rd):
        return "DRAFT: Some Greek witnesses omit %s%s (%s)." % (lem, _gloss_phrase(a_only), sig)
    if _is_om(lem):
        return "DRAFT: Some Greek witnesses add %s%s (%s)." % (rd, _gloss_phrase(b_only), sig)
    return "DRAFT: Some Greek witnesses read %s%s (%s) for %s%s." % (rd, _gloss_phrase(b_only), sig, lem,
                                                                     _gloss_phrase(a_only))


# ---------------------------------------------------------------------------------------------------
# check_book
# ---------------------------------------------------------------------------------------------------

#: English words never taken as content words by the lexical check (function words, archaic pronouns and
#: auxiliaries of the Saints English, words a translation adds freely).
ENGLISH_FUNCTION_WORDS = frozenset("""
a an the and or but nor for so yet of in on at by to from with into onto upon over under through about after
before against among around between beyond during except toward towards within without unto lest till until
i me my mine myself we us our ours ourselves you your yours yourself yourselves thou thee thy thine thyself ye
he him his himself she her hers herself it its itself they them their theirs themselves one ones
who whom whose which what whatever whoever that this these those there here then than when whenever where
wherever while whither whence why how
is am are was were be been being art wast wert have has had hast hath having do does did dost doth didst done
doing shall shalt will wilt would should may might can could must ought not no nay yes yea all any some every
each none own such very also even just only again more most much many few other another both either neither
let behold lo oh now therefore thus indeed surely truly even also
""".split())


def _english_content_words(text: str, common_words: Set[str]) -> List[str]:
    """Lower-case content words of an English text, in order, once each (function words, words under 3
    letters and capitalised words never written in lower case in the book -- proper names -- left out)."""
    out: List[str] = []
    for m in re.finditer(r"[A-Za-z][A-Za-z’']*", _strip_brackets(text)):
        w = re.sub(r"[’']s$", "", m.group(0)).strip("’'")
        lw = w.lower()
        if len(lw) < 3 or lw in ENGLISH_FUNCTION_WORDS or lw in _GLOSS_STOP:
            continue
        if w[0].isupper() and lw not in common_words:
            continue
        out.append(lw)
    return _ordered_unique(out)


def _word_stems(word: str) -> Set[str]:
    out = {en_stem(word)}
    base = _EN_IRREGULAR.get(word.lower())
    if base:
        out.add(en_stem(base))
    return out


_FUNCTION_POS = frozenset({"PREP", "CONJ", "PART", "PRON", "ART", "DET", "PROPN", "INTERJ", "NUM"})


def lexical_base_items(ctx: EnglishCheckContext, slug: str, members: Sequence[Ref], e_text: str, g_text: str,
                       verse_lemmas: Iterable[int], records: Sequence[Any], grefs: Sequence[Ref],
                       common_words: Set[str] = frozenset(), use_apparatus: bool = True) -> Dict[str, Any]:
    """English content words that no gloss of the Studio Greek verse covers but a gloss of an alternative
    lemma does (rule ``LEXICAL_RULE``).  Returns ``{'items', 'hebrew_status', 'hebrew_refs',
    'apparatus_used'}``; each item ``{'english_word', 'matches': [{'lemma_id', 'lemma', 'gloss', 'gloss_word',
    'evidence': [...]}]}``.  Heuristic; the English words are local-only data (``redact_detail``)."""
    g = ctx.greek
    prefer = sorted(set(verse_lemmas))
    greek_set: Set[int] = set(prefer)
    for tok in greek_tokens(g_text):
        lid = ctx.resolve(tok, prefer)
        if lid is not None:
            greek_set.add(lid)
    covered_glosses: List[str] = []
    for lid in greek_set:
        lem = g.lemmas.get(lid)
        if lem is not None:
            covered_glosses.extend(gloss_words(lemma_gloss(lem)))
    candidates: Dict[int, List[Dict[str, Any]]] = {}

    def candidate(lid: Optional[int], evidence: Dict[str, Any]) -> None:
        if lid is None or lid in greek_set:
            return
        lem = g.lemmas.get(lid)
        if lem is None or (lem.pos or "") in _FUNCTION_POS or not lem.content:
            return
        candidates.setdefault(lid, []).append(evidence)

    apparatus_used = False
    if use_apparatus:
        for rec, ref in zip(records, grefs):
            for ui, unit in enumerate(thaw(rec.apparatus)):
                for var in unit.get("variants") or []:
                    reading = str(var.get("reading") or "")
                    apparatus_used = True
                    for s, _k in _content_tokens(reading_for_compare(reading)):
                        candidate(ctx.resolve(s, prefer), {"source": "studio_greek_apparatus", "greek_ref": list(ref),
                                                           "unit_index": ui, "reading": reading,
                                                           "witnesses": [str(x) for x in var.get("witnesses") or []]})
    hebrew_status = "not_applicable"
    hebrew_refs: List[List[int]] = []
    if len(members) != 1:
        hebrew_status = "not_used: the English unit or the Greek covers several Saints verses"
    else:
        c, v = members[0]
        hrow = mapping.saints_row(slug, c, v)["hebrew"]
        hp = ctx.pack.lang("hebrew")
        if hrow.status != STATUS_ALIGNED or hrow.cardinality != "1" or hrow.shared:
            hebrew_status = "not_used: Hebrew %s (%s), cardinality %s" % (hrow.status, hrow.reason, hrow.cardinality)
        elif not (hp.present and hp.postings_status == PRESENT):
            hebrew_status = "not_used: no Hebrew Concordance pack"
        elif ctx.bridge is None:
            hebrew_status = "not_used: no heb-grc bridge (%s)" % ctx.bridge_status.get("reason", "")
        else:
            hebrew_status = "used"
            hebrew_refs = [list(r) for r in hrow.refs]
            br = ctx.bridge
            for h in sorted(hp.verse_lemmas(slug, c, v)):
                hl = hp.lemmas.get(h)
                if hl is None or (hl.pos or "") in _FUNCTION_POS:
                    continue
                partners = br.partners("hebrew", h, "greek")
                if not partners or partners & greek_set:
                    continue            # the Greek renders this Hebrew word (or the bridge knows no partner)
                for p in sorted(partners):
                    candidate(p, {"source": "hebrew_via_bridge", "hebrew_lemma_id": h, "hebrew_lemma": hl.lemma,
                                  "hebrew_gloss": hl.gloss, "hebrew_refs": hebrew_refs})
    items: List[Dict[str, Any]] = []
    if candidates:
        for w in _english_content_words(e_text, set(common_words)):
            stems = _word_stems(w)
            if any(_stem_hit(gw, stems) for gw in covered_glosses):
                continue
            matches = []
            for lid in sorted(candidates):
                lem = g.lemmas.get(lid)
                hit = next((gw for gw in gloss_words(lemma_gloss(lem)) if en_stem(gw) in stems), None)
                if hit is not None:
                    matches.append({"lemma_id": lid, "lemma": lem.lemma, "gloss": lem.gloss, "gloss_word": hit,
                                    "evidence": candidates[lid]})
            if matches:
                items.append({"english_word": w, "matches": matches})
    return {"items": items, "hebrew_status": hebrew_status, "hebrew_refs": hebrew_refs,
            "apparatus_used": apparatus_used}


class _UF:
    def __init__(self) -> None:
        self.parent: Dict[Ref, Ref] = {}

    def find(self, x: Ref) -> Ref:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: Ref, b: Ref) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _ordered_unique(items: Iterable[Any]) -> List[Any]:
    return list(OrderedDict.fromkeys(items))


def check_book(ctx_or_paths: Any, book: str, english: Optional[Union[EnglishBook, str, Path]], *,
               chapters: Optional[Iterable[int]] = None, apparatus: bool = True,
               lexical_check: Optional[bool] = None) -> EnglishBookReport:
    """Check the Saints English of ``book`` against the Studio Greek critical text (see module docstring).

    ``ctx_or_paths``: an ``EnglishCheckContext``, anything with ``reader`` / ``pack`` attributes, a mapping
    ``{'exports_root', 'pack_dir', 'open_only'}``, a tuple ``(exports_root, pack_dir)`` or ``None``
    (committed exports and pack, open gate on).  ``english``: an ``EnglishBook``, a file / directory path
    (``load_english``) or ``None`` (English ``missing_data``).  ``chapters`` restricts the Saints chapters
    checked.  ``lexical_check``: compute ``base_difference_lexical`` (default: the context's
    ``lexical_check``, i.e. ``LEXICAL_CHECK_DEFAULT``).  Pure: returns a report, writes nothing (a lemmatizer
    or bridge cache is written only when the context was given a cache path).
    """
    ctx = EnglishCheckContext.coerce(ctx_or_paths)
    do_lexical = ctx.lexical_check if lexical_check is None else bool(lexical_check)
    slug = book_info(book).slug
    eb: Optional[EnglishBook]
    if english is None or isinstance(english, EnglishBook):
        eb = english
    else:
        try:
            eb = load_english(english, slug)
        except EnglishSourceMissing:
            eb = None
    if eb is not None and eb.book != slug:
        raise ValueError("English book %s given for %s" % (eb.book, slug))
    chap_filter = set(int(c) for c in chapters) if chapters is not None else None
    ct = critical_text_base(ctx, slug)
    bdiff = _base_difference(eb.stated_base if eb else None, ct, slug) if eb is not None else None
    tag = MappingProxyType(dict(bdiff)) if bdiff else None
    base_sigla = set((bdiff or {}).get("english_base_witness_sigla") or [])
    # words the English writes in lower case somewhere are common words, not names, when capitalised
    common_words = english_common_words(eb) if eb is not None else set()
    findings: List[Finding] = []

    def add(kind: str, saints: Sequence[Ref], labels: Sequence[str], grefs: Sequence[Ref], status: str,
            reason: str, method: str = RULE, **detail: Any) -> None:
        findings.append(Finding(kind, tuple(saints), tuple(labels), tuple(grefs), status, reason, method,
                                MappingProxyType(detail), tag))

    # --- Saints verses and their Greek -------------------------------------------------------------
    verses = [r for r in saints_verses(slug) if chap_filter is None or r[0] in chap_filter]
    by_anchor = eb.by_anchor() if eb is not None else {}
    units = list(eb.verses) if eb is not None else []
    unit_index = {id(u): i for i, u in enumerate(units)}
    greek: Dict[Ref, Any] = {}
    maps: Dict[Ref, Any] = {}
    for (c, v) in verses:
        row = mapping.saints_row(slug, c, v)
        maps[(c, v)] = row["greek"]
        greek[(c, v)] = mapping.row_texts(row, ctx.reader)["greek"]

    # --- groups -------------------------------------------------------------------------------------
    uf = _UF()
    for r in verses:
        uf.find(r)
    vset = set(verses)
    for u in units:
        anchors = [a for a in u.anchors if a in vset]
        for a in anchors[1:]:
            uf.union(anchors[0], a)
    ref_owner: Dict[Ref, Ref] = {}
    for r in verses:
        for gref in maps[r].refs:
            if gref in ref_owner:
                uf.union(ref_owner[gref], r)
            else:
                ref_owner[gref] = r
    groups: "OrderedDict[Ref, List[Ref]]" = OrderedDict()
    for r in verses:
        groups.setdefault(uf.find(r), []).append(r)
    group_id = {r: i for i, (root, members) in enumerate(groups.items()) for r in members}

    rows: List[VerseRow] = []
    for r in verses:
        m = maps[r]
        lt = greek[r]
        eu = by_anchor.get(r, [])
        rows.append(VerseRow(r, encode_anchor(slug, r[0], r[1]), tuple(u.label for u in eu),
                             any(len(u.anchors) > 1 for u in eu), lt.status, lt.reason, tuple(m.refs),
                             m.cardinality, m.status, m.reason, group_id[r]))

    # --- presence -----------------------------------------------------------------------------------
    english_status = PRESENT if eb is not None else STATUS_MISSING_DATA
    if eb is None:
        add("english_book_missing", verses[:1], (), (), STATUS_MISSING_DATA, "no_english_source",
            note="no Saints English file was given or found for this book")
    for r in verses:
        m = maps[r]
        lt = greek[r]
        eu = by_anchor.get(r, [])
        labels = [u.label for u in eu]
        gpresent = lt.status not in (STATUS_MISSING_DATA, STATUS_MISSING_MATERIAL)
        mapping_info = {"mapping_status": m.status, "mapping_reason": m.reason, "cardinality": m.cardinality,
                        "shared": [{"ref": list(k), "targets": [list(t) for t in ts]} for k, ts in m.shared.items()],
                        "notes": list(m.notes)}
        if eu and not gpresent:
            add("english_without_studio_greek", [r], labels, m.refs, lt.status, lt.reason, **mapping_info)
        elif eb is not None and not eu and gpresent:
            add("studio_greek_without_english", [r], (), m.refs, STATUS_MISSING_MATERIAL,
                "english_has_no_unit_for_this_saints_verse", greek_status=lt.status, **mapping_info)
        elif eb is not None and not eu and not gpresent:
            add("saints_verse_without_text", [r], (), m.refs, lt.status, lt.reason,
                english="no unit", **mapping_info)
    for u in units:
        mp = u.mapping
        if not mp.anchors:
            if chap_filter is not None and u.heading_chapter is not None and u.heading_chapter not in chap_filter:
                continue
            status = STATUS_MISSING_DATA if mp.reason == "outside_saints_numbering" else STATUS_MISSING_MATERIAL
            hint = {"unnumbered_prologue": "Studio Greek Sir 1:1 holds the Prologue followed by Saints 1:1; the "
                                           "Prologue part has no Saints verse",
                    "outside_saints_numbering": "the Studio Greek has no Susanna / Bel and the Dragon",
                    "unnumbered_preface": "no Theodotion counterpart (the Old Greek's preface to Daniel 5)"}.get(mp.reason, "")
            add("english_unit_without_saints_anchor", (), [u.label], (), status, mp.reason,
                section=mp.section, unplaced=[list(x) for x in mp.unplaced], studio_greek=hint,
                notes=list(mp.notes))
            continue
        if chap_filter is not None and not any(a[0] in chap_filter for a in mp.anchors):
            continue
        if len(mp.anchors) > 1:
            add("english_unit_spans_several_saints_verses", mp.anchors, [u.label], (), STATUS_UNCERTAIN,
                mp.reason, targets=[list(a) for a in mp.anchors], kind_of_label=mp.kind, notes=list(mp.notes))
        if mp.kind == "subverse":
            add("english_label_folded", mp.anchors, [u.label], (), STATUS_ALIGNED, mp.reason,
                subverse=mp.subverse, base_verse=list(mp.anchors[0]))
        if mp.alt_refs:
            add("english_second_numbering_kept", mp.anchors, [u.label], (), STATUS_ALIGNED,
                "compound_label_second_part_not_anchored", alt_refs=list(mp.alt_refs), notes=list(mp.notes))
        if mp.unplaced and mp.anchors:
            add("english_label_part_without_saints_verse", mp.anchors, [u.label], (), STATUS_UNCERTAIN,
                "label_part_not_in_saints_numbering", unplaced=[list(x) for x in mp.unplaced])
    # with the reader: verses a newer local export holds beyond the pinned versification are reported too
    for uv in mapping.unmapped_source_verses("greek", slug, reader=ctx.reader):
        if chap_filter is not None and uv.ref[0] not in chap_filter:
            continue
        ustatus, ureason, unotes = uv.status, uv.reason, tuple(uv.notes)
        if uv.kind == mapping.KIND_PROLOGUE:
            # the Prologue part of Sir 1:1: as compare.py's source-only row (mapping.source_only_text), i.e.
            # uncertain_alignment / source_verse_holds_prologue when the export text does not split exactly
            _t, ustatus, ureason, unotes = mapping.source_only_text(uv, ctx.reader.verse("greek", slug, uv.ref[0],
                                                                                         uv.ref[1]))
        add("studio_greek_source_verse_without_saints_anchor", [uv.after_saints] if uv.after_saints != (0, 0) else (),
            (), [uv.ref], ustatus, ureason, source_kind=uv.kind, after_saints=list(uv.after_saints),
            extra_site_anchor=list(uv.extra_site_anchor) if uv.extra_site_anchor else None,
            **({"notes": list(unotes)} if uv.kind == mapping.KIND_PROLOGUE else {}))

    # --- content checks per group ---------------------------------------------------------------------
    stats = Counter()
    methods: Counter = Counter()
    g_pack = ctx.greek
    pack_ok = g_pack.present and g_pack.postings_status == PRESENT
    number_state = ctx.number_status
    number_impl = ("Greek: %s (%s); English: english_numbers (local: compare.py has no English extractor)"
                   % (number_state.get("greek"), number_state.get("reason")))
    lexical_items = 0
    for root, members in groups.items():
        eus = sorted({id(u): u for r in members for u in by_anchor.get(r, [])}.values(), key=lambda u: unit_index[id(u)])
        lookups = []
        seen_refs: Set[Ref] = set()
        for r in members:
            for lk in greek[r].lookups:
                key = (lk.chapter, lk.verse)
                if lk.status == PRESENT and key not in seen_refs:
                    seen_refs.add(key)
                    lookups.append(lk)
        if not eus or not lookups:
            continue
        labels = [u.label for u in eus]
        grefs = [(lk.chapter, lk.verse) for lk in lookups]
        # a partial source verse (mapping.PARTIAL_SOURCES: Sir 1:1 = Prologue + 1:1) whose export text did not split
        # exactly: the Greek is the whole source verse, longer than the group, so no content check is computed (as
        # compare.py leaves numbers, length and lexical findings undetermined for a 'shared_span' text)
        unsplit = [(ref, p) for r in members for ref, p in (getattr(greek[r], "parts", None) or {}).items()
                   if p.get("split") != "exact"]
        if unsplit:
            stats["groups_content_undetermined"] += 1
            add("content_checks_undetermined", members, labels, grefs, STATUS_UNCERTAIN,
                "partial_source_split_not_exact", RULE,
                partial_refs=[list(ref) for ref, _p in unsplit],
                note="Greek %s holds the %s followed by Saints %s, and the split marker %r was not found exactly "
                     "once after some %s text (mapping.row_texts): the Greek text is the whole source verse, so "
                     "the bracket, Diapsalma, number, name, lexical and apparatus checks are not computed for this "
                     "group" % (", ".join(cv(ref) for ref, _p in unsplit), unsplit[0][1].get("left_out"),
                                ", ".join(cv(r) for r in members), unsplit[0][1].get("marker"),
                                unsplit[0][1].get("left_out")))
            continue
        stats["groups_compared"] += 1
        uncertain = (any(greek[r].status == STATUS_UNCERTAIN for r in members) or len(members) > 1
                     or any(len(u.anchors) > 1 for u in eus))
        gstatus = STATUS_UNCERTAIN if uncertain else STATUS_ALIGNED
        e_text = " ".join(u.text for u in eus)
        g_text = " ".join(lk.text for lk in lookups)
        records = [lk.record for lk in lookups if lk.record is not None]
        lemma_ids: Set[int] = set()
        if pack_ok:
            for r in members:
                lemma_ids |= set(g_pack.verse_lemmas(slug, r[0], r[1]))
        stems = english_stems(e_text)
        if any(u.diapsalma for u in eus):
            stems |= {en_stem("pause"), "diapsalma"}      # διάψαλμα, glossed 'a pause'

        # brackets
        e_br = [u.label for u in eus if u.bracket]
        g_br = [cv(ref) for ref, rec in zip(grefs, records) if rec.bracketed or rec.has_bracketed_text]
        if e_br or g_br:
            reason = "both" if (e_br and g_br) else ("english_only" if e_br else "greek_only")
            add("bracketed_text", members, labels, grefs, gstatus, reason,
                english_bracketed=e_br, greek_bracketed=g_br,
                english_whole=[u.label for u in eus if u.bracket == "whole"],
                greek_whole=[cv(ref) for ref, rec in zip(grefs, records) if rec.bracketed])

        # diapsalma
        e_dia = any(u.diapsalma for u in eus)
        g_dia = any(gk_light(t).startswith("διαψαλμ") for t in greek_tokens(g_text))
        if e_dia != g_dia:
            add("diapsalma_mismatch", members, labels, grefs, gstatus,
                "english_only" if e_dia else "greek_only", english=e_dia, greek=g_dia)

        # numbers (Greek: compare.extract_numbers through the lemmatizer, or the local stem table)
        en_nums = english_numbers(e_text)
        gk_nums = ctx.greek_number_items(g_text, sorted(lemma_ids) if lemma_ids else None)
        cmpn = compare_numbers(en_nums, gk_nums)
        stats["groups_with_numbers"] += 1 if (cmpn["english"] or cmpn["greek"]) else 0
        if not cmpn["agree"]:
            in_app = []
            for item in cmpn["english_only"]:
                for rec, ref in zip(records, grefs):
                    for unit in thaw(rec.apparatus):
                        for var in unit.get("variants") or []:
                            rd_nums = ctx.greek_number_items(reading_for_compare(str(var.get("reading") or "")))
                            vals = [n.value for n in rd_nums] + [a for n in rd_nums for a in n.atoms]
                            if item["value"] in vals:
                                in_app.append({"value": item["value"], "greek_ref": list(ref),
                                               "reading": var.get("reading"), "witnesses": list(var.get("witnesses") or [])})
            add("number_mismatch", members, labels, grefs, gstatus,
                "english_only" if cmpn["english_only"] and not cmpn["greek_only"] else
                ("greek_only" if cmpn["greek_only"] and not cmpn["english_only"] else "both_sides"),
                HEURISTIC, english_only=cmpn["english_only"], greek_only=cmpn["greek_only"],
                english_numbers=cmpn["english"], greek_numbers=cmpn["greek"], found_in_apparatus=in_app,
                implementation=number_impl)

        # names
        if pack_ok:
            gnames = []
            for lid in sorted(lemma_ids):
                lem = g_pack.lemmas.get(lid)
                if lem is not None and lem.pos == "PROPN":
                    gnames.append(lem)
            enames = english_names(e_text)
            matched = []
            e_unmatched = []
            g_used: Set[int] = set()
            for name, initial in _ordered_unique(enames):
                best = (0.0, None)
                for lem in gnames:
                    glosses = [x.strip() for x in re.split(r"[;,/]", lem.gloss or "") if x.strip()]
                    sc = 1.0 if any(name.lower() == x.lower() for x in glosses) else max(
                        [name_similarity(name, lem.translit or lem.lemma)] +
                        [name_similarity(name, x) for x in glosses])
                    if sc > best[0]:
                        best = (sc, lem)
                if best[1] is not None and best[0] >= NAME_THRESHOLD:
                    matched.append({"english": name, "greek": best[1].lemma, "score": round(best[0], 3)})
                    g_used.add(best[1].id)
                elif not initial and name.lower() not in common_words:
                    e_unmatched.append(name)
            g_unmatched = []
            for lem in gnames:
                if lem.id in g_used:
                    continue
                glosses = [x.strip() for x in re.split(r"[;,/]", lem.gloss or "") if x.strip()]
                sc = max([0.0] + [name_similarity(n, lem.translit or lem.lemma) for n, _i in enames] +
                         [name_similarity(n, x) for n, _i in enames for x in glosses] +
                         [1.0 for x in glosses if len(x) >= 3 and
                          re.search(r"\b%s\b" % re.escape(x), e_text, re.I)])
                if sc < NAME_THRESHOLD:
                    g_unmatched.append({"lemma": lem.lemma, "gloss": lem.gloss, "translit": lem.translit})
            e_unmatched = _ordered_unique(e_unmatched)
            if e_unmatched or g_unmatched:
                add("name_unmatched", members, labels, grefs, gstatus,
                    "both_sides" if (e_unmatched and g_unmatched) else ("english_only" if e_unmatched else "greek_only"),
                    HEURISTIC, english_only=e_unmatched, greek_only=g_unmatched, matched=matched,
                    threshold=NAME_THRESHOLD)

        # gloss coverage of the verse (statistic used by the rival-omission rule)
        verse_gloss_hits = 0
        verse_glossed = 0
        gloss_owner: Dict[str, Set[int]] = {}
        for lid in lemma_ids:
            lem = g_pack.lemmas.get(lid)
            if lem is None:
                continue
            words = gloss_words(lemma_gloss(lem))
            for w in words:
                gloss_owner.setdefault(en_stem(w), set()).add(lid)
            if words:
                verse_glossed += 1
                if gloss_hits(lemma_gloss(lem), stems):
                    verse_gloss_hits += 1
        coverage = (verse_gloss_hits / verse_glossed) if verse_glossed else None

        # English word that only an alternative lemma (apparatus reading / Hebrew via bridge) glosses
        if do_lexical and pack_ok:
            lex = lexical_base_items(ctx, slug, members, e_text, g_text, lemma_ids, records, grefs,
                                     common_words, use_apparatus=apparatus)
            stats["lexical_groups_checked"] += 1
            if lex["hebrew_status"] == "used":
                stats["lexical_groups_with_hebrew"] += 1
            if lex["items"]:
                lexical_items += len(lex["items"])
                stats["lexical_flags"] += 1
                add("base_difference_lexical", members, labels, grefs, gstatus,
                    "english_word_glossed_only_by_an_alternative_lemma", HEURISTIC, items=lex["items"],
                    hebrew_status=lex["hebrew_status"], hebrew_refs=lex["hebrew_refs"],
                    apparatus_used=lex["apparatus_used"], rule_text=LEXICAL_RULE)

        # apparatus
        if not apparatus:
            continue
        for rec, ref in zip(records, grefs):
            app_only_sigla = set()
            ch = ctx.reader.chapter("greek", slug, ref[0])
            if ch.present:
                app_only_sigla = {w.siglum for w in ch.apparatus_witnesses}
            for ui, unit in enumerate(thaw(rec.apparatus)):
                lemma = str(unit.get("lemma") or "")
                for var in unit.get("variants") or []:
                    reading = str(var.get("reading") or "")
                    compared = reading_for_compare(reading)
                    sigla = [str(s) for s in var.get("witnesses") or []]
                    stats["apparatus_variants"] += 1
                    cls = classify_unit(lemma, compared)
                    stats["apparatus_" + cls] += 1
                    if cls != "content":
                        continue
                    lx = lexical_diff(ctx, lemma, compared, lemma_ids, methods)
                    relation = lx["relation"]
                    a_only, b_only = lx["adopted_only"], lx["reading_only"]
                    stats["apparatus_lexical_" + relation] += 1
                    if relation == LEXICAL_SAME:
                        stats["apparatus_same_lemmas"] += 1
                        continue
                    app_only = [s for s in sigla if s in app_only_sigla]
                    singular = len(sigla) == 1 and sigla[0] in app_only_sigla
                    note = draft_note(lemma, reading, sigla, a_only, b_only, app_only)
                    common = dict(unit_index=ui, lemma=lemma, reading=reading, witnesses=sigla,
                                  lemma_witnesses=[str(s) for s in unit.get("lemma_witnesses") or []],
                                  apparatus_only_witnesses=app_only, variant_type=unit.get("variant_type") or "",
                                  singular_apparatus_witness=singular, lexical_relation=relation,
                                  adopted_only=a_only, reading_only=b_only,
                                  unresolved_adopted=lx["unresolved_adopted"],
                                  unresolved_reading=lx["unresolved_reading"],
                                  spelling_similar=lx["spelling_similar"], draft_note=note)
                    if relation == LEXICAL_UNDETERMINED:
                        # the resolved lemmas agree but an unresolved word could hide a difference: reported
                        # as undetermined, never as 'same lemmas' and never as a translation impact
                        stats["apparatus_translation_impact_undetermined"] += 1
                        add("apparatus_impact_undetermined", members, labels, [ref], gstatus,
                            "unresolved_content_words", RULE, **common)
                        continue
                    stats["apparatus_translation_impact"] += 1
                    if singular:
                        stats["apparatus_translation_impact_singular"] += 1
                    add("apparatus_translation_impact", members, labels, [ref], gstatus, "content_lemma_differs",
                        RULE, **common)
                    # rival heuristic
                    # adopted words count only when their lemma is filed under the verse in the pack (a
                    # prefix guess outside the verse's lemmas is not trusted: γενέσθαι is not γένεσις)
                    # prepositions, particles and the copula εἰμί are no evidence either way: English adds,
                    # drops and varies them freely (measured: with the statistical lemmatizer resolving them
                    # they gave 60 of 263 new flags on the 14 sample books, nearly all spurious)
                    a_hits = {i["lemma_id"]: gloss_hits(i["gloss"], stems) for i in a_only
                              if i.get("gloss") and gloss_words(i["gloss"]) and i["lemma_id"] in lemma_ids
                              and _rival_evidence(g_pack, i["lemma_id"])}
                    b_hits = {}
                    for i in b_only:
                        # a rival word whose lemma the adopted verse already has (a word moved, or said
                        # twice) is no evidence: the English can be rendering the adopted occurrence
                        if not i.get("gloss") or i["lemma_id"] in lemma_ids or not _rival_evidence(g_pack, i["lemma_id"]):
                            continue
                        hits = [w for w in gloss_hits(i["gloss"], stems)
                                if not (gloss_owner.get(en_stem(w), set()) - {i["lemma_id"]})]
                        if hits:
                            b_hits[i["lemma_id"]] = hits
                    a_any = any(h for h in a_hits.values())
                    base_wit = bool(base_sigla.intersection(sigla))
                    rule = None
                    if b_hits and not a_any and (a_hits or not _content_tokens(lemma)):
                        rule = "rival_gloss_in_english"
                    elif (_is_om(reading) and a_hits and not a_any and coverage is not None
                          and coverage >= RIVAL_OMISSION_MIN_COVERAGE):
                        rule = "rival_omission"
                    if rule and singular and not base_wit:
                        # one manuscript's own reading (apparatus-only) is not a plausible English base
                        stats["rival_skipped_singular"] += 1
                        rule = None
                    if rule:
                        stats["rival_flags"] += 1
                        add("english_may_follow_rival_reading", members, labels, [ref], gstatus, rule, HEURISTIC,
                            unit_index=ui, lemma=lemma, reading=reading, witnesses=sigla,
                            apparatus_only_witnesses=app_only, singular_apparatus_witness=singular,
                            english_base_witness_reads=base_wit,
                            rival_gloss_hits={str(k): v for k, v in b_hits.items()},
                            adopted_glosses=[i.get("gloss") for i in a_only if i.get("gloss")],
                            verse_gloss_coverage=None if coverage is None else round(coverage, 3),
                            rule_text=RIVAL_RULE % int(RIVAL_OMISSION_MIN_COVERAGE * 100), draft_note=note)

    summary = _summary(slug, eb, verses, rows, findings, stats, pack_ok)
    summary["resolver"] = {
        "lemmatizer": ctx.lemmatizer_report,          # no cache state (built / loaded / given, cache name)
        "prefix_fallback": ctx.prefix_fallback if ctx.statistical is not None else None,
        "words_by_method": dict(sorted(methods.items())),
        "note": "content words of the adopted text and of each content variant, counted once per variant "
                "compared (resolve_with_method)"}
    summary["numbers"] = {"greek": number_state.get("greek"), "reason": number_state.get("reason"),
                          "english": "english_numbers", "label": HEURISTIC}
    summary["lexical_check"] = {"enabled": bool(do_lexical and pack_ok), "requested": bool(do_lexical),
                                "default": LEXICAL_CHECK_DEFAULT, "flags": stats.get("lexical_flags", 0),
                                "english_words": lexical_items,
                                "groups_checked": stats.get("lexical_groups_checked", 0),
                                "groups_with_hebrew": stats.get("lexical_groups_with_hebrew", 0),
                                "bridge": ctx.bridge_report if do_lexical and pack_ok else None,
                                "label": HEURISTIC}
    return EnglishBookReport(slug, eb, english_status, MappingProxyType(ct), tag, tuple(rows), tuple(findings),
                             MappingProxyType(summary), ctx.open_only)


def _summary(slug: str, eb: Optional[EnglishBook], verses: Sequence[Ref], rows: Sequence[VerseRow],
             findings: Sequence[Finding], stats: Counter, pack_ok: bool) -> Dict[str, Any]:
    units = list(eb.verses) if eb is not None else []
    kinds = Counter(u.mapping.kind for u in units)
    by_kind = Counter(f.kind for f in findings)
    by_status: Dict[str, Counter] = {}
    for f in findings:
        by_status.setdefault(f.kind, Counter())[f.status] += 1
    return {
        "book": slug,
        "english_units": len(units),
        "english_units_by_label_kind": dict(sorted(kinds.items())),
        "english_units_unanchored": sum(1 for u in units if not u.anchors),
        "english_bracketed_units": sum(1 for u in units if u.bracket),
        "english_diapsalma_units": sum(1 for u in units if u.diapsalma),
        "english_stated_base": (eb.stated_base or {}).get("label") if eb is not None and eb.stated_base else None,
        "saints_verses_checked": len(verses),
        "saints_verses_with_english": sum(1 for r in rows if r.english_labels),
        "saints_verses_with_studio_greek": sum(1 for r in rows if r.greek_status not in
                                               (STATUS_MISSING_DATA, STATUS_MISSING_MATERIAL)),
        "groups_compared": stats.get("groups_compared", 0),
        # groups left out of the content checks: a partial source verse whose export text did not split exactly
        "groups_content_undetermined": stats.get("groups_content_undetermined", 0),
        "findings_by_kind": dict(sorted(by_kind.items())),
        "findings_by_kind_and_status": {k: dict(sorted(v.items())) for k, v in sorted(by_status.items())},
        "apparatus": {k[len("apparatus_"):]: v for k, v in sorted(stats.items()) if k.startswith("apparatus_")},
        "rival_flags": stats.get("rival_flags", 0),
        "pack_used": pack_ok,
        "measured_on": "this call's inputs (English source %s, sha256 %s; exports root and pack of the context)"
                       % ((eb.source_name, eb.sha256) if eb is not None else ("none", "-")),
    }


def summary_counts(report: EnglishBookReport) -> Dict[str, Any]:
    """The report's summary as plain data."""
    return _plain(report.summary)


def check_dir(ctx_or_paths: Any, source: Optional[Union[str, Path]] = None, books: Optional[Iterable[str]] = None,
              **kw: Any) -> Dict[str, EnglishBookReport]:
    """``check_book`` for every book with an English file under ``source`` (default the env dir).  Books
    without a file are left out (say so in the caller's summary)."""
    ctx = EnglishCheckContext.coerce(ctx_or_paths)
    from .refs import books as all_books
    src = Path(source) if source is not None else default_english_dir()
    if src is None:
        raise EnglishSourceMissing("no English source given and %s is not set" % ENV_ENGLISH_DIR)
    slugs = [book_info(b).slug for b in books] if books is not None else [b.slug for b in all_books()]
    out: Dict[str, EnglishBookReport] = {}
    for slug in slugs:
        path = find_english_file(src, slug)
        if path is None:
            continue
        out[slug] = check_book(ctx, slug, load_english(path, slug), **kw)
    return out


__all__ = [
    "ENV_ENGLISH_DIR", "ENV_ENGLISH_OPEN", "SOURCES_PATH", "LABEL", "HEURISTIC", "RULE", "NAME_THRESHOLD",
    "RIVAL_RULE", "BASE_RAHLFS", "BASE_OG_DANIEL", "BASE_NA28", "BASE_LABELS", "SECTION_SUSANNA", "SECTION_BEL",
    "SECTION_PROLOGUE", "detect_stated_base", "pinned_sources", "pinned_file", "pinned_url", "git_blob_sha1",
    "fetch_english", "LabelMapping", "map_label", "is_label", "label_from_id", "EnglishVerse", "EnglishBook",
    "parse_txt", "parse_verses_json", "find_english_file", "load_english", "EnglishSourceMissing",
    "default_english_dir", "gk_light", "gk_ortho", "greek_tokens", "NumberItem", "greek_numbers",
    "english_numbers", "compare_numbers", "english_names", "name_key", "name_similarity", "en_stem",
    "english_stems", "gloss_words", "gloss_hits", "EnglishCheckContext", "Finding", "VerseRow",
    "EnglishBookReport", "critical_text_base", "classify_unit", "draft_note", "check_book", "summary_counts",
    "check_dir", "DISTRIBUTION_OPEN", "DISTRIBUTION_LOCAL", "SPELLING_SIMILARITY", "WEAK_NUMBER_KINDS",
    "EXTRA_GLOSSES", "lemma_gloss", "reading_for_compare", "english_base_witnesses", "english_common_words",
    "LEXICAL_SAME", "LEXICAL_DIFFERENT", "LEXICAL_UNDETERMINED", "LEXICAL_RELATIONS", "lexical_diff",
    "USED_STATES", "STATUS_USED",
]
