"""Read-only loader and decoder of the Saints Concordance pack (schema ``saints-concordance-pack/v3``).

Files read (default folder ``<repo>/Saints-Concordance-Pack``; the ``pack_dir`` argument or the
environment variable ``CTS_TRILINGUAL_PACK_DIR`` override it)::

    saints-concordance-{heb,grc,lat}.json.gz       lemmas, roots, books and lemma_postings
    saints-concordance-{heb,grc,lat}-lex.json.gz   the same lemmas / roots / books without postings
    manifest.json                                  measured counts, licences, attribution

Pack layout (as read by ``saints-concordance-decoder.js``, the reference implementation):

* ``lemmas``: ``[id, lang, lemma, key, rootId, pos, gloss, formula, content(0/1), verseCount, translit]``;
* ``roots``: ``[id, lang, label, homograph, gloss, source, translit]``;
* ``books``: ``[order, slug, usfm, title]``;
* ``lemma_postings[str(id)]``: base64 of unsigned LEB128 varints (7 bits per byte, low group first,
  high bit = "more bytes follow"); each varint is the difference from the previous anchor id and the
  first is the difference from 0, so the decoded list is the running sum.

``decode_varints`` is a line-by-line port of ``decodeVarints`` in the JS decoder (it accumulates with
multiplication by powers of two in JS; Python's integers make ``<<`` equivalent and overflow-free).
Measured on the committed pack (4 Dec 2026, commit 8cba0d5): decoding every posting list gives exactly
the manifest's ``lemma_verse_pairs`` (heb 208,028; grc 353,687; lat 311,390), every list is strictly
increasing, every anchor has subverse 0, and every lemma's ``verseCount`` equals its decoded length.

Anchors are Saints.Bible verses (``book*10000000 + chapter*10000 + verse*10``).  The pack indexes
content words only, and files every word of a source verse under the FIRST Saints verse of a
one-to-several mapping (``studio.lexica.versification``): a Saints verse that is only a secondary
target of a shared source verse may lack lemmas its text really has.  Source verses without a Saints
counterpart (extra-site verses) are not in the packs at all.

An absent pack (or an absent language file) is not an error: the loader reports ``missing_data``.

``ConcordancePack.info()`` / ``LanguagePack.info()`` describe the pack for reports with portable provenance only:
file NAMES, the folder as ``exports.portable_location`` gives it (``Saints-Concordance-Pack`` inside the
repository, ``<external>`` elsewhere) and the manifest's line-ending independent sha256 (``snapshot``); never an
absolute path.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .. import catalog
from .refs import (
    LANGS,
    PACK_CODES,
    PRESENT,
    STATUS_MISSING_DATA,
    cross_check_pack_books,
    decode_anchor,
    encode_anchor,
    norm_lang,
)

ENV_PACK_DIR = "CTS_TRILINGUAL_PACK_DIR"
PACK_DIRNAME = "Saints-Concordance-Pack"
SCHEMA = "saints-concordance-pack/v3"
LEX_SCHEMA = SCHEMA + ".lex"


def default_pack_dir() -> Path:
    """``$CTS_TRILINGUAL_PACK_DIR`` when set, else ``<repo>/Saints-Concordance-Pack`` (read at call time)."""
    env = os.environ.get(ENV_PACK_DIR)
    return Path(env) if env else Path(catalog.STUDIO_ROOT) / PACK_DIRNAME


def pack_file(lang: str, lex: bool = False) -> str:
    return "saints-concordance-%s%s.json.gz" % (PACK_CODES[norm_lang(lang)], "-lex" if lex else "")


def decode_varints(b64: Optional[str]) -> List[int]:
    """Decode one ``lemma_postings`` value into its sorted anchor ids (port of ``decodeVarints``).

    An empty / missing value gives ``[]``.  A truncated final varint (high bit set on the last byte) is
    dropped, exactly as the JS loop leaves an unfinished accumulator unused.
    """
    if not b64:
        return []
    # atob() is "forgiving": it ignores ASCII whitespace and accepts missing '=' padding.
    s = re.sub(r"[\t\n\f\r ]", "", str(b64))
    if len(s) % 4:
        s += "=" * (-len(s) % 4)
    try:
        raw = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("posting list is not valid base64: %s" % exc) from None
    out: List[int] = []
    acc = shift = prev = 0
    for b in raw:
        acc += (b & 0x7F) << shift
        if b & 0x80:
            shift += 7
        else:
            prev += acc
            out.append(prev)
            acc = shift = 0
    return out


def encode_varints(anchors: Iterable[int]) -> str:
    """Inverse of ``decode_varints`` for sorted, non-negative anchors (used by tests / fixtures)."""
    out = bytearray()
    prev = 0
    for a in anchors:
        a = int(a)
        delta = a - prev
        if delta < 0:
            raise ValueError("anchors must be sorted ascending")
        prev = a
        while True:
            byte = delta & 0x7F
            delta >>= 7
            if delta:
                out.append(byte | 0x80)
            else:
                out.append(byte)
                break
    return base64.b64encode(bytes(out)).decode("ascii")


@dataclass(frozen=True)
class Lemma:
    id: int
    lang: str            # pack code: 'heb' / 'grc' / 'lat'
    lemma: str
    key: str             # Strong's-style key ('H7225', 'G0746') or 'lat:<lemma>'
    root_id: int
    pos: str
    gloss: str
    formula: str
    content: bool
    verse_count: int
    translit: str

    @classmethod
    def from_row(cls, row: Sequence[Any]) -> "Lemma":
        return cls(int(row[0]), str(row[1]), str(row[2]), str(row[3] or ""), int(row[4] or 0), str(row[5] or ""),
                   str(row[6] or ""), str(row[7] or ""), bool(row[8]) if len(row) > 8 else True,
                   int(row[9] or 0) if len(row) > 9 else 0, str(row[10] or "") if len(row) > 10 else "")

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "lang": self.lang, "lemma": self.lemma, "key": self.key, "root_id": self.root_id,
                "pos": self.pos, "gloss": self.gloss, "formula": self.formula, "content": self.content,
                "verse_count": self.verse_count, "translit": self.translit}


@dataclass(frozen=True)
class Root:
    id: int
    lang: str
    label: str
    homograph: Any
    gloss: str
    source: str
    translit: str

    @classmethod
    def from_row(cls, row: Sequence[Any]) -> "Root":
        return cls(int(row[0]), str(row[1]), str(row[2]), row[3] if len(row) > 3 else None,
                   str(row[4] or "") if len(row) > 4 else "", str(row[5] or "") if len(row) > 5 else "",
                   str(row[6] or "") if len(row) > 6 else "")


def _read_gz_json(path: Path) -> Any:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


class LanguagePack:
    """The pack of one language.  ``status`` is ``present`` or ``missing_data`` (with ``reason``).

    ``postings_status`` says whether verse postings are available: a lex-only pack has lemma
    information but no postings (``missing_data`` / ``postings_file_absent``).
    """

    def __init__(self, lang: str, pack_dir: Path) -> None:
        self.lang = norm_lang(lang)
        self.code = PACK_CODES[self.lang]
        self.pack_dir = Path(pack_dir)
        self.status = STATUS_MISSING_DATA
        self.reason = "pack_file_absent"
        self.postings_status = STATUS_MISSING_DATA
        self.postings_reason = "pack_file_absent"
        self.path: Optional[Path] = None
        self.meta: Mapping[str, Any] = MappingProxyType({})
        self.books: Tuple[Tuple[Any, ...], ...] = ()
        self.lemmas: Mapping[int, Lemma] = MappingProxyType({})
        self.roots: Mapping[int, Root] = MappingProxyType({})
        self.by_key: Mapping[str, Lemma] = MappingProxyType({})
        self._postings: Mapping[str, str] = MappingProxyType({})
        self._decoded: Dict[int, Tuple[int, ...]] = {}
        self._inverted: Optional[Mapping[int, FrozenSet[int]]] = None
        self._load()

    # -- loading ------------------------------------------------------------------------------------
    def _load(self) -> None:
        main = self.pack_dir / pack_file(self.lang)
        lex = self.pack_dir / pack_file(self.lang, lex=True)
        payload = None
        if main.is_file():
            payload = _read_gz_json(main)
            if payload.get("schema") != SCHEMA:
                raise ValueError("%s: unsupported pack schema %r" % (main, payload.get("schema")))
            self.path = main
            self.postings_status, self.postings_reason = PRESENT, "ok"
        elif lex.is_file():
            payload = _read_gz_json(lex)
            if payload.get("schema") not in (LEX_SCHEMA, SCHEMA):
                raise ValueError("%s: unsupported pack schema %r" % (lex, payload.get("schema")))
            self.path = lex
            self.postings_status, self.postings_reason = STATUS_MISSING_DATA, "postings_file_absent"
        if payload is None:
            return
        if payload.get("language") not in (None, self.code):
            raise ValueError("%s: language %r, expected %r" % (self.path, payload.get("language"), self.code))
        self.status, self.reason = PRESENT, "ok"
        self.meta = MappingProxyType({k: payload.get(k) for k in ("schema", "language", "licence", "numbering",
                                                                  "changes", "attribution") if k in payload})
        self.books = tuple(tuple(b) for b in payload.get("books") or [])
        lemmas = {}
        by_key = {}
        for row in payload.get("lemmas") or []:
            lem = Lemma.from_row(row)
            lemmas[lem.id] = lem
            if lem.key:
                by_key[lem.key] = lem
        self.lemmas = MappingProxyType(lemmas)
        self.by_key = MappingProxyType(by_key)
        self.roots = MappingProxyType({r.id: r for r in (Root.from_row(x) for x in payload.get("roots") or [])})
        self._postings = MappingProxyType(dict(payload.get("lemma_postings") or {}))

    @property
    def present(self) -> bool:
        return self.status == PRESENT

    @property
    def licence(self) -> str:
        return str(self.meta.get("licence") or "")

    # -- lemma information --------------------------------------------------------------------------
    def lemma(self, id_or_key: Union[int, str]) -> Optional[Lemma]:
        """Lemma by numeric id or by key (Strong's 'G0746' / 'H7225' / 'lat:caput'), like ``c.lemma``."""
        if isinstance(id_or_key, int):
            return self.lemmas.get(id_or_key)
        s = str(id_or_key)
        if s.isdigit():
            return self.lemmas.get(int(s))
        return self.by_key.get(s)

    def root(self, root_id: int) -> Optional[Root]:
        return self.roots.get(int(root_id))

    # -- postings ------------------------------------------------------------------------------------
    def lemma_anchors(self, id_or_key: Union[int, str]) -> Tuple[int, ...]:
        """Sorted Saints anchor ids where the lemma occurs (``c.lemmaVerses``); () when unknown."""
        lem = self.lemma(id_or_key)
        if lem is None:
            return ()
        hit = self._decoded.get(lem.id)
        if hit is None:
            hit = tuple(decode_varints(self._postings.get(str(lem.id))))
            self._decoded[lem.id] = hit
        return hit

    def lemma_refs(self, id_or_key: Union[int, str]) -> List[Tuple[str, int, int]]:
        """(slug, chapter, verse) of every Saints verse of the lemma."""
        out = []
        for a in self.lemma_anchors(id_or_key):
            d = decode_anchor(a)
            out.append((self._slug(d.book_order), d.chapter, d.verse))
        return out

    def _slug(self, order: int) -> str:
        for b in self.books:
            if int(b[0]) == order:
                return str(b[1])
        from .refs import book
        return book(order).slug

    def inverted(self) -> Mapping[int, FrozenSet[int]]:
        """{anchor id: frozenset(lemma ids)} over every posting (built once, on first use)."""
        if self._inverted is None:
            inv: Dict[int, set] = {}
            for key in self._postings:
                lid = int(key)
                for a in self.lemma_anchors(lid):
                    inv.setdefault(a, set()).add(lid)
            self._inverted = MappingProxyType({a: frozenset(s) for a, s in inv.items()})
        return self._inverted

    def anchor_lemmas(self, anchor: int) -> FrozenSet[int]:
        return self.inverted().get(int(anchor), frozenset())

    def verse_lemmas(self, book_slug: str, chapter: int, verse: int) -> FrozenSet[int]:
        """Lemma ids filed under a Saints.Bible verse (content words only)."""
        return self.anchor_lemmas(encode_anchor(book_slug, chapter, verse))

    def info(self) -> Dict[str, Any]:
        """Portable description (file name only, no folder): status, postings, schema, licence."""
        return {"lang": self.lang, "code": self.code, "status": self.status, "reason": self.reason,
                "postings_status": self.postings_status, "postings_reason": self.postings_reason,
                "file": self.path.name if self.path is not None else None,
                "schema": self.meta.get("schema"), "licence": self.licence or None}

    def measured(self) -> Dict[str, int]:
        """Counts measured by decoding this file (compare with the manifest's ``measured`` block)."""
        pairs = sum(len(self.lemma_anchors(int(k))) for k in self._postings)
        return {"lemmas": len(self.lemmas), "roots": len(self.roots), "lemma_verse_pairs": pairs,
                "posting_lists": len(self._postings), "anchors": len(self.inverted())}


class ConcordancePack:
    """The three language packs plus the manifest.  Absent files give ``missing_data``, not errors.

    >>> pack = ConcordancePack()                                  # doctest: +SKIP
    >>> pack.lang('greek').lemma('G4983').lemma                   # doctest: +SKIP
    'σῶμα'
    """

    def __init__(self, pack_dir: Optional[Any] = None, langs: Sequence[str] = LANGS) -> None:
        self.pack_dir = Path(pack_dir) if pack_dir is not None else default_pack_dir()
        self.manifest: Optional[Dict[str, Any]] = None
        mpath = self.pack_dir / "manifest.json"
        if mpath.is_file():
            with open(mpath, "r", encoding="utf-8") as fh:
                self.manifest = json.load(fh)
        self._langs: Dict[str, LanguagePack] = {norm_lang(l): LanguagePack(l, self.pack_dir) for l in langs}

    def lang(self, lang: str) -> LanguagePack:
        key = norm_lang(lang)
        if key not in self._langs:
            self._langs[key] = LanguagePack(key, self.pack_dir)
        return self._langs[key]

    def __getitem__(self, lang: str) -> LanguagePack:
        return self.lang(lang)

    @property
    def present_languages(self) -> List[str]:
        return [l for l, p in self._langs.items() if p.present]

    def status(self, lang: str) -> Tuple[str, str]:
        p = self.lang(lang)
        return p.status, p.reason

    def verse_lemmas(self, lang: str, book_slug: str, chapter: int, verse: int) -> FrozenSet[int]:
        return self.lang(lang).verse_lemmas(book_slug, chapter, verse)

    def info(self) -> Dict[str, Any]:
        """Portable provenance of the pack: folder label (``exports.portable_location``), manifest name and its
        text sha256 (CR LF -> LF; ``snapshot.text_digest_bytes``), and ``LanguagePack.info()`` per language."""
        from .exports import portable_location
        from .snapshot import text_digest_bytes
        mpath = self.pack_dir / "manifest.json"
        digest = None
        if self.manifest is not None:
            try:
                digest = text_digest_bytes(mpath.read_bytes())
            except OSError:
                digest = None
        return {"pack_dir": portable_location(self.pack_dir),
                "manifest": "manifest.json" if self.manifest is not None else None,
                "manifest_sha256": digest, "schema": SCHEMA,
                "languages": {l: p.info() for l, p in self._langs.items()}}

    def verify_against_manifest(self) -> Dict[str, Dict[str, Any]]:
        """Per language: the manifest's measured counts, the decoded counts, and whether they agree.

        Compared: ``lemmas``, ``roots``, ``lemma_verse_pairs``.  Also reports the pack ``books`` list
        checked against the catalogue (``refs.cross_check_pack_books``).
        """
        out: Dict[str, Dict[str, Any]] = {}
        measured = (self.manifest or {}).get("measured", {})
        for lang, p in self._langs.items():
            if not p.present:
                out[lang] = {"status": p.status, "reason": p.reason}
                continue
            got = p.measured()
            want = measured.get(p.code, {})
            cmp = {k: {"manifest": want.get(k), "decoded": got[k], "match": want.get(k) == got[k]}
                   for k in ("lemmas", "roots", "lemma_verse_pairs") if p.postings_status == PRESENT or k != "lemma_verse_pairs"}
            out[lang] = {"status": p.status, "postings": p.postings_status, "counts": cmp,
                         "all_match": bool(want) and all(c["match"] for c in cmp.values()),
                         "books_problems": cross_check_pack_books(p.books)}
        return out


__all__ = ["ENV_PACK_DIR", "SCHEMA", "LEX_SCHEMA", "default_pack_dir", "pack_file", "decode_varints",
           "encode_varints", "Lemma", "Root", "LanguagePack", "ConcordancePack"]
