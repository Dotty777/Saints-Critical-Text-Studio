"""Read-only loader of the committed chapter exports of the three critical texts.

Layout read (one JSON file per chapter, written by ``studio.exporter.export_chapter_files``)::

    <root>/Saints-Greek-Critical-Text/<division>/<NN_Book>/<NN_Book>_<CC>_Critical_Text.json
    <root>/Saints-Hebrew-Critical-Text/...
    <root>/Saints-Latin-Critical-Text/...

``<root>`` defaults to the repository (the folder holding ``studio/``); the ``root`` argument or the
environment variable ``CTS_TRILINGUAL_EXPORTS_ROOT`` override it.  The default deliberately does not
follow ``CTS_OUTPUT_ROOT``: that variable points the Studio's *writers* elsewhere (the test suite sets it
to a temporary folder), while this layer only ever *reads* the committed exports.

Files are found by the book's canonical order number in the file name and the chapter number parsed as
an integer, so the chapter's zero padding does not matter (Psalms has ``_01_`` ... ``_99_`` and then
``_100_`` ... ``_151_``).  Each file's own ``book_slug`` and ``chapter`` must agree with the request or
the file is not used.  The verse numbers are the source-native numbers of each language (Studio Greek /
MT / Sixto-Clementine), the same numbering ``studio.lexica.versification`` maps from; on 4 Dec 2026
(commit 8cba0d5) the verse sets of all 1,291 Greek, 929 Hebrew and 1,298 Latin chapter files equal that
module's inventories exactly.

Two kinds of absence are kept apart (build spec §5):

* ``missing_data``: there is no export file for the chapter (or the language has no such book, or the
  file cannot be read, or it lies under a local-only path and the reader is in open mode);
* ``missing_material``: the chapter file exists but has no such verse (or the verse's text is empty).

Licence gate.  ``open_only=True`` (the default, for anything that may be committed or published)
removes every local-only witness from the records before they leave this module:

* the Tier-5 / NonCommercial sigla known to the exporter (``studio.exporter.KNOWN_TIER5_SIGLA`` and its
  ``is_tier5_witness`` metadata test) — the same scrub helpers the exporter uses for public files
  (``scrub_chapter_for_open_export`` to compute the excluded set, ``scrub_verse_for_open_export`` per
  verse);
* in addition, stricter than the exporter: witnesses whose licence is empty/unknown or NoDerivatives, and
  sigla that occur in readings or apparatus units without being described in the chapter's witness lists
  (licence unknown).  Group labels such as ``all other witnesses`` are not sigla and are kept;
* free-text fields the exporter's verse scrub does not cover (``rationale``, apparatus unit ``note``,
  ``versification_notes``) are blanked / dropped when they name an excluded siglum;
* a file under a path containing ``05_Tier5``, ``Quarantined`` or ``.local-nc-only`` is local-only as a
  whole and is treated as absent (``missing_data``) in open mode.

With ``open_only=False`` everything is returned and every witness carries its ``distribution``
(``open`` / ``local_only``) so a local report can label it.

Known local-only witnesses are recognised by siglum after Unicode (NFC) and whitespace normalisation, so a
re-spelt copy of a ``KNOWN_TIER5_SIGLA`` entry is not let through.  Anything derived from the Codex Sinaiticus
Project (siglum containing ``CSP``, e.g. ``א (01) [CSP-OT]``, or a title naming the Codex Sinaiticus Project;
CC BY-NC-SA) is local-only whatever licence its metadata claims: never open by default.

Books outside the 70-book canon.  Newer local exports can hold books this checkout's catalogue does not know
(on 5 Dec 2026 the owner's local Studio had Tobit).  Files are identified by the book NAME in the file name
(``31_Daniel_03_...`` -> ``daniel``), the order number only as a fallback, and a folder whose name is no canon
book is identified by the ``book_slug`` its first file declares.  A non-canon book is never mixed into a canon
book: ``books_available`` lists canon books only, ``extra_books`` the others, and ``chapter(lang, 'tobit', 1)``
reads such a file (``canon=False``) when it exists -- ``missing_data`` / ``book_not_in_studio`` only when the
export lacks it.  ``verse_inventory`` gives the verse numbers an export actually holds (used by ``mapping`` to
list verses its pinned versification does not know).

Portable provenance.  Every path a record carries (``ChapterExport.path``, ``VerseRecord.source``,
``VerseLookup.path``, problem notes, ``info()``) is relative to the exports root with ``/`` separators; error
details never quote an absolute path; the root itself is described by ``portable_location`` (``.`` for the
repository, a relative path inside it, else the label ``<external>``).

Records handed out are immutable (mappings are ``MappingProxyType``, lists are tuples) because chapters
are shared through an LRU cache; ``thaw`` / ``to_dict`` give plain JSON-ready copies.  Nothing is ever
written.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from .. import catalog
from .refs import (
    LANGS,
    PRESENT,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    book as book_info,
    norm_lang,
)

ENV_EXPORTS_ROOT = "CTS_TRILINGUAL_EXPORTS_ROOT"

EXPORT_DIRS: Dict[str, str] = {
    "greek": "Saints-Greek-Critical-Text",
    "hebrew": "Saints-Hebrew-Critical-Text",
    "latin": "Saints-Latin-Critical-Text",
}

#: Path fragments that make a file local-only regardless of what it says about itself.
LOCAL_ONLY_PATH_MARKERS: Tuple[str, ...] = ("05_Tier5", "Quarantined", ".local-nc-only")

#: Labels that appear where sigla stand but name a group, not a witness (Romans 14:24-26 apparatus).
PSEUDO_SIGLA = frozenset({"all other witnesses"})

DISTRIBUTION_OPEN = "open"
DISTRIBUTION_LOCAL = "local_only"

_FILE_RE = re.compile(r"^(?P<order>\d{2,3})_(?P<name>.+)_(?P<chapter>\d{1,3})_Critical_Text\.json$")
_NON_OPEN_RE = re.compile(
    r"(?:\bby[- ]nc\b|\bnc[- ](?:sa|nd)\b|\bby[- ]nd\b|\bnon[- ]?commercial\b|\bnoderiv|\bstudy[- ]only\b"
    r"|\bcopyrighted\b|\ball rights reserved\b|\bproprietary\b|\bunknown\b)",
    re.IGNORECASE,
)
_OPEN_RE = re.compile(
    r"(?:public domain|\bcc0\b|\bcc[ -]?by(?:-sa)?\b|\bgpl|\blgpl|\bmit\b|\bunlicense\b|\bapache\b|\bbsd\b"
    r"|\bmpl\b|\bodbl\b|\bopen government licen[cs]e\b)",
    re.IGNORECASE,
)


#: Sigla / titles of witnesses derived from the Codex Sinaiticus Project (CC BY-NC-SA): local-only whatever
#: their metadata says (``א (01) [CSP-OT]`` is also in ``KNOWN_TIER5_SIGLA``; this catches re-spelt copies).
_CSP_SIGLUM_RE = re.compile(r"(?<![A-Za-z])CSP(?![A-Za-z])")
_CSP_TITLE_RE = re.compile(r"codex\s+sinaiticus\s+project", re.IGNORECASE)

#: Label of an exports root / pack folder outside the repository (its absolute path is never serialised).
EXTERNAL_LOCATION = "<external>"


def default_exports_root() -> Path:
    """``$CTS_TRILINGUAL_EXPORTS_ROOT`` when set, else the repository folder (read at call time)."""
    env = os.environ.get(ENV_EXPORTS_ROOT)
    return Path(env) if env else Path(catalog.STUDIO_ROOT)


def portable_location(path: Any, base: Any = None) -> str:
    """A serialisable description of a folder: ``'.'`` for ``base`` itself (default: the repository folder),
    the relative path with ``/`` separators for a folder inside it, else ``'<external>'`` (an absolute path, a
    drive letter or a user name never leaves this function)."""
    base_path = Path(base) if base is not None else Path(catalog.STUDIO_ROOT)
    try:
        p = os.path.normcase(os.path.abspath(str(path)))
        b = os.path.normcase(os.path.abspath(str(base_path)))
        rel = os.path.relpath(p, b)
    except (OSError, ValueError):          # e.g. another drive on Windows
        return EXTERNAL_LOCATION
    rel = rel.replace("\\", "/")
    if rel == "." or rel == "":
        return "."
    if rel == ".." or rel.startswith("../") or os.path.isabs(rel):
        return EXTERNAL_LOCATION
    # relpath of normcased paths is lower-case on Windows: rebuild it from the real path's own tail
    parts = rel.split("/")
    real = Path(os.path.abspath(str(path))).parts
    return "/".join(real[-len(parts):]) if len(real) >= len(parts) else rel


def path_is_local_only(path: Any) -> bool:
    """True when a path lies under a quarantined / Tier-5 / local-NC folder (build spec §6)."""
    text = str(path).replace("\\", "/")
    return any(marker in text for marker in LOCAL_ONLY_PATH_MARKERS)


def normalise_siglum(siglum: Any) -> str:
    """NFC, runs of white space as one space, stripped (the form sigla are compared in)."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(siglum or ""))).strip()


@lru_cache(maxsize=1)
def _known_local_sigla() -> FrozenSet[str]:
    from ..exporter import KNOWN_TIER5_SIGLA
    return frozenset(normalise_siglum(s) for s in KNOWN_TIER5_SIGLA)


def is_known_local_siglum(siglum: Any, title: Any = None) -> bool:
    """True for a siglum of ``KNOWN_TIER5_SIGLA`` (compared after ``normalise_siglum``) and for any witness
    derived from the Codex Sinaiticus Project (siglum with ``CSP`` as a word, or a title naming the project)."""
    if siglum:
        n = normalise_siglum(siglum)
        if n in _known_local_sigla() or _CSP_SIGLUM_RE.search(n):
            return True
    return bool(title) and _CSP_TITLE_RE.search(str(title)) is not None


def classify_distribution(licence: Optional[str], tier: Any = None, siglum: Optional[str] = None,
                          path: Any = None, *, title: Optional[str] = None) -> str:
    """``'open'`` or ``'local_only'`` for one witness / version record (build spec §6).

    Local-only when any of: the path is under a quarantine marker; tier >= 5; the siglum is one of the
    exporter's ``KNOWN_TIER5_SIGLA`` (after NFC / white-space normalisation) or names the Codex Sinaiticus
    Project (``CSP``; also a ``title`` naming it); the licence is NonCommercial / NoDerivatives / copyrighted /
    study-only; or the licence is empty or not recognisably an open licence (unknown counts as closed).
    """
    if path is not None and path_is_local_only(path):
        return DISTRIBUTION_LOCAL
    try:
        if tier is not None and int(tier) >= 5:
            return DISTRIBUTION_LOCAL
    except (TypeError, ValueError):
        pass
    if is_known_local_siglum(siglum, title):
        return DISTRIBUTION_LOCAL
    lic = str(licence or "").strip()
    if not lic or _NON_OPEN_RE.search(lic) or not _OPEN_RE.search(lic):
        return DISTRIBUTION_LOCAL
    return DISTRIBUTION_OPEN


# ---------------------------------------------------------------------------------------------------
# Immutable views
# ---------------------------------------------------------------------------------------------------

def _freeze(obj: Any) -> Any:
    if isinstance(obj, dict):
        return MappingProxyType({k: _freeze(v) for k, v in obj.items()})
    if isinstance(obj, (list, tuple)):
        return tuple(_freeze(x) for x in obj)
    return obj


def thaw(obj: Any) -> Any:
    """Plain dicts / lists (JSON-ready) from the frozen structures this module hands out."""
    if isinstance(obj, (MappingProxyType, dict)):
        return {k: thaw(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [thaw(x) for x in obj]
    return obj


@dataclass(frozen=True)
class WitnessInfo:
    """A witness named by a chapter export, with its licence gate classification."""

    siglum: str
    title: str
    tier: Optional[int]
    licence: str
    role: str            # 'admitted' (voting), 'apparatus' (apparatus only), 'undescribed' (no metadata)
    distribution: str    # 'open' | 'local_only'

    def to_dict(self) -> Dict[str, Any]:
        return {"siglum": self.siglum, "title": self.title, "tier": self.tier, "licence": self.licence,
                "role": self.role, "distribution": self.distribution}


@dataclass(frozen=True)
class VerseRecord:
    """One verse of a chapter export (source-native numbering of ``lang``)."""

    lang: str
    book: str
    chapter: int
    verse: int
    critical_text: str
    confidence: Optional[float]
    needs_review: bool
    bracketed: bool                      # the whole verse is printed inside ⟦ ⟧ (doubtful verse)
    has_bracketed_text: bool             # some ⟦ ⟧ inside the verse
    witness_readings: Mapping[str, str]
    apparatus: Tuple[Mapping[str, Any], ...]
    apparatus_witnesses: Tuple[str, ...]  # apparatus-only sigla that read this verse
    absent_witnesses: Tuple[str, ...]
    analysis: Tuple[Any, ...]
    rationale: str
    decision_source: str
    human_locked: bool
    record_id: Optional[int]
    source: str                          # export file, relative to the exports root

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lang": self.lang, "book": self.book, "chapter": self.chapter, "verse": self.verse,
            "critical_text": self.critical_text, "confidence": self.confidence,
            "needs_review": self.needs_review, "bracketed": self.bracketed,
            "has_bracketed_text": self.has_bracketed_text,
            "witness_readings": thaw(self.witness_readings), "apparatus": thaw(self.apparatus),
            "apparatus_witnesses": list(self.apparatus_witnesses),
            "absent_witnesses": list(self.absent_witnesses), "analysis": thaw(self.analysis),
            "rationale": self.rationale, "decision_source": self.decision_source,
            "human_locked": self.human_locked, "record_id": self.record_id, "source": self.source,
        }


@dataclass(frozen=True)
class ChapterExport:
    """One chapter file, or the reason there is none (``status`` ``missing_data``)."""

    lang: str
    book: str
    chapter: int
    status: str                          # 'present' | 'missing_data'
    reason: str
    path: Optional[str] = None           # relative to the exports root
    detail: str = ""
    open_only: bool = True
    meta: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    admitted_witnesses: Tuple[WitnessInfo, ...] = ()
    apparatus_witnesses: Tuple[WitnessInfo, ...] = ()
    undescribed_sigla: Tuple[str, ...] = ()   # sigla used in readings with no metadata (local-only)
    versification_notes: Tuple[str, ...] = ()
    verses: Mapping[int, VerseRecord] = field(default_factory=lambda: MappingProxyType({}))
    problems: Tuple[str, ...] = ()            # rows of the file that could not be used, and why
    canon: bool = True                        # False: the book is not one of the 70 books (e.g. a local Tobit)
    # Deliberately absent: the gate's exclusion set and how many fields it blanked.  Both are derived from
    # local-only material, which must not reach open outputs even as a name or a count.

    @property
    def present(self) -> bool:
        return self.status == PRESENT

    def to_dict(self, include_verses: bool = True) -> Dict[str, Any]:
        """JSON-ready copy (paths relative to the exports root, ``/`` separators; only what the gate let
        through)."""
        out: Dict[str, Any] = {
            "lang": self.lang, "book": self.book, "chapter": self.chapter, "status": self.status,
            "reason": self.reason, "path": self.path, "detail": self.detail, "open_only": self.open_only,
            "canon": self.canon, "meta": thaw(self.meta),
            "admitted_witnesses": [w.to_dict() for w in self.admitted_witnesses],
            "apparatus_witnesses": [w.to_dict() for w in self.apparatus_witnesses],
            "undescribed_sigla": list(self.undescribed_sigla),
            "versification_notes": list(self.versification_notes), "problems": list(self.problems),
            "verse_numbers": sorted(self.verses),
        }
        if include_verses:
            out["verses"] = [v.to_dict() for v in self.verses.values()]
        return out

    def witness(self, siglum: str) -> Optional[WitnessInfo]:
        for w in self.admitted_witnesses + self.apparatus_witnesses:
            if w.siglum == siglum:
                return w
        return None

    def verse(self, verse: int) -> "VerseLookup":
        return _lookup(self, int(verse))


@dataclass(frozen=True)
class VerseLookup:
    """The answer to "give me verse V of chapter C of book B in language L"."""

    lang: str
    book: str
    chapter: int
    verse: int
    status: str                          # 'present' | 'missing_data' | 'missing_material'
    reason: str
    record: Optional[VerseRecord] = None
    path: Optional[str] = None

    @property
    def text(self) -> str:
        return self.record.critical_text if self.record is not None else ""

    def to_dict(self) -> Dict[str, Any]:
        return {"lang": self.lang, "book": self.book, "chapter": self.chapter, "verse": self.verse,
                "status": self.status, "reason": self.reason, "path": self.path,
                "record": self.record.to_dict() if self.record is not None else None}


def _lookup(ch: ChapterExport, verse: int) -> VerseLookup:
    if not ch.present:
        return VerseLookup(ch.lang, ch.book, ch.chapter, verse, STATUS_MISSING_DATA, ch.reason, None, ch.path)
    rec = ch.verses.get(verse)
    if rec is None:
        return VerseLookup(ch.lang, ch.book, ch.chapter, verse, STATUS_MISSING_MATERIAL,
                           "verse_absent_in_export", None, ch.path)
    if not rec.critical_text.strip():
        return VerseLookup(ch.lang, ch.book, ch.chapter, verse, STATUS_MISSING_MATERIAL,
                           "verse_text_empty", rec, ch.path)
    return VerseLookup(ch.lang, ch.book, ch.chapter, verse, PRESENT, "ok", rec, ch.path)


# ---------------------------------------------------------------------------------------------------
# File index
# ---------------------------------------------------------------------------------------------------

_FOLDER_RE = re.compile(r"^(?P<order>\d{2,3})_")


def _canon_by_name(name: str) -> Optional[Any]:
    """The canon book a file-name book part names ('Psalms', '1_Samuel', 'Song_of_Songs'), else None."""
    try:
        return book_info(name)
    except KeyError:
        return None


def _canon_by_order(order: int) -> Optional[Any]:
    try:
        return book_info(int(order))
    except (KeyError, ValueError):
        return None


def norm_book_key(book: Any) -> str:
    """Slug form of a book name that is not in the canon ('Tobit' / 'TOBIT ' -> 'tobit')."""
    return re.sub(r"[\s_]+", "-", unicodedata.normalize("NFC", str(book)).strip().lower())


def _read_payload(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _declared_book(path: str) -> Optional[str]:
    """``book_slug`` declared by a chapter file (None when unreadable or absent)."""
    try:
        payload = _read_payload(path)
    except (OSError, ValueError):
        return None
    slug = payload.get("book_slug") if isinstance(payload, dict) else None
    return str(slug) if slug else None


@dataclass(frozen=True)
class _Scan:
    canon: Mapping[str, Mapping[int, Tuple[str, ...]]]      # canon slug -> {chapter: candidate paths}
    extra: Mapping[str, Mapping[int, Tuple[str, ...]]]      # non-canon slug -> {chapter: candidate paths}


@lru_cache(maxsize=16)
def _scan(root: str, lang: str) -> _Scan:
    """Chapter files of one language directory (two levels deep), keyed by book.

    A file ``<NN>_<Name>_<CC>_Critical_Text.json`` inside a folder whose number is ``NN`` belongs to the canon
    book its ``Name`` names (the catalogue's folder spelling, title or slug); when ``Name`` names no canon book,
    the folder's first file says which book it is (``book_slug``): a canon slug files it there, anything else
    makes it an extra (non-canon) book; an unreadable first file falls back to the order number ``NN`` (if that
    is a canon order).  The file's own ``book_slug`` is checked again when it is read.
    """
    base = Path(root) / EXPORT_DIRS[lang]
    canon: Dict[str, Dict[int, List[str]]] = {}
    extra: Dict[str, Dict[int, List[str]]] = {}
    if not base.is_dir():
        return _Scan(MappingProxyType({}), MappingProxyType({}))
    for division in sorted(p for p in base.iterdir() if p.is_dir()):
        for book_dir in sorted(p for p in division.iterdir() if p.is_dir()):
            fm = _FOLDER_RE.match(book_dir.name)
            if not fm:
                continue
            identity: Dict[str, Tuple[str, str]] = {}      # file-name book part -> ('canon'|'extra', slug)
            for f in sorted(book_dir.iterdir()):
                m = _FILE_RE.match(f.name)
                if not m or not f.is_file():
                    continue
                order, chapter, name = int(m.group("order")), int(m.group("chapter")), m.group("name")
                if int(fm.group("order")) != order:
                    continue  # file filed under another book's folder: not trusted
                ident = identity.get(name)
                if ident is None:
                    b = _canon_by_name(name)
                    if b is not None:
                        ident = ("canon", b.slug)
                    else:
                        declared = _declared_book(str(f))
                        if declared and _canon_by_name(declared) is not None:
                            ident = ("canon", _canon_by_name(declared).slug)
                        elif declared:
                            ident = ("extra", norm_book_key(declared))
                        elif _canon_by_order(order) is not None:
                            ident = ("canon", _canon_by_order(order).slug)
                        else:
                            ident = ("extra", norm_book_key(name))
                    identity[name] = ident
                target = canon if ident[0] == "canon" else extra
                target.setdefault(ident[1], {}).setdefault(chapter, []).append(str(f))

    def freeze(d: Dict[str, Dict[int, List[str]]]) -> Mapping[str, Mapping[int, Tuple[str, ...]]]:
        return MappingProxyType({k: MappingProxyType({c: tuple(ps) for c, ps in sorted(chs.items())})
                                 for k, chs in d.items()})
    return _Scan(freeze(canon), freeze(extra))


def _index(root: str, lang: str) -> Mapping[int, Mapping[int, Tuple[str, ...]]]:
    """{book order: {chapter: (candidate paths...)}} of the canon books (kept for callers of the old index)."""
    return MappingProxyType({book_info(slug).order: chs for slug, chs in _scan(root, lang).canon.items()})


def clear_cache() -> None:
    """Forget cached directory listings and chapters (after the export folders changed)."""
    _scan.cache_clear()
    _build_chapter.cache_clear()
    _verse_inventory.cache_clear()


def _portable_error(exc: BaseException, path: Any = None, root: Any = None) -> str:
    """'<ExceptionType>: <message>' without any absolute path (OSError: its strerror only)."""
    if isinstance(exc, OSError):
        msg = exc.strerror or ("errno %s" % exc.errno if exc.errno is not None else "")
    else:
        msg = str(exc)
        for p in (path, root):
            if p:
                for form in {str(p), str(p).replace("\\", "/"), str(p).replace("/", "\\")}:
                    msg = msg.replace(form, "<file>" if p is path else "<exports root>")
    return "%s: %s" % (type(exc).__name__, msg) if msg else type(exc).__name__


# ---------------------------------------------------------------------------------------------------
# Chapter building (cached)
# ---------------------------------------------------------------------------------------------------

def _siglum_pattern(siglum: str) -> str:
    # Same boundary rule as studio.exporter._siglum_in_text: word boundaries only where the siglum starts
    # / ends with a word character, so "A (02)" is found in "... A (02) reads ..." but "B" not in "BHP".
    prefix = r"(?<!\w)" if (siglum[0].isalnum() or siglum[0] == "_") else ""
    suffix = r"(?!\w)" if (siglum[-1].isalnum() or siglum[-1] == "_") else ""
    return prefix + re.escape(siglum) + suffix


@lru_cache(maxsize=1024)
def _siglum_re(siglum: str) -> "re.Pattern[str]":
    return re.compile(_siglum_pattern(siglum))


def _mentions(text: str, sigla: Iterable[str]) -> bool:
    """True when ``text`` names one of ``sigla`` (exporter boundary rule).  A plain substring test runs
    first; the boundary pattern only runs for sigla that occur at all."""
    if not text:
        return False
    return any(s and s in text and _siglum_re(s).search(text) is not None for s in sigla)


def _referenced_sigla(verses: Sequence[Mapping[str, Any]]) -> Set[str]:
    out: Set[str] = set()
    for v in verses:
        out.update((v.get("witness_readings") or {}).keys())
        out.update((v.get("witness_refs") or {}).keys())
        out.update(v.get("absent_witnesses") or [])
        out.update(v.get("apparatus_witnesses") or [])
        for unit in v.get("apparatus") or []:
            out.update(unit.get("lemma_witnesses") or [])
            out.update(unit.get("credited_witnesses") or [])
            for var in unit.get("variants") or []:
                out.update(var.get("witnesses") or [])
        for dis in v.get("disregarded") or []:
            out.update(dis.get("witnesses") or [])
    return {str(s) for s in out if s}


def _witness_infos(rows: Iterable[Mapping[str, Any]], role: str, path: str) -> List[WitnessInfo]:
    out: List[WitnessInfo] = []
    for w in rows or []:
        sig = str(w.get("siglum") or "")
        if not sig:
            continue
        tier = w.get("tier")
        try:
            tier = int(tier) if tier is not None else None
        except (TypeError, ValueError):
            tier = None
        lic = str(w.get("license") or w.get("licence") or "")
        title = str(w.get("title") or "")
        out.append(WitnessInfo(sig, title, tier, lic or "unknown", role,
                               classify_distribution(lic, tier, sig, path, title=title)))
    return out


def _verse_record(lang: str, book: str, chapter: int, v: Mapping[str, Any], rel: str) -> VerseRecord:
    text = str(v.get("critical_text") or "")
    stripped = text.strip()
    conf = v.get("confidence")
    try:
        conf = float(conf) if conf is not None else None
    except (TypeError, ValueError):
        conf = None
    rid = v.get("id")
    return VerseRecord(
        lang=lang, book=book, chapter=chapter, verse=int(v["verse"]),
        critical_text=text, confidence=conf, needs_review=bool(v.get("needs_review")),
        bracketed=stripped.startswith("⟦") and stripped.endswith("⟧"),
        has_bracketed_text=("⟦" in text or "⟧" in text),
        witness_readings=_freeze(dict(v.get("witness_readings") or {})),
        apparatus=_freeze(list(v.get("apparatus") or [])),
        apparatus_witnesses=tuple(str(s) for s in (v.get("apparatus_witnesses") or [])),
        absent_witnesses=tuple(str(s) for s in (v.get("absent_witnesses") or [])),
        analysis=_freeze(list(v.get("analysis") or [])),
        rationale=str(v.get("rationale") or ""),
        decision_source=str(v.get("decision_source") or ""),
        human_locked=bool(v.get("human_locked")),
        record_id=int(rid) if isinstance(rid, int) else None,
        source=rel,
    )


def _open_gate(payload: Dict[str, Any], local_sigla: Set[str]) -> Tuple[List[Dict[str, Any]], List[str], Set[str], int]:
    """Apply the exporter's open-licence scrub plus the stricter local-only set.

    Returns (verse rows, versification notes, excluded sigla, number of redacted free-text fields).
    """
    from ..exporter import scrub_chapter_for_open_export, scrub_verse_for_open_export

    # Witness metadata only: the exporter computes the excluded set.  Verses and versification notes are
    # filtered below with the same rules (its note filter runs one regex per siglum per note, which costs
    # seconds on chapters with thousands of notes; ``_mentions`` first rules sigla out by substring).
    scrubbed = scrub_chapter_for_open_export(
        admitted_witnesses=list(payload.get("admitted_witnesses") or []),
        apparatus_witnesses=list(payload.get("apparatus_witnesses") or []),
        quarantined_witnesses=[],
        versification_notes=[],
        verse_rows=[],
        excluded_sigla=sorted(local_sigla),
    )
    # The exporter keeps any siglum whose metadata it considers open; the stricter local set wins.
    excluded = set(scrubbed["excluded_sigla"]) | set(local_sigla)
    # A verse whose JSON names no excluded siglum anywhere is left as it is (the scrub would be a no-op);
    # the shortcut is unsafe only for sigla that JSON escapes, so it is off when one contains '"' or '\\'.
    shortcut = not any(('"' in s or "\\" in s) for s in excluded)
    redactions = 0
    rows: List[Dict[str, Any]] = []
    for vr in payload.get("verses") or []:
        if shortcut and not _mentions(json.dumps(vr, ensure_ascii=False), excluded):
            rows.append(vr)
            continue
        row = scrub_verse_for_open_export(vr, excluded)
        if _mentions(str(row.get("rationale") or ""), excluded):
            row["rationale"] = ""
            redactions += 1
        for unit in row.get("apparatus") or []:
            if _mentions(str(unit.get("note") or ""), excluded):
                unit["note"] = ""
                redactions += 1
        rows.append(row)
    # exporter rule: drop a note that starts with "<siglum>:" or names the siglum (the pattern covers both)
    notes = [str(n) for n in payload.get("versification_notes") or [] if not _mentions(str(n), excluded)]
    return rows, notes, excluded, redactions


NON_CANON_DETAIL = ("not one of the 70 books of the Saints.Bible canon in this checkout: no pinned versification "
                    "(its verses are listed by mapping as not_in_pinned_versification)")


def _relpath(path: str, root: str) -> str:
    try:
        rel = os.path.relpath(path, root)
    except ValueError:                     # another drive (Windows): keep the file name only
        rel = os.path.basename(path)
    return rel.replace("\\", "/")


@lru_cache(maxsize=512)
def _build_chapter(path: str, mtime_ns: int, size: int, root: str, lang: str, book: str, chapter: int,
                   open_only: bool, canon: bool = True) -> ChapterExport:
    rel = _relpath(path, root)
    detail_ok = "" if canon else NON_CANON_DETAIL
    local_path = path_is_local_only(rel) or path_is_local_only(path)
    if local_path and open_only:
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "local_only_source_excluded", rel,
                             "the file lies under a local-only (Tier 5 / quarantined) path", open_only, canon=canon)
    try:
        payload = _read_payload(path)
    except (OSError, ValueError) as exc:
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "export_unreadable", rel,
                             _portable_error(exc, path, root), open_only, canon=canon)
    if not isinstance(payload, dict):
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "export_unreadable", rel,
                             "top level is not an object", open_only, canon=canon)
    p_book, p_chapter = payload.get("book_slug"), payload.get("chapter")
    p_lang = str(payload.get("language") or lang).lower()
    p_book_key = p_book if canon else (norm_book_key(p_book) if p_book else p_book)
    if p_book_key != book or str(p_chapter) != str(chapter) or p_lang != lang:
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "export_file_mismatch", rel,
                             "file says %s %s %s" % (p_lang, p_book, p_chapter), open_only, canon=canon)

    gate_path = path if local_path else rel
    admitted = _witness_infos(payload.get("admitted_witnesses") or [], "admitted", gate_path)
    apparatus = _witness_infos(payload.get("apparatus_witnesses") or [], "apparatus", gate_path)
    described = {w.siglum for w in admitted + apparatus}
    undescribed = sorted(_referenced_sigla(payload.get("verses") or []) - described - PSEUDO_SIGLA)
    local_sigla = {w.siglum for w in admitted + apparatus if w.distribution == DISTRIBUTION_LOCAL}
    local_sigla.update(undescribed)

    if open_only:
        rows, notes, excluded, _redactions = _open_gate(payload, local_sigla)
        admitted = [w for w in admitted if w.siglum not in excluded and w.distribution == DISTRIBUTION_OPEN]
        apparatus = [w for w in apparatus if w.siglum not in excluded and w.distribution == DISTRIBUTION_OPEN]
        undescribed_out: Tuple[str, ...] = ()
    else:
        rows = list(payload.get("verses") or [])
        notes = [str(n) for n in payload.get("versification_notes") or []]
        undescribed_out = tuple(undescribed)

    verses: Dict[int, VerseRecord] = {}
    problems: List[str] = []
    for i, v in enumerate(rows):
        try:
            rec = _verse_record(lang, book, chapter, v, rel)
        except (KeyError, TypeError, ValueError) as exc:
            problems.append("verse row %d ignored: %s: %s" % (i, type(exc).__name__, exc))
            continue
        if rec.verse in verses:   # exports have unique verse numbers; keep the first and say so
            problems.append("verse %d occurs twice; the second row (index %d) is ignored" % (rec.verse, i))
            continue
        verses[rec.verse] = rec
    meta = {k: payload.get(k) for k in ("edition", "language", "division", "book_title", "usfm_code",
                                         "versification", "versification_anchor", "orthographic_base",
                                         "updated_at", "model_used") if k in payload}
    return ChapterExport(
        lang=lang, book=book, chapter=chapter, status=PRESENT, reason="ok", path=rel, detail=detail_ok,
        open_only=open_only, meta=_freeze(meta), admitted_witnesses=tuple(admitted),
        apparatus_witnesses=tuple(apparatus), undescribed_sigla=undescribed_out,
        versification_notes=tuple(notes), verses=MappingProxyType(dict(sorted(verses.items()))),
        problems=tuple(problems), canon=canon,
    )


@lru_cache(maxsize=256)
def _verse_inventory(reader_key: Tuple[str, bool], lang: str, book: str,
                     signature: Tuple[Tuple[int, str, int, int], ...]) -> Mapping[int, FrozenSet[int]]:
    """Cached by the chapter files' (chapter, path, mtime_ns, size); computed by ``ExportsReader``."""
    root, open_only = reader_key
    rd = ExportsReader(root, open_only=open_only)
    out: Dict[int, FrozenSet[int]] = {}
    for chapter, _path, _m, _s in signature:
        ch = rd.chapter(lang, book, chapter)
        if ch.present:
            out[chapter] = frozenset(ch.verses)
    return MappingProxyType(out)


# ---------------------------------------------------------------------------------------------------
# Public reader
# ---------------------------------------------------------------------------------------------------

class ExportsReader:
    """Read-only access to the chapter exports under one root.

    >>> r = ExportsReader()                                   # repository exports, open-licence gate on
    >>> r.verse('greek', 'psalms', 39, 7).text                # doctest: +SKIP
    'θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας, σῶμα δὲ κατηρτίσω μοι· ...'
    """

    def __init__(self, root: Optional[Any] = None, open_only: bool = True) -> None:
        self.root = Path(root) if root is not None else default_exports_root()
        self.open_only = bool(open_only)

    def __repr__(self) -> str:
        return "ExportsReader(root=%r, open_only=%r)" % (str(self.root), self.open_only)

    def _root_key(self) -> str:
        return str(self.root.resolve()) if self.root.exists() else str(self.root)

    def language_dir(self, lang: str) -> Path:
        return self.root / EXPORT_DIRS[norm_lang(lang)]

    def _books(self, lang: str, book: Any) -> Tuple[Optional[Any], str, Mapping[int, Tuple[str, ...]]]:
        """(canon BookInfo or None, slug, {chapter: candidate paths}) of a book in one language."""
        scan = _scan(self._root_key(), lang)
        try:
            b = book_info(book)
        except KeyError:
            key = norm_book_key(book)
            return None, key, scan.extra.get(key, MappingProxyType({}))
        return b, b.slug, scan.canon.get(b.slug, MappingProxyType({}))

    def chapter_files(self, lang: str, book: str) -> Dict[int, Path]:
        """{chapter: path} of the export files of one book (the preferred file when there are several).

        Works for a book outside the canon too (``extra_books``); ``{}`` when the export has no such book.
        """
        lang = norm_lang(lang)
        b, _slug, cands = self._books(lang, book)
        return {c: Path(self._pick(paths, b)) for c, paths in sorted(cands.items())}

    @staticmethod
    def _pick(paths: Sequence[str], b: Any) -> str:
        if len(paths) == 1:
            return paths[0]
        if b is None:
            return sorted(paths)[0]
        # Prefer the catalogue's own folder and division; otherwise the first in sorted order.
        ranked = sorted(paths, key=lambda p: (Path(p).parent.name != b.folder_name,
                                              Path(p).parent.parent.name != b.division, p))
        return ranked[0]

    def books_available(self, lang: str) -> List[str]:
        """Slugs of the CANON books with at least one export file in ``lang``, in canonical order (books
        outside the 70-book canon are listed by ``extra_books``)."""
        lang = norm_lang(lang)
        return sorted(_scan(self._root_key(), lang).canon, key=lambda slug: book_info(slug).order)

    def extra_books(self, lang: str) -> List[str]:
        """Slugs (as the files declare them, lower case) of the books in ``lang``'s export that are not in the
        70-book canon of this checkout (e.g. ``['tobit']`` in a newer local export), sorted."""
        return sorted(_scan(self._root_key(), norm_lang(lang)).extra)

    def chapter(self, lang: str, book: str, chapter: int) -> ChapterExport:
        """The chapter export, or a ``missing_data`` record saying why there is none.

        Reasons: ``book_not_in_studio`` (not one of the 70 books and the export has no such book, e.g. Tobit
        in the public exports), ``export_root_absent``, ``language_lacks_book`` (the catalogue has no such
        book in the language and no file exists), ``export_chapter_absent``, ``export_unreadable``,
        ``export_file_mismatch``, ``local_only_source_excluded`` (open mode only).  A book outside the canon
        that the export does hold is read like any other (``canon=False``, ``detail`` says why it has no
        pinned versification).
        """
        lang = norm_lang(lang)
        chapter = int(chapter)
        if not self.language_dir(lang).is_dir():
            try:
                slug = book_info(book).slug
            except KeyError:
                return ChapterExport(lang, str(book), chapter, STATUS_MISSING_DATA, "book_not_in_studio", None,
                                     "not one of the 70 books of the Saints.Bible canon", self.open_only,
                                     canon=False)
            return ChapterExport(lang, slug, chapter, STATUS_MISSING_DATA, "export_root_absent", None,
                                 "no %s under the exports root" % EXPORT_DIRS[lang], self.open_only)
        b, slug, cands = self._books(lang, book)
        canon = b is not None
        if not canon and not cands:
            return ChapterExport(lang, str(book), chapter, STATUS_MISSING_DATA, "book_not_in_studio", None,
                                 "not one of the 70 books of the Saints.Bible canon", self.open_only, canon=False)
        paths = cands.get(chapter)
        if not paths:
            if canon:
                reason = "export_chapter_absent" if b.has(lang) else "language_lacks_book"
                detail = ""
            else:
                reason, detail = "export_chapter_absent", NON_CANON_DETAIL
            return ChapterExport(lang, slug, chapter, STATUS_MISSING_DATA, reason, None, detail, self.open_only,
                                 canon=canon)
        path = self._pick(paths, b)
        root_key = self._root_key()
        try:
            st = os.stat(path)
        except OSError as exc:
            return ChapterExport(lang, slug, chapter, STATUS_MISSING_DATA, "export_unreadable", _relpath(path, root_key),
                                 _portable_error(exc, path, root_key), self.open_only, canon=canon)
        ch = _build_chapter(path, st.st_mtime_ns, st.st_size, root_key, lang, slug, chapter, self.open_only, canon)
        if len(paths) > 1:   # never silently: say which other files claimed the same chapter
            others = [_relpath(p, root_key) for p in paths if p != path]
            ch = replace(ch, problems=ch.problems + ("other files for this chapter ignored: %s" % ", ".join(others),))
        return ch

    def verse(self, lang: str, book: str, chapter: int, verse: int) -> VerseLookup:
        return _lookup(self.chapter(lang, book, chapter), int(verse))

    def verses(self, lang: str, book: str, refs: Iterable[Sequence[int]]) -> List[VerseLookup]:
        """One lookup per (chapter, verse) ref, in the order given."""
        return [self.verse(lang, book, int(r[0]), int(r[1])) for r in refs]

    def verse_inventory(self, lang: str, book: str) -> Mapping[int, FrozenSet[int]]:
        """{chapter: frozenset(verse numbers)} that the export of ``book`` in ``lang`` actually holds (chapters
        whose file the reader cannot use -- absent, unreadable, local-only in open mode -- are left out).

        Cached by the files' (path, mtime, size); the export's own numbering (source-native)."""
        lang = norm_lang(lang)
        sig = []
        for c, p in self.chapter_files(lang, book).items():
            try:
                st = os.stat(p)
                sig.append((c, str(p), int(st.st_mtime_ns), int(st.st_size)))
            except OSError:
                sig.append((c, str(p), -1, -1))
        _b, slug, _c = self._books(lang, book)
        return _verse_inventory((self._root_key(), self.open_only), lang, slug, tuple(sig))

    def info(self) -> Dict[str, Any]:
        """Portable description of what this reader reads (no absolute path): the root as
        ``portable_location`` gives it, the gate mode, and per language the folder and its book counts."""
        root = self.root
        langs: Dict[str, Any] = {}
        for lang in LANGS:
            d = self.language_dir(lang)
            present = d.is_dir()
            langs[lang] = {"dir": EXPORT_DIRS[lang], "present": present,
                           "canon_books": len(self.books_available(lang)) if present else 0,
                           "extra_books": self.extra_books(lang) if present else []}
        return {"exports_root": portable_location(root), "open_only": self.open_only, "languages": langs}


def chapter_licence_summary(ch: ChapterExport) -> Dict[str, Any]:
    """Witness lists of a chapter with licences, for reports (only what the gate let through)."""
    return {
        "admitted_witnesses": [w.to_dict() for w in ch.admitted_witnesses],
        "apparatus_witnesses": [w.to_dict() for w in ch.apparatus_witnesses],
        "undescribed_sigla": list(ch.undescribed_sigla),
        "open_only": ch.open_only,
    }


__all__ = [
    "ENV_EXPORTS_ROOT", "EXPORT_DIRS", "LOCAL_ONLY_PATH_MARKERS", "PSEUDO_SIGLA",
    "DISTRIBUTION_OPEN", "DISTRIBUTION_LOCAL", "LANGS", "EXTERNAL_LOCATION", "NON_CANON_DETAIL",
    "default_exports_root", "portable_location", "path_is_local_only", "normalise_siglum",
    "is_known_local_siglum", "classify_distribution", "norm_book_key", "thaw", "clear_cache",
    "WitnessInfo", "VerseRecord", "ChapterExport", "VerseLookup", "ExportsReader", "chapter_licence_summary",
]
