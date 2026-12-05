"""Generic ``ref<TAB>text`` importer -> one version record with a declared numbering and licence.

File format (UTF-8)::

    #title: Some version
    #language: syc
    #numbering: KJV            (MT, Sefaria-MT, KJV, Vulg-Stuttgart, Clementine, Studio-Greek, Saints, ...)
    #licence: Public Domain
    #naming: english           (english | vulgate | lxx | etcbc: how book names are read)
    Matthew 1:1<TAB>text ...
    matthew.1.2<TAB>text ...   (Studio slug or OSIS id with dots also accepted)

Header lines are ``#key: value`` before the first data line; any other ``#`` line is a comment.  Keyword
arguments override the header, except the licence: the file's own ``#licence`` is the licence evidence
and a caller's ``licence=`` can only make the record stricter (``registry.decide_rights``).  Without a
declared numbering (or with ``apply_profile=False``) the record says ``unknown`` and every Saints lookup
is labelled ``uncertain_alignment`` (identity assumed); the numbering never changes the rights.  Without a
licence label it is ``unknown`` and therefore ``local_only`` (``unverified_edition``).  A repeated
reference keeps the first line and is noted (never merged); an empty text marks the verse as
present-but-empty.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from . import registry as R
from .sword_versification import slug_for_book_name

_REF_BOOK_RE = re.compile(r"^\s*(?P<book>.+?)[\s.]+(?P<c>\d{1,3})\s*[:.]\s*(?P<v>\d{1,3})\s*$")
_REF_CV_RE = re.compile(r"^\s*(?P<c>\d{1,3})\s*[:.]\s*(?P<v>\d{1,3})\s*$")
_HEADER_RE = re.compile(r"^#\s*([A-Za-z_]+)\s*[:=]\s*(.*)$")
_HEADER_KEYS = {"title", "language", "lang", "script", "numbering", "licence", "license", "naming", "source_url",
                "url", "id", "tier", "book", "classification"}


def parse_ref(ref: str, naming: str = "english", default_book: Optional[str] = None) -> Tuple[Optional[str], int, int]:
    """``'1 Samuel 3:4'`` / ``'1-samuel.3.4'`` / ``'1Sam.3.4'`` / ``'3:4'`` (with ``default_book``) ->
    (slug or None for a book outside the Studio canon, chapter, verse).  ValueError when unreadable."""
    m = _REF_BOOK_RE.match(ref) or _REF_CV_RE.match(ref)
    if not m:
        raise ValueError("unreadable reference %r" % ref)
    book = (m.groupdict().get("book") or "").strip().strip(".")
    c, v = int(m.group("c")), int(m.group("v"))
    if not book:
        if default_book is None:
            raise ValueError("reference %r has no book and no default book was given" % ref)
        book = default_book
    return slug_for_book_name(book, naming), c, v


def load_record(path: Union[str, Path], numbering: Optional[str] = None, licence: Optional[str] = None,
                language: Optional[str] = None, script: Optional[str] = None, title: Optional[str] = None,
                record_id: Optional[str] = None, naming: Optional[str] = None, tier: Optional[int] = None,
                default_book: Optional[str] = None, source_url: Optional[str] = None, *,
                apply_profile: bool = True) -> R.VersionRecord:
    """One ``ref<TAB>text`` file -> one record.  ``apply_profile=False`` ignores the declared numbering
    (``unknown``); licence, tier and distribution are decided the same way either way."""
    p = Path(path)
    data = p.read_bytes()
    lines = data.decode("utf-8-sig").splitlines()
    header: Dict[str, str] = {}
    body_started = False
    rows: List[Tuple[int, str, str]] = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if line.startswith("#"):
            m = _HEADER_RE.match(line)
            if m and not body_started and m.group(1).lower() in _HEADER_KEYS:
                header[m.group(1).lower()] = m.group(2).strip()
            continue
        body_started = True
        if "\t" not in line:
            rows.append((n, line.strip(), ""))
            continue
        ref, text = line.split("\t", 1)
        rows.append((n, ref.strip(), text))
    num = (numbering or header.get("numbering") or R.NUMBERING_UNKNOWN) if apply_profile else R.NUMBERING_UNKNOWN
    own = header.get("licence") or header.get("license") or ""
    labels = [{"source": "file header #licence", "licence": own, "evidence": True}]
    if licence:
        labels.append({"source": "caller (licence=; restriction only)", "licence": licence, "evidence": False})
    nm = naming or header.get("naming") or "english"
    hdr_tier = header.get("tier")
    t = tier if tier is not None else (int(hdr_tier) if hdr_tier and hdr_tier.isdigit() else None)
    decision = R.decide_rights(labels, tier=t, path=str(p.absolute()))
    decision["profile_applied"] = bool(apply_profile)
    rec = R.make_record(
        id=record_id or header.get("id") or "tsv-" + re.sub(r"[^a-z0-9]+", "-", p.stem.lower()).strip("-"),
        title=title or header.get("title") or p.stem,
        language=language or header.get("language") or header.get("lang") or "und",
        script=script or header.get("script") or "",
        classification=header.get("classification") or language or header.get("language") or "",
        numbering=num, licence=decision["licence"], kind=R.KIND_TSV, source_path=p, tier=t,
        distribution=decision["distribution"], licence_decision=decision,
        source_url=source_url or header.get("source_url") or header.get("url") or "",
        sha256=hashlib.sha256(data).hexdigest(),
    )
    if R.norm_numbering(num) == R.NUMBERING_UNKNOWN:
        rec.notes.append("numbering not declared (%r): Saints lookups assume identity and are uncertain" % num)
    rec.edition = {"file": p.name, "header": header, "naming": nm}
    books: List[str] = []
    bad: List[str] = []
    dups: List[str] = []
    outside: Dict[str, int] = {}
    dflt = default_book or header.get("book")
    for n, ref, raw in rows:
        try:
            slug, c, v = parse_ref(ref, nm, dflt)
        except ValueError as exc:
            bad.append("line %d: %s" % (n, exc))
            continue
        if slug is None:
            outside[ref.split()[0]] = outside.get(ref.split()[0], 0) + 1
            continue
        key = (slug, c, v)
        if key in rec.verses or key in rec.empty_refs:
            dups.append("line %d: %s repeated (first kept)" % (n, ref))
            continue
        text = " ".join(raw.split())
        if text:
            rec.verses[key] = R.NativeVerse(slug, c, v, text, raw, "%s line %d (%s)" % (p.name, n, ref))
            if slug not in books:
                books.append(slug)
        else:
            rec.empty_refs.add(key)
    rec.books = tuple(books)
    if bad:
        rec.notes.append("%d unreadable lines: %s" % (len(bad), "; ".join(bad[:5])))
    if dups:
        rec.notes.append("%d repeated references: %s" % (len(dups), "; ".join(dups[:5])))
    if outside:
        rec.notes.append("books outside the Studio canon skipped: %s" % ", ".join("%s (%d)" % kv for kv in sorted(outside.items())))
    return rec
