"""Statistical surface -> lemma resolver for the trilingual layer (Hebrew, Greek, Latin).  Non-voting.

What it learns from
    Verse-aligned pairs: the tokens of the ``critical_text`` of each NATIVE export verse (``exports``) against
    the Concordance-pack lemma set of the Saints.Bible verse it maps to (``pack``; postings are filed under
    Saints numbering).  Only mapping rows with cardinality ``'1'`` and status ``'aligned'``
    (``mapping.saints_row``) are used, so every training verse is one whole source verse paired with one
    Saints verse.  The pack indexes content words only, so function words have no lemma to learn and stay
    unresolved.

Forms (normalisation per language; Greek and Hebrew define a second, less specific level, but by default
only the FIRST level resolves: ``use_fallback_levels`` = 0, see ``DEFAULT_PARAMS`` for the measurement)
    Greek   ``accented`` (NFD, grave -> acute, lowercase, final sigma -> sigma) then ``bare`` (every accent,
            breathing, diaeresis and iota subscript stripped);
    Hebrew  ``pointed`` (vowel points, dagesh and shin/sin dots kept; cantillation, meteg and rafe stripped;
            qamats qatan -> qamats; final letters -> medial) then ``consonantal`` (letters only).  Maqaf
            splits words; a parenthesised ketiv is dropped (the Studio prints the qere pointed and the ketiv
            in parentheses);
    Latin   ``norm`` (accents stripped, lowercase, ae/oe ligatures expanded, j -> i, v -> u); the enclitics
            -que / -ne / -ve (-ue after v -> u) are tried as ALTERNATES only when the whole form is unresolved
            (``filiique`` -> ``filii``), never in training.

Decision rule for one form at one level (``params`` holds the numbers; all are stated in ``DEFAULT_PARAMS``)
    ``count(form)`` = training verses containing the form; ``count(form, lemma)`` = those whose pack set
    holds the lemma; ``share = count(form, lemma) / count(form)``.  A candidate must have
    ``count(form, lemma) >= min_support`` and ``share >= min_share`` AND pass one of two guards:

    * bare-form prefix guard: the guard keys of the lemma headword and of the form share a stem prefix of at
      least 3 characters (Greek also after a one-letter augment, or when only the initial vowel differs:
      temporal augment; Latin/Greek lemmas shorter than 4 letters need ``min(3, max(2, len-1))``); Hebrew
      compares consonants with the matres lectionis (vav, yod) removed: the first 3 letters of the lemma's
      stem (final he of weak roots and plural -im/-ot dropped, at least 2 letters) must occur in the form;
    * high-confidence set (suppletive / irregular forms: ``εἶπεν`` -> ``λέγω``, ``fecit`` -> ``facio``):
      ``count(form, lemma) >= hc_support``, ``share >= hc_share``, lift ``share / P(lemma) >= hc_lift`` and
      the best OTHER lemma's share (any lemma, guard or not) ``<= hc_runner_up``.

    The best passing candidate wins (share, then guard strength, then count); a runner-up that also passes
    within ``ambiguity_margin`` of the winner's share and with the same guard strength makes the form
    ambiguous -> unresolved.  A form never seen in training falls back to the lemma headword index (the form
    equals the normalised headword of exactly ONE lemma of the language) -> method ``headword``.  Anything
    else is ``None``: unresolved stays unresolved, never guessed.

Determinism
    Training iterates books, rows and forms in sorted order and breaks every tie on the lemma id, so two
    trainings on the same inputs give byte-identical caches.

Cache
    ``Lemmatizer.save(path)`` writes JSON (gzip when the path ends in ``.gz``) holding the decision tables, the
    parameters, a fingerprint of the inputs (``fingerprint``: the cache algorithm version, the text sha256 of the
    pack manifest, per language the count and a rollup of the text digests of the export chapter files, all
    line-ending independent) and the measured statistics.  ``build_or_load(..., cache_path=)`` reuses
    a cache whose fingerprint and parameters match and otherwise retrains and rewrites it.  Nothing is written
    unless the caller passes a path; there is no default cache location inside the repository.

Measured numbers (resolution rate, hold-out precision estimate) come from ``evaluate_holdout`` and are
reported by the caller together with the inputs they were measured on.  Measured with the default parameters
on the committed exports + pack (5 Dec 2026; hold-out = Saints verses with verse number % 10 == 0, trained on
the rest): token resolution rate / precision estimate Greek 0.520 / 0.995 (54,795 tokens), Hebrew
0.627 / 0.987 (24,416), Latin 0.521 / 0.998 (47,754).  Unresolved tokens are mostly function words, which
the pack does not index.  No OSHB / MorphHB morphology is
present in this checkout (``studio.lexica.hebrew.corpora_available()`` is False), so the precision estimate
is a hold-out estimate against the pack's own verse lemma sets, an upper bound for token precision (a wrong
lemma that happens to occur elsewhere in the same verse counts as right).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from .pack import cache_rights, same_cache_source
from .refs import LANGS, PRESENT, STATUS_ALIGNED, books as all_books, norm_lang

SCHEMA = "saints-trilingual-lemmatizer/v1"
#: Cache algorithm version, part of the cache fingerprint (2: line-ending independent fingerprint, 6 Dec 2026).
VERSION = 2
LABEL = "statistical"

#: Levels of each language, most specific first.
LEVELS: Dict[str, Tuple[str, ...]] = {
    "greek": ("accented", "bare"),
    "hebrew": ("pointed", "consonantal"),
    "latin": ("norm",),
}

DEFAULT_PARAMS: Dict[str, float] = {
    "min_support": 1,          # count(form, lemma) for the prefix-guard path
    "min_share": 0.75,         # count(form, lemma) / count(form)
    "hc_support": 5,           # high-confidence set (no prefix guard)
    "hc_share": 0.9,
    "hc_lift": 2.0,            # share / P(lemma) over the training verses
    "hc_runner_up": 0.6,       # best other lemma's share must not exceed this
    "ambiguity_margin": 0.1,   # two passing candidates this close (same guard strength) -> unresolved
    "fallback_min_support": 3, # the less specific levels (Greek bare, Hebrew consonantal) are stricter:
    "fallback_min_share": 0.9, #   homographs merge there (hold-out precision of the first build 0.63-0.86)
    "fallback_when_seen": 0,   # 0: a form seen but unresolved at a more specific level does not fall back
    "use_fallback_levels": 0,  # 0 (default): only the most specific level resolves.  Measured on the hold-out
                               #   (verse % 10 == 0, committed exports + pack, 5 Dec 2026) the fallback levels
                               #   added 270 Hebrew tokens at 0.70 and 75 Greek tokens at 0.88 precision: an
                               #   unseen pointing is mostly another word with the same letters (homograph).
}

# ---------------------------------------------------------------------------------------------------
# Normalisation and tokenisation
# ---------------------------------------------------------------------------------------------------

_GREEK_CHARS = "\u0370-\u03ff\u1f00-\u1fff"
_GREEK_TOKEN_RE = re.compile(r"[%s][%s\u0300-\u036f]*" % (_GREEK_CHARS, _GREEK_CHARS))
_GREEK_NON_LETTERS = set("\u0374\u0375\u037e\u0387\u1fbd\u1fbf\u1fc0\u1fc1\u1fcd\u1fce\u1fcf\u1fdd\u1fde\u1fdf"
                         "\u1fed\u1fee\u1fef\u1ffd\u1ffe\u0384\u0385")
_HEB_TOKEN_RE = re.compile(r"[\u05d0-\u05ea\u05f0-\u05f2][\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7"
                           r"\u05d0-\u05ea\u05f0-\u05f4]*")
_LAT_TOKEN_RE = re.compile(r"[A-Za-z\u00c6\u00e6\u0152\u0153]+")
_PAREN_RE = re.compile(r"\([^)]*\)")

_HEB_FINALS = {"\u05da": "\u05db", "\u05dd": "\u05de", "\u05df": "\u05e0", "\u05e3": "\u05e4", "\u05e5": "\u05e6"}
_HEB_KEEP_POINTED = set(chr(c) for c in range(0x05B0, 0x05BD)) | {"\u05c1", "\u05c2", "\u05c7"}  # vowels, dagesh, dots
_HEB_POINT_MAP = {"\u05ba": "\u05b9", "\u05c7": "\u05b8"}   # holam haser for vav -> holam; qamats qatan -> qamats

_GREEK_ACUTE, _GREEK_GRAVE = "\u0301", "\u0300"

_LAT_QUE_WORDS = frozenset("""quoque atque neque itaque usque denique utique ubique undique plerumque quisque quaeque
quodque quidque quique cuiusque cuique quemque quamque quaque quoque uterque utraque utrumque absque namque
quandoque quousque abusque adusque aeque torque quicumque quacumque quodcumque""".split())
_LAT_NE_WORDS = frozenset("""bene sine pone paene superne interne omne nomine agmine sanguine homine ordine
imagine origine carne mane cane sane plane immane inane""".split())


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _strip_marks(s: str) -> str:
    return "".join(ch for ch in _nfd(s) if not unicodedata.combining(ch))


def greek_bare(s: str) -> str:
    """Greek key with every diacritic stripped, lowercase, final sigma -> sigma."""
    out = _strip_marks(s).lower().replace("\u03c2", "\u03c3")
    return "".join(ch for ch in out if ch not in _GREEK_NON_LETTERS)


def greek_accented(s: str) -> str:
    """Greek key with accents kept (grave -> acute), lowercase, final sigma -> sigma."""
    d = _nfd(s).replace(_GREEK_GRAVE, _GREEK_ACUTE).lower().replace("\u03c2", "\u03c3")
    return _nfc("".join(ch for ch in d if ch not in _GREEK_NON_LETTERS))


def hebrew_consonants(s: str) -> str:
    """Hebrew letters only, final forms -> medial."""
    return "".join(_HEB_FINALS.get(ch, ch) for ch in _nfd(s) if "\u05d0" <= ch <= "\u05ea")


def hebrew_pointed(s: str) -> str:
    """Hebrew letters with vowel points, dagesh and shin/sin dots (cantillation, meteg, rafe stripped)."""
    out = []
    for ch in _nfd(s):
        if "\u05d0" <= ch <= "\u05ea":
            out.append(_HEB_FINALS.get(ch, ch))
        elif ch in _HEB_KEEP_POINTED or ch == "\u05ba":
            out.append(_HEB_POINT_MAP.get(ch, ch))
    return _nfc("".join(out))


def latin_norm(s: str) -> str:
    """Latin key: accents stripped, lowercase, ae/oe expanded, j -> i, v -> u."""
    t = _strip_marks(s).lower()
    t = t.replace("\u00e6", "ae").replace("\u0153", "oe")
    return t.replace("j", "i").replace("v", "u")


def latin_enclitic_alternates(key: str) -> List[str]:
    """Alternates of a normalised Latin form with -que / -ne / -ue (= -ve) removed (stem >= 3 letters)."""
    out: List[str] = []
    if key.endswith("que") and len(key) - 3 >= 3 and key not in _LAT_QUE_WORDS:
        out.append(key[:-3])
    if key.endswith("ne") and len(key) - 2 >= 3 and key not in _LAT_NE_WORDS:
        out.append(key[:-2])
    if key.endswith("ue") and not key.endswith("que") and len(key) - 2 >= 3:
        out.append(key[:-2])
    return out


def tokenize(lang: str, text: str) -> List[str]:
    """Surface word tokens of a critical text, in order (NFC).  Punctuation, brackets and verse marks are
    dropped; Hebrew maqaf splits words and a parenthesised Hebrew ketiv is dropped."""
    lang = norm_lang(lang)
    if not text:
        return []
    if lang == "greek":
        d = _nfd(text)
        return [_nfc(m.group(0)) for m in _GREEK_TOKEN_RE.finditer(d)
                if any(not unicodedata.combining(ch) and ch not in _GREEK_NON_LETTERS for ch in m.group(0))]
    if lang == "hebrew":
        d = _nfd(_PAREN_RE.sub(" ", text))
        return [_nfc(m.group(0)) for m in _HEB_TOKEN_RE.finditer(d)]
    return [m.group(0) for m in _LAT_TOKEN_RE.finditer(_nfc(_strip_marks(text)))]


#: Bare forms (``greek_bare``) of Greek function words: article, pronouns, particles, prepositions,
#: conjunctions (moved here from ``quotations``, which re-exports it unchanged).  The pack indexes content
#: words only, so these never resolve; callers use the list to tell an unresolved CONTENT word from a
#: function word.
GREEK_FUNCTION_FORMS = frozenset(greek_bare(w) for w in """
ὁ ἡ τό τοῦ τῆς τῷ τῇ τόν τήν οἱ αἱ τά τῶν τοῖς ταῖς τούς τάς
καί δέ δ τε γάρ οὖν ἀλλά ἀλλ ἤ εἰ ἐάν ἄν ὅτι ἵνα ὡς ὥσπερ καθώς ἕως ὅπως ὅταν ὅτε μέν μή μηδέ οὐ οὐκ οὐχ οὐδέ
οὔτε μήτε εἴτε διό διότι ὅθεν ἄρα γε ἐπεί ἐπειδή πλήν ὅπου μήποτε ἄχρι μέχρι ἰδού
ἐν εἰς ἐκ ἐξ ἀπό ἀπ ἀφ πρός ἐπί ἐπ ἐφ διά δι κατά κατ καθ μετά μετ μεθ περί ὑπό ὑπ ὑφ ὑπέρ παρά παρ σύν ἀντί ἀντ
ἔμπροσθεν ἐνώπιον
ἐγώ μου μοι με ἐμοῦ ἐμοί ἐμέ ἡμεῖς ἡμῶν ἡμῖν ἡμᾶς σύ σου σοι σε σοῦ σοί σέ ὑμεῖς ὑμῶν ὑμῖν ὑμᾶς
αὐτός αὐτοῦ αὐτῷ αὐτόν αὐτή αὐτῆς αὐτῇ αὐτήν αὐτό αὐτοί αὐτῶν αὐτοῖς αὐτούς αὐταῖς αὐτάς αὐτά
ὅς ἥ ὅ οὗ ᾧ ὅν ἧς ᾗ ἥν οἵ αἵ ἅ ὧν οἷς οὕς αἷς ἅς ὅστις ἥτις οἵτινες αἵτινες
οὗτος αὕτη τοῦτο τούτου ταύτης τούτῳ ταύτῃ τοῦτον ταύτην οὗτοι αὗται ταῦτα τούτων τούτοις ταύταις τούτους ταύτας
ἐκεῖνος ἐκείνου ἐκείνῳ ἐκεῖνον ἐκείνη ἐκείνης ἐκείνην ἐκεῖνο ἐκεῖνοι ἐκείνων ἐκείνοις ἐκείνους
τίς τί τις τι τινα τινες τινος τινι
""".split())

#: Bare forms of the Greek negations.  They are in ``GREEK_FUNCTION_FORMS`` but change what a reading says, so
#: a lexical comparison of readings (``compare.lexical_relation``) counts them as content words.
GREEK_NEGATION_FORMS = frozenset(greek_bare(w) for w in "οὐ οὐκ οὐχ οὐχί μή μηδέ οὐδέ οὔτε μήτε".split())


def is_greek_content_token(token: str) -> bool:
    """True unless ``token`` is a Greek function word (``GREEK_FUNCTION_FORMS``); negations count as content."""
    key = greek_bare(token)
    return bool(key) and (key not in GREEK_FUNCTION_FORMS or key in GREEK_NEGATION_FORMS)


def form_key(lang: str, level: str, token: str) -> str:
    """The key of ``token`` at one level of ``lang``."""
    lang = norm_lang(lang)
    if lang == "greek":
        return greek_accented(token) if level == "accented" else greek_bare(token)
    if lang == "hebrew":
        return hebrew_pointed(token) if level == "pointed" else hebrew_consonants(token)
    return latin_norm(token)


def guard_key(lang: str, s: str) -> str:
    """Bare key used by the prefix guard (Greek bare, Hebrew consonants, Latin norm)."""
    lang = norm_lang(lang)
    if lang == "greek":
        return greek_bare(s)
    if lang == "hebrew":
        return hebrew_consonants(s)
    return latin_norm(s)


def _lcp(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def _heb_core(cons: str) -> str:
    return cons.replace("\u05d5", "").replace("\u05d9", "")


def _heb_stem(lemma_cons: str) -> str:
    stem = lemma_cons
    if len(stem) > 3 and (stem.endswith("\u05d9\u05de") or stem.endswith("\u05d5\u05ea")):   # -im / -ot
        stem = stem[:-2]
    core = _heb_core(stem)
    if len(core) > 2 and core.endswith("\u05d4"):     # final he of III-he roots / feminine -a
        core = core[:-1]
    return core


def prefix_guard(lang: str, form_guard: str, lemma_guard: str) -> int:
    """Guard strength (0 = fails): length of the shared stem between a form and a lemma headword, both
    given as ``guard_key``s.  See the module docstring for the rule of each language."""
    lang = norm_lang(lang)
    if not form_guard or not lemma_guard:
        return 0
    if lang == "hebrew":
        stem = _heb_stem(lemma_guard)
        if len(stem) < 2:
            stem = _heb_core(lemma_guard) or lemma_guard
        probe = stem[:3]
        core = _heb_core(form_guard)
        if len(probe) >= 2 and probe in core:
            return len(probe)
        if lemma_guard in form_guard and len(lemma_guard) >= 2:
            return len(lemma_guard)
        return 0
    need = 3 if len(lemma_guard) >= 4 else min(3, max(2, len(lemma_guard) - 1))
    best = _lcp(form_guard, lemma_guard)
    if lang == "greek":
        best = max(best, _lcp(form_guard[1:], lemma_guard))            # syllabic augment / reduplication vowel
        if form_guard[:1] != lemma_guard[:1]:
            best = max(best, _lcp(form_guard[1:], lemma_guard[1:]))   # temporal augment (α- -> η-)
    return best if best >= need else 0


# ---------------------------------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Resolution:
    """How one token was (or was not) resolved."""

    token: str
    lemma_id: Optional[int]
    method: str            # 'stat:<level>:prefix' | 'stat:<level>:hc' | 'headword:<level>' | 'unresolved'
    level: Optional[str]
    form: Optional[str]
    share: Optional[float] = None
    support: Optional[int] = None
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"token": self.token, "lemma_id": self.lemma_id, "method": self.method, "level": self.level,
                "form": self.form, "share": self.share, "support": self.support, "reason": self.reason}


class Lemmatizer:
    """Decision tables per language and level.  ``resolve`` returns a lemma id or None.

    ``tables[lang][level][form] = [lemma_id or None, share, support, guard]`` for every form seen in
    training (None = seen but unresolved); ``headwords[lang][level][key] = [lemma ids]``.
    """

    def __init__(self, tables: Mapping[str, Mapping[str, Mapping[str, Sequence[Any]]]],
                 headwords: Mapping[str, Mapping[str, Mapping[str, Sequence[int]]]],
                 params: Optional[Mapping[str, float]] = None, fingerprint: Optional[Mapping[str, Any]] = None,
                 stats: Optional[Mapping[str, Any]] = None) -> None:
        self.tables = {l: {lv: dict(t) for lv, t in levels.items()} for l, levels in tables.items()}
        self.headwords = {l: {lv: dict(t) for lv, t in levels.items()} for l, levels in headwords.items()}
        self.params = dict(DEFAULT_PARAMS if params is None else params)
        self.fingerprint = dict(fingerprint or {})
        self.stats = dict(stats or {})
        self._memo: Dict[Tuple[str, str], Resolution] = {}

    # -- resolution ------------------------------------------------------------------------------------
    @property
    def languages(self) -> List[str]:
        return [l for l in LANGS if l in self.tables]

    def _lookup(self, lang: str, token: str, key_override: Optional[Dict[str, str]] = None) -> Resolution:
        seen = False
        tables = self.tables.get(lang, {})
        for level in LEVELS[lang]:
            key = key_override[level] if key_override else form_key(lang, level, token)
            entry = tables.get(level, {}).get(key)
            if entry is None:
                continue
            seen = True
            if entry[0] is not None:
                return Resolution(token, int(entry[0]), "stat:%s:%s" % (level, entry[3]), level, key,
                                  float(entry[1]), int(entry[2]))
            if not self.params.get("fallback_when_seen"):
                break
        if seen:
            return Resolution(token, None, "unresolved", None, None, reason="seen_in_training_unsupported")
        heads = self.headwords.get(lang, {})
        for level in LEVELS[lang][:1]:      # headword fallback only at the most specific level
            key = key_override[level] if key_override else form_key(lang, level, token)
            ids = heads.get(level, {}).get(key)
            if ids and len(ids) == 1:
                return Resolution(token, int(ids[0]), "headword:%s" % level, level, key)
            if ids:
                return Resolution(token, None, "unresolved", None, None, reason="headword_homograph")
        return Resolution(token, None, "unresolved", None, None, reason="unseen")

    def resolve_detail(self, lang: str, token: str) -> Resolution:
        lang = norm_lang(lang)
        memo_key = (lang, token)
        hit = self._memo.get(memo_key)
        if hit is not None:
            return hit
        if lang not in self.tables:
            res = Resolution(token, None, "unresolved", None, None, reason="language_not_trained")
        else:
            res = self._lookup(lang, token)
            if res.lemma_id is None and lang == "latin":
                for alt in latin_enclitic_alternates(latin_norm(token)):
                    r2 = self._lookup(lang, alt, {"norm": alt})
                    if r2.lemma_id is not None:
                        res = Resolution(token, r2.lemma_id, r2.method + ":enclitic", r2.level, alt, r2.share,
                                         r2.support)
                        break
        if len(self._memo) < 500_000:
            self._memo[memo_key] = res
        return res

    def resolve(self, lang: str, token: str) -> Optional[int]:
        """Lemma id of a surface token, or None (unresolved stays unresolved)."""
        return self.resolve_detail(lang, token).lemma_id

    def lemmatize(self, lang: str, text: str) -> List[Tuple[str, Optional[int]]]:
        """(token, lemma id or None) for every token of ``text``."""
        return [(t, self.resolve(lang, t)) for t in tokenize(lang, text)]

    def lemma_ids(self, lang: str, text: str) -> List[int]:
        """Resolved lemma ids of a text, in token order (with repeats)."""
        return [i for _t, i in self.lemmatize(lang, text) if i is not None]

    # -- persistence -----------------------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA, "version": VERSION, "label": LABEL,
            "params": dict(sorted(self.params.items())), "fingerprint": self.fingerprint, "stats": self.stats,
            "tables": {l: {lv: {k: list(v) for k, v in sorted(t.items())} for lv, t in self.tables[l].items()}
                       for l in self.languages},
            "headwords": {l: {lv: {k: list(v) for k, v in sorted(t.items())}
                              for lv, t in self.headwords.get(l, {}).items()} for l in self.languages},
        }

    def save(self, path: Union[str, Path]) -> Path:
        """Write the cache (gzip when the name ends in ``.gz``; header mtime 0, no file name).  The file is
        written next to ``path`` and moved into place, so a reader never sees a half-written cache."""
        data = json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"), sort_keys=False).encode("utf-8")
        return write_cache_bytes(path, data)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Lemmatizer":
        if d.get("schema") != SCHEMA:
            raise ValueError("not a lemmatizer cache (schema %r)" % d.get("schema"))
        return cls(d.get("tables") or {}, d.get("headwords") or {}, d.get("params"), d.get("fingerprint"),
                   d.get("stats"))

    @classmethod
    def load(cls, path: Union[str, Path]) -> "Lemmatizer":
        p = Path(path)
        if p.name.endswith(".gz"):
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                return cls.from_dict(json.load(fh))
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))

    # -- training --------------------------------------------------------------------------------------
    @classmethod
    def train(cls, reader: Any, pack: Any, langs: Sequence[str] = LANGS, books: Optional[Iterable[str]] = None,
              params: Optional[Mapping[str, float]] = None,
              exclude_anchor: Optional[Callable[[int], bool]] = None) -> "Lemmatizer":
        """Learn the decision tables from ``reader`` (``exports.ExportsReader``) and ``pack``
        (``pack.ConcordancePack``).  ``exclude_anchor(anchor) -> True`` leaves a Saints verse out (hold-out)."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        tables: Dict[str, Dict[str, Dict[str, List[Any]]]] = {}
        heads: Dict[str, Dict[str, Dict[str, List[int]]]] = {}
        stats: Dict[str, Any] = {}
        for lang in [norm_lang(l) for l in langs]:
            lp = pack.lang(lang)
            if not lp.present or lp.postings_status != PRESENT:
                continue
            verses = list(training_verses(reader, pack, lang, books, exclude_anchor))
            tables[lang] = _train_language(lang, lp, verses, prm)
            heads[lang] = headword_index(lang, lp)
            stats[lang] = {"training_verses": len(verses),
                           "forms": {lv: len(t) for lv, t in tables[lang].items()},
                           "resolved_forms": {lv: sum(1 for e in t.values() if e[0] is not None)
                                              for lv, t in tables[lang].items()}}
        fp = fingerprint(reader, pack, [norm_lang(l) for l in langs])
        return cls(tables, heads, prm, fp, stats)

    @classmethod
    def build_or_load(cls, reader: Any, pack: Any, cache_path: Optional[Union[str, Path]] = None,
                      langs: Sequence[str] = LANGS, params: Optional[Mapping[str, float]] = None) -> "Lemmatizer":
        """Load ``cache_path`` when its fingerprint and parameters match the inputs, else train (and write the
        cache when a path is given)."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        want_langs = [norm_lang(l) for l in langs]
        if cache_path is not None and Path(cache_path).is_file():
            try:
                cached = cls.load(cache_path)
            except (OSError, EOFError, ValueError, KeyError):    # unreadable / truncated cache: retrain
                cached = None
            if cached is not None and cached.params == prm and same_cache_source(cached.fingerprint,
                                                                                 fingerprint(reader, pack, want_langs)):
                return cached
        model = cls.train(reader, pack, want_langs, params=prm)
        if cache_path is not None:
            try:
                model.save(cache_path)
            except OSError:                                       # the cache is an optimisation only
                pass
        return model


def headword_index(lang: str, lp: Any) -> Dict[str, Dict[str, List[int]]]:
    """{level: {normalised headword: sorted lemma ids}} of a language pack."""
    out: Dict[str, Dict[str, List[int]]] = {lv: defaultdict(list) for lv in LEVELS[lang]}
    for lid in sorted(lp.lemmas):
        lem = lp.lemmas[lid]
        for lv in LEVELS[lang]:
            key = form_key(lang, lv, lem.lemma)
            if key:
                out[lv][key].append(lid)
    return {lv: dict(sorted(d.items())) for lv, d in out.items()}


def training_verses(reader: Any, pack: Any, lang: str, books: Optional[Iterable[str]] = None,
                    exclude_anchor: Optional[Callable[[int], bool]] = None):
    """Yield (anchor, tokens, frozenset(lemma ids)) for every training verse of ``lang``: Saints rows whose
    ``lang`` mapping has cardinality '1' and status 'aligned', whose native verse is present in the exports and
    whose Saints verse has at least one pack lemma."""
    from . import mapping
    lang = norm_lang(lang)
    lp = pack.lang(lang)
    slugs = [b.slug for b in all_books() if b.has(lang)] if books is None else list(books)
    for slug in slugs:
        if not mapping.language_has_book(lang, slug):
            continue
        for row in mapping.book_rows(slug):
            m = row.langs[lang]
            if m.cardinality != "1" or m.status != STATUS_ALIGNED:
                continue
            if exclude_anchor is not None and exclude_anchor(row.anchor):
                continue
            lemmas = lp.anchor_lemmas(row.anchor)
            if not lemmas:
                continue
            look = reader.verse(lang, slug, m.refs[0][0], m.refs[0][1])
            if look.status != PRESENT:
                continue
            toks = tokenize(lang, look.text)
            if toks:
                yield row.anchor, toks, lemmas


def _train_language(lang: str, lp: Any, verses: Sequence[Tuple[int, List[str], frozenset]],
                    prm: Mapping[str, float]) -> Dict[str, Dict[str, List[Any]]]:
    n_verses = len(verses)
    lemma_df: Counter = Counter()
    for _a, _t, lem in verses:
        lemma_df.update(lem)
    lemma_guard = {lid: guard_key(lang, lp.lemmas[lid].lemma) for lid in lemma_df if lid in lp.lemmas}
    out: Dict[str, Dict[str, List[Any]]] = {}
    levels = LEVELS[lang] if prm.get("use_fallback_levels") else LEVELS[lang][:1]
    for li, level in enumerate(levels):
        level_prm = dict(prm)
        if li > 0:
            level_prm["min_support"] = max(prm["min_support"], prm["fallback_min_support"])
            level_prm["min_share"] = max(prm["min_share"], prm["fallback_min_share"])
        occ: Dict[str, List[int]] = defaultdict(list)
        cache: Dict[str, str] = {}
        for vi, (_a, toks, _lem) in enumerate(verses):
            seen: Set[str] = set()
            for t in toks:
                k = cache.get(t)
                if k is None:
                    k = cache[t] = form_key(lang, level, t)
                if k and k not in seen:
                    seen.add(k)
                    occ[k].append(vi)
        table: Dict[str, List[Any]] = {}
        for form in sorted(occ):
            vis = occ[form]
            counts: Counter = Counter()
            for vi in vis:
                counts.update(verses[vi][2])
            table[form] = _decide(lang, form, len(vis), counts, lemma_df, n_verses, lemma_guard, level_prm)
        if li > 0:
            _consistency(lang, level, table, out[LEVELS[lang][0]])
        out[level] = table
    return out


def _consistency(lang: str, level: str, table: Dict[str, List[Any]], specific: Mapping[str, Sequence[Any]]) -> None:
    """A less specific form (Greek bare, Hebrew consonantal) keeps its lemma only when every more specific
    form that collapses onto it and was resolved in training resolved to that same lemma, and at least one
    did: a spelling tied to one lemma.  Otherwise it becomes unresolved (guard ``'inconsistent'``)."""
    agree: Dict[str, Set[Any]] = defaultdict(set)
    for form, entry in specific.items():
        if entry[0] is not None:
            agree[form_key(lang, level, form)].add(entry[0])
    for form, entry in table.items():
        if entry[0] is None:
            continue
        if agree.get(form) != {entry[0]}:
            table[form] = [None, entry[1], entry[2], "inconsistent"]


def _decide(lang: str, form: str, n_form: int, counts: Counter, lemma_df: Counter, n_verses: int,
            lemma_guard: Mapping[int, str], prm: Mapping[str, float]) -> List[Any]:
    """[lemma id or None, share, support, guard] for one form (see the module docstring)."""
    if not counts:
        return [None, 0.0, 0, ""]
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    top_share = ranked[0][1] / n_form
    form_guard = guard_key(lang, form)
    passing: List[Tuple[float, int, int, int, str]] = []    # (share, strength, count, lemma, guard)
    for lid, c in ranked:
        share = c / n_form
        if share < prm["min_share"]:
            break                                           # ranked by count: later ones are smaller
        if c < prm["min_support"]:
            continue
        strength = prefix_guard(lang, form_guard, lemma_guard.get(lid, ""))
        guard = ""
        if strength:
            guard = "prefix"
        else:
            runner_up = max((cc / n_form for l2, cc in ranked[:3] if l2 != lid), default=0.0)
            lift = share / (lemma_df[lid] / n_verses) if lemma_df[lid] else 0.0
            if (c >= prm["hc_support"] and share >= prm["hc_share"] and lift >= prm["hc_lift"]
                    and runner_up <= prm["hc_runner_up"]):
                guard, strength = "hc", 0
            else:
                continue
        passing.append((share, strength, c, lid, guard))
    if not passing:
        return [None, round(top_share, 4), ranked[0][1], ""]
    passing.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]))
    best = passing[0]
    for other in passing[1:]:
        if best[0] - other[0] <= prm["ambiguity_margin"] and other[1] == best[1] and other[4] == best[4]:
            return [None, round(best[0], 4), best[2], "ambiguous"]
    return [best[3], round(best[0], 4), best[2], best[4]]


# ---------------------------------------------------------------------------------------------------
# Fingerprint and evaluation
# ---------------------------------------------------------------------------------------------------

def write_cache_bytes(path: Union[str, Path], data: bytes) -> Path:
    """Write a cache file atomically: gzip (header mtime 0, no file name, so equal data gives equal files) when
    the name ends in ``.gz``; written to a temporary sibling first and moved into place with ``os.replace``."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name("%s.tmp-%d" % (p.name, os.getpid()))
    try:
        if p.name.endswith(".gz"):
            with open(tmp, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as fh:
                fh.write(data)
        else:
            tmp.write_bytes(data)
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return p


def fingerprint(reader: Any, pack: Any, langs: Sequence[str] = LANGS) -> Dict[str, Any]:
    """What a cache was built from, independent of line endings (a Windows checkout with ``core.autocrlf``
    reuses a cache built from LF files): the cache algorithm version (``VERSION``); the pack manifest's text
    sha256 (``snapshot.text_digest_bytes``: CR LF -> LF); per language the number of export chapter files
    (``<division>/<book>/*_Critical_Text.json``, the files the reader reads) and ``digest``, the sha256 of the
    lines ``<path relative to the language folder> TAB <text digest> LF`` sorted by that path (NFC, ``/``;
    ``snapshot.file_text_digest``, cached per process); the reader's open_only flag; and ``pack_rights``
    (``pack.cache_rights`` over ``langs``: per stream its distribution and whether its content was used), so a
    model trained on a local-only pack stream is never reused by an open run (``pack.same_cache_source``).

    For an open reader (``open_only``, the default) the export files the reader treats as local-only are left
    out of the count and digest -- every file when the exports root is local-only, else every file whose path
    as found or as resolved lies under a quarantine folder (``exports.path_is_local_only``: a book folder that is
    a symlink / Windows junction into ``05_Tier5_*``), judged afresh on each call -- so an open fingerprint never
    counts or digests local-only material, and a file that becomes local-only changes the fingerprint (an open
    cache trained on it is rebuilt without it)."""
    from .exports import label_is_local_only, path_is_local_only
    from .snapshot import file_text_digest, text_digest_bytes
    try:
        manifest = text_digest_bytes((Path(pack.pack_dir) / "manifest.json").read_bytes())
    except OSError:
        manifest = None
    out: Dict[str, Any] = {"algorithm_version": VERSION, "pack_manifest_sha256": manifest,
                           "open_only": bool(getattr(reader, "open_only", True)), "exports": {},
                           "pack_rights": cache_rights(pack, [norm_lang(l) for l in langs])}
    open_only = bool(getattr(reader, "open_only", True))
    root_local = open_only and bool(getattr(reader, "root_local_only", False))
    for lang in langs:
        files = 0
        h = hashlib.sha256()
        base = reader.language_dir(lang)
        if not root_local and base.is_dir() and not (open_only and path_is_local_only(base)):
            entries = sorted((unicodedata.normalize("NFC", p.relative_to(base).as_posix()), p)
                             for p in base.glob("*/*/*_Critical_Text.json"))
            for rel, p in entries:
                if open_only and (path_is_local_only(p) or label_is_local_only(rel)):
                    continue
                try:
                    digest = file_text_digest(p)
                except OSError:
                    continue
                h.update(("%s\t%s\n" % (rel, digest)).encode("utf-8"))
                files += 1
        out["exports"][lang] = {"files": files, "digest": h.hexdigest()}
    return out


def holdout_split(modulus: int = 10, remainder: int = 0) -> Callable[[int], bool]:
    """``exclude(anchor)`` for a deterministic hold-out: Saints verses with ``verse % modulus == remainder``."""
    def held(anchor: int) -> bool:
        return (anchor // 10) % modulus == remainder
    return held


def evaluate(model: Lemmatizer, reader: Any, pack: Any, langs: Sequence[str] = LANGS,
             include_anchor: Optional[Callable[[int], bool]] = None) -> Dict[str, Any]:
    """Token-level resolution rate and the precision / recall proxies of ``model`` on the training-eligible
    verses for which ``include_anchor(anchor)`` is true (all when None).

    ``precision`` = resolved tokens whose lemma is in the verse's pack set / resolved tokens (an upper bound
    of true precision); ``recall`` = pack lemmas of the verse produced by some token / pack lemmas.
    """
    out: Dict[str, Any] = {}
    for lang in [norm_lang(l) for l in langs]:
        if pack.lang(lang).postings_status != PRESENT:
            continue
        tokens = resolved = correct = lem_total = lem_hit = verses = 0
        by_method: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
        for anchor, toks, lemmas in training_verses(reader, pack, lang):
            if include_anchor is not None and not include_anchor(anchor):
                continue
            verses += 1
            got: Set[int] = set()
            for t in toks:
                r = model.resolve_detail(lang, t)
                tokens += 1
                if r.lemma_id is None:
                    continue
                resolved += 1
                ok = r.lemma_id in lemmas
                correct += ok
                got.add(r.lemma_id)
                meth = r.method.split(":")
                key = meth[0] + (":" + meth[1] if len(meth) > 1 else "") + (":" + meth[2] if len(meth) > 2 else "")
                by_method[key][0] += 1
                by_method[key][1] += ok
            lem_total += len(lemmas)
            lem_hit += len(got & lemmas)
        out[lang] = {
            "verses": verses, "tokens": tokens, "resolved": resolved,
            "resolution_rate": round(resolved / tokens, 4) if tokens else None,
            "precision": round(correct / resolved, 4) if resolved else None,
            "recall_of_pack_lemmas": round(lem_hit / lem_total, 4) if lem_total else None,
            "by_method": {k: {"resolved": v[0], "precision": round(v[1] / v[0], 4) if v[0] else None}
                          for k, v in sorted(by_method.items())},
        }
    return out


def evaluate_holdout(reader: Any, pack: Any, langs: Sequence[str] = LANGS, modulus: int = 10, remainder: int = 0,
                     params: Optional[Mapping[str, float]] = None) -> Dict[str, Any]:
    """Train without the hold-out verses (``verse % modulus == remainder``) and evaluate on them."""
    held = holdout_split(modulus, remainder)
    model = Lemmatizer.train(reader, pack, langs, params=params, exclude_anchor=held)
    rep = evaluate(model, reader, pack, langs, include_anchor=held)
    return {"holdout": "Saints verse number %% %d == %d" % (modulus, remainder), "params": model.params,
            "results": rep}


__all__ = [
    "SCHEMA", "VERSION", "LABEL", "LEVELS", "DEFAULT_PARAMS", "greek_bare", "greek_accented", "hebrew_consonants",
    "hebrew_pointed", "latin_norm", "latin_enclitic_alternates", "tokenize", "GREEK_FUNCTION_FORMS",
    "GREEK_NEGATION_FORMS", "is_greek_content_token", "form_key", "guard_key",
    "prefix_guard", "Resolution", "Lemmatizer", "headword_index", "training_verses", "fingerprint",
    "holdout_split", "evaluate", "evaluate_holdout", "write_cache_bytes",
]
