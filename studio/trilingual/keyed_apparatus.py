"""Hand-keyed, verified-entries-only apparatus importer (Larger Cambridge Septuagint pilot).  Never votes.

Why hand-keyed
    The scans of Brooke & McLean's *The Old Testament in Greek* (Cambridge 1906-1940, public domain) carry no
    usable Greek OCR, and the Penn CATSS remapping has redistribution restrictions: neither may feed a public
    apparatus import (QA lead of 4 Dec 2026).  So the only source is a visual reading of the printed page
    image (the source scan); every entry records who verified it, how, whether a person has signed it off
    (``human_signoff``) and where the page can be seen.  The Genesis 7:4 pilot entry was visually verified by
    a Codex agent against the source scan; no human sign-off is recorded for it.

Data file
    ``vendored/brooke_mclean_verified.json`` (schema ``saints-trilingual-keyed-apparatus/v1``): an ``entries``
    list.  Every entry must pass ``validate_entry``; ``load_entries`` refuses a file with an invalid entry
    (``strict=True``, default) or drops the invalid ones and reports them (``strict=False``).

Entry fields (all required unless marked optional)
    ``edition`` (key of the file's ``editions`` table or a free title), ``short_title``, ``volume``, ``part``,
    ``book`` (Studio slug), ``year`` (int), ``printed_page`` (int), ``apparatus_band`` (one of
    ``APPARATUS_BANDS``: Brooke-McLean print three: an upper band of orthographic variants, the main band of
    manuscripts and versions, a lower band of Hexaplaric readings), ``native_ref`` ``{book, chapter, verse,
    numbering}`` (numbering one of ``NUMBERINGS``), ``lemma`` (the running-text word the reading is
    attached to), ``reading_as_printed`` (exact characters as printed: never normalised, never re-accented),
    ``sigla_as_printed`` (list, exactly as printed), ``classification`` (one of ``CLASSIFICATIONS``),
    ``voting`` (must be ``false``), ``verified_by``, ``verified_how`` (must describe a visual check and may
    not mention OCR or CATSS), ``verified_on`` (YYYY-MM-DD), ``source_url`` (https; not a CATSS host),
    ``licence`` (``Public Domain``), ``distribution`` (``open``).  Optional: ``id``, ``printed_line``,
    ``notes``, ``provenance`` (checked like ``verified_how`` when present), ``edition_title`` (filled from the
    file's ``editions`` table by the loader when absent), ``human_signoff``.

Human sign-off
    ``human_signoff`` is ``null`` (or absent: the same) when no person has signed the entry off, else an
    object ``{by, on (YYYY-MM-DD)[, how]}`` naming who did and when.  Entries without a human sign-off are
    valid; but then ``verified_by``, ``verified_how``, ``provenance`` and ``notes`` may not claim a human,
    owner or reviewer check (``HUMAN_CLAIM_RE``): the provenance must say what actually happened, e.g.
    "visually verified by a Codex agent against the source scan; no human sign-off recorded."
    ``entries_for_saints`` adds ``human_signoff`` (``None`` when absent) to every entry it returns.

Mapping
    ``native_ref`` numbering ``Studio-Greek`` is the Studio Greek (Swete) numbering; it is mapped to Saints.Bible
    numbering with ``studio.lexica.versification.to_saints('greek', ...)``.  An entry whose native verse maps
    onto several Saints verses is returned for each, with ``saints_targets`` and ``primary``.
"""

from __future__ import annotations

import copy
import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .refs import is_canon_book

SCHEMA = "saints-trilingual-keyed-apparatus/v1"
DEFAULT_PATH = Path(__file__).resolve().parent / "vendored" / "brooke_mclean_verified.json"
LABEL = "apparatus only (hand-keyed, verified; never votes)"

APPARATUS_BANDS = ("upper/orthographic", "main/manuscripts", "lower/hexaplaric")
CLASSIFICATIONS = ("orthographic", "lexical", "omission", "addition", "transposition", "other")
#: numbering name -> the Studio stream it is mapped with
NUMBERINGS: Dict[str, str] = {"Studio-Greek": "greek"}

REQUIRED_FIELDS: Tuple[str, ...] = (
    "edition", "short_title", "volume", "part", "book", "year", "printed_page", "apparatus_band", "native_ref",
    "lemma", "reading_as_printed", "sigla_as_printed", "classification", "voting", "verified_by", "verified_how",
    "verified_on", "source_url", "licence", "distribution",
)
OPTIONAL_FIELDS: Tuple[str, ...] = ("id", "printed_line", "notes", "provenance", "edition_title", "human_signoff")

#: Provenance that disqualifies an entry: OCR output or the CATSS remapping (redistribution restricted).
FORBIDDEN_PROVENANCE_RE = re.compile(
    r"\bocr\b|optical[\s-]+character|\bcatss\b|\bccat\b|ccat\.sas\.upenn\.edu|\bmachine[\s-]+read", re.IGNORECASE)
_VISUAL_RE = re.compile(r"\bvisual(?:ly)?\b|\bby eye\b|\bread (?:from|off) the (?:printed )?page\b", re.IGNORECASE)
#: Wording that claims a human / owner / reviewer check.  Allowed only with a recorded ``human_signoff``.
HUMAN_CLAIM_RE = re.compile(
    r"\bowner(?:'s)?\b|\breviewer|\b(?:human|manual|person(?:al)?)\s+(?:review|check|verification|reading)\b"
    r"|\b(?:checked|verified|reviewed|read|signed[\s-]off|approved)\s+by\s+(?:a\s+|the\s+)?"
    r"(?:person|human|owner|people|scholar|editor)\b|\bby a person\b",
    re.IGNORECASE)
#: The provenance of an entry visually verified by a Codex agent without a human sign-off.
CODEX_VISUAL_PROVENANCE = "visually verified by a Codex agent against the source scan; no human sign-off recorded."
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate_entry(entry: Any) -> List[str]:
    """Problems of one entry (empty list = valid).  Nothing is corrected or normalised."""
    if not isinstance(entry, Mapping):
        return ["entry is not an object"]
    problems: List[str] = []
    for f in REQUIRED_FIELDS:
        if f not in entry:
            problems.append("missing field %r" % f)
    unknown = sorted(set(entry) - set(REQUIRED_FIELDS) - set(OPTIONAL_FIELDS))
    if unknown:
        problems.append("unknown fields %s" % ", ".join(repr(u) for u in unknown))

    for f in ("edition", "short_title", "volume", "part", "lemma", "verified_by", "verified_how"):
        if f in entry and not _nonempty_str(entry[f]):
            problems.append("%s must be a non-empty string" % f)
    book = entry.get("book")
    if "book" in entry and not (isinstance(book, str) and is_canon_book(book)):
        problems.append("book %r is not a Studio book slug" % (book,))
    year = entry.get("year")
    if "year" in entry and not (isinstance(year, int) and not isinstance(year, bool) and 1450 <= year <= 2100):
        problems.append("year must be an integer year (got %r)" % (year,))
    page = entry.get("printed_page")
    if "printed_page" in entry and not (isinstance(page, int) and not isinstance(page, bool) and page > 0):
        problems.append("printed_page must be a positive integer (got %r)" % (page,))
    if "apparatus_band" in entry and entry.get("apparatus_band") not in APPARATUS_BANDS:
        problems.append("apparatus_band must be one of %s (got %r)" % (", ".join(APPARATUS_BANDS), entry.get("apparatus_band")))

    ref = entry.get("native_ref")
    if "native_ref" in entry:
        if not isinstance(ref, Mapping):
            problems.append("native_ref must be an object {book, chapter, verse, numbering}")
        else:
            for k in ("book", "chapter", "verse", "numbering"):
                if k not in ref:
                    problems.append("native_ref lacks %r" % k)
            for k in ("chapter", "verse"):
                v = ref.get(k)
                if k in ref and not (isinstance(v, int) and not isinstance(v, bool) and v > 0):
                    problems.append("native_ref.%s must be a positive integer (got %r)" % (k, v))
            if "numbering" in ref and ref.get("numbering") not in NUMBERINGS:
                problems.append("native_ref.numbering must be one of %s (got %r)" % (", ".join(NUMBERINGS), ref.get("numbering")))
            if "book" in ref and ref.get("book") != book:
                problems.append("native_ref.book %r differs from book %r" % (ref.get("book"), book))

    reading = entry.get("reading_as_printed")
    if "reading_as_printed" in entry:
        if not _nonempty_str(reading):
            problems.append("reading_as_printed must be a non-empty string")
        elif reading != reading.strip() or _CONTROL_RE.search(reading):
            problems.append("reading_as_printed has surrounding whitespace or control characters")
    sigla = entry.get("sigla_as_printed")
    if "sigla_as_printed" in entry:
        if not (isinstance(sigla, list) and sigla and all(_nonempty_str(s) for s in sigla)):
            problems.append("sigla_as_printed must be a non-empty list of non-empty strings")
    if "classification" in entry and entry.get("classification") not in CLASSIFICATIONS:
        problems.append("classification must be one of %s (got %r)" % (", ".join(CLASSIFICATIONS), entry.get("classification")))

    if "voting" in entry and entry.get("voting") is not False:
        problems.append("voting must be false: keyed apparatus entries never vote (got %r)" % (entry.get("voting"),))

    how = entry.get("verified_how")
    if _nonempty_str(how):
        if FORBIDDEN_PROVENANCE_RE.search(how):
            problems.append("verified_how mentions OCR or CATSS: only a visual check of the printed page qualifies")
        elif not _VISUAL_RE.search(how):
            problems.append("verified_how must describe a visual check of the printed page")
    for f in ("verified_by", "source_url", "provenance"):
        v = entry.get(f)
        if isinstance(v, str) and FORBIDDEN_PROVENANCE_RE.search(v):
            problems.append("%s mentions OCR or CATSS: not an admissible source" % f)
    on = entry.get("verified_on")
    if "verified_on" in entry:
        ok = isinstance(on, str) and bool(_DATE_RE.match(on))
        if ok:
            try:
                date.fromisoformat(on)
            except ValueError:
                ok = False
        if not ok:
            problems.append("verified_on must be a date YYYY-MM-DD (got %r)" % (on,))
    signoff = entry.get("human_signoff")
    if signoff is not None:
        if not isinstance(signoff, Mapping):
            problems.append("human_signoff must be null (none recorded) or an object {by, on[, how]} (got %r)" % (signoff,))
        else:
            extra = sorted(set(signoff) - {"by", "on", "how"})
            if extra:
                problems.append("human_signoff has unknown fields %s" % ", ".join(repr(u) for u in extra))
            if not _nonempty_str(signoff.get("by")):
                problems.append("human_signoff.by must name who signed the entry off")
            son = signoff.get("on")
            ok = isinstance(son, str) and bool(_DATE_RE.match(son))
            if ok:
                try:
                    date.fromisoformat(son)
                except ValueError:
                    ok = False
            if not ok:
                problems.append("human_signoff.on must be a date YYYY-MM-DD (got %r)" % (son,))
            if "how" in signoff and not _nonempty_str(signoff.get("how")):
                problems.append("human_signoff.how must be a non-empty string when present")
    else:
        for f in ("verified_by", "verified_how", "provenance", "notes"):
            v = entry.get(f)
            if isinstance(v, str) and HUMAN_CLAIM_RE.search(v):
                problems.append("%s claims a human / owner / reviewer check but no human_signoff is recorded" % f)
    url = entry.get("source_url")
    if "source_url" in entry and not (isinstance(url, str) and url.startswith("https://") and " " not in url):
        problems.append("source_url must be an https URL (got %r)" % (url,))
    if "licence" in entry and entry.get("licence") != "Public Domain":
        problems.append("licence must be 'Public Domain' (got %r)" % (entry.get("licence"),))
    if "distribution" in entry and entry.get("distribution") != "open":
        problems.append("distribution must be 'open' (got %r)" % (entry.get("distribution"),))
    return problems


def _read(path: Union[str, Path]) -> Dict[str, Any]:
    """The parsed file; errors name the file by its name only (no folder: portable provenance)."""
    name = Path(path).name
    data = json.loads(Path(path).read_bytes().decode("utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("%s is not a keyed apparatus file (schema %r)" % (name, getattr(data, "get", lambda k: None)("schema")))
    if not isinstance(data.get("entries"), list):
        raise ValueError("%s has no 'entries' list" % name)
    return data


def load_report(path: Optional[Union[str, Path]] = None) -> Tuple[List[Dict[str, Any]], List[Tuple[int, str, List[str]]]]:
    """(valid entries, [(index, id, problems)...]) of a file.  Duplicate ids are a problem of the later entry."""
    p = Path(path) if path is not None else DEFAULT_PATH
    data = _read(p)
    good: List[Dict[str, Any]] = []
    bad: List[Tuple[int, str, List[str]]] = []
    seen_ids = set()
    for i, e in enumerate(data["entries"]):
        probs = validate_entry(e)
        eid = str(e.get("id") or "") if isinstance(e, Mapping) else ""
        if eid:
            if eid in seen_ids:
                probs.append("duplicate id %r" % eid)
            seen_ids.add(eid)
        if probs:
            bad.append((i, eid, probs))
        else:
            item = copy.deepcopy(dict(e))
            ed = data.get("editions", {}).get(item["edition"]) if isinstance(data.get("editions"), dict) else None
            if isinstance(ed, Mapping) and ed.get("edition"):
                item.setdefault("edition_title", ed["edition"])
            good.append(item)
    return good, bad


def load_entries(path: Optional[Union[str, Path]] = None, strict: bool = True) -> List[Dict[str, Any]]:
    """Entries of a keyed apparatus file (default: the vendored Brooke-McLean file), as read.

    ``strict=True`` raises ``ValueError`` naming every problem when any entry is invalid; ``strict=False``
    returns only the valid entries.  Returned dicts are copies; readings and sigla are byte-identical to the
    file (nothing is normalised).
    """
    good, bad = load_report(path)
    if bad and strict:
        raise ValueError("invalid keyed apparatus entries: " + "; ".join(
            "#%d %s: %s" % (i, eid or "?", ", ".join(ps)) for i, eid, ps in bad))
    return good


@lru_cache(maxsize=8)
def _default_entries(path: str, mtime_ns: int) -> Tuple[Dict[str, Any], ...]:
    return tuple(load_entries(path))


def _entries(path: Optional[Union[str, Path]], entries: Optional[Sequence[Mapping[str, Any]]]) -> List[Mapping[str, Any]]:
    if entries is not None:
        return list(entries)
    p = Path(path) if path is not None else DEFAULT_PATH
    return list(_default_entries(str(p), p.stat().st_mtime_ns))


def saints_targets(entry: Mapping[str, Any]) -> List[Tuple[int, int]]:
    """Saints.Bible verses an entry's native verse maps onto (in the versification module's order)."""
    from ..lexica import versification as vf
    ref = entry["native_ref"]
    stream = NUMBERINGS[ref["numbering"]]
    return [(int(c), int(v)) for c, v in vf.to_saints(stream, ref["book"], int(ref["chapter"]), int(ref["verse"]))]


def entries_for_saints(book: str, chapter: int, verse: int, path: Optional[Union[str, Path]] = None,
                       entries: Optional[Sequence[Mapping[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Keyed entries attached to one Saints.Bible verse (copies, with ``saints_targets``, ``primary``, the
    non-voting ``label`` and ``human_signoff``, None when no human sign-off is recorded)."""
    from .refs import book as book_info
    slug = book_info(book).slug if is_canon_book(book) else str(book)
    want = (int(chapter), int(verse))
    out: List[Dict[str, Any]] = []
    for e in _entries(path, entries):
        if e.get("book") != slug:
            continue
        targets = saints_targets(e)
        if want not in targets:
            continue
        item = copy.deepcopy(dict(e))
        item.setdefault("human_signoff", None)
        item["saints_targets"] = [list(t) for t in targets]
        item["primary"] = targets[0] == want
        item["label"] = LABEL
        out.append(item)
    return out


__all__ = ["SCHEMA", "DEFAULT_PATH", "LABEL", "APPARATUS_BANDS", "CLASSIFICATIONS", "NUMBERINGS", "REQUIRED_FIELDS",
           "OPTIONAL_FIELDS", "FORBIDDEN_PROVENANCE_RE", "HUMAN_CLAIM_RE", "CODEX_VISUAL_PROVENANCE", "validate_entry",
           "load_report", "load_entries", "saints_targets", "entries_for_saints"]
