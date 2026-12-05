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
  written independently of ``studio.trilingual.pack``.
"""

from __future__ import annotations

import base64
import gzip
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

# slug -> (order, folder_name, division, usfm, title), as in studio.catalog.BOOKS
FIXTURE_BOOKS: Dict[str, Tuple[int, str, str, str, str]] = {
    "genesis": (1, "01_Genesis", "01_Law", "GEN", "Genesis"),
    "psalms": (21, "21_Psalms", "03_Wisdom", "PSA", "Psalms"),
    "sirach": (27, "27_Sirach", "03_Wisdom", "SIR", "Sirach"),
    "jeremiah": (29, "29_Jeremiah", "04_Providence", "JER", "Jeremiah"),
    "daniel": (31, "31_Daniel", "04_Providence", "DAN", "Daniel"),
    "romans": (49, "49_Romans", "06_Discipleship", "ROM", "Romans"),
    "hebrews": (62, "62_Hebrews", "06_Discipleship", "HEB", "Hebrews"),
}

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
    order, folder, division, usfm, title = FIXTURE_BOOKS[book]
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


def chapter_path(root: Union[str, Path], lang: str, book: str, chapter: int, pad: Optional[int] = None) -> Path:
    order, folder, division, _usfm, _title = FIXTURE_BOOKS[book]
    width = pad if pad is not None else (3 if chapter >= 100 else 2)
    return Path(root) / EXPORT_DIRS[lang] / division / folder / ("%s_%0*d_Critical_Text.json" % (folder, width, chapter))


def write_chapter(root: Union[str, Path], payload: Mapping[str, Any], pad: Optional[int] = None) -> Path:
    path = chapter_path(root, payload["language"], payload["book_slug"], int(payload["chapter"]), pad)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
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
