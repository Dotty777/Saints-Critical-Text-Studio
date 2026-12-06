"""Statistical surface -> lemma resolver for the trilingual layer (Hebrew, Greek, Latin).  Non-voting.

What it learns from
    Verse-aligned pairs: the tokens of the ``critical_text`` of each NATIVE export verse (``exports``) against
    the Concordance-pack lemma set of the Saints.Bible verse it maps to (``pack``; postings are filed under
    Saints numbering).  Only mapping rows with cardinality ``'1'`` and status ``'aligned'``
    (``mapping.saints_row``) are used, so every training verse is one whole source verse paired with one
    Saints verse.  The pack has no lemma for the article, the pronouns, the conjunctions and most particles,
    so those stay unresolved; it does index the prepositions (pos ``PREP``) and ``ἰδού``, so those resolve.
    Whether a Greek token is a function word is decided from its form (``is_greek_function_token``), never
    from whether it resolved.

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
      temporal augment; Latin/Greek lemmas shorter than 4 letters need ``min(3, max(2, len-1))``); a Greek
      function-word lemma key shorter than 4 letters (the prepositions ``ἐν``, ``ἐπί``, ``ἐκ``; a key in
      ``GREEK_FUNCTION_FORMS``) must also share its prefix from the form's first letter (no augment variant)
      and the form may run on past the shared prefix by at most ``min(3, len(lemma key))`` letters
      (``GREEK_SHORT_LEMMA_RUN_ON``), so ``ἐπέθηκαν`` is not ``ἐπί`` and ``κεκλωσμένης`` is not ``ἐκ`` (review
      of 5 Dec 2026); a short Greek content key (``γῆ``, ``νύξ``, ``λύω``) has no run-on bound (``νύκτας`` ->
      ``νύξ``) and shares its prefix from the form's first letter or past a syllabic ``ε-`` augment only
      (``ἔλυσεν`` -> ``λύω``), so ``ἀπαγγειλάτωσαν`` / ``σπαρῇ`` are not ``πᾶς`` and ``Θανθάν`` is not ``ἄνω``;
      Hebrew compares consonants with the matres
      lectionis (vav, yod) removed: the first 3 letters of the lemma's stem (final he of weak roots and plural
      -im/-ot dropped, at least 2 letters) must occur in the form;
    * high-confidence set (suppletive / irregular forms: ``εἶπεν`` -> ``λέγω``, ``fecit`` -> ``facio``):
      ``count(form, lemma) >= hc_support``, ``share >= hc_share``, lift ``share / P(lemma) >= hc_lift`` and
      the best OTHER lemma's share (any lemma, guard or not) ``<= hc_runner_up``.  A Greek function word
      (``is_greek_function_token``, or an elided one: ``ἀνθ'``) never takes a lemma that is not itself a function
      word through this set: it learns collocations there (``μοί`` / ``Οὗτός`` -> ``εἰμί``), not forms.

    A Greek content word never takes a function-word lemma (a lemma whose headword ``is_greek_function_token``:
    the proper prepositions, ``ἔμπροσθεν``, ``ἐνώπιον``, ``ἰδού``) through either guard: ``εἰσι`` is not ``εἰς``,
    ``ἐπιστῇ`` not ``ἐπί``, ``τάχει`` (of ``ἐν τάχει``) not ``ἐν``, ``ἀναστῆτε`` not ``ἀνά``, the names ``Ἔναβ`` /
    ``Ἐνώ`` not ``ἐν`` (review of 5 Dec 2026; the pack's ``content`` flag is true even for ``ἀπό``, so the
    headword's form decides; so the adjective forms ``ἐνωπίῳ`` / ``ἐνώπιος`` stay unresolved, not the preposition
    ``ἐνώπιον``, which ``compare.lexical_relation`` sets aside as a function word).  The pack's other prepositions
    (pos ``PREP``, headword not a function word: ``ἔξω``, ``ἐπάνω``, ``ἀπέναντι``, ``ἕνεκα``) are content words,
    but a prefix match with one of them is refused when the form runs on past the shared stem by more than
    ``GREEK_SHORT_LEMMA_RUN_ON`` letters (``ἐξέθρεψας`` is not ``ἔξω``, ``πεπαλαιωμένα`` not ``ἐπάνω``; ``ἕνεκεν``
    -> ``ἕνεκα``, ``ὄπισθε`` -> ``ὄπισθεν`` are kept).
    The best passing candidate wins (share, then guard strength, then count); a runner-up that also passes
    within ``ambiguity_margin`` of the winner's share and with the same guard strength makes the form
    ambiguous -> unresolved.  So does a Greek candidate that only a rule of cache ``VERSION`` 3 to 5 refused (the
    short-key rules, the function-word rules, the run-on rule for the other prepositions) when, under the
    ``VERSION`` 2 rule, it tied with the winner (share within the margin, the same guard and strength) and the
    winner has fewer than ``hc_support`` training verses: refusing one side of a tie is no evidence for the other
    (``ἀποστήσῃ`` tied ``ἀπό`` with ``ἀποκτείνω``; ``Ἐνώ`` / ``Νεισά`` stay unresolved, not ``Ωνω``'s rival ``ἐν``
    or ``σεισμός``), while from ``hc_support`` verses on the share is evidence (``ἐπιθήσουσιν``, 20 verses:
    ``ἐπιτίθημι``).  A form never seen in training falls back to the lemma headword index (the form
    equals the normalised headword of exactly ONE lemma of the language) -> method ``headword``.  For Greek
    that fallback is refused (``headword_allowed``) to an accented function word (``ὡς``, ``ἅ``) and to a
    lower-case token with no accent or breathing: the unaccented manuscript transcriptions of the NT
    apparatus (``ως``, ``ω``, ``α`` are ὡς, ᾧ, ἅ, not the name Ως or the letters omega and alpha; ``αλα``,
    ``ιδια``, ``μεγαλα``) match the many unaccented transliterated names of the pack (Ως, Αλα, Ιδια, Μεγαλα),
    which they almost never are; nor to an unmarked capitalised token of two or more letters whose bare form is
    a function form (``Ως``, ``Ιν`` = ἵν'), nor to an unmarked token in capitals throughout (``ΑΛΑ``, a majuscule
    transcription); such a token keeps the reason ``unseen``.  A diaeresis or an overline alone is no mark.
    Anything else is ``None``: unresolved stays unresolved, never guessed.

Determinism
    Training iterates books, rows and forms in sorted order and breaks every tie on the lemma id, so two
    trainings on the same inputs give byte-identical caches.

Cache
    ``Lemmatizer.save(path)`` writes JSON (gzip when the path ends in ``.gz``) holding the decision tables, the
    parameters, a fingerprint of the inputs taken before training (``fingerprint``: the cache algorithm version,
    the text sha256 of the pack manifest, the text digest of each pack file's decompressed payload read afresh at
    each call, a digest of the lemmas and postings the pack object holds per language, per language the count and
    a rollup of the text digests of the export chapter files, all independent of line endings and of gzip bytes)
    and the measured statistics.  ``build_or_load(..., cache_path=)`` reuses
    a cache whose fingerprint and parameters match (the reused model then carries the current fingerprint) and
    otherwise, or when the cache cannot be read (corrupt, nested too deeply, of the wrong shape, short of a trained
    language, level or entry), retrains and
    rewrites it; the model's ``cache_status`` says which (``loaded`` / ``built`` / ``built_not_saved`` /
    ``built_no_cache``).  Nothing is written unless the caller passes a path; there is no default cache location
    inside the repository.

Measured numbers (resolution rate, hold-out precision estimate) come from ``evaluate_holdout`` and are reported
by the caller together with the inputs they were measured on.  Measured with the default parameters on the
committed exports + pack (5 Dec 2026; hold-out = Saints verses with verse number % 10 == 0, trained on the
rest): token resolution rate / precision estimate Greek 0.519 / 0.996 (54,795 tokens, ``VERSION`` 5 and 6:
28,459 resolved, 28,451 at ``VERSION`` 4; 0.520 / 0.995 before ``VERSION`` 3), Hebrew 0.627 / 0.987 (24,416), Latin
0.521 / 0.998 (47,754).  Unresolved tokens are mostly function words, which the pack does not index.  No OSHB /
MorphHB morphology is present in this checkout (``studio.lexica.hebrew.corpora_available()`` is False), so the
precision estimate is a hold-out estimate against the pack's own verse lemma sets, an upper bound for token
precision (a wrong lemma that happens to occur elsewhere in the same verse counts as right).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import unicodedata
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from .pack import cache_rights, same_cache_source
from .refs import LANGS, PRESENT, STATUS_ALIGNED, books as all_books, norm_lang

SCHEMA = "saints-trilingual-lemmatizer/v1"
#: ``Lemmatizer.cache_status`` after ``build_or_load``: the cache was reused; trained and the cache written;
#: trained but the cache could not be written (a file held open on Windows, a read-only folder); trained, no path.
CACHE_LOADED = "loaded"
CACHE_BUILT = "built"
CACHE_BUILT_NOT_SAVED = "built_not_saved"
CACHE_BUILT_NO_CACHE = "built_no_cache"
#: Cache algorithm version, part of the cache fingerprint (2: line-ending independent fingerprint, 6 Dec 2026;
#: 3: Greek prefix guard for short lemma keys, no high-confidence content lemma for a function word, headword
#: fallback refused to function-word forms and to lower-case tokens, and the pack files' payload digests in the
#: fingerprint, so a pack corrected under an unchanged manifest retrains the cache; 4: a Greek content word never
#: takes a function-word lemma, and a candidate refused only by a rule added in version 3 or 4 still makes a
#: version-2 tie ambiguous; 5: ἀνά, πρό, ἀμφί and ἔμπροσθε are function words and ὤ is ὦ, the pack's other
#: prepositions (pos PREP) refuse a prefix match that runs on, and a refused rival keeps a tie ambiguous only below
#: hc_support training verses; 6: the fingerprint, taken before training, also digests the pack data the pack
#: object holds (``pack_data``), and a cache must cover the trained languages and levels; the tables are those of
#: version 5).
VERSION = 6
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


def reading_for_compare(reading: str) -> str:
    """The text of an apparatus reading that is compared (tokenised): a transcription given with its expansion,
    ``raw (= expansion)`` (``θυ̅ (= θεοῦ)``, ``παντοτε κε̅ (= παντοτε κύριε)``), is compared in its expanded form,
    so each word counts once; any other reading as it stands (the reading itself is reported verbatim).  The
    expansion is the last parenthesised group of the reading when it ends the reading and opens with ``=``;
    parentheses inside it may nest (the shorter ending of Mark 16).  Shared with ``english.reading_for_compare``
    (same result for every reading without nested parentheses in its expansion)."""
    s = str(reading or "")
    t = s.rstrip()
    if not t.endswith(")"):
        return s
    depth = 0
    for i in range(len(t) - 1, -1, -1):
        if t[i] == ")":
            depth += 1
        elif t[i] == "(":
            depth -= 1
            if depth == 0:
                inner = t[i + 1:-1].lstrip()
                return inner[1:].strip() if inner.startswith("=") else s
    return s


#: Bare forms (``greek_bare``) of Greek function words: article, pronouns, particles, the eighteen proper
#: prepositions (``ἀνά``, ``πρό`` and ``ἀμφί`` since cache ``VERSION`` 5, review of 5 Dec 2026) and ``ἔμπροσθεν`` /
#: ``ἐνώπιον`` (also ``ἔμπροσθε``, without the movable nu), conjunctions (moved here from ``quotations``, which
#: re-exports it unchanged).  The pack has no lemma for most of them, but it does index the prepositions (pos
#: ``PREP``) and ``ἰδού``, so those resolve: callers decide function words by form (``is_greek_function_token``),
#: never by whether a token resolved.  The pack's other ``PREP`` lemmas (improper prepositions that are also
#: adverbs: ``ἔξω``, ``ἐπάνω``, ``ἕνεκα``, ``ἐναντίον`` ...) are content words here.
GREEK_FUNCTION_FORMS = frozenset(greek_bare(w) for w in """
ὁ ἡ τό τοῦ τῆς τῷ τῇ τόν τήν οἱ αἱ τά τῶν τοῖς ταῖς τούς τάς
καί δέ δ τε γάρ οὖν ἀλλά ἀλλ ἤ εἰ ἐάν ἄν ὅτι ἵνα ὡς ὥσπερ καθώς ἕως ὅπως ὅταν ὅτε μέν μή μηδέ οὐ οὐκ οὐχ οὐδέ
οὔτε μήτε εἴτε διό διότι ὅθεν ἄρα γε ἐπεί ἐπειδή πλήν ὅπου μήποτε ἄχρι μέχρι ἰδού
ἐν εἰς ἐκ ἐξ ἀπό ἀπ ἀφ πρός ἐπί ἐπ ἐφ διά δι κατά κατ καθ μετά μετ μεθ περί ὑπό ὑπ ὑφ ὑπέρ παρά παρ σύν ἀντί ἀντ
ἀνά πρό ἀμφί
ἔμπροσθεν ἔμπροσθε ἐνώπιον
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

#: Accented forms (``greek_accented``) of content words whose bare form is that of a function word: forms of
#: εἰμί (``ἦν`` is not ``ἥν``, ``εἶ`` not ``εἰ``, ``ᾖ`` / ``ἦ`` not ``ἡ`` / ``ἤ``, ``ὤν`` / ``ὄν`` not ``ὧν`` /
#: ``ὅν``), εἷς / ἕν 'one' (not ``εἰς`` / ``ἐν``), ἕξ 'six' (not ``ἐξ``), ἄλλα 'others' (not ``ἀλλά``), οὖς 'ear'
#: (not ``οὕς``), ἀρά 'curse' (not ``ἄρα``), ὦ and its accent variant ὤ (smooth breathing: not ``ᾧ``), Δία,
#: accusative of Ζεύς (not ``διά``; Acts 14:12).
#: These were the collisions among the apparatus tokens of the committed exports (5 Dec 2026); any other spelling
#: of a function form, also an unusual accent (``τήσ``, ``αὑτοῦ``, ``ἐκείνῃ``), stays a function word.
GREEK_FUNCTION_HOMOGRAPHS = frozenset(greek_accented(w)
                                      for w in "ἦν εἶ ᾖ ᾖς ἦς ἦ ὤν ὄν ὦ ὤ εἷς ἕν ἕξ ἄλλα οὖς ἀρά Δία".split())

#: Accented forms of function words whose bare form is that of a negation: ``οὗ`` 'of which, where' (not ``οὐ``;
#: 119 apparatus tokens of the committed exports, 5 Dec 2026).
GREEK_NEGATION_HOMOGRAPHS = frozenset(greek_accented(w) for w in "οὗ".split())


def is_greek_content_token(token: str) -> bool:
    """True unless ``token`` is a Greek function word (``GREEK_FUNCTION_FORMS``); negations count as content."""
    key = greek_bare(token)
    return bool(key) and (key not in GREEK_FUNCTION_FORMS or key in GREEK_NEGATION_FORMS)


def is_greek_function_token(token: str) -> bool:
    """True when ``token`` is a Greek function word: its bare form is in ``GREEK_FUNCTION_FORMS``, it is not a
    negation (negations count as content; ``οὗ`` is not one, ``GREEK_NEGATION_HOMOGRAPHS``) and its accented form
    is not one of the content words with those letters (``GREEK_FUNCTION_HOMOGRAPHS``: ``ἦν``, ``εἷς``, ``ἕν``,
    ``ἕξ`` ...).  Judged by form only, whether or not the token resolved to a lemma (the pack indexes the
    prepositions)."""
    key = greek_bare(token)
    if not key or key not in GREEK_FUNCTION_FORMS:
        return False
    if key in GREEK_NEGATION_FORMS:
        return greek_accented(token) in GREEK_NEGATION_HOMOGRAPHS
    return greek_accented(token) not in GREEK_FUNCTION_HOMOGRAPHS


#: The marks of an accented Greek text, after NFD: grave, acute, circumflex, smooth and rough breathing, iota
#: subscript (a koronis decomposes to the smooth breathing, a dialytika-tonos to diaeresis + acute).  Not the
#: diaeresis alone, nor the overline of a nomen sacrum (``θυ̅``) or other combining marks of a transcription.
_GREEK_ACCENT_MARKS = frozenset("\u0300\u0301\u0342\u0313\u0314\u0345")


def _has_greek_marks(token: str) -> bool:
    """Whether ``token`` carries an accent, a breathing or an iota subscript (``_GREEK_ACCENT_MARKS``): an accented
    text's word, not an unaccented transcription (``ϊδια`` with a diaeresis only, ``θυ̅`` with an overline only,
    are unmarked)."""
    return any(ch in _GREEK_ACCENT_MARKS for ch in _nfd(token))


#: Movable letters of the orthographic key (``greek_ortho_key``) and the elided forms it restores.
_ORTHO_APOSTROPHES = "’'ʼ᾽᾿̓ʼ"
_ORTHO_ELIDED = {"δ": "δε", "απ": "απο", "αφ": "απο", "επ": "επι", "εφ": "επι", "κατ": "κατα", "καθ": "κατα",
                 "μετ": "μετα", "μεθ": "μετα", "παρ": "παρα", "υπ": "υπο", "υφ": "υπο", "αλλ": "αλλα", "αντ": "αντι",
                 "ανθ": "αντι", "δι": "δια", "ουδ": "ουδε", "μηδ": "μηδε", "τ": "τε", "γ": "γε", "εστ": "εστι",
                 "εφεστ": "εφεστι", "ουτ": "ουτε", "μητ": "μητε", "ιν": "ινα"}
_ORTHO_ASSIMILATION = (("νγ", "γγ"), ("νκ", "γκ"), ("νχ", "γχ"), ("νξ", "γξ"), ("νμ", "μμ"), ("νπ", "μπ"),
                       ("νβ", "μβ"), ("νφ", "μφ"), ("νψ", "μψ"), ("νλ", "λλ"), ("νρ", "ρρ"))


def greek_ortho_key(token: str, keep_double_liquids: bool = False) -> str:
    """Orthographic key of one Greek word (heuristic): no accents, breathings, iota subscripts or diaeresis,
    lower case, final sigma -> sigma; elision restored (``ἀπ’`` -> απο); ``οὐκ`` / ``οὐχ`` -> ου; final sigma of
    ``οὕτως`` / ``μέχρις`` / ``ἄχρις`` and a movable nu after ε / ι dropped; nasal assimilation (νγ -> γγ ...);
    itacism (ει, η, οι, υ, υι -> i; αι, ε -> e; ο, ω -> o; ηυ -> ευ); doubled letters single.  Two words with
    the same key may differ in spelling only (``Ἰεσσαί`` / ``ιεσσε``, ``Θάρα`` / ``Θάῤῥα``), but the key also
    merges different words (``λιμοί`` / ``λοιμοί``, ``ἔστη`` / ``ἐστί``): it never decides that two words
    are the same.  With the default arguments it equals ``english.gk_ortho`` for every token.
    ``keep_double_liquids`` keeps λλ and νν apart from λ and ν (``ἐγεννήθη`` / ``ἐγενήθη``, ``βάλλω`` /
    ``ἔβαλον``: tense and word distinctions, AGENTS.md rule 16)."""
    t = _nfc("".join(ch for ch in _nfd(str(token)) if not unicodedata.combining(ch))).lower().replace("ς", "σ")
    t = "".join(ch for ch in t if ch.isalpha() or ch in _ORTHO_APOSTROPHES)
    if t and t[-1] in _ORTHO_APOSTROPHES:
        stem = t.rstrip(_ORTHO_APOSTROPHES)
        t = _ORTHO_ELIDED.get(stem, stem)
    t = "".join(ch for ch in t if ch not in _ORTHO_APOSTROPHES)
    if t in ("ουκ", "ουχ"):
        t = "ου"
    if t in ("ουτωσ", "μεχρισ", "αχρισ"):
        t = t[:-1]
    for a, b in _ORTHO_ASSIMILATION:
        t = t.replace(a, b)
    t = t.replace("ηυ", "ευ").replace("ου", "U").replace("αυ", "A").replace("ευ", "E")
    for a in ("ει", "οι", "υι"):
        t = t.replace(a, "i")
    t = t.replace("αι", "e")
    t = t.translate(str.maketrans({"η": "i", "ι": "i", "υ": "i", "ε": "e", "ο": "o", "ω": "o"}))
    t = t.replace("U", "ου").replace("A", "αυ").replace("E", "ευ")
    if len(t) > 2 and t.endswith("ν") and t[-2] in "ei":
        t = t[:-1]
    if keep_double_liquids:
        t = t.replace("λλ", "L").replace("νν", "N")
        t = re.sub(r"(.)\1+", r"\1", t)
        return t.replace("L", "λλ").replace("N", "νν")
    return re.sub(r"(.)\1+", r"\1", t)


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


#: Greek function-word lemma keys shorter than 4 letters (the prepositions the pack indexes: ``ἐν``, ``ἐπί``,
#: ``ἀπό``, ``ἐκ``, ``εἰς``, ``διά``, ``σύν``; a key in ``GREEK_FUNCTION_FORMS``): the most letters a form may run
#: on past the shared prefix (and no more than the key's length).  Short CONTENT keys (``γῆ``, ``νύξ``, ``ἔχω``,
#: ``ῥέω``, ``θύω``) have no run-on bound, since their inflected forms run on (``νύκτας``, ``ῥέουσαν``), but
#: they match only from the form's first letter or past a syllabic ``ε-`` augment (``ἔλυσεν``): the other
#: one-letter shifts matched two letters inside unrelated words (``σπαρῇ`` -> ``πᾶς``, ``Ἰραμεήλ`` -> ``Ραμ``).
#: On the hold-out (module docstring) that restriction drops 3 of 28,467 Greek resolutions, all wrong by the proxy;
#: it also loses the aorist stem ``σχ-`` of ``ἔχω`` (``σχῶμεν``).
GREEK_SHORT_LEMMA_RUN_ON = 3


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
        if len(lemma_guard) < 4 and lemma_guard in GREEK_FUNCTION_FORMS:
            # a short function-word lemma key (ἐν, ἐπί, ἐκ): prefix from the first letter only, bounded run-on
            run_on = len(form_guard) - best
            return best if best >= need and run_on <= min(GREEK_SHORT_LEMMA_RUN_ON, len(lemma_guard)) else 0
        if len(lemma_guard) < 4:
            # a short content key (γῆ, λύω): from the first letter or past a syllabic ε- augment only
            if form_guard[:1] == "ε" and lemma_guard[:1] != "ε":
                best = max(best, _lcp(form_guard[1:], lemma_guard))
            return best if best >= need else 0
        best = max(best, _lcp(form_guard[1:], lemma_guard))            # syllabic augment / reduplication vowel
        if form_guard[:1] != lemma_guard[:1]:
            best = max(best, _lcp(form_guard[1:], lemma_guard[1:]))   # temporal augment (α- -> η-)
    return best if best >= need else 0


def _greek_prefix_guard_v2(form_guard: str, lemma_guard: str) -> int:
    """The Greek prefix guard of cache ``VERSION`` 2 (2bebbc3): every key, short or long, also matches past a
    one-letter augment and with a differing first letter.  Not used to resolve anything: ``_decide`` uses it only
    to find the candidates that a later rule refused, which stay rivals of the ambiguity test."""
    if not form_guard or not lemma_guard:
        return 0
    need = 3 if len(lemma_guard) >= 4 else min(3, max(2, len(lemma_guard) - 1))
    best = max(_lcp(form_guard, lemma_guard), _lcp(form_guard[1:], lemma_guard))
    if form_guard[:1] != lemma_guard[:1]:
        best = max(best, _lcp(form_guard[1:], lemma_guard[1:]))
    return best if best >= need else 0


def _is_greek_function_form(form: str) -> bool:
    """A Greek function word by form (``is_greek_function_token``), or an elided one whose bare key the
    orthographic key restores to a function form that is not a negation (``ἀνθ'`` = ἀντί, ``ἵν'`` = ἵνα; not
    ``οὐδ'``; ``_ORTHO_ELIDED``)."""
    full = _ORTHO_ELIDED.get(greek_bare(form))
    return is_greek_function_token(form) or (full in GREEK_FUNCTION_FORMS and full not in GREEK_NEGATION_FORMS)


# ---------------------------------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------------------------------

def _is_entry(e: Any) -> bool:
    """A decision-table entry as ``_decide`` writes it: [int or None, number, int, str] (JSON types; no bool)."""
    return (type(e) is list and len(e) == 4 and (e[0] is None or type(e[0]) is int) and type(e[1]) in (int, float)
            and type(e[2]) is int and type(e[3]) is str)


def _is_id_list(v: Any) -> bool:
    return type(v) is list and all(type(i) is int for i in v)


def _check_shape(obj: Any, ok: Callable[[Any], bool], what: str) -> None:
    """``{lang: {level: {str: value}}}`` with known languages and levels and ``ok(value)`` true, else ValueError."""
    if not isinstance(obj, Mapping):
        raise ValueError("lemmatizer cache: %s is not an object" % what)
    for lang, levels in obj.items():
        if lang not in LEVELS or not isinstance(levels, Mapping):
            raise ValueError("lemmatizer cache: %s of an unknown language %r" % (what, lang))
        for level, table in levels.items():
            if level not in LEVELS[lang] or not isinstance(table, Mapping):
                raise ValueError("lemmatizer cache: %s of an unknown level %r/%r" % (what, lang, level))
            for key, value in table.items():
                if type(key) is not str or not ok(value):
                    raise ValueError("lemmatizer cache: %s %s/%s/%r has the wrong shape" % (what, lang, level, key))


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
        #: sorted by name, as ``to_dict`` writes them: a trained model (``DEFAULT_PARAMS`` order) and the same model
        #: loaded from its cache then serialise their params to the same bytes wherever a product records them
        #: (review of 6 Dec 2026: the English report and ``CompareContext.describe`` differed in key order only)
        self.params = dict(sorted(dict(DEFAULT_PARAMS if params is None else params).items()))
        self.fingerprint = dict(fingerprint or {})
        self.stats = dict(stats or {})
        #: how ``build_or_load`` produced this model (``CACHE_*``); None for a model made otherwise.  Not saved.
        self.cache_status: Optional[str] = None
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
        if not headword_allowed(lang, token):
            return Resolution(token, None, "unresolved", None, None, reason="unseen")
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
        """A model from ``to_dict`` output.  Raises ValueError for anything else, down to each table entry
        (``[lemma id or None, share, support, guard]``) and each headword id list, so a cache that was edited or
        damaged into another shape is retrained by ``build_or_load``, never reused and failing in ``resolve``.
        ``tables`` and ``headwords`` must be present and be objects (``[]``, ``null`` or a missing key is not an
        empty model); which languages they must hold is checked by ``build_or_load`` (``_covers``)."""
        if not isinstance(d, Mapping) or d.get("schema") != SCHEMA:
            raise ValueError("not a lemmatizer cache (schema %r)" % (d.get("schema") if isinstance(d, Mapping) else d))
        tables, headwords = d.get("tables"), d.get("headwords")
        for name, value in (("tables", tables), ("headwords", headwords)):
            if not isinstance(value, Mapping):
                raise ValueError("lemmatizer cache: %s is missing or not an object" % name)
        for name, value in (("params", d.get("params")), ("fingerprint", d.get("fingerprint")),
                            ("stats", d.get("stats"))):
            if value is not None and not isinstance(value, Mapping):
                raise ValueError("lemmatizer cache: %s is not an object" % name)
        _check_shape(tables, _is_entry, "table entry")
        _check_shape(headwords, _is_id_list, "headword ids")
        return cls(tables, headwords, d.get("params"), d.get("fingerprint"), d.get("stats"))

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
        (``pack.ConcordancePack``).  ``exclude_anchor(anchor) -> True`` leaves a Saints verse out (hold-out).

        The fingerprint is taken BEFORE training (review of 5 Dec 2026): a pack or export file corrected while
        the model trains then leaves a fingerprint of the older inputs, so the next run retrains, never one of the
        newer files over tables learnt from the older ones; and ``pack_data`` digests what ``pack`` holds, so a
        pack object parsed before a correction on disk gives a fingerprint that no later run matches."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        fp = fingerprint(reader, pack, [norm_lang(l) for l in langs])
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
        return cls(tables, heads, prm, fp, stats)

    @classmethod
    def build_or_load(cls, reader: Any, pack: Any, cache_path: Optional[Union[str, Path]] = None,
                      langs: Sequence[str] = LANGS, params: Optional[Mapping[str, float]] = None) -> "Lemmatizer":
        """Load ``cache_path`` when its fingerprint and parameters match the inputs, else train (and write the
        cache when a path is given).  The returned model's ``cache_status`` says which happened: ``loaded`` (the
        cache was reused), ``built`` (trained and the cache written), ``built_not_saved`` (trained, but the cache
        could not be written: the file on disk, if any, is the old one, so a caller must not infer reuse from it)
        or ``built_no_cache`` (trained, no path given).  A cache that cannot be read (a corrupt gzip stream, not
        JSON, JSON nested too deeply, a payload of the wrong shape), or whose tables do not cover what a training
        on these inputs would hold (a language or a level dropped, entries removed: ``_covers``), is retrained and
        rewritten the same way.  A reused model carries the current fingerprint, as a fresh training records it (a
        cache written before ``pack_rights`` existed matches an all-open pack, but its own fingerprint lacks the
        key)."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        want_langs = [norm_lang(l) for l in langs]
        if cache_path is not None and Path(cache_path).is_file():
            try:
                cached = cls.load(cache_path)
            except (OSError, EOFError, zlib.error, ValueError, KeyError, TypeError, AttributeError, RecursionError):
                # unreadable (corrupt gzip, not JSON, nested too deeply), truncated or of the wrong shape: retrain
                cached = None
            if cached is not None and cached.params == prm:
                current = fingerprint(reader, pack, want_langs)
                if same_cache_source(cached.fingerprint, current) and _covers(cached, pack, want_langs, prm):
                    cached.fingerprint = current
                    cached.cache_status = CACHE_LOADED
                    return cached
        model = cls.train(reader, pack, want_langs, params=prm)
        model.cache_status = CACHE_BUILT_NO_CACHE
        if cache_path is not None:
            try:
                model.save(cache_path)
                model.cache_status = CACHE_BUILT
            except OSError:                                       # the cache is an optimisation only
                model.cache_status = CACHE_BUILT_NOT_SAVED
        return model


def _covers(model: "Lemmatizer", pack: Any, langs: Sequence[str], prm: Mapping[str, float]) -> bool:
    """Whether a loaded cache holds what ``Lemmatizer.train`` would build for ``langs`` on ``pack``: exactly the
    languages trained there (present, with postings), each with the trained levels (the first only, unless
    ``use_fallback_levels``) and a headword index at every level equal to the pack's (``headword_index``), and
    per table as many forms, and as many resolved ones, as the cache's own ``stats`` recorded at training.  A
    cache that lost a language, a level or entries (an edited file: random damage fails the gzip check) is
    retrained, not reused as a smaller model (review of 5 Dec 2026).  A table entry whose lemma id was edited to
    another id, with the counts kept, is not detected: only a training could show it."""
    want = set()
    for lang in [norm_lang(l) for l in langs]:
        lp = pack.lang(lang)
        if getattr(lp, "present", False) and getattr(lp, "postings_status", None) == PRESENT:
            want.add(lang)
    if set(model.tables) != want or set(model.headwords) != want:
        return False
    for lang in want:
        levels = LEVELS[lang] if prm.get("use_fallback_levels") else LEVELS[lang][:1]
        if set(model.tables[lang]) != set(levels) or set(model.headwords[lang]) != set(LEVELS[lang]):
            return False
        # the headword index is the pack's, not learnt: a cached one must equal it exactly (an entry dropped, a
        # level emptied or an id changed in the file would otherwise be reused; review of 6 Dec 2026)
        if model.headwords[lang] != headword_index(lang, pack.lang(lang)):
            return False
        st = model.stats.get(lang)
        try:
            for lv in levels:
                table = model.tables[lang][lv]
                if (int(st["forms"][lv]) != len(table)
                        or int(st["resolved_forms"][lv]) != sum(1 for e in table.values() if e[0] is not None)):
                    return False
        except (TypeError, KeyError, ValueError):
            return False
    return True


def headword_allowed(lang: str, token: str) -> bool:
    """May ``token``, never seen in training, take a lemma from the headword index?  A Greek token with an
    accent or breathing may, unless it is a function word (``is_greek_function_token``: ``ὡς``, ``ἅ``).  A Greek
    token with neither may only when capitalised (a transliterated name, ``Αβραμ``, or a letter, ``τὸ Α καὶ τὸ
    Ω``): in lower case it is an unaccented manuscript transcription (``ως`` is ὡς, not the name Ως; ``ω`` is ᾧ,
    not omega; ``αλα`` is ἅλα(ς), ``ιδια`` ἴδια, not the unaccented names Αλα, Ιδια).  Measured on the apparatus
    readings of the committed exports (5 Dec 2026): the NT readings had 654 headword resolutions; the 550
    unaccented lower-case ones are now refused: mostly wrong (``ως`` / ``ωσ`` / ``ων`` / ``αρα`` / ``ω`` / ``α``
    alone 393; ``αλα``, ``ιδια``, ``ανα``, ``ιν`` ...), with some right names lost (``αβραμ`` 3, ``ιωαννην``
    4, ``σαουλ`` 4, ``γεννησαρ`` 3, ``σοδομων`` 2, ``αμμων`` 2, ``ισαι`` 2, ``ζαρε`` 1, perhaps ``ιωανου`` 9: they
    stay unresolved, never wrong); the other 104 (accented, or ``Α`` / ``Ω``) and 389 of the OT's 392 are kept;
    the 3 OT tokens refused are ``α`` and twice ``ραμεν`` (a name Ραμεν).  A capital is not evidence of a name
    either (sentence-initial, majuscule): an unmarked capitalised token of two or more letters whose bare form
    is a function form, also elided (``Ως``, ``Ων``, ``ΚΑΙ``, ``Ιν`` = ἵν'), is refused like its lower-case
    form; a single capital letter (``Α``, ``Ω``) is kept.  Only an accent, a breathing or an iota subscript counts
    as a mark (``_has_greek_marks``): a diaeresis alone (``ϊδια``) or the overline of a nomen sacrum (``θυ̅``) is
    a transcription's, and such a token is unmarked.  Only a title-case token (``str.istitle``: a capital, then
    lower case, in each part of a hyphenated word) counts as capitalised: an unmarked token in capitals throughout
    (``ΑΛΑ``, ``ΙΔΙΑ``, majuscule transcription) or with a capital after a letter (``ΑλΑ``) is a transcription,
    refused like its lower-case form (review of 5 Dec 2026: ``ΑΛΑ``
    took the name Αλα, ``ΙΔΙΑ`` the name Ιδια; none of the committed apparatus tokens was affected)."""
    if norm_lang(lang) != "greek":
        return True
    if _has_greek_marks(token):
        return not is_greek_function_token(token)
    if not _strip_marks(token).istitle():
        return False
    key = greek_bare(token)
    return len(key) < 2 or (key not in GREEK_FUNCTION_FORMS and _ORTHO_ELIDED.get(key) not in GREEK_FUNCTION_FORMS)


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
    # Greek lemmas whose headword is a function word (the prepositions the pack indexes, ἰδού): judged by form,
    # like the tokens, not by the pack's ``content`` flag (it is true for ἀπό) or its part of speech
    lemma_func = ({lid: is_greek_function_token(lp.lemmas[lid].lemma) for lid in lemma_guard}
                  if lang == "greek" else {})
    # the pack's other Greek prepositions (pos PREP: ἔξω, ἐπάνω, ἀπέναντι, παρέξ), content words here: a prefix
    # match with a form that runs on past the shared stem is another word (ἐξέθρεψας is not ἔξω)
    lemma_prep = ({lid: getattr(lp.lemmas[lid], "pos", "") == "PREP" and not lemma_func[lid] for lid in lemma_guard}
                  if lang == "greek" else {})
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
            table[form] = _decide(lang, form, len(vis), counts, lemma_df, n_verses, lemma_guard, level_prm,
                                  lemma_func, lemma_prep)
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
            lemma_guard: Mapping[int, str], prm: Mapping[str, float],
            lemma_func: Optional[Mapping[int, bool]] = None,
            lemma_prep: Optional[Mapping[int, bool]] = None) -> List[Any]:
    """[lemma id or None, share, support, guard] for one form (see the module docstring).  ``lemma_func``:
    Greek lemma id -> its headword is a function word (``is_greek_function_token``); ``lemma_prep``: Greek lemma
    id -> its pos is ``PREP`` but its headword is not a function word (``ἔξω``, ``ἐπάνω``)."""
    if not counts:
        return [None, 0.0, 0, ""]
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    top_share = ranked[0][1] / n_form
    form_guard = guard_key(lang, form)
    greek = lang == "greek"
    lemma_func = lemma_func or {}
    lemma_prep = lemma_prep or {}
    # Greek function-word rules.  A function word takes a high-confidence lemma only when that lemma is a function
    # word too (ἐξ -> ἐκ, ἐφ -> ἐπί): otherwise the set has learnt a collocation (μοί / Οὗτός -> εἰμί), not a form.
    # A content word never takes a function-word lemma, by any guard: the prepositions the pack indexes are
    # collocations of a content word too (εἰσι is not εἰς, ἐπιστῇ not ἐπί, τάχει not ἐν).  An elided preposition
    # (ἀνθ' = ἀντί) counts as a function word here.
    func_form = greek and _is_greek_function_form(form)
    # (share, strength, count, lemma, guard, (guard, strength) under the version-2 rule)
    passing: List[Tuple[float, int, int, int, str, Tuple[str, int]]] = []
    # candidates refused only by a rule added in version 3 to 5 that version 2 accepted: (share, (guard, strength))
    rivals: List[Tuple[float, Tuple[str, int]]] = []
    for lid, c in ranked:
        share = c / n_form
        if share < prm["min_share"]:
            break                                           # ranked by count: later ones are smaller
        if c < prm["min_support"]:
            continue
        lg = lemma_guard.get(lid, "")
        func_lemma = bool(lemma_func.get(lid))
        refused = greek and func_lemma and not func_form
        old = _greek_prefix_guard_v2(form_guard, lg) if greek else 0
        strength = 0 if refused else prefix_guard(lang, form_guard, lg)
        if strength and lemma_prep.get(lid) and len(form_guard) - strength > GREEK_SHORT_LEMMA_RUN_ON:
            # another preposition of the pack (ἔξω, ἐπάνω): a form that runs on past the shared stem by more than
            # GREEK_SHORT_LEMMA_RUN_ON letters is another word (ἐξέθρεψας, πεπαλαιωμένα); ἕνεκεν -> ἕνεκα is kept
            refused, strength = True, 0
        if strength:
            passing.append((share, strength, c, lid, "prefix", ("prefix", old or strength)))
            continue
        runner_up = max((cc / n_form for l2, cc in ranked[:3] if l2 != lid), default=0.0)
        lift = share / (lemma_df[lid] / n_verses) if lemma_df[lid] else 0.0
        hc = (c >= prm["hc_support"] and share >= prm["hc_share"] and lift >= prm["hc_lift"]
              and runner_up <= prm["hc_runner_up"])
        if hc and not refused and not (func_form and not func_lemma):
            passing.append((share, 0, c, lid, "hc", ("prefix", old) if old else ("hc", 0)))
        elif old:
            rivals.append((share, ("prefix", old)))
        elif greek and hc:
            rivals.append((share, ("hc", 0)))
    if not passing:
        return [None, round(top_share, 4), ranked[0][1], ""]
    passing.sort(key=lambda x: (-x[0], -x[1], -x[2], x[3]))
    best = passing[0]
    for other in passing[1:]:
        if best[0] - other[0] <= prm["ambiguity_margin"] and other[1] == best[1] and other[4] == best[4]:
            return [None, round(best[0], 4), best[2], "ambiguous"]
    # a refused candidate that tied with the winner under the version-2 rule (the same share within the margin and
    # the same guard and strength there) leaves the form ambiguous, as it was: refusing one side of a tie is no
    # evidence for the other (ἀποστήσῃ tied ἀπό with ἀποκτείνω, Ἐνώ ἐν with Ωνω, Νεισά εἰς with σεισμός).  Only
    # below hc_support training verses: from there on the winner's share is evidence of its own, as for the
    # high-confidence set (ἐπιθήσουσιν, 20 verses, all with ἐπιτίθημι, 19 with ἐπί: ἐπιτίθημι)
    for share, sig in (rivals if best[2] < prm["hc_support"] else ()):
        if abs(best[0] - share) <= prm["ambiguity_margin"] and sig == best[5]:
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


def _pack_payload_digests(pack_dir: Any) -> Dict[str, Optional[str]]:
    """Per pack file (``snapshot.PACK_FILES``) the text digest of its decompressed payload, ``None`` when absent,
    ``unreadable:<error>`` when it cannot be read (a truncated or corrupt gzip stream: ``EOFError``,
    ``gzip.BadGzipFile``, ``zlib.error`` for a bad deflate block): the values of
    ``snapshot.pack_fingerprint(pack_dir)['files']``, but read from the bytes on disk at every call, not through
    ``snapshot``'s per-process digest cache.  That cache is keyed by path, mtime and size, so in one long-lived
    process a pack corrected in place with the same size and an unchanged mtime (a 2-second file clock on FAT /
    exFAT, or a copy that keeps file times) would return the old digest and reuse a stale cache (review of 5 Dec
    2026).  An unreadable file never raises here: the fingerprint records it, so a cache is not reused across it,
    and a stream the caller does not train on (the Latin ``-lex`` file for the Greek-only English check) does not
    stop the build.  About half a second on the committed pack."""
    from .snapshot import PACK_FILES, text_digest_bytes
    base = Path(pack_dir)
    out: Dict[str, Optional[str]] = {}
    for name in sorted(PACK_FILES):
        p = base / name
        if not p.is_file():
            out[name] = None
            continue
        try:
            if name.endswith(".gz"):
                with gzip.open(p, "rb") as fh:
                    data = fh.read()
            else:
                data = p.read_bytes()
        except (OSError, EOFError, zlib.error, ValueError) as exc:     # gzip.BadGzipFile is an OSError
            out[name] = "unreadable:%s" % type(exc).__name__
            continue
        out[name] = text_digest_bytes(data)
    return out


def _pack_data_digests(pack: Any, langs: Sequence[str]) -> Dict[str, Optional[str]]:
    """Per language of ``langs`` the sha256 of the pack data the lemmatizer trains on, AS HELD BY ``pack`` (not as
    on disk): every lemma's id, headword and part of speech and every posting list, in id order; ``None`` for a
    language that is not trained (absent, local-only in an open pack, or without postings).  ``pack_files``
    digests the files on disk; a ``ConcordancePack`` parses its files when it is made, so a pack corrected on disk
    after that (during a run, or under a pack object kept by a long-lived process) would otherwise give a cache
    whose tables come from the old payload under the new files' digests, reused by every later run (review of 5
    Dec 2026).  With this digest a cache records the data it was trained on whatever the timing.  About 0.02 s per
    language on the committed pack.  The posting lists are read from ``LanguagePack._postings`` (the base64
    strings as parsed; no public accessor yet), else from the public ``inverted()`` map."""
    out: Dict[str, Optional[str]] = {}
    for lang in [norm_lang(l) for l in langs]:
        lp = pack.lang(lang)
        if not getattr(lp, "present", False) or getattr(lp, "postings_status", None) != PRESENT:
            out[lang] = None
            continue
        h = hashlib.sha256()
        lemmas = getattr(lp, "lemmas", {}) or {}
        for lid in sorted(lemmas):
            lem = lemmas[lid]
            h.update(("%d\t%s\t%s\n" % (int(lid), getattr(lem, "lemma", ""), getattr(lem, "pos", ""))).encode("utf-8"))
        h.update(b"--postings\n")
        postings = getattr(lp, "_postings", None)
        if isinstance(postings, Mapping):
            for key in sorted(postings, key=str):
                h.update(("%s\t%s\n" % (key, postings[key])).encode("utf-8"))
        else:
            inv = lp.inverted()
            for anchor in sorted(inv):
                h.update(("%d\t%s\n" % (anchor, ",".join(str(i) for i in sorted(inv[anchor])))).encode("utf-8"))
        out[lang] = h.hexdigest()
    return out


def _export_chapter_files(reader: Any, lang: str, base: Path) -> List[Tuple[str, Path]]:
    """(path relative to the language folder: NFC, ``/``; path) of the export chapter files of ``lang``, sorted by
    that relative path.  For an ``exports.ExportsReader``: the file it reads for each chapter of each book it
    lists (``books_available``, ``extra_books``, ``chapter_files``), taken from the same folder listing as its
    reads, which is cached per process (``exports._scan``).  So in a long-lived process whose listing predates a
    chapter file, the fingerprint leaves that file out, as the training does: the next new process sees the file
    and retrains, never reuses a cache trained without it under a fingerprint that counts it (review of 6 Dec
    2026).  For any other reader: every ``<division>/<book>/*_Critical_Text.json`` under ``base``."""
    from .exports import ExportsReader
    if isinstance(reader, ExportsReader):
        lang = norm_lang(lang)
        paths = {p for book in list(reader.books_available(lang)) + list(reader.extra_books(lang))
                 for p in reader.chapter_files(lang, book).values()}
        # a listed file lies at <language folder>/<division>/<book>/<file>; the listing is of the resolved root
        return sorted((unicodedata.normalize("NFC", "/".join(p.parts[-3:])), p) for p in paths)
    return sorted((unicodedata.normalize("NFC", p.relative_to(base).as_posix()), p)
                  for p in base.glob("*/*/*_Critical_Text.json"))


def fingerprint(reader: Any, pack: Any, langs: Sequence[str] = LANGS) -> Dict[str, Any]:
    """What a cache was built from, independent of line endings (a Windows checkout with ``core.autocrlf``
    reuses a cache built from LF files) and of gzip bytes (a re-compressed pack reuses it): the cache algorithm
    version (``VERSION``); the pack manifest's text sha256 (``snapshot.text_digest_bytes``: CR LF -> LF);
    ``pack_files``, per pack file the text digest of its DECOMPRESSED payload on disk (``None`` when absent,
    ``unreadable:<error>`` when it cannot be read), the values ``bridge.source_info`` records
    (``snapshot.pack_fingerprint``) but read afresh at every call (``_pack_payload_digests``), so a pack whose
    lemma headwords or postings were corrected under a byte-identical manifest retrains the cache, also when the
    file kept its size and mtime (a change to a stream of a language not in ``langs`` also retrains,
    conservatively); ``pack_data``, per language of ``langs`` the digest of the lemmas and postings that ``pack``
    HOLDS (``_pack_data_digests``), so a model trained from a pack object parsed before a correction on disk never
    carries the corrected files' digests alone (``Lemmatizer.train`` takes the fingerprint before it trains);
    per language the number of export chapter files
    (``<division>/<book>/*_Critical_Text.json``, the files the reader reads, from the reader's own folder listing:
    ``_export_chapter_files``) and ``digest``, the sha256 of the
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
                           "pack_files": _pack_payload_digests(pack.pack_dir),
                           "pack_data": _pack_data_digests(pack, langs),
                           "open_only": bool(getattr(reader, "open_only", True)), "exports": {},
                           "pack_rights": cache_rights(pack, [norm_lang(l) for l in langs])}
    open_only = bool(getattr(reader, "open_only", True))
    root_local = open_only and bool(getattr(reader, "root_local_only", False))
    for lang in langs:
        files = 0
        h = hashlib.sha256()
        base = reader.language_dir(lang)
        if not root_local and base.is_dir() and not (open_only and path_is_local_only(base)):
            for rel, p in _export_chapter_files(reader, lang, base):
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
    "SCHEMA", "VERSION", "LABEL", "CACHE_LOADED", "CACHE_BUILT", "CACHE_BUILT_NOT_SAVED", "CACHE_BUILT_NO_CACHE",
    "LEVELS", "DEFAULT_PARAMS", "greek_bare", "greek_accented", "hebrew_consonants",
    "hebrew_pointed", "latin_norm", "latin_enclitic_alternates", "tokenize", "reading_for_compare",
    "GREEK_FUNCTION_FORMS", "GREEK_NEGATION_FORMS", "GREEK_FUNCTION_HOMOGRAPHS", "GREEK_NEGATION_HOMOGRAPHS",
    "is_greek_content_token",
    "is_greek_function_token", "greek_ortho_key", "form_key", "guard_key", "GREEK_SHORT_LEMMA_RUN_ON",
    "prefix_guard", "Resolution", "Lemmatizer", "headword_allowed", "headword_index", "training_verses", "fingerprint",
    "holdout_split", "evaluate", "evaluate_holdout", "write_cache_bytes",
]
