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

Licence gate (``open_only=True`` by default, like every reader of this layer).  Each language stream (its main
or lex file) gets ``LanguagePack.distribution`` / ``rights`` from the same classification as a witness
(``exports.licence_verdict`` / ``path_is_local_only``) over every licence label of the file's metadata (the
payload without its data keys) and of ``manifest.json``, wherever and however it is keyed (``metadata_labels``:
``licence`` / ``license`` / ``licences`` / ``rights`` / ``spdx`` ... in any case and at any depth, maps keyed by
file name -- './' and case variants included -- applying to that file only, attribution entries, licence
objects).  A label under a primary licence key is judged in full: an explicit restriction (NC / ND / closed /
negated / conditioned) or a label naming no open licence makes the stream local-only.  A label under any other
rights key (``licence_notes``, ``copyright``, ``terms``, a field of a licence object that accompanies its label --
'url', 'note', 'holder', 'version' ...; any other field of a licence object, such as a part of the data keying a
licence of its own, is a primary label --, a bare string attribution) only ever restricts: an explicit
restriction makes the stream local-only, anything else adds nothing.  Every other string of the metadata
(``notes``, ``changes``, ``description``, an attribution's ``source`` or ``link``; not the data keys or long base64
data strings) is free text: it closes the stream when it states an explicit restriction
(``exports.explicit_restriction``).  A URL is a label like any other string: under a primary key, as the only
label of its scope in its entry, a Creative Commons NC / ND deed URL is restricted and any other URL is unknown
(no URL is read as an open licence), so a stream whose only licence is a URL is local-only; beside a licence label
of the same scope in the same entry, and under any other key, a URL is judged on its path, query and fragment, as
written and decoded, never on its host (``exports.judged_forms``: '/licenses/by-nc/4.0/'
closes, 'archives.nd.edu' does not).  Restrictions stated as a yes / no flag (``"noncommercial": true``,
``"commercial_use": false`` or ``0``, ``{"commercial_use": {"allowed": false}}``: ``exports.flag_restriction``;
a state of the work such as ``"modified": false`` is no restriction), as a mapping key (``{"rights": {"CC BY-NC
4.0": [...]}}``: ``exports.key_restriction``; not a count below 'counts' / 'measured' / 'coverage' or a key
holding nothing) or as a permission listed under a restriction key (``"limitations": ["commercial use"]``:
``exports.listed_restriction``) close the stream too, at any depth.  A key naming a stream scopes its labels to that
stream: a file name with or without '.json' / '.gz' ('saints-concordance-grc.json' and '...grc.json.gz' are the
same stream) or the stream's language code or name ('grc', 'Greek', 'grc.json.gz'); a manifest label keyed by a
name that is no file of the pack or its layout ('greek-lex.json', 'saints_concordance_grc.json.gz') applies to
every stream.  ``manifest.json`` in another case
('MANIFEST.json' on a case-sensitive file system) is read too.  The most restrictive label wins, and a stream
with no primary label at all is local-only.  The pack
folder, the file and ``manifest.json`` are checked as supplied AND resolved (a symlink or Windows junction into
``05_Tier5_*`` / ``Quarantined`` / ``.local-nc-only``).  A present ``manifest.json`` that cannot be read, gives
a key twice in one object or has an invalid shape makes every stream local-only (``pack_manifest_unreadable``);
a file whose own metadata does so is local-only (``pack_metadata_invalid``).

Known schemas (review round 5, repair 5; ``exports.schema_findings``): ``manifest.json`` and each file's payload
metadata must keep to the keys and value forms of the committed pack (``MANIFEST_SCHEMA``, ``PAYLOAD_SCHEMA``).
Keys are compared exactly, case included ('License', 'Licence', 'rights', 'distribution', 'tier', 'notes',
'postings', a counter under 'measured' that the pack never wrote ...): any other key, another value form (a
number where a label belongs, an object where a count belongs, a 'schema' other than the pack's own), a
duplicate key in any object and nesting deeper than ``exports.SCHEMA_MAX_DEPTH`` close: the manifest outside its
schema makes every stream local-only (``pack_manifest_unreadable``), a payload outside its schema its own stream
(``pack_metadata_invalid``).  The data tables ``lemmas``, ``roots``, ``books`` and ``lemma_postings`` of a
payload are data, not metadata: they are not checked against the schema (a key the pack does not use, such as
``hubs`` or ``sense_postings`` in a payload, is not data and closes).  The schemas only ever close: everything they
accept is still judged by the licence, free-text, flag and key rules above.  Since review round 7 every node of the
manifest is controlled or judged: its ``files`` map is exactly the committed layout (``PACK_LAYOUT``), each key of
its licence map is one of ``LICENCE_MAP_KEYS`` (review round 8: a file name of the layout, with or without './', a
layout key or a language name) and is read as an identifier, each word of its ``schema`` identifier is read as an
identifier, and every schema closure
names the owner's remedy (the constant to extend, or a rebuild without the field).  A file whose ``language`` names
another stream is that stream's data, not this one's: it is left out with a reason, never raised as an error.
In open mode a local-only
stream is left out BEFORE anything is derived from it: ``status`` / ``postings_status`` ``missing_data``,
reason ``local_only_pack_excluded``, no lemma, root, posting, licence label or attribution in memory, so no
lemma, bridge link, lexical finding, filing or count can come from it; ``rights`` keeps the reason codes.
With ``open_only=False`` the stream is loaded and labelled ``local_only`` (for local reports only).
``ConcordancePack.rights()`` is recorded in the bridge / lemmatizer cache fingerprints, so a cache trained on a
local-only stream is never reused by an open run (it is rebuilt without the stream); ``gated()`` gives the
open view of a pack loaded in local mode.  The command line refuses an open run over a pack with a local-only
stream (``cli.Run.pack``).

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
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .. import catalog
from .exports import (SCHEMA_COUNT, SCHEMA_DATA, SCHEMA_LABEL, SCHEMA_NUMBER, SCHEMA_TEXT, schema_enum,
                      schema_findings, schema_list, schema_map, schema_pattern, schema_problem)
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

#: Reason of a language stream left out of an open-mode pack (``LanguagePack.status`` / ``postings_reason``).
PACK_EXCLUDED = "local_only_pack_excluded"
#: Rights reason codes of a local-only stream (``LanguagePack.rights['reasons']``).
PACK_RIGHTS_PATH = "pack_path_quarantined"          # the pack folder, the file or manifest.json, supplied or resolved
PACK_RIGHTS_LICENCE = "pack_licence_restricted"     # NC / ND / closed / negated label (file, manifest, attribution)
PACK_RIGHTS_UNKNOWN = "pack_licence_unknown"        # no licence label, or one that names no open licence
PACK_RIGHTS_MANIFEST = "pack_manifest_unreadable"   # manifest.json present but unreadable / invalid shape
PACK_RIGHTS_METADATA = "pack_metadata_invalid"      # the file's own metadata ill-shaped (duplicate keys, attribution)
PACK_RIGHTS_REASONS = (PACK_RIGHTS_PATH, PACK_RIGHTS_LICENCE, PACK_RIGHTS_UNKNOWN, PACK_RIGHTS_MANIFEST,
                       PACK_RIGHTS_METADATA)

#: Payload keys holding pack data (never searched for licence labels; everything else is metadata).
_DATA_KEYS = frozenset({"lemmas", "roots", "books", "lemma_postings"})
#: A key whose value states rights: every string below it is a licence label (any case, either spelling).
_RIGHTS_KEY_RE = re.compile(r"licen[cs]|rights|copyright|spdx|terms|usage|permission|restrict", re.I)
#: Rights keys whose value IS the licence (judged in full: a restricted or unknown label makes the stream
#: local-only); any other rights key ('licence_notes', 'copyright', 'terms' ...) is judged restriction only.  These
#: readings apply to what the known schemas accept (``MANIFEST_SCHEMA``, ``PAYLOAD_SCHEMA``: only 'licence',
#: 'licences' / 'licenses' and an attribution entry's 'licence' there); any other key closes before them.
_PRIMARY_RIGHTS_KEYS = frozenset({"licence", "license", "licences", "licenses", "licence_label", "license_label",
                                  "licence_name", "license_name", "licence_id", "license_id", "spdx", "rights",
                                  "file_licence", "file_license", "default_licence", "default_license"})
#: Inside a primary rights value that is an object: the fields naming the licence.
_LABEL_FIELDS = frozenset({"id", "name", "spdx", "label", "licence", "license", "title", "code"})
#: Inside a primary rights value that is an object: fields that accompany a label (a link, a note, a holder, a
#: version ...), judged restriction only -- matched on the key's whole words (``exports.licence_aux_field``: 'url',
#: 'licence_url', 'holder', 'notes'; not 'verse_text', 'commentary_notes', 'updates'), and only when the same object
#: also holds a label field with a label (``{"name": "CC BY 4.0", "url": ...}``).  Any other field (a part of the
#: data: 'glosses', 'all', 'text' alone ...) keys a licence of its own and stays primary.
def _aux_field(key: Any) -> bool:
    from .exports import licence_aux_field
    return licence_aux_field(key)


#: Attribution keys: object entries are searched like the rest; a bare string entry is judged restriction only.
_ATTRIBUTION_KEY_RE = re.compile(r"attribut|credit", re.I)
#: A key naming a file (its labels apply to that file only): matched by normalised base name.
_FILE_KEY_RE = re.compile(r"\.(?:gz|json|js|csv|tsv|txt|xml|zip|md)\s*$", re.I)


#: The known schema of the pack's metadata (review round 5, repair 5; ``exports.schema_findings``): exactly the keys
#: and value forms of the committed pack (``manifest.json`` and the six language files of 4 Dec 2026) and of the
#: layout documented above.  Any other key (in any case or spelling: 'License', 'rights', 'tier', 'notes'), another
#: value form (an object where a label belongs, prose where a count belongs) or deeper nesting makes every stream
#: local-only (an unknown manifest key: ``pack_manifest_unreadable``) or the file's own stream local-only (an
#: unknown key of a pack file's metadata: ``pack_metadata_invalid``).  The data keys of a pack file
#: (``_DATA_KEYS``, exactly, at its top level) are data and are not judged.
_STREAM_COUNTS = schema_map({k: SCHEMA_COUNT for k in (
    "indexed_tokens", "lemmas", "roots", "surface_forms", "lemma_verse_pairs", "surface_verse_pairs", "raw_bytes",
    "gz_bytes", "surface_baseline_postings_gz_bytes")})
_HUB_COUNTS = schema_map({k: SCHEMA_COUNT for k in ("hubs", "raw_bytes", "gz_bytes")})
_COVERAGE = schema_map(dict({k: SCHEMA_COUNT for k in (
    "tokens", "verses", "indexed", "content_words", "function_words", "with_morph", "untagged", "extra_site_verses",
    "skipped_duplicate_verses", "tokens_in_duplicate_verses", "unmapped_verses", "tokens_in_unmapped_verses")},
    **{k: SCHEMA_NUMBER for k in ("indexed_share_of_tokens", "content_share_of_tokens", "morph_share_of_indexed",
                                  "untagged_share_of_tokens")}))
#: An attribution entry: what data, its source, its licence (a label, judged in full) and a link.  ``data``,
#: ``source`` and ``link`` name the provider of the data (the pack's holder statements), so they must be exactly one
#: of the strings the committed pack carries (``manifest.json`` and the language files of 4 Dec 2026): any other
#: text there, however harmless it looks ('internal draft', 'by arrangement'), is a statement the gate cannot read
#: and closes (owner decision 13).  A rebuilt pack that names a new provider needs these sets extended.
_ATTRIBUTION_DATA = frozenset({
    "Brief lexicon glosses (Gloss column only)",
    "English-word links (alignment dictionary)",
    "Greek NT lemmas",
    "Greek lemma keys and word families (src field)",
    "Greek word families",
    "Greek word families (derivations)",
    "Hebrew roots (BDB) and lemma glosses",
    "Hebrew/Aramaic lemmas and morphology",
    "Latin and Hebrew proper names",
    "Latin lemmas and word families",
    "Parsing of Hebrew and Greek NT words (word layer)",
    "Septuagint lemmas",
    "Septuagint parsing (word layer)",
    "Verse-number correspondences",
})
_ATTRIBUTION_SOURCES = frozenset({
    "GLAUx corpus, A. Keersmaekers (Keersmaekers 2021, LChange); LXX source texts from el.wikisource; aligned "
    "word by word to the Saints Critical Greek Text",
    "Lewis & Short, A Latin Dictionary (Perseus Digital Library TEI)",
    "MACULA Greek SBLGNT (Biblica, CC BY 4.0; english by Cherith CC BY 4.0, gloss Berean PD): english/gloss columns",
    "MACULA Hebrew WLC (Biblica, CC BY 4.0; english by Cherith CC BY 4.0): english/gloss and greekstrong columns",
    "MorphGNT morphological-lexicon derivation.yaml (J. Tauber)",
    "OSHB VerseMap.xml, STEPBible TVTMS and the Saints.Bible verse map",
    "OSHB morphology; STEPBible TAGNT, TEHMC, TEGMC",
    "Open Scriptures Greek Word List (GreekResources)",
    "Open Scriptures Septuagint Project (LxxLemmas)",
    "OpenScriptures Hebrew Bible (OSHB) morphology of the WLC",
    "OpenScriptures Hebrew Lexicon (lexical index of Brown-Driver-Briggs)",
    "STEPBible TAGNT, Translators Amalgamated Greek NT (STEPBible.org / Tyndale House Cambridge, CC BY 4.0): "
    "per-word English used as alignment dictionary",
    "STEPBible TAGNT, Tyndale House Cambridge",
    "STEPBible TAHOT, Translators Amalgamated Hebrew OT (STEPBible.org / Tyndale House Cambridge, CC BY 4.0): "
    "per-morpheme English used as alignment dictionary",
    "STEPBible TBESH/TBESG, Tyndale House Cambridge",
    "STEPBible TIPNR, Tyndale House Cambridge",
    "Strong's Greek Dictionary in XML (U. Sandborg-Petersen)",
})
_ATTRIBUTION_LINKS = frozenset({
    "https://STEPBible.github.io/STEPBible-Data",
    "https://github.com/Clear-Bible/macula-greek",
    "https://github.com/Clear-Bible/macula-hebrew",
    "https://github.com/PerseusDL/lexica",
    "https://github.com/alekkeersmaekers/glaux",
    "https://github.com/morphgnt/morphological-lexicon",
    "https://github.com/morphgnt/strongs-dictionary-xml",
    "https://github.com/openscriptures/GreekResources",
    "https://github.com/openscriptures/HebrewLexicon",
    "https://hb.openscriptures.org",
})
ATTRIBUTION_SCHEMA = schema_list(schema_map({"data": schema_enum(*_ATTRIBUTION_DATA),
                                             "source": schema_enum(*_ATTRIBUTION_SOURCES),
                                             "licence": SCHEMA_LABEL,
                                             "link": schema_enum(*_ATTRIBUTION_LINKS)}))
#: The manifest's ``schema``: a format identifier (letters, digits and '._/:-'; the committed
#: 'saints-concordance-pack/v3'), read as such: an identifier stating a restriction, access or an unsettled status
#: in one of its words ('cc-by-nc', 'private', 'internal', 'local-only', 'draft': ``exports.identifier_restriction``)
#: closes every stream (review round 6, ``_schema_problem``).  Since review round 7 its words are also controlled:
#: each must be one of ``_SCHEMA_ID_WORDS``, a version ('v3', '3', 'v3.1') or a single letter or digit, so a word no
#: list names ('v3-nonfree', 'v3-paid') closes too.  A manifest of another identifier made of those words
#: ('saints-concordance-pack/v4') is read as before (``verify_against_manifest`` reports its counts).
_SCHEMA_ID_WORDS = frozenset({"saints", "concordance", "pack", "lex", "manifest", "schema", "licence", "license"})
_SCHEMA_ID_TOKEN = re.compile(r"v?\d+|[a-z0-9]")
#: The manifest's ``files`` (review round 7: exact, the layer never reads it, so a free value could only carry a
#: statement such as 'saints-concordance-grc-private.json.gz'): the committed layout's keys, each naming exactly
#: its committed file; any other key or file name closes every stream.
PACK_LAYOUT = MappingProxyType({
    "heb": "saints-concordance-heb.json.gz", "heb-lex": "saints-concordance-heb-lex.json.gz",
    "grc": "saints-concordance-grc.json.gz", "grc-lex": "saints-concordance-grc-lex.json.gz",
    "lat": "saints-concordance-lat.json.gz", "lat-lex": "saints-concordance-lat-lex.json.gz",
    "hubs": "saints-concordance-hubs.json.gz", "decoder": "saints-concordance-decoder.js",
    "csv": "saints-concordance-hub-occurrences.csv"})
_FILES_MAP = schema_map({k: schema_enum(v) for k, v in PACK_LAYOUT.items()})
#: The keys of the manifest's ``licences`` / ``licenses`` map (review round 8, D5: exact, as 'files'): a file name of
#: the committed layout (``PACK_LAYOUT``), with or without './' (the committed manifest keys all eight of its files
#: this way), a layout key ('grc', 'grc-lex', 'hubs') or a stream's language name ('greek').  Any other key --
#: 'grc-paid', 'grc-withheld', 'grc-donotpublish', a case variant, a file name without its ending -- closes every
#: stream.  Each key is also read as an identifier (``exports.identifier_restriction``, review round 7), so a key
#: stating a restriction ('grc-private') names it in the reason (``_schema_problem``).
LICENCE_MAP_KEYS = frozenset(set(PACK_LAYOUT.values()) | {"./" + v for v in PACK_LAYOUT.values()} | set(PACK_LAYOUT)
                             | set(PACK_CODES))
_LICENCE_MAP = schema_map({k: SCHEMA_LABEL for k in sorted(LICENCE_MAP_KEYS)})
MANIFEST_SCHEMA = schema_map({
    "schema": schema_pattern(r"[A-Za-z0-9][A-Za-z0-9._/:-]{0,79}"),
    "files": _FILES_MAP,
    "licences": _LICENCE_MAP,
    "licenses": _LICENCE_MAP,
    "measured": schema_map({"heb": _STREAM_COUNTS, "grc": _STREAM_COUNTS, "lat": _STREAM_COUNTS, "hubs": _HUB_COUNTS,
                            "csv_rows": SCHEMA_COUNT}),
    "coverage": schema_map({"hebrew": _COVERAGE, "greek": _COVERAGE, "latin": _COVERAGE}),
    "attribution": ATTRIBUTION_SCHEMA,
    "changes": SCHEMA_TEXT,
})
PAYLOAD_SCHEMA = schema_map(dict({
    "schema": schema_enum(SCHEMA, LEX_SCHEMA),
    "language": schema_enum(*sorted(set(PACK_CODES.values()))),
    "licence": SCHEMA_LABEL,
    "numbering": SCHEMA_TEXT,
    "attribution": ATTRIBUTION_SCHEMA,
    "changes": SCHEMA_TEXT,
}, **{k: SCHEMA_DATA for k in _DATA_KEYS}))


#: What the owner does when a pack file or manifest is closed by its schema (review round 7, S5: every closure names
#: its remedy): shown after the findings (``exports.schema_problem``).
_MANIFEST_REMEDY = ("If the field or value is legitimate, the owner adds it to MANIFEST_SCHEMA in "
                    "studio/trilingual/pack.py (a 'files' entry: PACK_LAYOUT; a 'licences' key: LICENCE_MAP_KEYS; a "
                    "'schema' word: _SCHEMA_ID_WORDS; an attribution string: _ATTRIBUTION_DATA / "
                    "_ATTRIBUTION_SOURCES / _ATTRIBUTION_LINKS), or rebuilds the pack without it; until then every "
                    "stream of the pack stays local_only")
_PAYLOAD_REMEDY = ("If the field or value is legitimate, the owner adds it to PAYLOAD_SCHEMA in "
                   "studio/trilingual/pack.py (an attribution string: _ATTRIBUTION_DATA / _ATTRIBUTION_SOURCES / "
                   "_ATTRIBUTION_LINKS), or rebuilds the pack file without it; until then this stream stays local_only")


def _schema_problem(data: Any, form: Any, what: str) -> Optional[str]:
    """``exports.schema_problem`` of ``data`` against ``form`` (``MANIFEST_SCHEMA`` / ``PAYLOAD_SCHEMA``), with the
    owner's remedy; for the manifest also its ``schema`` identifier read as an identifier
    (``exports.identifier_restriction``) and kept to its vocabulary (``_SCHEMA_ID_WORDS``), and each key of its
    ``licences`` / ``licenses`` map read as an identifier (review round 7)."""
    from .exports import identifier_restriction
    found = schema_findings(data, form)
    manifest = form is MANIFEST_SCHEMA and isinstance(data, Mapping)
    ident = data.get("schema") if manifest else None
    if isinstance(ident, str):
        shown = json.dumps(ident[:80], ensure_ascii=False)
        word = identifier_restriction(ident) or next(
            (w for w in re.split(r"[._/:-]+", ident.casefold())
             if w and w not in _SCHEMA_ID_WORDS and not _SCHEMA_ID_TOKEN.fullmatch(w)), None)
        if word:
            found.append("schema: the format identifier %s holds %r (rule: an identifier states no restriction "
                         "and holds only the words of _SCHEMA_ID_WORDS, versions and single characters)"
                         % (shown, word))
    for mk in ("licences", "licenses") if manifest else ():
        m = data.get(mk)
        for k in (m if isinstance(m, Mapping) else ()):
            word = identifier_restriction(k) if isinstance(k, str) else None
            if word:
                found.append("%s.%s: the key states %r (rule: a key of the licence map names a file or a "
                             "stream, never who may use it)" % (mk, json.dumps(str(k)[:80], ensure_ascii=False),
                                                                word))
    return schema_problem(found, what, _MANIFEST_REMEDY if form is MANIFEST_SCHEMA else _PAYLOAD_REMEDY)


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


def _json_pairs_hook(duplicates: List[str]):
    """``object_pairs_hook`` recording keys that occur twice in one object (compared after NFC + casefold):
    ``json`` would keep only the last, so a restriction could be silently overwritten."""
    def hook(pairs: List[Tuple[Any, Any]]) -> Dict[Any, Any]:
        out: Dict[Any, Any] = {}
        seen: set = set()
        for k, v in pairs:
            f = unicodedata.normalize("NFC", k).casefold() if isinstance(k, str) else k
            if f in seen:
                duplicates.append(str(k))
            seen.add(f)
            out[k] = v
        return out
    return hook


def _read_gz_json(path: Path, duplicates: Optional[List[str]] = None) -> Any:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        if duplicates is None:
            return json.load(fh)
        return json.load(fh, object_pairs_hook=_json_pairs_hook(duplicates))


def file_key(name: Any) -> str:
    """A file name as manifest keys are compared: NFC, '\\' -> '/', leading './' and folders dropped, casefolded,
    and the '.gz' / '.json' endings dropped ('saints-concordance-grc.json.gz', '...grc.json' and '...grc' are one
    stream: a label keyed by any of them applies to it)."""
    s = unicodedata.normalize("NFC", str(name)).strip().replace("\\", "/")
    s = s.rsplit("/", 1)[-1].casefold().strip()
    while True:
        t = re.sub(r"\.(?:gz|json)$", "", s)
        if t == s:
            return s
        s = t


def _scope_key(key: str) -> Optional[str]:
    """The file a metadata key scopes its labels to (``file_key``), or None: a key naming a file
    (``_FILE_KEY_RE``; a file named by a stream's language code or name alone -- 'grc.json.gz', 'greek.json' --
    is that stream's main file), a stream's file name without its ending ('saints-concordance-grc'), or a language
    code or name of a stream ('grc', 'greek', 'heb', 'lat' ...: that stream's main file).  A scope that names no
    file of the pack applies to every stream (``LanguagePack``: ``_known_file_keys``)."""
    ks = str(key)
    k = file_key(ks)
    if k.startswith("saints-concordance-"):
        return k
    try:
        return file_key(pack_file(norm_lang(k)))
    except (ValueError, KeyError):
        return k if _FILE_KEY_RE.search(ks) else None


def _known_file_keys(pack_dir: Path) -> FrozenSet[str]:
    """``file_key`` of every file a manifest label can be scoped to without applying to every stream: the files in
    the pack folder and the files of the pack layout (each stream's main and lex file, the hubs, the decoder and
    the hub-occurrence table).  A label keyed by any other name ('greek.json', 'grc-lex.json.gz',
    'saints-concordance-grc.json.gzip', a name with an invisible character) cannot be tied to a file of the pack,
    so it applies to every stream (fail closed)."""
    keys = {file_key(pack_file(lang, lex=lex)) for lang in LANGS for lex in (False, True)}
    keys |= {file_key(n) for n in ("saints-concordance-hubs.json.gz", "saints-concordance-decoder.js",
                                   "saints-concordance-hub-occurrences.csv", "manifest.json")}
    try:
        keys |= {file_key(q.name) for q in pack_dir.iterdir()}
    except OSError:
        pass
    return frozenset(keys)


def _data_string(v: str, *, postings: bool = False) -> bool:
    """Data, not a statement (pack postings): below a key ending in 'postings' (``postings``), a string of base64
    characters only that holds a digit or one of '+', '/', '='.  Anywhere else every string is text (review round 6:
    a long base64-shaped string in 'changes' or 'numbering' is judged like any other; the known schemas admit no
    'postings' key in metadata, and a payload's data keys are never walked)."""
    s = v.strip()
    return (postings and re.fullmatch(r"[A-Za-z0-9+/=]+", s) is not None
            and re.search(r"[0-9+/=]", s) is not None)


def metadata_labels(obj: Any, source: str, *, data_keys: bool = True) -> List[Dict[str, Any]]:
    """Every licence label in pack metadata (a payload without its data keys, or ``manifest.json``), wherever and
    however it is keyed: ``[{"source", "licence", "scope", "kind", "top"}]``.

    Data keys.  With ``data_keys`` (a payload) only the payload's own data keys are skipped: the exact top-level
    keys the loader reads as data (``_DATA_KEYS``: 'lemmas', 'roots', 'books', 'lemma_postings').  A key spelt
    otherwise (' books', 'Lemmas'), a data-like key below the top level and every key of ``manifest.json``
    (``data_keys=False``: it holds no data) is metadata and is judged.  A key ending in 'postings' is walked like
    any other; below it a base64 string is data (``_data_string``; such a key is outside the known schemas).

    * ``kind`` ``'primary'``: a string under a primary rights key (``licence`` / ``license`` / ``licences`` /
      ``rights`` / ``spdx`` ..., any case, any depth; in an object value its label fields and every field keyed by a
      file, a stream or a part of the data -- ``{"licences": {"glosses": "unknown"}}``, ``{"licence": {"all":
      "<URL>"}}`` --, at any depth), judged in full;
    * ``kind`` ``'restriction'``: a string under any other rights key (``licence_notes``, ``copyright``, ``terms``),
      a field of a licence object that accompanies its label (``_aux_field``: 'url', 'link', 'note', 'holder',
      'version' ...) or a bare string attribution entry, judged restriction only;
    * ``kind`` ``'text'``: any other string of the metadata ('notes', 'changes', 'description', an attribution's
      'source' ...): free text, which closes the stream only when it states an explicit restriction
      (``exports.explicit_restriction``: 'non-commercial use only', 'CC BY-NC 4.0', 'all rights reserved');
      only a base64 data string below a key ending in 'postings' (``_data_string``) is skipped;
    * ``scope``: the normalised file name (``file_key``) when the label sits under a key naming a file or a stream
      (``licences`` / ``licenses`` / ``files`` maps keyed by file name with or without '.json' / '.gz', './' or
      case variants, or by a stream's language code or name: 'grc', 'greek'), else None (all files);
    * ``top``: the label is the object's own top-level licence field (``licence`` / ``license``, any case).

    URLs.  A URL under a primary key is judged in full (a Creative Commons NC / ND deed URL is restricted; any other
    URL names no open licence the gate can read, so it is unknown and closes the stream) unless a licence label of
    the same scope sits in the same entry (``"licence": ["CC BY-SA 4.0", "<its deed URL>"]``: the URL is restriction
    only).  An entry is the value of one key; a key naming a file, a stream or a part of the data starts an entry of
    its own, so ``{"licences": {"glosses": "<URL>", "lemmas": "CC BY 4.0"}}`` leaves the URL the only label of its
    entry.  Under any other key a URL is judged on its path, query and
    fragment, as written and percent-decoded, for licence-deed restriction tokens only (``exports.judged_forms``):
    a deed path such as '/licenses/by-nc/4.0/' closes the stream; a host such as 'archives.nd.edu' and a page name
    such as '/web/copyright.htm' or '/terms-of-use' state nothing.  Other restriction-only and free text with
    percent escapes is judged decoded too.

    Flags and keys.  Mapping keys and yes / no flags state restrictions too (``exports.key_restriction`` /
    ``flag_restriction``): below a rights key, a key that ``exports.licence_verdict`` calls restricted
    (``{"rights": {"CC BY-NC 4.0": [...]}}``) is a ``'restriction'`` label; elsewhere a key stating an explicit
    restriction is a ``'text'`` label (a key made only of field-name words such as 'copyright' or 'restrictions'
    names a field and is not judged; a key holding nothing -- '', [], {} -- or a count below a count key such as
    'counts' / 'measured' / 'coverage' is not judged either).  Directly below a primary key a key other than a
    label field or a file / stream name can only be a label, so it is judged whatever it holds (``{"licence":
    {"CC BY-NC 4.0": ""}}``, ``{"rights": {"CC BY-NC 4.0": false}}``: ``exports.key_restriction(any_value=True)``).
    A flag read as a restriction (``"noncommercial": true``, ``"commercial_use": false`` or ``0``,
    ``"redistributable": false``, ``{"commercial_use": {"allowed": false}}``; not a state of the work such as
    ``"modified": false`` or ``"modifications": "none"``) is a ``'restriction'`` label wherever it is, and so is a
    permission listed under a restriction key (``"limitations": ["commercial use"]``: ``exports.listed_restriction``)
    and a list of permitted uses naming only limited ones (``"permitted_use": "research"``).  Empty strings are not
    labels; numbers, null and flags stating no restriction carry no label."""
    from .exports import (counting_key, descriptor_words, flag_restriction, is_url, judged_forms, key_restriction,
                          listed_restriction, open_licence_url)
    out: List[Dict[str, Any]] = []

    def add(src: str, value: str, scope: Optional[str], kind: str, top: bool, entry: Optional[str] = None) -> None:
        v = value.strip()
        if not v:
            return
        for f in ([v] if kind == "primary" else judged_forms(v)):
            out.append({"source": src, "licence": f, "scope": scope, "kind": kind, "top": top, "entry": entry})

    def flag(src: str, key: str, value: Any, scope: Optional[str], parent: Optional[str], siblings: List[str],
             counting: bool) -> None:
        text = flag_restriction(key, value, parent=parent, siblings=siblings, counting=counting)
        if text:
            add(src, text, scope, "restriction", False)

    def listed(src: str, key: Optional[str], value: str, scope: Optional[str]) -> None:
        text = listed_restriction(key, value)
        if text:
            add(src, text, scope, "restriction", False)

    def demote(start: int) -> None:
        # a URL under a primary key beside a licence label of the same scope in the same entry: restriction only
        block = out[start:]

        def paired(x: Mapping[str, Any]) -> bool:
            return (x["kind"] == "primary" and is_url(x["licence"])
                    and (x["scope"], x["entry"]) in labelled)
        labelled = {(x["scope"], x["entry"]) for x in block if x["kind"] == "primary" and not is_url(x["licence"])}
        if not any(paired(x) for x in block):
            return
        del out[start:]
        for x in block:
            if paired(x):
                add("%s (a URL beside a licence label: restriction only)" % x["source"], x["licence"], x["scope"],
                    "restriction", False, x["entry"])
            else:
                out.append(x)

    def under(v: Any, src: str, scope: Optional[str], kind: str, top: bool, key: Optional[str],
              counting: bool, entry: str) -> None:
        if isinstance(v, str):
            add(src, v, scope, kind, top, entry)
            listed(src, key, v, scope)
        elif isinstance(v, Mapping):
            siblings = descriptor_words(v)
            # an object holding a label field with a label ({"name": "CC BY 4.0", "url": ...}): its fields that
            # accompany the label are restriction only; without one ({"url": "<custom>"}) every field is primary
            labelled_object = any(str(kk).strip().casefold() in _LABEL_FIELDS and isinstance(vv, str) and vv.strip()
                                  for kk, vv in v.items())
            for k, x in v.items():
                ks = str(k)
                named = _scope_key(ks)
                sc = named if named is not None else scope
                ksrc = "%s[%s]" % (src, ks)
                flag(ksrc, ks, x, sc, key, siblings, counting)
                # directly below a primary key a key that is no label field or file / stream name is a label
                any_value = kind == "primary" and named is None and ks.strip().casefold() not in _LABEL_FIELDS
                kr = key_restriction(ks, x, label=True, counting=counting, any_value=any_value)
                if kr:
                    add("%s (key)" % ksrc, kr, sc, "restriction", False)
                label_field = ks.strip().casefold() in _LABEL_FIELDS
                if kind == "primary" and named is None and not label_field and _aux_field(ks) and (
                        labelled_object or (isinstance(x, str) and open_licence_url(x))):
                    # a field accompanying the label ('url', 'note', 'holder'; a link that is a recognised open
                    # licence URL, label or not: {"url": "<the CC0 deed>"})
                    sub_kind = "restriction"
                else:
                    sub_kind = kind               # a label field, or a file / stream / part keying a licence
                # a label field stays in its object's entry; any other key starts an entry of its own
                under(x, ksrc, sc, sub_kind, False, ks, counting or counting_key(ks), entry if label_field else ksrc)
        elif isinstance(v, (list, tuple)):
            for i, x in enumerate(v):
                # a string item shares the list's entry (["CC BY-SA 4.0", "<its deed URL>"]); an object item is a
                # licence statement of its own, so a URL in it is never paired with another item's label
                isrc = "%s[%d]" % (src, i)
                under(x, isrc, scope, kind, False, key, counting, entry if isinstance(x, str) else isrc)

    def walk(v: Any, src: str, scope: Optional[str], depth: int, key: Optional[str], counting: bool,
             postings: bool) -> None:
        if isinstance(v, str):
            # free text under any other key ('notes', 'changes', 'description', an attribution's 'source' or
            # 'link'): it closes the stream when it states an explicit restriction (``exports.explicit_restriction``;
            # a URL on the deed tokens of its path, query and fragment), never opens it.  A base64 string below a
            # key ending in 'postings' is data.
            if not _data_string(v, postings=postings):
                add(src, v, scope, "text", False)
            listed(src, key, v, scope)
        elif isinstance(v, Mapping):
            siblings = descriptor_words(v)
            for k, x in v.items():
                ks = str(k)
                kf = ks.strip().casefold()
                named = _scope_key(ks)
                sc = named if named is not None else scope
                sub = "%s %r" % (src, ks) if depth == 0 else "%s[%s]" % (src, ks)
                if data_keys and depth == 0 and ks in _DATA_KEYS:
                    continue                                  # the payload's data, exactly as the loader reads it
                cnt = counting or counting_key(ks)
                pst = postings or kf.endswith("postings")
                flag(sub, ks, x, sc, key, siblings, counting)
                kr = key_restriction(ks, x, counting=counting)
                if kr:
                    add("%s (key)" % sub, kr, sc, "text", False)
                if _RIGHTS_KEY_RE.search(kf):
                    kind = "primary" if kf in _PRIMARY_RIGHTS_KEYS else "restriction"
                    start = len(out)
                    under(x, sub, sc, kind, depth == 0 and kf in ("licence", "license"), ks, cnt, sub)
                    if kind == "primary":
                        demote(start)
                elif _ATTRIBUTION_KEY_RE.search(kf):
                    entries = x if isinstance(x, (list, tuple)) else [x]
                    for i, e in enumerate(entries):
                        esrc = "%s[%d]" % (sub, i) if isinstance(x, (list, tuple)) else sub
                        if isinstance(e, str):
                            add(esrc, e, sc, "restriction", False)
                        else:
                            walk(e, esrc, sc, depth + 1, ks, cnt, pst)
                else:
                    walk(x, sub, sc, depth + 1, ks, cnt, pst)
        elif isinstance(v, (list, tuple)):
            for i, x in enumerate(v):
                walk(x, "%s[%d]" % (src, i), scope, depth + 1, key, counting, postings)

    try:
        walk(obj, source, None, 0, None, False, False)
    except RecursionError:
        # metadata nested too deeply to walk (the schema check closes it too: ``schema_problem``): fail closed
        del out[:]
        add(source, "nested too deeply to judge: restricted", None, "restriction", False, source)
    for x in out:
        del x["entry"]
    return out


def _metadata_shape_problem(meta: Mapping[str, Any], duplicates: Sequence[str], what: str) -> Optional[str]:
    """Why a payload's metadata / a manifest cannot be trusted as licence evidence, or None: a key given twice in
    one object; an attribution that is not a list of objects; a ``licences`` / ``licenses`` map that is not an
    object of labels (strings or label objects)."""
    if duplicates:
        return "%s gives the key %r more than once in one object (a label could be lost)" % (what, duplicates[0])
    for k, v in meta.items():
        kf = str(k).strip().casefold()
        if kf in ("licences", "licenses"):
            if not isinstance(v, Mapping):
                return "%s %r is a JSON %s, not an object" % (what, str(k), type(v).__name__)
            bad = [kk for kk, vv in v.items() if not isinstance(vv, (str, Mapping))]
            if bad:
                return "%s %r entry %r is not a licence label" % (what, str(k), bad[0])
        elif _ATTRIBUTION_KEY_RE.search(kf) and not (isinstance(v, list) and all(isinstance(e, Mapping) for e in v)):
            return "%s %r is not a list of objects" % (what, str(k))
    return None


def decide_stream_rights(labels: Sequence[Tuple[str, str]], *, own_label: Optional[str],
                         paths: Sequence[Any] = (), manifest_problem: Optional[str] = None,
                         restriction_only: Sequence[Tuple[str, str]] = (),
                         metadata_problem: Optional[str] = None) -> Dict[str, Any]:
    """The rights of one language stream (see the module docstring).  ``labels``: ``(source, licence)`` pairs
    judged in full (the file's own label first): a restricted or unknown one makes the stream local-only;
    ``restriction_only``: pairs that can only close it (a restricted verdict); ``own_label``: the label that can
    establish a licence (the file's own or the manifest's entry for the file; None: no evidence -> unknown).
    Returns ``{"distribution", "licence" (the most restrictive label, or 'unknown'), "labels" ([{source, licence,
    verdict[, restriction_only]}]), "reasons" (codes), "details" ([{code, detail}])}`` -- never an absolute path."""
    from .exports import (DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, LICENCE_OPEN, LICENCE_RESTRICTED,
                          licence_verdict, path_local_only_reason)
    seen = [{"source": src, "licence": lic, "verdict": licence_verdict(lic)[0]} for src, lic in labels]
    extra = [{"source": src, "licence": lic, "verdict": licence_verdict(lic)[0], "restriction_only": True}
             for src, lic in restriction_only]
    details: List[Dict[str, str]] = []

    def add(code: str, detail: str) -> None:
        if not any(d["code"] == code for d in details):
            details.append({"code": code, "detail": detail})
    for p in paths:
        if p is None:
            continue
        where = path_local_only_reason(p)
        if where is not None:
            add(PACK_RIGHTS_PATH, "the pack folder, file or manifest lies under a quarantine folder (%s)" % where)
    if manifest_problem:
        add(PACK_RIGHTS_MANIFEST, "manifest.json is present but cannot be used: %s" % manifest_problem)
    if metadata_problem:
        add(PACK_RIGHTS_METADATA, "the file's metadata cannot be used as licence evidence: %s" % metadata_problem)
    restricted = [x for x in seen + extra if x["verdict"] == LICENCE_RESTRICTED]
    unknown = [x for x in seen if x["verdict"] not in (LICENCE_OPEN, LICENCE_RESTRICTED)]
    if restricted:
        add(PACK_RIGHTS_LICENCE, "licence %r (%s) is not open" % (restricted[0]["licence"], restricted[0]["source"]))
    if not own_label:
        add(PACK_RIGHTS_UNKNOWN, "no licence label in the file or in manifest.json")
    elif unknown:
        add(PACK_RIGHTS_UNKNOWN, "licence %r (%s) names no open licence" % (unknown[0]["licence"], unknown[0]["source"]))
    win = (restricted or unknown or seen or [{"licence": "unknown"}])[0]["licence"]
    return {"distribution": DISTRIBUTION_LOCAL if details else DISTRIBUTION_OPEN, "licence": win,
            "labels": seen + extra, "reasons": [d["code"] for d in details], "details": details}


class LanguagePack:
    """The pack of one language.  ``status`` is ``present`` or ``missing_data`` (with ``reason``).

    ``postings_status`` says whether verse postings are available: a lex-only pack has lemma
    information but no postings (``missing_data`` / ``postings_file_absent``).

    ``distribution`` / ``rights``: the licence gate's decision for the stream (module docstring); with
    ``open_only`` a local-only stream is ``missing_data`` / ``local_only_pack_excluded`` and holds nothing.
    ``manifest_labels`` (``(source, licence)`` from ``manifest.json``) and ``manifest_problem`` come from the
    ``ConcordancePack``.
    """

    def __init__(self, lang: str, pack_dir: Path, open_only: bool = False, *,
                 manifest_labels: Sequence[Any] = (), manifest_attribution: Sequence[Tuple[str, str]] = (),
                 manifest_problem: Optional[str] = None, manifest_path: Optional[Path] = None) -> None:
        self.lang = norm_lang(lang)
        self.code = PACK_CODES[self.lang]
        self.pack_dir = Path(pack_dir)
        self.open_only = bool(open_only)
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
        #: The gate's decision (``decide_stream_rights``); None while no file of the stream exists.
        self.rights: Optional[Dict[str, Any]] = None
        #: True when ``open_only`` left this local-only stream out (nothing of it is held).
        self.excluded = False
        self._manifest_labels = tuple(manifest_labels)
        self._manifest_attribution = tuple(manifest_attribution)
        self._manifest_problem = manifest_problem
        self._manifest_path = manifest_path
        self._load()

    @property
    def distribution(self) -> Optional[str]:
        """``'open'`` / ``'local_only'`` of the stream (None when no file of it exists)."""
        return None if self.rights is None else self.rights["distribution"]

    # -- loading ------------------------------------------------------------------------------------
    def _load(self) -> None:
        main = self.pack_dir / pack_file(self.lang)
        lex = self.pack_dir / pack_file(self.lang, lex=True)
        payload = None
        duplicates: List[str] = []
        if main.is_file() or lex.is_file():
            try:
                payload = _read_gz_json(main if main.is_file() else lex, duplicates)
            except RecursionError:
                # a pack file nested too deeply to parse: never a reason to use it (fail closed, nothing held)
                self.path = main if main.is_file() else lex
                self.rights = decide_stream_rights(
                    [], own_label=None, paths=(self.pack_dir, self.path, self._manifest_path),
                    manifest_problem=self._manifest_problem,
                    metadata_problem="%s is nested too deeply to read" % self.path.name)
                self.excluded = True
                self.status, self.reason = STATUS_MISSING_DATA, PACK_EXCLUDED
                self.postings_status, self.postings_reason = STATUS_MISSING_DATA, PACK_EXCLUDED
                return
        if main.is_file():
            if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
                raise ValueError("%s: unsupported pack schema %r" % (main.name, payload.get("schema")
                                                                     if isinstance(payload, dict) else None))
            self.path = main
            self.postings_status, self.postings_reason = PRESENT, "ok"
        elif lex.is_file():
            if not isinstance(payload, dict) or payload.get("schema") not in (LEX_SCHEMA, SCHEMA):
                raise ValueError("%s: unsupported pack schema %r" % (lex.name, payload.get("schema")
                                                                    if isinstance(payload, dict) else None))
            self.path = lex
            self.postings_status, self.postings_reason = STATUS_MISSING_DATA, "postings_file_absent"
        if payload is None:
            return
        if payload.get("language") not in (None, self.code):
            # a file naming another stream's language is not this stream's data (review round 7: was a ValueError
            # that ended ``compare`` with a traceback): never used, closed with a visible reason
            self.rights = decide_stream_rights(
                [], own_label=None, paths=(self.pack_dir, self.path, self._manifest_path),
                manifest_problem=self._manifest_problem,
                metadata_problem="%s names the language %s, not %r (the file is not this stream's data; the owner "
                                 "rebuilds the pack or puts the file under its own name)"
                                 % (self.path.name, json.dumps(payload.get("language"), ensure_ascii=False)[:80],
                                    self.code))
            del payload
            self.excluded = True
            self.status, self.reason = STATUS_MISSING_DATA, PACK_EXCLUDED
            self.postings_status, self.postings_reason = STATUS_MISSING_DATA, PACK_EXCLUDED
            return
        # -- licence gate: decided before anything of the payload is kept --------------------------------
        # Every label of the file's metadata (any key spelling / case / depth, attribution included) and every
        # label of manifest.json that applies to the stream's main or lex file (or to the whole pack).
        meta = {k: v for k, v in payload.items() if k not in _DATA_KEYS}
        found = metadata_labels(meta, self.path.name)
        names = {file_key(pack_file(self.lang)), file_key(pack_file(self.lang, lex=True))}
        known = _known_file_keys(self.pack_dir)
        mine: List[Dict[str, Any]] = []
        for x in self._manifest_labels:
            if isinstance(x, Mapping):
                # a label scoped to a name that is no file of the pack applies to every stream (it is never the
                # stream's own label: ``own_label`` below takes only labels scoped to the stream's own files)
                if x.get("scope") is None or x.get("scope") in names or x.get("scope") not in known:
                    mine.append(dict(x))
            elif isinstance(x, (tuple, list)) and len(x) == 2:        # (source, licence) from an older caller
                scope = next((n for n in names if str(x[0]).casefold().endswith("[%s]" % n)), None)
                mine.append({"source": str(x[0]), "licence": str(x[1]), "scope": scope, "kind": "primary",
                             "top": False})
        labels = [(x["source"], x["licence"]) for x in found + mine if x["kind"] == "primary"]
        from .exports import explicit_restriction
        restriction_only = [(x["source"], x["licence"]) for x in found + mine
                            if x["kind"] == "restriction" or (x["kind"] == "text" and explicit_restriction(x["licence"]))]
        labels.extend(self._manifest_attribution)          # (source, licence) pairs from older callers
        own_label = next((x["licence"] for x in found if x["kind"] == "primary" and x["top"]), None) or next(
            (x["licence"] for x in mine if x["kind"] == "primary" and x.get("scope") in names), None)
        # a key given twice anywhere in the file (metadata or data: the parser cannot tell them apart, and the
        # committed files have none) and metadata outside the known schema (``PAYLOAD_SCHEMA``) close the stream
        self.rights = decide_stream_rights(labels, own_label=own_label,
                                           paths=(self.pack_dir, self.path, self._manifest_path),
                                           manifest_problem=self._manifest_problem,
                                           restriction_only=restriction_only,
                                           metadata_problem=_metadata_shape_problem(meta, duplicates, self.path.name)
                                           or _schema_problem(payload, PAYLOAD_SCHEMA, self.path.name))
        if self.open_only and self.rights["distribution"] != "open":
            del payload
            self.excluded = True
            self.status, self.reason = STATUS_MISSING_DATA, PACK_EXCLUDED
            self.postings_status, self.postings_reason = STATUS_MISSING_DATA, PACK_EXCLUDED
            return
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
        """The stream's licence label: the most restrictive label seen (file, manifest, attribution) when that is
        not the file's own; '' for a stream left out of an open-mode pack (its label is not shown)."""
        if self.excluded:
            return ""
        own = str(self.meta.get("licence") or "")
        if self.rights is not None and self.rights["distribution"] != "open" and self.rights.get("licence"):
            return str(self.rights["licence"])
        return own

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
        """Portable description (file name only, no folder): status, postings, schema, licence, distribution and
        (for a local-only stream) the rights reason codes."""
        out = {"lang": self.lang, "code": self.code, "status": self.status, "reason": self.reason,
               "postings_status": self.postings_status, "postings_reason": self.postings_reason,
               "file": self.path.name if self.path is not None else None,
               "schema": self.meta.get("schema"), "licence": self.licence or None,
               "distribution": self.distribution}
        if self.rights is not None and self.rights["reasons"]:
            out["rights_reasons"] = list(self.rights["reasons"])
        return out

    def rights_summary(self) -> Optional[Dict[str, Any]]:
        """``{"distribution", "used"}`` of a stream whose file exists (None otherwise): what the bridge and the
        lemmatizer record in their cache fingerprints."""
        if self.rights is None:
            return None
        return {"distribution": self.rights["distribution"], "used": self.present}

    @classmethod
    def _excluded_copy(cls, lp: "LanguagePack") -> "LanguagePack":
        """An open-mode view of a stream loaded in local mode: the same file and rights, nothing of its content."""
        out = cls.__new__(cls)
        out.lang, out.code, out.pack_dir, out.open_only = lp.lang, lp.code, lp.pack_dir, True
        out.status, out.reason = STATUS_MISSING_DATA, PACK_EXCLUDED
        out.postings_status, out.postings_reason = STATUS_MISSING_DATA, PACK_EXCLUDED
        out.path = lp.path
        out.meta = MappingProxyType({})
        out.books = ()
        out.lemmas = MappingProxyType({})
        out.roots = MappingProxyType({})
        out.by_key = MappingProxyType({})
        out._postings = MappingProxyType({})
        out._decoded = {}
        out._inverted = None
        out.rights = lp.rights
        out.excluded = True
        out._manifest_labels, out._manifest_attribution = lp._manifest_labels, lp._manifest_attribution
        out._manifest_problem = lp._manifest_problem
        out._manifest_path = lp._manifest_path
        return out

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

    def __init__(self, pack_dir: Optional[Any] = None, langs: Sequence[str] = LANGS, open_only: bool = True) -> None:
        self.pack_dir = Path(pack_dir) if pack_dir is not None else default_pack_dir()
        self.open_only = bool(open_only)
        self.manifest: Optional[Dict[str, Any]] = None
        #: Why a present manifest.json cannot be used (unreadable / invalid shape), else None: every stream is
        #: then local-only (``pack_manifest_unreadable``).
        self.manifest_problem: Optional[str] = None
        mpath = self.pack_dir / "manifest.json"
        #: Every licence label of manifest.json (``metadata_labels``), each scoped to a file name or the pack.
        self._manifest_found: List[Dict[str, Any]] = []
        if mpath.is_file() or (mpath.exists() and not mpath.is_dir()) or os.path.islink(mpath):
            dups: List[str] = []
            try:
                with open(mpath, "r", encoding="utf-8") as fh:
                    data = json.load(fh, object_pairs_hook=_json_pairs_hook(dups))
            except (OSError, ValueError, RecursionError) as exc:
                self.manifest_problem = "%s%s" % (type(exc).__name__, (": " + exc.strerror) if isinstance(
                    exc, OSError) and exc.strerror else (": " + str(exc)) if not isinstance(exc, OSError) else "")
            else:
                self.manifest_problem = _manifest_shape_problem(data) or (
                    _metadata_shape_problem(data, dups, "manifest.json") if isinstance(data, dict) else None) or (
                    _schema_problem(data, MANIFEST_SCHEMA, "manifest.json"))
                if isinstance(data, dict):
                    self.manifest = data
                    self._manifest_found = metadata_labels(data, "manifest.json", data_keys=False)
        elif mpath.is_dir():
            self.manifest_problem = "manifest.json is a folder"
        self._read_manifest_variants(mpath)
        self._langs: Dict[str, LanguagePack] = {norm_lang(l): self._make(l) for l in langs}

    def _read_manifest_variants(self, mpath: Path) -> None:
        """Every other entry of the pack folder named ``manifest.json`` in another case ('MANIFEST.json',
        'Manifest.json' on a case-sensitive file system) is read too: its labels apply like manifest.json's,
        and one that cannot be read or is invalid makes every stream local-only (never ignored)."""
        try:
            names = sorted(os.listdir(self.pack_dir)) if self.pack_dir.is_dir() else []
        except OSError:
            names = []
        for n in names:
            if n.casefold() != "manifest.json" or n == "manifest.json":
                continue
            q = self.pack_dir / n
            try:
                if mpath.exists() and os.path.samefile(q, mpath):
                    continue                     # the same file (a case-insensitive file system)
            except OSError:
                pass
            dups: List[str] = []
            try:
                with open(q, "r", encoding="utf-8") as fh:
                    data = json.load(fh, object_pairs_hook=_json_pairs_hook(dups))
            except (OSError, ValueError, RecursionError) as exc:
                self.manifest_problem = self.manifest_problem or "%s cannot be read (%s)" % (n, type(exc).__name__)
                continue
            problem = _manifest_shape_problem(data) or (
                _metadata_shape_problem(data, dups, n) if isinstance(data, dict) else None) or (
                _schema_problem(data, MANIFEST_SCHEMA, n))
            if problem is not None:
                self.manifest_problem = self.manifest_problem or "%s: %s" % (n, problem)
            elif isinstance(data, dict):
                self._manifest_found.extend(metadata_labels(data, n, data_keys=False))

    def _make(self, lang: str) -> LanguagePack:
        key = norm_lang(lang)
        labels = list(self._manifest_found) if self.manifest_problem is None else []
        mpath = self.pack_dir / "manifest.json"
        return LanguagePack(key, self.pack_dir, self.open_only, manifest_labels=labels,
                            manifest_attribution=(), manifest_problem=self.manifest_problem,
                            manifest_path=mpath if (os.path.lexists(mpath) and self.manifest is not None) else None)

    def lang(self, lang: str) -> LanguagePack:
        key = norm_lang(lang)
        if key not in self._langs:
            self._langs[key] = self._make(key)
        return self._langs[key]

    def rights(self) -> Dict[str, Dict[str, Any]]:
        """``{lang: {"distribution", "used"}}`` of every loaded stream whose file exists (``used``: its content
        is held; False for a stream left out of an open-mode pack).  Recorded in the bridge / lemmatizer cache
        fingerprints."""
        out: Dict[str, Dict[str, Any]] = {}
        for l, p in sorted(self._langs.items()):
            r = p.rights_summary()
            if r is not None:
                out[l] = r
        return out

    def local_only_streams(self) -> List[Dict[str, Any]]:
        """The streams whose file exists and whose distribution is ``local_only``: ``{lang, file, licence,
        reasons, details, used}`` (``licence``: the most restrictive label; for messages and local reports)."""
        out: List[Dict[str, Any]] = []
        for l, p in sorted(self._langs.items()):
            if p.rights is not None and p.rights["distribution"] != "open":
                out.append({"lang": l, "file": p.path.name if p.path is not None else None,
                            "licence": p.rights.get("licence"), "reasons": list(p.rights["reasons"]),
                            "details": [dict(d) for d in p.rights["details"]], "used": p.present})
        return out

    @property
    def distribution(self) -> str:
        """``'local_only'`` when any stream this pack holds content of is local-only, else ``'open'``."""
        return "local_only" if any(x["used"] for x in self.local_only_streams()) else "open"

    def gated(self) -> "ConcordancePack":
        """The open-mode view of this pack without reloading: itself when it is already open-only, else a pack
        whose local-only streams are left out (``local_only_pack_excluded``) and whose open streams are shared."""
        if self.open_only:
            return self
        out = ConcordancePack.__new__(ConcordancePack)
        out.pack_dir, out.open_only = self.pack_dir, True
        out.manifest, out.manifest_problem = self.manifest, self.manifest_problem
        out._manifest_found = list(getattr(self, "_manifest_found", []))
        out._langs = {l: (p if p.rights is None or p.rights["distribution"] == "open" else LanguagePack._excluded_copy(p))
                      for l, p in self._langs.items()}
        return out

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
        out = {"pack_dir": portable_location(self.pack_dir),
               "manifest": "manifest.json" if self.manifest is not None else None,
               "manifest_sha256": digest, "schema": SCHEMA, "open_only": self.open_only,
               "languages": {l: p.info() for l, p in self._langs.items()}}
        if self.manifest_problem:
            out["manifest_problem"] = "manifest.json is present but cannot be used (every stream is local_only)"
        return out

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


def _manifest_shape_problem(data: Any) -> Optional[str]:
    """Why a parsed manifest.json cannot be used as licence evidence, or None: the top level must be an object,
    ``licences`` / ``licenses`` (when present, any case) an object of file name -> label strings, ``attribution``
    (when present) a list of objects.  (``_metadata_shape_problem`` adds duplicate keys.)"""
    if not isinstance(data, dict):
        return "the top level is a JSON %s, not an object" % type(data).__name__
    for k, lic in data.items():
        if str(k).strip().casefold() not in ("licences", "licenses"):
            continue
        if not isinstance(lic, dict):
            return "%r is a JSON %s, not an object" % (str(k), type(lic).__name__)
        bad = [kk for kk, v in lic.items() if not isinstance(v, str)]
        if bad:
            return "%r entry %r is not a licence label" % (str(k), bad[0])
    for k, att in data.items():
        if _ATTRIBUTION_KEY_RE.search(str(k)) and not (isinstance(att, list) and all(isinstance(e, dict) for e in att)):
            return "%r is not a list of objects" % str(k)
    return None


def cache_rights(pack: Any, langs: Optional[Sequence[str]] = None) -> Dict[str, Dict[str, Any]]:
    """``{lang: {"distribution", "used"}}`` of ``pack`` (``ConcordancePack.rights``; restricted to ``langs`` when
    given), recorded as ``pack_rights`` in the bridge / lemmatizer cache fingerprints.  ``{}`` for an object
    without ``rights`` (a test double)."""
    if langs is not None:
        getter = getattr(pack, "lang", None)
        out: Dict[str, Dict[str, Any]] = {}
        for l in langs:
            lp = getter(l) if callable(getter) else None
            summ = getattr(lp, "rights_summary", None)
            r = summ() if callable(summ) else None
            if r is not None:
                out[norm_lang(l)] = r
        return dict(sorted(out.items()))
    fn = getattr(pack, "rights", None)
    return fn() if callable(fn) else {}


def _trivial_rights(rights: Any) -> bool:
    return isinstance(rights, Mapping) and all(isinstance(v, Mapping) and v.get("distribution") == "open"
                                               and v.get("used", True) for v in rights.values())


def same_cache_source(cached: Any, current: Any) -> bool:
    """Whether a cache's recorded source / fingerprint matches the current one.  ``pack_rights`` takes part
    unless it is trivial (every stream open and used) on that side, so a cache written before the licence gate
    from an all-open pack is still reused, while a cache trained on a local-only stream (or with it left out)
    never matches a run that holds the stream differently."""
    def norm(d: Any) -> Any:
        if not isinstance(d, Mapping):
            return d
        d = dict(d)
        if "pack_rights" in d and (d["pack_rights"] is None or _trivial_rights(d["pack_rights"])):
            d.pop("pack_rights")
        return d
    return norm(cached) == norm(current)


def open_pack(pack: Any) -> Any:
    """``pack.gated()`` for a ``ConcordancePack`` loaded in local mode, else ``pack`` itself: what an open-mode
    caller holding a pack of unknown mode should use (``compare.CompareContext``, ``english.EnglishCheckContext``)."""
    gated = getattr(pack, "gated", None)
    return gated() if callable(gated) else pack


__all__ = ["ENV_PACK_DIR", "SCHEMA", "LEX_SCHEMA", "PACK_EXCLUDED", "PACK_RIGHTS_PATH", "PACK_RIGHTS_LICENCE",
           "PACK_RIGHTS_UNKNOWN", "PACK_RIGHTS_MANIFEST", "PACK_RIGHTS_METADATA", "PACK_RIGHTS_REASONS", "file_key",
           "metadata_labels", "default_pack_dir", "pack_file",
           "decode_varints", "encode_varints", "decide_stream_rights", "open_pack", "cache_rights", "same_cache_source", "Lemma", "Root", "LanguagePack",
           "ConcordancePack"]
