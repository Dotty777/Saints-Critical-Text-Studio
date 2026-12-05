"""Synthetic fixtures for the trilingual-layer tests (data and file builders only).

Importing this module imports nothing from ``studio`` and touches no file: every builder takes an explicit
target folder, which the tests create with ``tempfile``.  The texts are invented placeholders
("grc ps 9:1"), never copied from an edition, so the fixtures carry no licence of their own.

What is here:

* ``FIXTURE_BOOKS`` / ``EXPORT_DIRS``: the few catalogue facts the builders need (order, folder, division),
  copied from ``studio.catalog`` so the module stays import-free; a test checks they still agree;
* ``verse_row`` / ``chapter_payload`` / ``write_chapter``: chapter-export JSON in the layout written by
  ``studio.exporter`` (``<root>/Saints-<Lang>-Critical-Text/<division>/<NN_Book>/<NN_Book>_<CC>_Critical_Text.json``);
* ``psalms_9_10_tree``: Greek / Hebrew / Latin Psalms 9-11 with each verse's text naming its own source
  reference, so a test can see which source verse a Saints verse's text came from;
* licence-gate witnesses: ``TIER5_SIGLUM`` (one of ``studio.exporter.KNOWN_TIER5_SIGLA``), an NC witness, a
  witness with no licence, an undescribed siglum and the group label ``all other witnesses``;
* ``leb128_b64`` / ``pack_payload`` / ``write_pack``: a Concordance pack (schema v3) with a varint encoder
  written independently of ``studio.trilingual.pack``;
* exports newer than the public snapshot (the owner's local Studio, 5 Dec 2026): ``daniel_13_14_tree`` (Greek
  Susanna / Bel as Daniel 13-14, which the pinned Greek inventory lacks; Latin 13-14, which it has),
  ``tobit_tree`` (a book outside the 70-book canon, ``NON_CANON_BOOKS``) and ``csp_chapter_payload`` (readings of
  the Codex Sinaiticus Project OT witness ``א (01) [CSP-OT]`` with an NC licence, no licence, a claimed open
  licence, a re-spelt siglum or no metadata at all).

Test helpers (they import ``studio.trilingual`` lazily, inside the function, so importing this module still
touches nothing):

* ``public_snapshot_status`` / ``require_public_snapshot``: exact-count assertions measured on the public snapshot
  (GitHub main 8cba0d5) run only when the inputs are that snapshot (``studio.trilingual.snapshot``); otherwise the
  test is skipped with a message naming what differs ("local mode");
* ``local_mode_invariants`` (and the ``check_*`` helpers it uses): invariants that hold on ANY exports -- statuses
  in the vocabulary, cardinality consistent with the refs, 0/1/many preserved through the export lookups,
  well-formed source-only rows (including ``not_in_pinned_versification``), the open-only exclusion;
* ``absolute_path_hits``: absolute paths (POSIX, drive letters, UNC, given folders) inside serialised output.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

# slug -> (order, folder_name, division, usfm, title), as in studio.catalog.BOOKS
FIXTURE_BOOKS: Dict[str, Tuple[int, str, str, str, str]] = {
    "genesis": (1, "01_Genesis", "01_Law", "GEN", "Genesis"),
    "psalms": (21, "21_Psalms", "03_Wisdom", "PSA", "Psalms"),
    "sirach": (27, "27_Sirach", "03_Wisdom", "SIR", "Sirach"),
    "jeremiah": (29, "29_Jeremiah", "04_Providence", "JER", "Jeremiah"),
    "esther": (17, "17_Esther", "02_Judgement", "EST", "Esther"),
    "daniel": (31, "31_Daniel", "04_Providence", "DAN", "Daniel"),
    "romans": (49, "49_Romans", "06_Discipleship", "ROM", "Romans"),
    "hebrews": (62, "62_Hebrews", "06_Discipleship", "HEB", "Hebrews"),
}

# Books outside the 70-book canon of this checkout, as a newer local export may file them (the order number
# and folder are the fixture's choice: nothing in the reader relies on them).
NON_CANON_BOOKS: Dict[str, Tuple[int, str, str, str, str]] = {
    "tobit": (71, "71_Tobit", "04_Providence", "TOB", "Tobit"),
}


def _book_entry(book: str) -> Tuple[int, str, str, str, str]:
    return FIXTURE_BOOKS[book] if book in FIXTURE_BOOKS else NON_CANON_BOOKS[book]


EXPORT_DIRS: Dict[str, str] = {
    "greek": "Saints-Greek-Critical-Text",
    "hebrew": "Saints-Hebrew-Critical-Text",
    "latin": "Saints-Latin-Critical-Text",
}

PACK_CODES: Dict[str, str] = {"greek": "grc", "hebrew": "heb", "latin": "lat"}

# --- witnesses ---------------------------------------------------------------------------------------

OPEN_WITNESSES: Dict[str, List[Dict[str, Any]]] = {
    "greek": [{"siglum": "Swete-Amicarelli", "title": "synthetic Swete copy", "tier": 1, "weight": 0.93,
               "license": "GPL-3.0"},
              {"siglum": "Sixtine/Brenton", "title": "synthetic Brenton copy", "tier": 2, "weight": 0.8,
               "license": "Public Domain"}],
    "hebrew": [{"siglum": "WLC (L)", "title": "synthetic WLC", "tier": 1, "weight": 0.9, "license": "Public Domain"}],
    "latin": [{"siglum": "Clem1598-USFX", "title": "synthetic Clementine", "tier": 1, "weight": 0.9,
               "license": "Public Domain"}],
}
OPEN_APPARATUS_WITNESS = {"siglum": "LXX-Orthodox (Οʹ)", "title": "synthetic apparatus edition", "tier": 3,
                          "license": "Public Domain", "role": "apparatus only (recorded, not voting)"}

TIER5_SIGLUM = "Rahlfs (1935)"                     # in studio.exporter.KNOWN_TIER5_SIGLA
TIER5_WITNESS = {"siglum": TIER5_SIGLUM, "title": "synthetic Tier 5 edition", "tier": 5,
                 "license": "CC BY-NC-SA 4.0", "role": "apparatus only (recorded, not voting)"}
NC_SIGLUM = "NC-Synthetic"
NC_WITNESS = {"siglum": NC_SIGLUM, "title": "synthetic NonCommercial witness", "tier": 4,
              "license": "CC BY-NC 4.0", "role": "apparatus only (recorded, not voting)"}
ND_SIGLUM = "ND-Synthetic"
ND_WITNESS = {"siglum": ND_SIGLUM, "title": "synthetic NoDerivatives witness", "tier": 3,
              "license": "CC BY-ND 4.0", "role": "apparatus only (recorded, not voting)"}
NOLICENCE_SIGLUM = "NoLicence-Synthetic"
NOLICENCE_WITNESS = {"siglum": NOLICENCE_SIGLUM, "title": "synthetic witness without a licence", "tier": 3,
                     "license": "", "role": "apparatus only (recorded, not voting)"}
UNDESCRIBED_SIGLUM = "Undescribed-Synthetic"       # used in readings but absent from the witness lists
GROUP_LABEL = "all other witnesses"

LOCAL_ONLY_SIGLA = (TIER5_SIGLUM, NC_SIGLUM, ND_SIGLUM, NOLICENCE_SIGLUM, UNDESCRIBED_SIGLUM)


# --- chapter exports ---------------------------------------------------------------------------------

def verse_row(verse: int, text: str, readings: Optional[Mapping[str, str]] = None,
              apparatus: Optional[Sequence[Mapping[str, Any]]] = None, *, confidence: float = 0.99,
              needs_review: bool = False, apparatus_witnesses: Sequence[str] = (), rationale: str = "",
              analysis: Sequence[Mapping[str, Any]] = (), absent: Sequence[str] = ()) -> Dict[str, Any]:
    """One ``verses[*]`` row of a chapter export."""
    return {
        "id": 1000 + int(verse), "verse": int(verse), "critical_text": text, "confidence": confidence,
        "decision_source": "synthetic fixture", "witness_readings": dict(readings or {}),
        "absent_witnesses": list(absent), "witness_refs": {}, "apparatus_witnesses": list(apparatus_witnesses),
        "apparatus": [dict(u) for u in (apparatus or [])], "disregarded": [], "rationale": rationale,
        "human_locked": False, "analysis": [dict(a) for a in analysis], "needs_review": needs_review,
    }


def apparatus_unit(lemma: str, lemma_witnesses: Sequence[str], variants: Sequence[Tuple[str, Sequence[str]]],
                   note: str = "") -> Dict[str, Any]:
    return {"slot_index": -1, "lemma": lemma, "lemma_witnesses": list(lemma_witnesses),
            "variants": [{"reading": r, "witnesses": list(w), "weight_sum": 0.0} for r, w in variants],
            "note": note, "word_index": 0, "word_count": 1, "kind": "word", "variant_type": "", "analysis": [],
            "lemma_key": "", "confidence": 0.99, "credited_witnesses": []}


def chapter_payload(lang: str, book: str, chapter: int, verses: Mapping[int, Union[str, Mapping[str, Any]]], *,
                    admitted: Optional[Sequence[Mapping[str, Any]]] = None,
                    apparatus_witnesses: Sequence[Mapping[str, Any]] = (),
                    versification_notes: Sequence[str] = ()) -> Dict[str, Any]:
    """A chapter export payload.  ``verses`` maps verse number -> text (an open reading by the first
    admitted witness is added) or -> a full ``verse_row`` dict."""
    order, folder, division, usfm, title = _book_entry(book)
    adm = [dict(w) for w in (admitted if admitted is not None else OPEN_WITNESSES[lang])]
    rows = []
    for v in sorted(verses):
        item = verses[v]
        if isinstance(item, str):
            rows.append(verse_row(v, item, {adm[0]["siglum"]: item} if adm else {}))
        else:
            rows.append(dict(item))
    return {
        "edition": "Synthetic %s fixture" % lang, "language": lang, "division": division, "book_slug": book,
        "book_title": title, "usfm_code": usfm, "chapter": int(chapter), "model_used": "none",
        "updated_at": "2026-12-04T00:00:00Z", "versification": "synthetic", "versification_anchor": adm[0]["siglum"] if adm else "",
        "orthographic_base": adm[0]["siglum"] if adm else "", "versification_notes": list(versification_notes),
        "admitted_witnesses": adm, "apparatus_witnesses": [dict(w) for w in apparatus_witnesses], "verses": rows,
    }


def chapter_path(root: Union[str, Path], lang: str, book: str, chapter: int, pad: Optional[int] = None, *,
                 folder: Optional[str] = None) -> Path:
    """Where the exporter files a chapter; ``folder`` ('17_Tobit') overrides the book's folder (and file prefix)."""
    order, book_folder, division, _usfm, _title = _book_entry(book)
    folder = folder or book_folder
    width = pad if pad is not None else (3 if chapter >= 100 else 2)
    return Path(root) / EXPORT_DIRS[lang] / division / folder / ("%s_%0*d_Critical_Text.json" % (folder, width, chapter))


def write_chapter(root: Union[str, Path], payload: Mapping[str, Any], pad: Optional[int] = None, *,
                  folder: Optional[str] = None, crlf: bool = False) -> Path:
    """Write a chapter export; ``crlf`` writes Windows line endings (as a ``core.autocrlf`` checkout has)."""
    path = chapter_path(root, payload["language"], payload["book_slug"], int(payload["chapter"]), pad, folder=folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return path


def placeholder(lang: str, book: str, chapter: int, verse: int) -> str:
    """The synthetic text of a source verse: it names its own language and source reference."""
    return "%s %s %d:%d" % (PACK_CODES[lang], book, chapter, verse)


# Native verse counts of Psalms 9-11 (Studio Greek = LXX, Hebrew = MT, Latin = Clementine), from
# studio.lexica.versification.inventory on 4 Dec 2026.
PSALMS_9_11_COUNTS: Dict[str, Dict[int, int]] = {
    "greek": {9: 39, 10: 7, 11: 9},
    "hebrew": {9: 21, 10: 18, 11: 7},
    "latin": {9: 39, 10: 8, 11: 9},
}


def psalms_9_10_tree(root: Union[str, Path], *, skip: Iterable[Tuple[str, int, int]] = (),
                     omit_chapters: Iterable[Tuple[str, int]] = ()) -> Path:
    """Write Psalms 9-11 in all three languages under ``root``; return ``root``.

    ``skip`` drops single verses (lang, chapter, verse) from their file (-> missing_material);
    ``omit_chapters`` leaves out whole chapter files (lang, chapter) (-> missing_data).
    """
    skip_set = set(skip)
    omit = set(omit_chapters)
    for lang, chapters in PSALMS_9_11_COUNTS.items():
        for ch, n in chapters.items():
            if (lang, ch) in omit:
                continue
            verses = {v: placeholder(lang, "psalms", ch, v) for v in range(1, n + 1) if (lang, ch, v) not in skip_set}
            write_chapter(root, chapter_payload(lang, "psalms", ch, verses))
    return Path(root)


def gate_chapter_payload() -> Dict[str, Any]:
    """Greek Psalms 39 (synthetic) mixing open and local-only witnesses, for the licence-gate tests."""
    open_sig = OPEN_WITNESSES["greek"][0]["siglum"]
    other = OPEN_WITNESSES["greek"][1]["siglum"]
    v7 = verse_row(
        7, "grc open text seven",
        readings={open_sig: "grc open text seven", other: "grc open text seven",
                  TIER5_SIGLUM: "tier five words", NC_SIGLUM: "nc words", ND_SIGLUM: "nd words",
                  NOLICENCE_SIGLUM: "no licence words", UNDESCRIBED_SIGLUM: "undescribed words"},
        apparatus=[
            apparatus_unit("seven", [open_sig, other], [("septem", [TIER5_SIGLUM])],
                           note="Reading of an apparatus witness (recorded in the apparatus; it does not vote)."),
            apparatus_unit("open", [open_sig], [("aperta", [OPEN_APPARATUS_WITNESS["siglum"], NC_SIGLUM])],
                           note="Only %s and LXX-Orthodox (Οʹ) read aperta." % NC_SIGLUM),
            apparatus_unit("text", [open_sig, other, TIER5_SIGLUM], [("om.", [GROUP_LABEL])]),
        ],
        apparatus_witnesses=[OPEN_APPARATUS_WITNESS["siglum"], TIER5_SIGLUM, NC_SIGLUM],
        rationale="Unanimous apart from %s." % TIER5_SIGLUM,
        analysis=[{"canon": "synthetic", "note": "%s agrees with B" % TIER5_SIGLUM},
                  {"canon": "synthetic", "note": "open note"}],
        absent=[UNDESCRIBED_SIGLUM],
    )
    v8 = verse_row(8, "⟦grc bracketed eight⟧", readings={open_sig: "⟦grc bracketed eight⟧"},
                   rationale="Printed inside brackets.", needs_review=True, confidence=0.5)
    return chapter_payload(
        "greek", "psalms", 39, {7: v7, 8: v8},
        apparatus_witnesses=[OPEN_APPARATUS_WITNESS, TIER5_WITNESS, NC_WITNESS, ND_WITNESS, NOLICENCE_WITNESS],
        versification_notes=["%s: 39:7 re-aligned" % TIER5_SIGLUM, "Swete-Amicarelli: 39:8 kept"],
    )


# --- Concordance pack --------------------------------------------------------------------------------

def leb128_b64(anchors: Iterable[int]) -> str:
    """Base64 of unsigned LEB128 deltas (first value from 0) — written independently of the decoder."""
    data = bytearray()
    prev = 0
    for a in sorted(int(x) for x in anchors):
        n = a - prev
        prev = a
        groups = []
        while True:
            groups.append(n & 0x7F)
            n >>= 7
            if not n:
                break
        for i, g in enumerate(groups):
            data.append(g | (0x80 if i < len(groups) - 1 else 0))
    return base64.b64encode(bytes(data)).decode("ascii")


def anchor(order: int, chapter: int, verse: int, subverse: int = 0) -> int:
    return order * 10_000_000 + chapter * 10_000 + verse * 10 + subverse


PACK_BOOKS = [[o, s, u, t] for s, (o, _f, _d, u, t) in sorted(FIXTURE_BOOKS.items(), key=lambda kv: kv[1][0])]


def pack_payload(code: str, lemmas: Sequence[Sequence[Any]], postings: Mapping[int, Sequence[int]], *,
                 lex: bool = False, books: Optional[Sequence[Sequence[Any]]] = None,
                 roots: Optional[Sequence[Sequence[Any]]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "schema": "saints-concordance-pack/v3" + (".lex" if lex else ""), "language": code,
        "licence": "CC BY 4.0", "numbering": "Saints.Bible (synthetic)", "attribution": [], "changes": "synthetic",
        "books": [list(b) for b in (books if books is not None else PACK_BOOKS)],
        "roots": [list(r) for r in (roots or [[1, code, "root", 1, "root gloss", "synthetic", ""]])],
        "lemmas": [list(l) for l in lemmas],
    }
    if not lex:
        out["lemma_postings"] = {str(k): leb128_b64(v) for k, v in postings.items()}
    return out


def write_gz_json(path: Union[str, Path], obj: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False)
    return path


def write_pack(root: Union[str, Path], packs: Mapping[str, Tuple[Sequence[Sequence[Any]], Mapping[int, Sequence[int]]]],
               *, manifest: Optional[Mapping[str, Any]] = None, with_lex: bool = True,
               main: bool = True) -> Path:
    """Write ``saints-concordance-<code>.json.gz`` (+ ``-lex``) for each language in ``packs``
    ({lang: (lemmas, postings)}) and a manifest whose ``measured`` block is computed from the input."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    measured: Dict[str, Dict[str, int]] = {}
    for lang, (lemmas, postings) in packs.items():
        code = PACK_CODES[lang]
        if main:
            write_gz_json(root / ("saints-concordance-%s.json.gz" % code), pack_payload(code, lemmas, postings))
        if with_lex:
            write_gz_json(root / ("saints-concordance-%s-lex.json.gz" % code),
                          pack_payload(code, lemmas, postings, lex=True))
        measured[code] = {"lemmas": len(lemmas), "roots": 1,
                          "lemma_verse_pairs": sum(len(set(v)) for v in postings.values())}
    man = dict(manifest) if manifest is not None else {"schema": "saints-concordance-pack/v3", "measured": measured}
    (root / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return root


def synthetic_lemmas(code: str) -> List[List[Any]]:
    """Three lemmas [id, lang, lemma, key, rootId, pos, gloss, formula, content, verseCount, translit]."""
    return [
        [1, code, "%s-body" % code, "%s:K1" % code, 1, "N", "body", "", 1, 2, "body"],
        [2, code, "%s-ear" % code, "%s:K2" % code, 1, "N", "ear", "", 1, 1, "ozen"],
        [3, code, "%s-offer" % code, "%s:K3" % code, 1, "V", "offer", "", 1, 3, ""],
    ]


# --- exports newer than the public snapshot (local mode) -----------------------------------------------

#: Studio Greek Daniel 12 has 13 verses (pinned inventory); the Theodotion Susanna / Bel of a newer local
#: export filed as Daniel 13-14 (64 / 42 verses here: invented counts, the reader must not care) and the
#: Vulgate's Daniel 13 (65) and 14 (42), which ARE in the pinned Latin inventory.
DANIEL_LOCAL_COUNTS: Dict[str, Dict[int, int]] = {
    "greek": {12: 13, 13: 64, 14: 42},
    "hebrew": {12: 13},
    "latin": {12: 13, 13: 65, 14: 42},
}


def daniel_13_14_tree(root: Union[str, Path], *, extra_greek_3: Sequence[int] = ()) -> Path:
    """Daniel 12-14 as a newer local export may hold them (``DANIEL_LOCAL_COUNTS``); ``extra_greek_3`` also
    writes a Greek Daniel 3 holding the pinned verses 66 and 71 plus the given verses (e.g. 67, which the pinned
    Studio Greek lacks)."""
    for lang, chapters in DANIEL_LOCAL_COUNTS.items():
        for ch, n in chapters.items():
            write_chapter(root, chapter_payload(lang, "daniel", ch,
                                                {v: placeholder(lang, "daniel", ch, v) for v in range(1, n + 1)}))
    if extra_greek_3:
        verses = sorted({66, 71} | {int(v) for v in extra_greek_3})
        write_chapter(root, chapter_payload("greek", "daniel", 3, {v: placeholder("greek", "daniel", 3, v) for v in verses}))
    return Path(root)


#: Tobit chapters written by ``tobit_tree`` (invented verse counts).
TOBIT_COUNTS: Dict[int, int] = {1: 22, 2: 14}


def tobit_tree(root: Union[str, Path], langs: Sequence[str] = ("greek", "latin"), *,
               folder: Optional[str] = None, chapters: Optional[Mapping[int, int]] = None) -> Path:
    """Tobit (not one of the 70 books) in ``langs``; ``folder`` (e.g. '17_Tobit', the order number of a canon
    book) files it under another number."""
    for lang in langs:
        for ch, n in (chapters or TOBIT_COUNTS).items():
            write_chapter(root, chapter_payload(lang, "tobit", ch, {v: placeholder(lang, "tobit", ch, v)
                                                                    for v in range(1, n + 1)}), folder=folder)
    return Path(root)


CSP_SIGLUM = "א (01) [CSP-OT]"                       # in studio.exporter.KNOWN_TIER5_SIGLA
CSP_TITLE = "Codex Sinaiticus Project Full TEI-XML v1.95 — Greek OT (synthetic)"
CSP_VARIANTS: Dict[str, Dict[str, Any]] = {
    # how a newer local export may describe the witness (the gate must close on every one)
    "nc": {"siglum": CSP_SIGLUM, "title": CSP_TITLE, "tier": 5, "license": "CC BY-NC-SA 3.0",
           "role": "apparatus only (recorded, not voting)"},
    "no_licence": {"siglum": CSP_SIGLUM, "title": CSP_TITLE, "tier": 4, "license": "",
                   "role": "apparatus only (recorded, not voting)"},
    "claims_open": {"siglum": CSP_SIGLUM, "title": CSP_TITLE, "tier": 3, "license": "CC BY-SA 4.0",
                    "role": "apparatus only (recorded, not voting)"},
    "respelt": {"siglum": "א  (01)\u00a0[CSP-OT]", "title": "synthetic", "tier": 3, "license": "CC BY-SA 4.0",
                "role": "apparatus only (recorded, not voting)"},
    "other_siglum": {"siglum": "S [CSP OT]", "title": "synthetic", "tier": 3, "license": "Public Domain",
                     "role": "apparatus only (recorded, not voting)"},
    "title_only": {"siglum": "Sin-OT-synthetic", "title": "Codex Sinaiticus Project transcription", "tier": 3,
                   "license": "Public Domain", "role": "apparatus only (recorded, not voting)"},
    "undescribed": None,                              # readings under the siglum, no witness metadata
}


def csp_chapter_payload(variant: str = "nc") -> Dict[str, Any]:
    """Greek Psalms 39 (synthetic) with a CSP-OT reading in ``witness_readings``, an apparatus variant read
    only by it, a rationale and a versification note naming it, described as ``CSP_VARIANTS[variant]``."""
    meta = CSP_VARIANTS[variant]
    sig = meta["siglum"] if meta else CSP_SIGLUM
    open_sig = OPEN_WITNESSES["greek"][0]["siglum"]
    v7 = verse_row(
        7, "grc open text seven",
        readings={open_sig: "grc open text seven", sig: "csp words seven"},
        apparatus=[apparatus_unit("seven", [open_sig], [("csp-variant", [sig])],
                                  note="Only %s reads csp-variant." % sig)],
        apparatus_witnesses=[sig], rationale="Unanimous apart from %s." % sig,
    )
    v8 = verse_row(8, "grc open text eight", readings={open_sig: "grc open text eight"})
    return chapter_payload("greek", "psalms", 39, {7: v7, 8: v8},
                           apparatus_witnesses=[OPEN_APPARATUS_WITNESS] + ([dict(meta)] if meta else []),
                           versification_notes=["%s: 39:7 re-aligned" % sig])


# --- public-snapshot gate (exact counts) -------------------------------------------------------------

def public_snapshot_status(*, exports: bool = True, pack: bool = False, langs: Optional[Sequence[str]] = None,
                           exports_root: Any = None, pack_dir: Any = None,
                           public: Any = None) -> Tuple[bool, str, Dict[str, Any]]:
    """(ok, one-line summary, details) of ``studio.trilingual.snapshot.matches_public`` for the given inputs
    (defaults: the readers' defaults, i.e. the repository or the CTS_TRILINGUAL_* env variables)."""
    from studio.trilingual import snapshot
    ok, details = snapshot.matches_public(exports_root, pack_dir, langs=langs, exports=exports, pack=pack,
                                          public=public)
    return ok, details["summary"], details


def require_public_snapshot(testcase: Any, *, exports: bool = True, pack: bool = False,
                            langs: Optional[Sequence[str]] = None, exports_root: Any = None, pack_dir: Any = None,
                            what: str = "exact counts measured on the public snapshot",
                            public: Any = None) -> Dict[str, Any]:
    """Skip the calling test (``testcase.skipTest``) unless the inputs equal the pinned public snapshot.

    Use it at the top of a test (or a ``subTest``) that asserts numbers measured on GitHub main 8cba0d5; keep
    invariant checks in tests that do not call it, so they still run on newer local exports.  The skip message
    says it is local mode and names what differs (book folders, file counts, pack files).
    """
    ok, summary, details = public_snapshot_status(exports=exports, pack=pack, langs=langs, exports_root=exports_root,
                                                  pack_dir=pack_dir, public=public)
    if not ok:
        testcase.skipTest("local mode: %s not asserted -- %s" % (what, summary))
    return details


# --- local-mode invariants (any exports) -------------------------------------------------------------

def check_row(tc: Any, row: Any) -> None:
    """A ``mapping.SaintsRow``: statuses in the vocabulary, cardinality = len(refs), shared refs well formed."""
    from studio.trilingual import mapping
    from studio.trilingual.refs import LANGS, STATUSES, STATUS_MISSING_DATA, STATUS_MISSING_MATERIAL, STATUS_UNCERTAIN
    tc.assertEqual(tuple(row.langs), LANGS)
    for lang, m in row.langs.items():
        where = (row.book, row.chapter, row.verse, lang)
        tc.assertIn(m.status, STATUSES, where)
        tc.assertTrue(m.reason, where)
        tc.assertEqual(m.cardinality, {0: "0", 1: "1"}.get(len(m.refs), "many"), where)
        tc.assertEqual(len(set(m.refs)), len(m.refs), where)
        tc.assertTrue(set(m.shared) <= set(m.refs), where)
        for r, targets in m.shared.items():
            tc.assertGreater(len(targets), 1, where)
            tc.assertIn(row.ref, targets, where)
        if m.status == STATUS_MISSING_DATA:
            tc.assertEqual(m.refs, (), where)
        if not m.refs and m.status != STATUS_MISSING_DATA:
            tc.assertIn((m.status, m.reason), {(STATUS_MISSING_MATERIAL, mapping.REASON_NO_COUNTERPART),
                                               (STATUS_UNCERTAIN, mapping.REASON_SOURCES_DISAGREE)}, where)
        json.dumps(m.to_dict())


def check_texts(tc: Any, row: Any, texts: Mapping[str, Any]) -> Counter:
    """``mapping.row_texts`` output: statuses in the vocabulary; one lookup per ref, in ref order (0 / 1 /
    many preserved); texts only from present verses; the refinement rules of ``row_texts``."""
    from studio.trilingual import mapping
    from studio.trilingual.refs import (LANGS, PRESENT, STATUSES, STATUS_ALIGNED, STATUS_MISSING_DATA,
                                        STATUS_MISSING_MATERIAL, STATUS_UNCERTAIN)
    seen: Counter = Counter()
    tc.assertEqual(tuple(texts), LANGS)
    for lang, t in texts.items():
        m = row.langs[lang]
        where = (row.book, row.chapter, row.verse, lang, t.status, t.reason)
        tc.assertIn(t.status, STATUSES, where)
        tc.assertTrue(t.reason, where)
        seen[t.status] += 1
        if t.lookups:
            tc.assertEqual([(l.chapter, l.verse) for l in t.lookups], list(m.refs), where)
            tc.assertTrue(all(l.status in (PRESENT, STATUS_MISSING_MATERIAL, STATUS_MISSING_DATA) for l in t.lookups),
                          where)
        else:
            tc.assertTrue(m.status == STATUS_MISSING_DATA or not m.refs, where)
        tc.assertEqual([r for r, _x in t.texts], [(l.chapter, l.verse) for l in t.lookups if l.status == PRESENT],
                       where)
        if any(l.status == STATUS_MISSING_DATA for l in t.lookups):
            tc.assertEqual(t.status, STATUS_MISSING_DATA, where)
        if t.status == STATUS_ALIGNED:
            tc.assertTrue(t.lookups and all(l.status == PRESENT for l in t.lookups), where)
        if t.reason == mapping.REASON_NOT_IN_PINNED:
            tc.assertEqual(t.status, STATUS_UNCERTAIN, where)
            tc.assertIn(m.status, (STATUS_MISSING_MATERIAL, STATUS_MISSING_DATA), where)
            tc.assertTrue(t.notes, where)
        tc.assertTrue(set(t.parts) <= set(m.partial), where)          # only reviewed partial source verses
        if t.reason == mapping.REASON_PROLOGUE_SPLIT:
            tc.assertEqual(m.reason, mapping.REASON_HOLDS_PROLOGUE, where)
            tc.assertTrue(t.parts and all(p["split"] == "exact" for p in t.parts.values()), where)
        json.dumps(t.to_dict(), ensure_ascii=False)
    return seen


def check_source_only_rows(tc: Any, items: Sequence[Any], lang: str, book: str, reader: Any) -> Counter:
    """``mapping.unmapped_source_verses(..., reader=)``: source order, one row per verse, kinds / statuses in
    the vocabulary, placement inside the book, ``not_in_pinned_versification`` rows really held by the export
    and really unknown to the pinned inventory, ordinary source-only rows really without a Saints verse."""
    from studio.lexica import versification as vf
    from studio.trilingual import mapping
    from studio.trilingual.refs import PRESENT, STATUSES, STATUS_MISSING_MATERIAL, STATUS_UNCERTAIN, is_canon_book
    kinds: Counter = Counter()
    refs_ = [u.ref for u in items]
    tc.assertEqual(refs_, sorted(refs_), (lang, book))
    tc.assertEqual(len(set(refs_)), len(refs_), (lang, book))
    pinned = vf.inventory(lang).get(book, {})
    for u in items:
        where = (lang, book, u.ref, u.kind)
        kinds[u.kind] += 1
        tc.assertIn(u.kind, (mapping.KIND_SOURCE_ONLY, mapping.KIND_DUPLICATE, mapping.KIND_NOT_IN_PINNED,
                             mapping.KIND_PROLOGUE), where)
        if u.kind == mapping.KIND_PROLOGUE:           # the left-out part of a reviewed partial source verse
            tc.assertIsNotNone(mapping.partial_source_of(lang, book, u.ref), where)
            tc.assertEqual(u.reason, mapping.REASON_UNNUMBERED_PROLOGUE, where)
        tc.assertIn(u.status, STATUSES, where)
        tc.assertTrue(u.reason, where)
        tc.assertEqual((u.lang, u.book), (lang, book), where)
        tc.assertTrue(isinstance(u.after_saints, tuple) and len(u.after_saints) == 2, where)
        if u.after_saints != (0, 0):
            tc.assertTrue(vf.saints_has(book, *u.after_saints), where)
        if u.before_saints is not None:          # not necessarily after after_saints: MT / LXX orders differ
            tc.assertTrue(vf.saints_has(book, *u.before_saints), where)
        if u.kind == mapping.KIND_NOT_IN_PINNED:
            tc.assertEqual((u.status, u.reason, u.extra_site_anchor),
                           (STATUS_UNCERTAIN, mapping.REASON_NOT_IN_PINNED, None), where)
            tc.assertNotIn(u.ref[1], pinned.get(u.ref[0], ()), where)
            tc.assertIn(u.ref[1], reader.verse_inventory(lang, book).get(u.ref[0], ()), where)
            tc.assertIn(reader.verse(lang, book, *u.ref).status, (PRESENT, STATUS_MISSING_MATERIAL), where)
            tc.assertTrue(u.notes, where)
        else:
            tc.assertTrue(is_canon_book(book), where)
            tc.assertIn(u.ref[1], pinned.get(u.ref[0], ()), where)
            tc.assertEqual(vf.to_saints(lang, book, *u.ref), [], where)
            tc.assertEqual(u.status, STATUS_MISSING_MATERIAL, where)
        json.dumps(u.to_dict(), ensure_ascii=False)
    return kinds


def check_open_only_chapter(tc: Any, ch: Any) -> None:
    """An open-mode ``exports.ChapterExport``: only open witnesses, no local-only siglum (KNOWN_TIER5_SIGLA,
    CSP-derived, undescribed) as a key, value or quoted string anywhere in its serialised form."""
    from studio.exporter import KNOWN_TIER5_SIGLA
    from studio.trilingual import exports
    tc.assertTrue(ch.open_only)
    if not ch.present:
        return
    where = (ch.lang, ch.book, ch.chapter)
    tc.assertEqual(ch.undescribed_sigla, (), where)
    described = {w.siglum for w in ch.admitted_witnesses + ch.apparatus_witnesses}
    tc.assertTrue(all(w.distribution == exports.DISTRIBUTION_OPEN for w in ch.admitted_witnesses + ch.apparatus_witnesses),
                  where)
    tc.assertFalse(any(exports.is_known_local_siglum(w.siglum, w.title) for w in ch.admitted_witnesses + ch.apparatus_witnesses),
                   where)
    allowed = described | set(exports.PSEUDO_SIGLA)
    for v in ch.verses.values():
        used = set(v.witness_readings) | set(v.apparatus_witnesses) | set(v.absent_witnesses)
        for unit in v.apparatus:
            used.update(unit.get("lemma_witnesses") or ())
            for var in unit.get("variants") or ():
                used.update(var.get("witnesses") or ())
        tc.assertTrue(used <= allowed, (where, v.verse, sorted(used - allowed)))
    dumped = json.dumps(ch.to_dict(), ensure_ascii=False)
    for sig in KNOWN_TIER5_SIGLA:
        tc.assertNotIn(json.dumps(sig, ensure_ascii=False), dumped, (where, sig))
    tc.assertNotIn("CSP", dumped, where)


def local_mode_invariants(tc: Any, reader: Any, books: Iterable[str], *,
                          chapters: Optional[Mapping[str, Iterable[int]]] = None,
                          check_open_only: bool = True) -> Dict[str, Any]:
    """Run every invariant above over ``books`` (Saints chapters ``chapters[book]``, default all) of any
    exports (``reader``: an ``exports.ExportsReader``); returns what was checked (counts) for messages.

    Per language and book: ``language_book_status(reader=)`` agrees with the export's coverage
    (``missing_data`` only when the export lacks the book); source-only rows (``check_source_only_rows``); per
    Saints verse ``check_row`` and ``check_texts``; in open mode ``check_open_only_chapter`` on every chapter
    file the rows read and on every chapter of a book outside the canon.
    """
    from studio.trilingual import mapping
    from studio.trilingual.refs import (LANGS, PRESENT, STATUSES, STATUS_MISSING_DATA, is_canon_book,
                                        saints_verses)
    summary: Dict[str, Any] = {"rows": 0, "source_only": Counter(), "statuses": Counter(), "chapters_open_checked": 0}
    for book in books:
        canon = is_canon_book(book)
        touched = set()
        for lang in LANGS:
            st, reason = mapping.language_book_status(lang, book, reader=reader)
            tc.assertIn(st, STATUSES + (PRESENT,), (lang, book))
            files = reader.chapter_files(lang, book)
            if st == STATUS_MISSING_DATA:
                tc.assertEqual(files, {}, (lang, book, reason))
            elif not canon:
                tc.assertTrue(files, (lang, book))
            items = mapping.unmapped_source_verses(lang, book, reader=reader)
            summary["source_only"].update(check_source_only_rows(tc, items, lang, book, reader))
            if not canon:
                touched.update((lang, c) for c in files)
        if canon:
            wanted = set(chapters[book]) if chapters and book in chapters else None
            for c in sorted({c for c, _v in saints_verses(book)}):
                if wanted is not None and c not in wanted:
                    continue
                for row in mapping.chapter_rows(book, c):
                    check_row(tc, row)
                    texts = mapping.row_texts(row, reader)
                    summary["statuses"].update(check_texts(tc, row, texts))
                    summary["rows"] += 1
                    for lang, t in texts.items():
                        touched.update((lang, l.chapter) for l in t.lookups)
        if check_open_only and reader.open_only:
            for lang, c in sorted(touched):
                check_open_only_chapter(tc, reader.chapter(lang, book, c))
                summary["chapters_open_checked"] += 1
    return summary


# --- portable provenance -----------------------------------------------------------------------------

_POSIX_ABS_RE = re.compile(r"(?<![\w.:/~-])/(?:[^/\s\"']+/)+[^/\s\"']*")
_DRIVE_RE = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")
_UNC_RE = re.compile(r"\\\\[^\\\s]+\\")


def absolute_path_hits(obj: Any, folders: Iterable[Union[str, Path]] = ()) -> List[str]:
    """Strings inside ``obj`` (any JSON-like structure) that look like absolute paths: POSIX ``/a/b``, Windows
    drive letters ``C:\\`` / ``C:/``, UNC ``\\\\host\\``, a backslash path, or that contain one of ``folders``
    (e.g. the temporary folder or the home directory)."""
    needles = set()
    for f in folders:
        f = str(f)
        if f and f not in (".", "/"):
            needles.update({f, f.replace("\\", "/"), f.replace("/", "\\")})
    hits: List[str] = []

    def visit(x: Any) -> None:
        if isinstance(x, Mapping):
            for k, v in x.items():
                visit(k)
                visit(v)
        elif isinstance(x, (list, tuple, set, frozenset)):
            for v in x:
                visit(v)
        elif isinstance(x, (str, os.PathLike)):
            text = os.fspath(x)
            if (_POSIX_ABS_RE.search(text) or _DRIVE_RE.search(text) or _UNC_RE.search(text) or "\\" in text
                    or any(n in text for n in needles)):
                hits.append(text)

    visit(obj)
    return hits
