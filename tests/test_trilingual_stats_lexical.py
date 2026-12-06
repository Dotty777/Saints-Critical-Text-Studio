"""Lexical relation accuracy of the trilingual comparison layer (review of 5 Dec 2026, stats items 1-4):

* the headword fallback of the lemmatizer is refused to function words and to unaccented lower-case
  transcriptions (``lemmatize.headword_allowed``); only an accent, a breathing or an iota subscript is a mark
  (not the overline of ``θυ̅`` or a diaeresis), and only a title-case token is capitalised (not ``ΑΛΑ``);
* function words are judged by form, not by whether they resolved (``lemmatize.is_greek_function_token``), so a
  preposition-only difference is not a lexical difference, also with ``ἀνά``, ``πρό`` or ``ἀμφί``; ``ὤ`` is the
  interjection ``ὦ``, a content word;
* a resolved word against an unresolved word with the same orthographic key (``lemmatize.greek_ortho_key``)
  is ``undetermined``, never ``same`` and never a confirmed difference; so is a word against 2 or 3 adjacent
  words that join to it (``προ τον`` / ``πρῶτον``, Luke 12:1) and against a lone unmarked preposition that
  begins it or differs from it by one letter (``προ`` / ``προφάσει``, ``ανα`` / ``ἕνα``); each pair names its
  ``basis``; two resolved lemmas are never paired; a lone unmarked preposition never confirms a difference
  (``ανα`` / ``Ἅγια``, Heb 9:3);
* content lemmas are counted with repeats; a Greek function-word lemma key shorter than 4 letters needs a
  prefix from the form's first letter and a bounded run-on (``lemmatize.prefix_guard``), a short content key
  has no run-on bound but matches only from the first letter or past a syllabic ``ε-`` augment; a function
  word never takes a high-confidence content lemma, and a content word never takes a function-word lemma
  (``εἰσι`` is not ``εἰς``); the pack's other prepositions (pos PREP, content words: ``ἔξω``) refuse a prefix
  match that runs on (``ἐξέθρεψας``); a candidate refused only by these newer rules still makes a version-2 tie
  ambiguous below ``hc_support`` training verses (``ἀποστήσῃ``: ἀπό / ἀποκτείνω; not ``ἐπιθήσουσιν``, 20
  verses); the owner's prefix-guard cases P1-P5 on the real Greek pack (``ἀπέστη`` is not ``ἀπό``, ``ἔλυσεν``
  is ``λύω``, Luke 4:13, ``τάχει`` takes no ``ἐν`` through the high-confidence set);
* the same-spelling step (owner's regression check of 5 Dec 2026): a token takes a lemma only from ANOTHER
  reading; a function-word form takes the lemma of a content homograph only while its reading has that
  spelling with that lemma fewer times than another reading, only with the same breathing and only with no
  accent, never as the proclitic ``εἰ`` and never breathed beside an accented word (``εἶ εἰ`` against ``εἶ``
  is 'same', function words differ, no repeated word; ``ἤ`` against ``ᾖ``, ``ἀλλά`` against ``ἄλλα``, ``εἰ``
  against ``εἶ`` and ``εἰ σὺ`` against ``εἶ σὺ`` are 'undetermined'); a content form whose own reading already
  has the spelling with that lemma is bounded the same way (``ὄρος ὅρος`` against ``ὄρος`` is 'undetermined');
* a reading written ``raw (= expansion)`` is compared as its expansion, each word once
  (``lemmatize.reading_for_compare``);
* the lemmatizer cache fingerprint holds the decompressed payload digests of the pack files, read afresh at
  each call: a Greek headword corrected in both pack files under a byte-identical manifest retrains the cache
  (warm == cold, the CLI reports the cache as rebuilt), also in the same process with the file's size and mtime
  unchanged, while a CR LF manifest or a re-compressed pack file reuses it; ``Lemmatizer.cache_status`` says
  whether the cache was loaded, rebuilt, or rebuilt but not saved; an unreadable cache (corrupt, nested too
  deeply, of the wrong shape, down to one table entry) is rebuilt like a cold one, and a reused cache carries
  the current fingerprint (cross-stream items L-C1 / L-C2 of the stats-cache review); the fingerprint is taken
  before training and holds the pack data as the pack object holds it (``pack_data``), so a pack corrected
  during a run, or under a pack object loaded before, never leaves a cache that a later run reuses; a pack file
  that cannot be read is recorded (``unreadable:error``), not raised; a cache that lost tables, headwords, a
  language, a level, an entry or its stats is rebuilt;
* (review of 6 Dec 2026) a cache whose headword index differs from the pack's in any way (an entry dropped or
  added, a level emptied, an id changed, in any language) is rebuilt; the export files are fingerprinted from
  the reader's own per-process folder listing, so a listing that predates a chapter file is fingerprinted as
  read and a later process retrains (warm == cold); a trained and a loaded model record their params in the
  same order (``CompareContext.describe``, ``EnglishCheckContext.lemmatizer_status``).

Synthetic inputs (hand-written token lists, lemma ids and decision tables, and the synthetic CLI world of
``tests/test_trilingual_cli.py``: ``World``, Psalms 9-11 exports and a three-lemma pack per language, built in a
temporary folder), except ``OwnerPrefixGuardRealPackTests``, which reads the committed Concordance pack (and the
Greek export of Luke 4:13) and is skipped without it.  The Studio is pointed at a fresh temporary folder before
``studio`` is imported (AGENTS.md invariant 1).

Run:  python3 -B -m unittest tests.test_trilingual_stats_lexical -v
"""

from __future__ import annotations

import atexit
import gzip
import hashlib
import io
import itertools
import json
import os
import shutil
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_stats_lexical_tests_")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, Path(__file__).resolve().parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import test_trilingual_cli as _cli_tests  # noqa: E402  (the synthetic CLI world; that module is not changed)

from studio.trilingual import bridge as B  # noqa: E402
from studio.trilingual import cli as CLI  # noqa: E402
from studio.trilingual import compare as C  # noqa: E402
from studio.trilingual import english as E  # noqa: E402
from studio.trilingual import exports as X  # noqa: E402
from studio.trilingual import lemmatize as L  # noqa: E402
from studio.trilingual import report as RP  # noqa: E402
from studio.trilingual.exports import ExportsReader  # noqa: E402
from studio.trilingual.pack import ConcordancePack, default_pack_dir, pack_file  # noqa: E402
from studio.trilingual.refs import PRESENT, anchor_ref  # noqa: E402

# the CLI test module makes its own sandbox on import; it removes it in its tearDownModule when its tests run
atexit.register(shutil.rmtree, _cli_tests._SANDBOX, True)


def tearDownModule() -> None:
    shutil.rmtree(_SANDBOX, ignore_errors=True)


# synthetic lemma ids
SALT, NAME_ALA, NAME_WS, LETTER_ALPHA, NAME_ABRAM, CITY, HOUSE, PREP_EN = 11, 12, 13, 14, 15, 16, 17, 18
BE, ONE, SWORD, ALL, WORD, JESSE, FAMINE, PLAGUE, BECOME, STAND = 21, 22, 23, 24, 25, 26, 27, 28, 29, 30
OTHER, FIRST, WHY, SPOKE, BECAUSE, LIKE, SAND, PRETEXT, HOLY, THUS, STILL, JESUS = range(90, 102)
# owner's regression check of 5 Dec 2026: synthetic lemma ids
YOU_ARE, KNEW, EARTH, LOGOS, CHRIST = 7, 5, 6, 3, 60


def headword_model() -> L.Lemmatizer:
    """A lemmatizer with no training forms and a Greek headword index whose keys are the accented keys of
    synthetic headwords: two unaccented names, a letter name, an accented name and an unaccented capitalised
    name, plus one Latin headword."""
    heads = {"Αλα": NAME_ALA, "Ως": NAME_WS, "α": LETTER_ALPHA, "Καπερναούμ": CITY, "Αβραμ": NAME_ABRAM}
    index = {"accented": {L.greek_accented(h): [i] for h, i in heads.items()}}
    return L.Lemmatizer({"greek": {"accented": {}}, "latin": {"norm": {}}},
                        {"greek": index, "latin": {"norm": {"ala": [99]}}})


class HeadwordFallbackTests(unittest.TestCase):
    def setUp(self):
        self.lem = headword_model()

    def test_unaccented_transcriptions_and_function_words_take_no_headword(self):
        for token in ("αλα", "ως", "ωσ", "α", "ὡς", "ἃ"):
            r = self.lem.resolve_detail("greek", token)
            self.assertIsNone(r.lemma_id, token)
            # the reason stays 'unseen': english.py's prefix rule may still try the word
            self.assertEqual((r.method, r.reason), ("unresolved", "unseen"), token)

    def test_a_capital_letter_without_marks_is_the_letter(self):
        """Rev 1:8 shape 'τὸ Α καὶ τὸ Ω': an unmarked capital is not the relative pronoun of a transcription."""
        self.assertEqual(self.lem.resolve("greek", "Α"), LETTER_ALPHA)

    def test_accented_or_capitalised_names_keep_their_headword(self):
        self.assertEqual(self.lem.resolve_detail("greek", "Καπερναούμ").method, "headword:accented")
        self.assertEqual(self.lem.resolve("greek", "Καπερναούμ"), CITY)
        self.assertEqual(self.lem.resolve("greek", "Αβραμ"), NAME_ABRAM)            # capitalised, unaccented
        self.assertEqual(self.lem.resolve("latin", "ala"), 99)                    # only Greek is restricted

    def test_headword_allowed(self):
        self.assertFalse(L.headword_allowed("greek", "μεγαλα"))
        self.assertFalse(L.headword_allowed("greek", "ὡς"))                       # a function word, accented
        self.assertFalse(L.headword_allowed("greek", "ω"))
        self.assertTrue(L.headword_allowed("greek", "Ω"))
        self.assertTrue(L.headword_allowed("greek", "Μεγαλα"))
        self.assertTrue(L.headword_allowed("greek", "χερουβὶμ"))
        self.assertTrue(L.headword_allowed("latin", "magna"))

    def test_a_capital_is_not_evidence_of_a_name(self):
        """Sentence-initial or majuscule function words (``Ως``, ``Ων``, ``ΚΑΙ``, the elided ``Ιν`` = ἵν') take no
        headword, as their lower-case forms do not; single capital letters and capitalised names still may."""
        for t in ("Ως", "ΩΣ", "Ων", "ΚΑΙ", "Ιν", "ΙΝ"):
            self.assertFalse(L.headword_allowed("greek", t), t)
            r = self.lem.resolve_detail("greek", t)
            self.assertEqual((r.lemma_id, r.reason), (None, "unseen"), t)
        for t in ("Α", "Ω", "Αβραμ", "Αλα"):
            self.assertTrue(L.headword_allowed("greek", t), t)
        self.assertEqual(self.lem.resolve("greek", "Αλα"), NAME_ALA)

    def test_only_accents_breathings_and_iota_subscript_are_marks(self):
        """Review of 5 Dec 2026, round 4: the overline of a nomen sacrum (U+0305) and a diaeresis (U+0308) are a
        transcription's marks, not accents, so ``θυ̅`` and ``ϊδια`` are unmarked lower-case tokens; an unmarked
        token in capitals throughout (``ΑΛΑ``, ``ΙΔΙΑ``: a majuscule transcription) is not a capitalised name
        (it took the name Αλα before); an accent, a breathing or an iota subscript alone still counts."""
        for t in ("θυ̅", "ις̅", "ϊδια", "αλα̅", "ΑΛΑ", "ΙΔΙΑ", "ΑλΑ", "ΘΥ̅"):
            self.assertFalse(L.headword_allowed("greek", t), t)
        for t in ("ΑΛΑ", "αλα̅", "ΑλΑ"):
            r = self.lem.resolve_detail("greek", t)
            self.assertEqual((r.lemma_id, r.reason), (None, "unseen"), t)
        for t in ("δοξῃ", "Ἀλα", "αλά", "ἀλα", "Ϊδια", "Αλα̅"):
            self.assertTrue(L.headword_allowed("greek", t), t)


class FunctionWordFormTests(unittest.TestCase):
    def test_function_words_with_accents(self):
        for t in ("ἐν", "εἰς", "ἐπὶ", "διὰ", "ὑπὸ", "ἐξ", "ἐφ᾽", "ὃ", "ἃ", "ᾧ", "ὧν", "ἥν", "εἰ", "ᾗ", "ἄρα", "ἀλλὰ",
                  "μοί", "μού", "Οὗτός", "οὗτοί", "τινές", "ἐνώπιόν", "αἷς"):
            self.assertTrue(L.is_greek_function_token(t), t)

    def test_every_proper_preposition_is_a_function_word(self):
        """Review of 5 Dec 2026 (L2): ``ἀνά``, ``πρό`` and ``ἀμφί`` were missing, so a difference of ``πρὸ`` or
        ``ἀνὰ`` alone was a confirmed lexical difference; ``ἔμπροσθε`` is ``ἔμπροσθεν`` without the movable nu.
        The pack's improper prepositions that are also adverbs (``ἔξω``, ``ἕνεκα``, ``ἐναντίον``) stay content."""
        for t in ("ἐν", "εἰς", "ἐκ", "ἀπό", "πρός", "ἐπί", "διά", "κατά", "μετά", "περί", "ὑπό", "ὑπέρ", "παρά", "σύν",
                  "ἀντί", "ἀνά", "ἀνὰ", "πρό", "πρὸ", "ἀμφί", "ἀμφὶ", "ἔμπροσθε", "ἔμπροσθέ", "ἔμπροσθεν"):
            self.assertTrue(L.is_greek_function_token(t), t)
        for t in ("ἔξω", "ἕνεκα", "ἕνεκεν", "ἐναντίον", "ὄπισθεν", "ἐνωπίῳ", "ἐνώπιος"):
            self.assertFalse(L.is_greek_function_token(t), t)

    def test_unusual_spellings_of_function_words_stay_function_words(self):
        for t in ("αὑτοῦ", "αὑτῷ", "ἐκείνῃ", "τήσ", "τῶ", "αὐτῶ", "ἴνα"):              # rough breathing, iota, accent
            self.assertTrue(L.is_greek_function_token(t), t)

    def test_same_letters_other_accents_are_content(self):
        for t in ("ἦν", "ἕν", "εἷς", "ἕξ", "εἶ", "ᾖ", "ὤν", "ἄλλα", "οὖς", "ἀρά", "ὦ", "ὤ", "ὢ", "Δία", "Εἶ"):
            self.assertFalse(L.is_greek_function_token(t), t)
            self.assertIn(L.greek_bare(t), L.GREEK_FUNCTION_FORMS, t)               # the bare form collides
        for w in L.GREEK_FUNCTION_HOMOGRAPHS:
            self.assertIn(L.greek_bare(w), L.GREEK_FUNCTION_FORMS, w)

    def test_negations_and_unaccented_tokens(self):
        for t in ("οὐκ", "μὴ", "οὐδὲ", "οὐ", "οὔ", "ου"):
            self.assertFalse(L.is_greek_function_token(t), t)
            self.assertTrue(L.is_greek_content_token(t), t)
        self.assertTrue(L.is_greek_function_token("οὗ"))                         # 'of which, where', not οὐ
        for t in ("εν", "ως", "ην", "και", "δια", "διά", "Διὰ", "Εἰ"):              # no mark: judged on the bare form
            self.assertTrue(L.is_greek_function_token(t), t)
        self.assertFalse(L.is_greek_function_token(""))

    def test_dia_the_name_is_content(self):
        """Acts 14:12 shape: ``Δία`` (accusative of Ζεύς) is a content word; a reading that lacks it differs."""
        r = C.lexical_relation([[("Δία", 50), ("Ἑρμῆν", 51)], [("Ἑρμῆν", 51)]])
        self.assertEqual((r["relation"], r["difference_confirmed"], r["function_words_differ"]),
                         (C.LEX_DIFFERENT, True, False))


class OrthoKeyTests(unittest.TestCase):
    TOKENS = ("Ἰεσσαὶ", "ιεσσε", "Θάρα", "Θάῤῥα", "ἀπ᾽", "οὐκ", "οὕτως", "συνλαλέω", "ἐγεννήθη", "λιμοί", "λοιμοί",
              "ἔστη", "εστι", "χειμάρρων", "χιμάρων", "ηὐλόγησεν", "εὐλόγησεν", "ἐστὶν", "ἐστί")

    def test_default_key_equals_the_english_key(self):
        for t in self.TOKENS:
            self.assertEqual(L.greek_ortho_key(t), E.gk_ortho(t), t)

    def test_spelling_variants_share_a_key(self):
        for a, b in (("Ἰεσσαὶ", "ιεσσε"), ("Θάρα", "Θάῤῥα"), ("ἐστὶν", "ἐστί"), ("ηὐλόγησεν", "εὐλόγησεν")):
            self.assertEqual(L.greek_ortho_key(a, True), L.greek_ortho_key(b, True), (a, b))

    def test_double_lambda_and_nu_kept_apart_on_request(self):
        for a, b in (("ἐγεννήθη", "ἐγενήθη"), ("βάλλω", "βαλω")):
            self.assertEqual(L.greek_ortho_key(a), L.greek_ortho_key(b), (a, b))
            self.assertNotEqual(L.greek_ortho_key(a, keep_double_liquids=True),
                                L.greek_ortho_key(b, keep_double_liquids=True), (a, b))


class PrefixGuardTests(unittest.TestCase):
    def g(self, form, lemma):
        return L.prefix_guard("greek", L.guard_key("greek", form), L.guard_key("greek", lemma))

    def test_short_lemma_keys(self):
        for form, lemma in (("ἐπέθηκαν", "ἐπί"), ("ἀπέστη", "ἀπό"), ("κεκλωσμένης", "ἐκ"), ("γενέσθε", "ἐν"),
                            ("πέποιθας", "ἐπί"), ("ἐνάτῃ", "ἐν")):
            self.assertEqual(self.g(form, lemma), 0, (form, lemma))
        for form, lemma in (("γῆς", "γῆ"), ("γῆν", "γῆ"), ("ἐπὶ", "ἐπί"), ("ἐπ᾽", "ἐπί"), ("νυκτὶ", "νύξ"),
                            ("πυρός", "πῦρ")):
            self.assertGreater(self.g(form, lemma), 0, (form, lemma))

    def test_short_content_lemma_keys_run_on_and_take_a_syllabic_augment(self):
        """The run-on bound is for the prepositions: inflected forms of short content lemmas run on past the
        shared prefix or carry a syllabic augment and must still resolve (review of 5 Dec 2026)."""
        for form, lemma in (("νύκτας", "νύξ"), ("ῥέουσαν", "ῥέω"), ("ἔλυσεν", "λύω"), ("ἐχούσης", "ἔχω"),
                            ("θύσεις", "θύω"), ("δεδεμένον", "δέω"), ("ᾄδουσιν", "ᾄδω"), ("ΝΥΚΤΟΣ", "νύξ")):
            self.assertGreater(self.g(form, lemma), 0, (form, lemma))

    def test_short_content_lemma_keys_take_no_other_one_letter_shift(self):
        """Without the first letter, two letters of a three-letter key match inside unrelated words; only the
        syllabic ε- augment may be skipped (apparatus readings of Deut 1:22, Mark 4:32, 2 Kgs 18:17, 1 Chr 2:9,
        Jer 32:16 at 2bebbc3)."""
        for form, lemma in (("ἀπαγγειλάτωσαν", "πᾶς"), ("σπαρῇ", "πᾶς"), ("Γασήρων", "πᾶς"), ("Θανθάν", "ἄνω"),
                            ("Ἰραμεήλ", "Ραμ"), ("μανήσονται", "ἀνά")):
            self.assertEqual(self.g(form, lemma), 0, (form, lemma))
        self.assertGreater(self.g("ἐποίησεν", "ποιέω"), 0)                            # 4+ letters: unchanged
        self.assertGreater(self.g("ἠγάπησεν", "ἀγαπάω"), 0)
        for lemma in ("ἐπί", "ἀπό", "ἐκ", "ἐν", "εἰς", "διά", "σύν"):
            self.assertIn(L.guard_key("greek", lemma), L.GREEK_FUNCTION_FORMS, lemma)
        for lemma in ("νύξ", "ῥέω", "λύω", "ἔχω", "θύω", "γῆ"):
            self.assertNotIn(L.guard_key("greek", lemma), L.GREEK_FUNCTION_FORMS, lemma)

    def test_long_lemma_keys_keep_the_augment_variants(self):
        self.assertGreater(self.g("ἐποίησεν", "ποιέω"), 0)                            # syllabic augment
        self.assertGreater(self.g("ἠγάπησεν", "ἀγαπάω"), 0)                           # temporal augment
        self.assertGreater(self.g("γῆς", "γῆ"), 0)
        self.assertGreater(L.prefix_guard("latin", "regis", "rex"), 0)                # Latin unchanged
        self.assertEqual(L.prefix_guard("latin", "fecit", "facio"), 0)

    def test_high_confidence_set_gives_a_function_word_no_content_lemma(self):
        prm = dict(L.DEFAULT_PARAMS)
        lemma_df = Counter({BE: 10, PREP_EN: 10, ONE: 10})
        guards = {BE: L.guard_key("greek", "εἰμί"), PREP_EN: L.guard_key("greek", "ἐκ"),
                  ONE: L.guard_key("greek", "εἷς")}
        func = {BE: False, PREP_EN: True, ONE: False}           # as _train_language derives it from the headwords
        decide = lambda form, lid: L._decide("greek", L.greek_accented(form), 10, Counter({lid: 10}), lemma_df, 100,
                                             guards, prm, func)
        self.assertEqual(decide("μοί", BE)[0], None)                 # a collocation, not a form of 'to be'
        self.assertEqual(decide("Οὗτός", BE)[0], None)
        self.assertEqual(decide("ἦν", BE)[:4:3], [BE, "hc"])          # a form of 'to be' with the letters of ἥν
        self.assertEqual(decide("ἕν", ONE)[:4:3], [ONE, "hc"])
        self.assertEqual(decide("ἐξ", PREP_EN)[:4:3], [PREP_EN, "hc"])  # function word -> function lemma

    @staticmethod
    def decide_among(form, cands, func=(), n_form=1, prep=()):
        """``_decide`` for ``form`` seen in ``n_form`` training verses, each holding every lemma of ``cands``
        ({lemma id: headword}); ``func``: the ids whose headword is a function word; ``prep``: the ids of the
        pack's other prepositions (pos PREP, headword not a function word)."""
        guards = {lid: L.guard_key("greek", head) for lid, head in cands.items()}
        return L._decide("greek", L.greek_accented(form), n_form, Counter({lid: n_form for lid in cands}),
                         Counter({lid: n_form for lid in cands}), 1000, guards, dict(L.DEFAULT_PARAMS),
                         {lid: lid in func for lid in cands}, {lid: lid in prep for lid in cands})

    def test_a_content_word_never_takes_a_function_word_lemma(self):
        """Review of 5 Dec 2026 (L4): a content word by form never takes a preposition's lemma, by prefix or by
        the high-confidence set (``εἰσι`` 'they are' is not ``εἰς``: Matt 10:2 ``ἐστιν`` / ``εἰσι``); a function
        word and an elided preposition (``ἀνθ'`` = ἀντί) still take one."""
        for form, head in (("εἰσι", "εἰς"), ("ἐπιστῇ", "ἐπί"), ("ἔπιδε", "ἐπί"), ("διέδυ", "διά"),
                           ("Ἔναβ", "ἐν"), ("προσνοήθητι", "πρός"), ("ἐπέριψαν", "ὑπέρ")):
            self.assertTrue(L.is_greek_function_token(head) and not L.is_greek_function_token(form), form)
            self.assertEqual(self.decide_among(form, {PREP_EN: head}, func={PREP_EN})[0], None, form)
            self.assertEqual(self.decide_among(form, {PREP_EN: head}, func={PREP_EN}, n_form=10)[0], None, form)
        # τάχει: the preposition of ἐν τάχει through the high-confidence set
        self.assertEqual(self.decide_among("τάχει", {PREP_EN: "ἐν"}, func={PREP_EN}, n_form=10)[0], None)
        # εἰσι beside both lemmas: neither the preposition nor (no guard, the preposition's share) 'to be'
        self.assertEqual(self.decide_among("εἰσι", {PREP_EN: "εἰς", BE: "εἰμί"}, func={PREP_EN}, n_form=3)[0],
                         None)
        for form, head, guard in (("ἐν", "ἐν", "prefix"), ("εἰς", "εἰς", "prefix"), ("ὑπὲρ", "ὑπέρ", "prefix"),
                                  ("ἀνθ", "ἀντί", "hc"), ("ἐξ", "ἐκ", "hc")):
            got = self.decide_among(form, {PREP_EN: head}, func={PREP_EN}, n_form=10)
            self.assertEqual(got[:4:3], [PREP_EN, guard], form)
        # the same headwords with the function flag off: the guard alone would have accepted them
        self.assertEqual(self.decide_among("εἰσι", {PREP_EN: "εἰς"})[:4:3], [PREP_EN, "prefix"])

    def test_the_new_function_forms_take_and_refuse_function_lemmas(self):
        """Review of 5 Dec 2026: ``ἀνά`` is a function lemma now, so ``ἀναστῆτε`` / ``ἀνεστέναξεν`` do not take it;
        ``ἔμπροσθέ`` (movable nu dropped) is a function form and takes ``ἔμπροσθεν``; the adjective forms
        ``ἐνωπίῳ`` / ``ἐνώπιος`` are content words and do not take the preposition ``ἐνώπιον`` (compare sets the
        preposition aside, so that lemma on an adjective would read as a confirmed difference against it)."""
        for form, head in (("ἀναστῆτε", "ἀνά"), ("ἀνεστέναξεν", "ἀνά"), ("προέδραμεν", "πρό"), ("ἐνωπίῳ", "ἐνώπιον"),
                           ("ἐνώπιος", "ἐνώπιον"), ("ἐνωπίους", "ἐνώπιον")):
            self.assertTrue(L.is_greek_function_token(head), head)
            self.assertEqual(self.decide_among(form, {PREP_EN: head}, func={PREP_EN})[0], None, form)
        for form, head in (("ἔμπροσθέ", "ἔμπροσθεν"), ("ἀνὰ", "ἀνά"), ("πρὸ", "πρό")):
            self.assertEqual(self.decide_among(form, {PREP_EN: head}, func={PREP_EN})[:4:3], [PREP_EN, "prefix"],
                             form)

    def test_the_other_prepositions_refuse_a_form_that_runs_on(self):
        """Review of 5 Dec 2026 (owner P3 principle): the pack's other prepositions (pos PREP, content words here:
        ``ἔξω``, ``ἐπάνω``, ``ἀπέναντι``, ``παρέξ``) refuse a prefix match with a form that runs on past the shared
        stem by more than GREEK_SHORT_LEMMA_RUN_ON letters; their own spellings and endings still resolve."""
        X = 47
        for form, head in (("ἐξέθρεψας", "ἔξω"), ("ἐξελοῦσιν", "ἔξω"), ("πεπαλαιωμένα", "ἐπάνω"),
                           ("ἀπενίψατο", "ἀπέναντι"), ("παρέδειξά", "παρέξ")):
            self.assertEqual(self.decide_among(form, {X: head}, prep={X})[0], None, form)
            self.assertEqual(self.decide_among(form, {X: head}, prep={X}, n_form=10)[0], None, form)   # nor by hc
            self.assertEqual(self.decide_among(form, {X: head})[:4:3], [X, "prefix"], form)   # the guard alone
        for form, head in (("ἕνεκεν", "ἕνεκα"), ("ἕνεκέν", "ἕνεκα"), ("ὄπισθε", "ὄπισθεν"), ("ἀπέναντί", "ἀπέναντι"),
                           ("ἔξω", "ἔξω"), ("ἐναντίον", "ἐναντίον"), ("ἀντιπέρα", "ἀντιπέραν")):
            self.assertEqual(self.decide_among(form, {X: head}, prep={X})[:4:3], [X, "prefix"], form)

    def test_omega_with_an_acute_is_the_interjection(self):
        """``ὤ`` (smooth breathing, so not the relative ``ᾧ``) is an accent variant of the interjection ``ὦ``: a
        content word, which takes ``ὦ`` through the high-confidence set (16 training verses; lost in round 2)."""
        INTERJ = 48
        self.assertFalse(L.is_greek_function_token("ὤ"))
        self.assertEqual(self.decide_among("ὤ", {INTERJ: "ὦ"}, n_form=16)[:4:3], [INTERJ, "hc"])
        self.assertTrue(L.is_greek_function_token("ᾧ"))
        self.assertEqual(self.decide_among("ᾧ", {INTERJ: "ὦ"}, n_form=16)[0], None)

    def test_a_refused_rival_keeps_a_version_2_tie_ambiguous(self):
        """Review of 5 Dec 2026: a candidate that only a version-3/4 rule refuses still makes a version-2 tie
        ambiguous, so the other side of the tie does not win by default (``ἀποστήσῃ`` beside ἀπό and ἀποκτείνω,
        ``Νεισά`` beside εἰς and σεισμός, ``Ἐνώ`` beside ἐν and Ωνω, ``συνκαίει`` beside σύν and συντρίβω)."""
        KILL, DIE, QUAKE, ONO, CRUSH, OTHER = 41, 42, 43, 44, 45, 46
        for form, cands in (("ἀποστήσῃ", {PREP_EN: "ἀπό", KILL: "ἀποκτείνω"}),
                            ("ἀποστῆσαί", {PREP_EN: "ἀπό", DIE: "ἀποθνήσκω"}),
                            ("Νεισά", {PREP_EN: "εἰς", QUAKE: "σεισμός"}),
                            ("συνκαίει", {PREP_EN: "σύν", CRUSH: "συντρίβω"})):
            self.assertEqual(self.decide_among(form, cands, func={PREP_EN}), [None, 1.0, 1, "ambiguous"], form)
            # without the refused rival the other candidate passes the guard: the tie is what keeps it out
            alone = {k: v for k, v in cands.items() if k != PREP_EN}
            self.assertEqual(self.decide_among(form, alone)[:4:3], [list(alone)[0], "prefix"], form)
        # Ἐνώ: the preposition (content word) and the short content key Ωνω (no first-letter match) both refused
        self.assertEqual(self.decide_among("Ἐνώ", {PREP_EN: "ἐν", ONO: "Ωνω"}, func={PREP_EN})[0], None)
        # a short content key refused by the first-letter rule is a rival too (Ἰραμεήλ: Ραμ, version 2 strength 3)
        self.assertEqual(self.decide_among("Ἰραμεήλ", {ONO: "Ραμ", OTHER: "Ἰραθ"}), [None, 1.0, 1, "ambiguous"])
        self.assertEqual(self.decide_among("Ἰραμεήλ", {OTHER: "Ἰραθ"})[:4:3], [OTHER, "prefix"])
        # no tie under version 2 (a candidate with a longer shared stem, here a synthetic headword, won there too):
        # the refused preposition changes nothing
        self.assertEqual(self.decide_among("ἐπιθήσουσιν", {PREP_EN: "ἐπί", OTHER: "ἐπιθήσω"}, func={PREP_EN})[:4:3],
                         [OTHER, "prefix"])
        self.assertEqual(self.decide_among("ἔλυσεν", {OTHER: "λύω"})[:4:3], [OTHER, "prefix"])

    def test_a_refused_rival_counts_only_below_hc_support_verses(self):
        """Review of 5 Dec 2026: from ``hc_support`` training verses on, the winner's share is evidence of its own
        (as for the high-confidence set), so a refused rival no longer keeps the tie: ``ἐπιθήσουσιν`` (20 verses,
        each with ἐπιτίθημι, the preposition refused) resolves; with fewer verses the tie stays."""
        PUT, FINISH = 49, 50
        cands = {PREP_EN: "ἐπί", PUT: "ἐπιτίθημι"}
        self.assertEqual(L.DEFAULT_PARAMS["hc_support"], 5)
        for n in (20, 6, 5):
            self.assertEqual(self.decide_among("ἐπιθήσουσιν", cands, func={PREP_EN}, n_form=n), [PUT, 1.0, n, "prefix"])
        for n in (1, 2, 4):
            self.assertEqual(self.decide_among("ἐπιθήσουσιν", cands, func={PREP_EN}, n_form=n),
                             [None, 1.0, n, "ambiguous"])
        # a candidate that the version-2 guard accepted as well still makes a tie ambiguous at any support
        self.assertEqual(self.decide_among("ἐπιθήσουσιν", {PUT: "ἐπιτίθημι", FINISH: "ἐπιτελέω"}, n_form=20),
                         [None, 1.0, 20, "ambiguous"])


class LexicalRelationReviewTests(unittest.TestCase):
    def rel(self, *readings):
        return C.lexical_relation([list(r) for r in readings])

    def test_preposition_only_difference_is_not_lexical(self):
        r = self.rel([("ἐν", PREP_EN), ("οἴκῳ", HOUSE)], [("οἴκῳ", HOUSE)])
        self.assertEqual((r["relation"], r["function_words_differ"]), (C.LEX_SAME, True))
        self.assertEqual([x["lemma_ids"] for x in r["readings"]], [[HOUSE], [HOUSE]])
        self.assertEqual(r["readings"][0]["function_lemma_ids"], [PREP_EN])
        r = self.rel([("διὰ", 31)], [("ὑπὸ", 32)])
        self.assertEqual((r["relation"], r["function_words_differ"], r["difference_confirmed"]),
                         (C.LEX_SAME, True, None))
        # ἀνά and πρό too (review of 5 Dec 2026): Mark 6:40 κατὰ / ἀνὰ, Josh 9:24 ἀπὸ / πρὸ, Dan 7:7 om. / πρὸ αὐτοῦ
        for readings in (([("κατὰ", 33)], [("ἀνὰ", 34)]), ([("ἀπὸ", 35)], [("πρὸ", 36)]),
                         ([], [("πρὸ", 36), ("αὐτοῦ", None)]), ([("πρὸ", 36), ("προσώπου", 37)], [("προσώπου", 37)]),
                         ([("ἀμφὶ", 38), ("οἴκῳ", HOUSE)], [("οἴκῳ", HOUSE)])):
            r = self.rel(*readings)
            self.assertEqual((r["relation"], r["function_words_differ"], r["difference_confirmed"]),
                             (C.LEX_SAME, True, None), readings)

    def test_same_letters_as_a_function_word_stay_content(self):
        r = self.rel([("ἦν", BE)], [])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))
        r = self.rel([("ἦν", BE), ("ἐκεῖ", 40)], [("ἐκεῖ", 40), ("καὶ", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"], r["orthographic_pairs"]),
                         (C.LEX_DIFFERENT, True, []))

    def test_unresolved_function_form_with_the_letters_of_a_content_word(self):
        """Deut 15:21 / John 18:15 shapes: ``ἠ`` against ``ᾖ``, the unaccented ``ην`` against ``ἦν``.  Accents,
        breathings and iota subscript are editorial, so the same-spelling step gives the unresolved token the
        lemma of the content word with its letters, as for any other unresolved token."""
        r = self.rel([("ἦν", BE), ("ἐκεῖ", 40)], [("ην", None), ("ἐκεῖ", 40)])
        self.assertEqual((r["relation"], r["orthographic_pairs"]), (C.LEX_SAME, []))
        self.assertEqual(r["readings"][1]["spelling_resolved"], [{"token": "ην", "lemma_id": BE, "from_reading": 0}])
        for other in ("ἠ", "η"):                       # the smooth breathing of ᾖ, or none (a transcription)
            self.assertEqual(self.rel([("ᾖ", BE)], [(other, None)])["relation"], C.LEX_SAME, other)
        # Lev 13:28 shape: the article ἡ (rough breathing) is not ᾖ (smooth): at most the same letters
        r = self.rel([("ᾖ", BE)], [("ἡ", None)])
        self.assertEqual((r["relation"], r["readings"][1]["spelling_resolved"]), (C.LEX_UNDETERMINED, []))
        self.assertEqual(r["orthographic_pairs"],
                         [{"reading": 0, "token": "ᾖ", "lemma_id": BE, "other_reading": 1, "other_token": "ἡ",
                           "basis": "same_letters"}])
        r = self.rel([("ἦν", BE), ("ἕν", ONE)], [("ην", None)])         # 'one' is still missing
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))
        r = self.rel([("εν", None), ("οἴκῳ", HOUSE)], [("ἐν", PREP_EN), ("οἴκῳ", HOUSE)])
        self.assertEqual((r["relation"], r["orthographic_pairs"]), (C.LEX_SAME, []))

    def test_resolved_function_word_with_the_same_letters_is_a_pair(self):
        """A function word that resolved (``ἐν``, the pack's preposition) neither lends nor takes a lemma by
        spelling, but against ``ἕν`` it may be the same letters accented otherwise: undetermined, never same."""
        r = self.rel([("ἕν", ONE)], [("ἐν", PREP_EN)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None))
        self.assertEqual(r["orthographic_pairs"],
                         [{"reading": 0, "token": "ἕν", "lemma_id": ONE, "other_reading": 1, "other_token": "ἐν",
                           "basis": "same_letters"}])
        r = self.rel([("ἕν", ONE)], [("εἰς", 31)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))

    def test_a_wrong_lemma_on_a_function_word_is_set_aside(self):
        """Gen 43:29 shape: an enclitic-accented demonstrative resolved to 'to be' must not hide the verb that
        the other reading lacks, nor lend its lemma to the other reading's demonstrative."""
        r = self.rel([("αὐτοῖς", None), ("Οὗτός", BE), ("ἐστιν", BE)], [("οὗτος", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))
        self.assertEqual(r["readings"][1]["spelling_resolved"], [])
        self.assertEqual(r["readings"][0]["lemma_counts"], {BE: 1})

    def test_repeated_word_is_a_difference(self):
        r = self.rel([("κύριος", 1), ("πᾶσι", ALL), ("λόγοις", WORD)],
                     [("κύριος", 1), ("πᾶσι", ALL), ("λόγοις", WORD), ("πᾶσι", ALL)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))
        self.assertIn("more often", r["reason"])
        self.assertEqual(r["readings"][1]["lemma_counts"][ALL], 2)
        r = self.rel([("μάχαιρα", SWORD)], [("μάχαιρα", SWORD), ("μάχαιρα", SWORD)])     # dittography
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))
        r = self.rel([("μάχαιρα", SWORD), ("ἄγνωστον", None)], [("μάχαιρα", SWORD), ("μάχαιρα", SWORD)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, False))
        # an unresolved spelling found in every reading but not as often may hide a difference
        r = self.rel([("ξενον", None)], [("ξενον", None), ("ξενον", None)])
        self.assertEqual(r["relation"], C.LEX_UNDETERMINED)

    def test_orthographic_pair_is_undetermined_never_same(self):
        r = self.rel([("Ἰεσσαὶ", JESSE)], [("ιεσσε", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None))
        self.assertEqual(r["orthographic_pairs"], [{"reading": 0, "token": "Ἰεσσαὶ", "lemma_id": JESSE,
                                                    "other_reading": 1, "other_token": "ιεσσε",
                                                    "basis": "orthographic_key"}])
        self.assertEqual(r["undetermined_tokens"], [{"reading": 1, "tokens": ["ιεσσε"]}])
        self.assertIn("same orthographic key", r["reason"])
        # the key merges different words: a resolved verb against an unresolved itacistic spelling
        r = self.rel([("ἔστη", STAND)], [("εστι", None)])
        self.assertEqual(r["relation"], C.LEX_UNDETERMINED)
        # a pair explains one occurrence only; a second missing lemma is still a difference
        r = self.rel([("Ἰεσσαὶ", JESSE), ("λόγος", WORD)], [("ιεσσε", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, False))

    def test_two_resolved_lemmas_are_never_paired(self):
        r = self.rel([("λιμοί", FAMINE)], [("λοιμοί", PLAGUE)])
        self.assertEqual((r["relation"], r["difference_confirmed"], r["orthographic_pairs"]),
                         (C.LEX_DIFFERENT, True, []))

    def test_double_lambda_nu_and_micah_6_7_are_not_merged(self):
        r = self.rel([("ἐγενήθη", BECOME)], [("ἐγεννήθη", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"], r["orthographic_pairs"]),
                         (C.LEX_DIFFERENT, False, []))
        # χειμάρρων / χιμάρων share the key even with λλ / νν kept: at most undetermined, never same
        r = self.rel([("χειμάρρων", 41)], [("χιμάρων", None)])
        self.assertEqual(r["relation"], C.LEX_UNDETERMINED)
        r = self.rel([("χειμάρρων", 41)], [("χιμάρων", 42)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))

    def test_basis_names_the_rules(self):
        for word in ("counted with repeats", "is_greek_function_token", "greek_ortho_key", "undetermined",
                     "adjacent words that join to it", "preposition alone"):
            self.assertIn(word, C.LEXICAL_BASIS)

    def pair(self, a, token, lid, b, other, basis):
        return {"reading": a, "token": token, "lemma_id": lid, "other_reading": b, "other_token": other,
                "basis": basis}

    def test_an_accented_function_form_never_borrows(self):
        """Review of 5 Dec 2026, round 4: the place of an accent is evidence too.  ``ἀλλά`` 'but' (acute on the
        last syllable) is not ``ἄλλα`` 'other things' (acute on the first), although both accents are acute; nor
        is ``ἀλλὰ`` (grave), ``ἤ`` 'or' ``ᾖ``, ``διά`` ``Δία`` or ``ἄρα`` ``ἀρά``: at most the same letters."""
        for fw, cw in (("ἀλλά", "ἄλλα"), ("ἀλλὰ", "ἄλλα"), ("ἤ", "ᾖ"), ("διά", "Δία"), ("ἄρα", "ἀρά"), ("εἴ", "εἶ")):
            for order in (0, 1):
                readings = [[(fw, None)], [(cw, OTHER)]]
                if order:
                    readings.reverse()
                r = self.rel(*readings)
                self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None), fw)
                self.assertEqual([x["spelling_resolved"] for x in r["readings"]], [[], []], fw)
                self.assertEqual(r["orthographic_pairs"],
                                 [self.pair(1 - order, cw, OTHER, order, fw, "same_letters")], fw)
        # unaccented, a function form may still take the content word's lemma (a transcription: αλλα, ην)
        for fw in ("αλλα", "ην"):
            cw = {"αλλα": "ἄλλα", "ην": "ἦν"}[fw]
            r = self.rel([(fw, None)], [(cw, OTHER)])
            self.assertEqual((r["relation"], r["readings"][0]["spelling_resolved"]),
                             (C.LEX_SAME, [{"token": fw, "lemma_id": OTHER, "from_reading": 1}]), fw)

    def test_the_proclitic_does_not_borrow(self):
        """Review of 5 Dec 2026, round 4: where the text writes breathings, a missing accent is evidence.  The
        proclitic ``εἰ`` 'if' is written with its breathing and no accent, so ``εἰ`` (also capitalised, also
        alone) does not take the lemma of ``εἶ`` 'you are': at most the same letters, undetermined, never 'same'.
        Nor does another breathed, unaccented form beside an accented word (``ἠ ἐκεῖ``).  An unaccented
        transcription (``ει``, ``ει συ``) or a lone non-proclitic form (``ἠ``) still may."""
        for readings, k in ((([("εἰ", None), ("σὺ", None)], [("εἶ", YOU_ARE), ("σὺ", None)]), 0),
                            (([("εἰ", None)], [("εἶ", YOU_ARE)]), 0),
                            (([("Εἰ", None)], [("εἶ", YOU_ARE)]), 0),
                            (([("εἶ", YOU_ARE)], [("εἰ", None)]), 1)):
            r = self.rel(*readings)
            self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None), readings)
            self.assertEqual([x["spelling_resolved"] for x in r["readings"]], [[], []], readings)
            self.assertEqual(r["orthographic_pairs"],
                             [self.pair(1 - k, "εἶ", YOU_ARE, k, readings[k][0][0], "same_letters")], readings)
        r = self.rel([("ἠ", None), ("ἐκεῖ", 91)], [("ᾖ", BE), ("ἐκεῖ", 91)])
        self.assertEqual((r["relation"], r["readings"][0]["spelling_resolved"]), (C.LEX_UNDETERMINED, []))
        for readings, lid in ((([("ει", None)], [("εἶ", YOU_ARE)]), YOU_ARE),
                              (([("ει", None), ("συ", None)], [("εἶ", YOU_ARE), ("σὺ", None)]), YOU_ARE),
                              (([("ἠ", None)], [("ᾖ", BE)]), BE)):
            r = self.rel(*readings)
            self.assertEqual((r["relation"], r["readings"][0]["spelling_resolved"][0]["lemma_id"]),
                             (C.LEX_SAME, lid), readings)

    def test_a_divided_word_is_undetermined(self):
        """Review of 5 Dec 2026, round 4 (Luke 12:1): a transcription that divides ``πρῶτον`` as ``προ τον`` has
        two function words and no content word; read so, it would confirm a difference.  2 or 3 adjacent words
        that join to the token (orthographic key; an editor's accented division only with the same letters) are
        paired with it (``word_division``): undetermined, never same."""
        r = self.rel([("πρῶτον", FIRST)], [("προ", None), ("τον", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None))
        self.assertEqual(r["orthographic_pairs"], [self.pair(0, "πρῶτον", FIRST, 1, "προ τον", "word_division")])
        self.assertIn("join", r["reason"])
        r = self.rel([("Ἱνατί", WHY), ("ἐλάλησας", SPOKE)], [("Ἵνα", None), ("τί", None), ("ἐλάλησας", SPOKE)])
        self.assertEqual((r["relation"], r["orthographic_pairs"]),
                         (C.LEX_UNDETERMINED, [self.pair(0, "Ἱνατί", WHY, 1, "Ἵνα τί", "word_division")]))
        r = self.rel([("καθότι", BECAUSE)], [("κα", None), ("θο", None), ("τι", None)])     # three pieces
        self.assertEqual(r["orthographic_pairs"], [self.pair(0, "καθότι", BECAUSE, 1, "κα θο τι", "word_division")])
        # negative controls: four pieces; an accented run with other letters (ὡς ἡ is not ὡσεί: itacism alone);
        # a word that the other reading has too (the article of ὡσεὶ ἡ); a resolved content word in the run
        for readings, confirmed in (
                (([("καθότι", BECAUSE)], [("κ", None), ("α", None), ("θο", None), ("τι", None)]), False),
                (([("ὡσεὶ", LIKE), ("ἄμμος", SAND)], [("ὡς", None), ("ἡ", None), ("ἄμμος", SAND)]), True),
                (([("ωσει", LIKE), ("η", None), ("αμμος", SAND)], [("ως", None), ("η", None), ("αμμος", SAND)]), True),
                (([("ἀπόστολος", 81)], [("απο", None), ("στολος", 82)]), True)):
            r = self.rel(*readings)
            self.assertEqual((r["relation"], r["difference_confirmed"], r["orthographic_pairs"]),
                             (C.LEX_DIFFERENT, confirmed, []), readings)

    def test_a_lone_unaccented_preposition_may_be_a_fragment_or_a_slip(self):
        """Review of 5 Dec 2026, round 4 (Luke 20:47, Acts 1:24): a reading that is one unaccented, unresolved
        preposition alone, whose key begins the other reading's content word (``προ`` / ``προφάσει``: the rest of
        the word is in the witness's next unit) or differs from it by one letter (``ανα`` / ``ἕνα``), is paired
        with it (``near_spelling``): undetermined, not a confirmed difference.  Such a reading never confirms a
        difference, also where its letters are further from the word (``ανα`` / ``Ἅγια``, Heb 9:3; ``εν`` /
        ``ἕνα``): 'different', not confirmed (``_lone_fragment``)."""
        r = self.rel([("προφάσει", PRETEXT)], [("προ", None)])
        self.assertEqual((r["relation"], r["orthographic_pairs"]),
                         (C.LEX_UNDETERMINED, [self.pair(0, "προφάσει", PRETEXT, 1, "προ", "near_spelling")]))
        r = self.rel([("ἕνα", ONE)], [("ὃν", None), ("ἕνα", ONE), ("ἐξελέξω", None)], [("ανα", None)])
        self.assertEqual([x for x in r["orthographic_pairs"] if x["other_reading"] == 2],
                         [self.pair(0, "ἕνα", ONE, 2, "ανα", "near_spelling"),
                          self.pair(1, "ἕνα", ONE, 2, "ανα", "near_spelling")])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None))
        # no pair, each a difference as transcribed: an accented or a resolved preposition (the editor's or the
        # pack's, confirmed); a preposition with other words in its reading (here μεσον, unresolved); letters too
        # far apart or a key too short (Heb 9:3 ανα / Ἅγια, εν / ἕνα: a lone preposition, not confirmed); another
        # function word alone (ουτος / οὕτως, οτι / ἔτι, της / γῆς, ο / ὁ Ἰησοῦς: no preposition, confirmed)
        for readings, confirmed in ((([("ἕνα", ONE)], [("ἀνὰ", None)]), True),
                                    (([("ἕνα", ONE)], [("ανα", 34)]), True),
                                    (([("ἕνα", ONE)], [("ανα", None), ("μεσον", None)]), False),
                                    (([("Ἅγια", HOLY)], [("ανα", None)]), False),
                                    (([("ἕνα", ONE)], [("εν", None)]), False),
                                    (([("ἕνα", ONE)], [("ἐν", None)]), True),
                                    (([("οὕτως", THUS)], [("ουτος", None)]), True),
                                    (([("ἔτι", STILL)], [("οτι", None)]), True),
                                    (([("γῆς", EARTH)], [("της", None)]), True),
                                    (([("ὁ", None), ("Ἰησοῦς", JESUS)], [("ο", None)]), True)):
            r = self.rel(*readings)
            self.assertEqual((r["relation"], r["difference_confirmed"], r["orthographic_pairs"]),
                             (C.LEX_DIFFERENT, confirmed, []), readings)
            if not confirmed and len(readings[1]) == 1:
                self.assertIn("preposition alone", r["reason"], readings)
        # the lone preposition against a reading that has it, or with the lemma missing elsewhere too
        r = self.rel([("Ἅγια", HOLY)], [("τα", None), ("αγια", HOLY), ("των", None)], [("ανα", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, False))
        r = self.rel([("Ἅγια", HOLY)], [("ανα", None)], [])                 # an omission confirms it
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))




_REAL_PACK = default_pack_dir()
_HAVE_GREEK_PACK = (_REAL_PACK / pack_file("greek")).is_file() and (_REAL_PACK / "manifest.json").is_file()


@unittest.skipUnless(_HAVE_GREEK_PACK, "Concordance pack not found")
class OwnerPrefixGuardRealPackTests(unittest.TestCase):
    """Owner's prefix-guard cases P1-P4 (native Windows, 2bebbc3): the real Greek pack (its lemma headwords and,
    for P4, the lemma set filed at Luke 4:13) with hand-made training rows.  The guard that refuses ``ἀπέστη`` ->
    ``ἀπό`` is a preposition guard, not a higher threshold: ``ἔλυσεν`` -> ``λύω`` has the same version-2 prefix
    score and still resolves."""

    @classmethod
    def setUpClass(cls):
        cls.pk = ConcordancePack(_REAL_PACK)
        cls.lp = cls.pk.lang("greek")
        if cls.lp.postings_status != PRESENT:
            raise unittest.SkipTest("Greek pack postings not present")
        cls.apo, cls.luo, cls.aphistemi = cls.lp.lemma("G0575"), cls.lp.lemma("G3089"), cls.lp.lemma("G0868")
        cls.eis, cls.eimi = cls.lp.lemma("G1519"), cls.lp.lemma("G1510")

    def table(self, rows):
        """The Greek decision table trained on ``rows`` [(tokens, lemma ids)] alone, with the real pack's
        headwords (``_train_language``, default parameters)."""
        verses = [(1_000_000 + i, list(toks), frozenset(ids)) for i, (toks, ids) in enumerate(rows)]
        return L._train_language("greek", self.lp, verses, dict(L.DEFAULT_PARAMS))["accented"]

    def entry(self, token, ids, times=1):
        return self.table([([token], ids)] * times)[L.greek_accented(token)]

    def test_p1_a_verb_is_not_the_preposition(self):
        """P1: one row with ``ἀπέστη`` and the single candidate G0575 (ἀπό, PREP): no ``[ἀπό, 1.0, 1, 'prefix']``,
        the token stays unresolved."""
        self.assertEqual((self.apo.id, self.apo.lemma, self.apo.pos), (9621, "ἀπό", "PREP"))
        got = self.entry("ἀπέστη", {self.apo.id})
        self.assertNotEqual(got, [self.apo.id, 1.0, 1, "prefix"])
        self.assertEqual(got, [None, 1.0, 1, ""])

    def test_p2_the_paired_augment_control_still_resolves(self):
        """P2: the same helper with ``ἔλυσεν`` and the single candidate G3089 (λύω) resolves by the augment."""
        self.assertEqual((self.luo.id, self.luo.lemma), (11283, "λύω"))
        self.assertEqual(self.entry("ἔλυσεν", {self.luo.id}), [self.luo.id, 1.0, 1, "prefix"])

    def test_p3_a_preposition_guard_not_a_threshold(self):
        """P3: P1 and P2 have the same version-2 prefix score (2); only the preposition is refused.  The pack's
        ``content`` flag is true for ἀπό, so the guard reads the headword's form (``is_greek_function_token``)."""
        g = lambda s: L.guard_key("greek", s)
        self.assertEqual(L._greek_prefix_guard_v2(g("ἀπέστη"), g("ἀπό")), 2)
        self.assertEqual(L._greek_prefix_guard_v2(g("ἔλυσεν"), g("λύω")), 2)
        self.assertEqual(L.prefix_guard("greek", g("ἀπέστη"), g("ἀπό")), 0)
        self.assertEqual(L.prefix_guard("greek", g("ἔλυσεν"), g("λύω")), 2)
        self.assertEqual(L.DEFAULT_PARAMS["min_support"], 1)                      # no threshold was raised
        self.assertTrue(self.apo.content)
        self.assertTrue(L.is_greek_function_token(self.apo.lemma))
        self.assertFalse(L.is_greek_function_token(self.luo.lemma))
        # the content-word rule alone also refuses it, whatever the prefix score
        self.assertEqual(self.entry("ἀπέστη", {self.apo.id}, times=10)[0], None)

    def test_p4_luke_4_13(self):
        """P4: Luke 4:13 has ``ἀπέστη`` right before the elided ``ἀπ’``, and the pack files both G0868 (ἀφίστημι)
        and G0575 (ἀπό) there.  Trained on that verse alone, ``ἀπέστη`` does not take ἀπό: it stays unresolved
        (ἀφίστημι shares one letter with it, so no guard accepts it from one verse); the elided ``ἀπ`` takes ἀπό."""
        (anchor,) = [a for a in self.lp.lemma_anchors("G0868") if anchor_ref(a) == ("luke", 4, 13)]
        lemmas = self.lp.anchor_lemmas(anchor)
        self.assertTrue({self.apo.id, self.aphistemi.id} <= lemmas)
        reader = ExportsReader()
        look = reader.verse("greek", "luke", 4, 13)
        if look.status != PRESENT:
            self.skipTest("Greek NT export of Luke 4:13 not found")
        toks = L.tokenize("greek", look.text)
        i = toks.index("ἀπέστη")
        self.assertEqual(L.greek_bare(toks[i + 1]), "απ")
        table = self.table([(toks, lemmas)])
        self.assertEqual(table[L.greek_accented("ἀπέστη")], [None, 1.0, 1, ""])
        self.assertEqual(table[L.greek_accented(toks[i + 1])][0], self.apo.id)

    def test_p5_the_high_confidence_path_gives_no_preposition(self):
        """P5 (owner, native Windows, 2bebbc3): five rows of ``τάχει`` with the single candidate G1722 (ἐν, 9189)
        plus five rows of ``ἔλυσεν`` with G3089 (λύω): at 2bebbc3 ``τάχει`` took ``[9189, 1.0, 5, 'hc']`` (Luke 18:8,
        Acts 12:7 ``ἐν τάχει``); the same preposition guard covers the high-confidence path, and ``ἔλυσεν`` still
        resolves to λύω."""
        en = self.lp.lemma("G1722")
        self.assertEqual((en.id, en.lemma, en.pos), (9189, "ἐν", "PREP"))
        table = self.table([(["τάχει"], {en.id})] * 5 + [(["ἔλυσεν"], {self.luo.id})] * 5)
        got = table[L.greek_accented("τάχει")]
        self.assertNotEqual(got, [en.id, 1.0, 5, "hc"])
        self.assertEqual(got, [None, 1.0, 5, ""])
        self.assertEqual(table[L.greek_accented("ἔλυσεν")], [self.luo.id, 1.0, 5, "prefix"])

    def test_the_pack_prepositions_by_form_and_by_pos(self):
        """Review of 5 Dec 2026, on the real pack's headwords: ἀνά (G0303) and πρό (G4253) are function lemmas
        (PREP, function words by form), so ``ἀναστῆτε`` does not take ἀνά; ἔξω (G1854) and ἕνεκα (G1752) are
        PREP but content words by form: ``ἐξέθρεψας`` (runs on) does not take ἔξω, ``ἕνεκεν`` takes ἕνεκα;
        ``ἔμπροσθέ`` takes ἔμπροσθεν (G1715); the adjective ``ἐνωπίῳ`` does not take the preposition ἐνώπιον."""
        ana, pro, exo, heneka = (self.lp.lemma(s) for s in ("G0303", "G4253", "G1854", "G1752"))
        emprosthen, enopion = self.lp.lemma("G1715"), self.lp.lemma("G1799")
        for lem in (ana, pro, exo, heneka, emprosthen, enopion):
            self.assertEqual(lem.pos, "PREP", lem.lemma)
            self.assertTrue(lem.content, lem.lemma)                         # the pack's flag cannot tell them apart
        self.assertTrue(all(L.is_greek_function_token(x.lemma) for x in (ana, pro, emprosthen, enopion)))
        self.assertFalse(any(L.is_greek_function_token(x.lemma) for x in (exo, heneka)))
        for token, lem, want in (("ἀναστῆτε", ana, None), ("ἀνεστέναξεν", ana, None), ("ἐξέθρεψας", exo, None),
                                 ("ἐξελοῦσιν", exo, None), ("ἐνωπίῳ", enopion, None), ("ἀνὰ", ana, ana.id),
                                 ("πρὸ", pro, pro.id), ("ἕνεκεν", heneka, heneka.id),
                                 ("ἔμπροσθέ", emprosthen, emprosthen.id)):
            self.assertEqual(self.entry(token, {lem.id})[0], want, token)

    def test_they_are_is_not_into(self):
        """Review of 5 Dec 2026 (L4): ``εἰσι`` beside εἰς and εἰμί in every training verse resolves to neither
        (the preposition is refused; 'to be' has no guard, and the preposition's share blocks the high-confidence
        set), so Matt 10:2 ``ἐστιν`` / ``εἰσι`` is not a confirmed difference (εἰμί against εἰς)."""
        got = self.entry("εἰσι", {self.eis.id, self.eimi.id}, times=3)
        self.assertNotEqual(got[0], self.eis.id)
        self.assertEqual(got[0], None)
        r = C.lexical_relation([[("ἐστιν", self.eimi.id)], [("εἰσι", got[0])]])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, False))
        self.assertEqual(r["readings"][1]["unresolved_content"], ["εἰσι"])


class SameSpellingOwnerCaseTests(unittest.TestCase):
    """The same-spelling step of ``compare.lexical_relation`` (owner's Windows regression check of 5 Dec 2026):
    a token takes a lemma only from ANOTHER reading; a function-word form takes a content homograph's lemma only
    while its reading has that spelling with that lemma fewer times than another reading."""

    def rel(self, *readings):
        return C.lexical_relation([list(r) for r in readings])

    def reading(self, r, k):
        x = r["readings"][k]
        return {key: x[key] for key in ("lemma_ids", "lemma_counts", "function_lemma_ids", "spelling_resolved",
                                        "unresolved", "unresolved_content")}

    @staticmethod
    def plain(ids, counts, unresolved=(), unresolved_content=(), spelled=()):
        return {"lemma_ids": list(ids), "lemma_counts": dict(counts), "function_lemma_ids": [],
                "spelling_resolved": list(spelled), "unresolved": list(unresolved),
                "unresolved_content": list(unresolved_content)}

    def assert_same_function_words_differ(self, r):
        self.assertEqual((r["relation"], r["difference_confirmed"], r["function_words_differ"],
                          r["undetermined_tokens"], r["orthographic_pairs"]), (C.LEX_SAME, None, True, [], []))
        self.assertNotIn("more often", r["reason"])                       # no repeated-word finding

    def test_owner_case_1_if_beside_you_are_keeps_one_lemma(self):
        """``εἶ εἰ`` against ``εἶ``: εἶ ('you are') keeps its direct lemma in both readings; εἰ ('if') is not
        given that lemma (its reading already has εἶ as often as the other reading) and stays an unresolved
        FUNCTION word, not unresolved content; the function words differ; no repeated word."""
        r = self.rel([("εἶ", YOU_ARE), ("εἰ", None)], [("εἶ", YOU_ARE)])
        self.assert_same_function_words_differ(r)
        self.assertEqual(self.reading(r, 0), self.plain([YOU_ARE], {YOU_ARE: 1}, unresolved=["εἰ"]))
        self.assertEqual(self.reading(r, 1), self.plain([YOU_ARE], {YOU_ARE: 1}))
        self.assertEqual(r["reason"], "every reading has the same resolved content-lemma set and no unresolved "
                                      "content token")

    def test_owner_case_1_other_orders_and_a_capital(self):
        for readings, k in ((([("εἶ", YOU_ARE)], [("εἶ", YOU_ARE), ("εἰ", None)]), 1),
                            (([("εἰ", None), ("εἶ", YOU_ARE)], [("εἶ", YOU_ARE)]), 0),
                            (([("εἶ", YOU_ARE)], [("εἰ", None), ("εἶ", YOU_ARE)]), 1),
                            (([("εἶ", YOU_ARE), ("Εἰ", None)], [("εἶ", YOU_ARE)]), 0),     # sentence-initial 'If'
                            (([("Εἰ", None), ("σὺ", None), ("εἶ", YOU_ARE), ("ὁ", None), ("Χριστός", CHRIST)],
                              [("σὺ", None), ("εἶ", YOU_ARE), ("ὁ", None), ("Χριστός", CHRIST)]), 0)):
            r = self.rel(*readings)
            self.assert_same_function_words_differ(r)
            self.assertEqual([x["spelling_resolved"] for x in r["readings"]], [[], []], readings)
            self.assertEqual([x["lemma_counts"][YOU_ARE] for x in r["readings"]], [1, 1], readings)
            self.assertIn(readings[k][0][0] if readings[k][0][1] is None else readings[k][-1][0],
                          r["readings"][k]["unresolved"], readings)
            self.assertEqual([x["unresolved_content"] for x in r["readings"]], [[], []], readings)

    def test_function_form_and_content_homograph_in_one_reading(self):
        """Both εἰ and εἶ unresolved in one reading, εἶ resolved in the other: the content form takes the lemma
        first, so the function form stays a function word, whatever the token order."""
        for toks in ([("εἰ", None), ("εἶ", None)], [("εἶ", None), ("εἰ", None)]):
            r = self.rel([("εἶ", YOU_ARE)], toks)
            self.assert_same_function_words_differ(r)
            self.assertEqual(r["readings"][1]["spelling_resolved"],
                             [{"token": "εἶ", "lemma_id": YOU_ARE, "from_reading": 0}], toks)
            self.assertEqual((r["readings"][1]["lemma_counts"], r["readings"][1]["unresolved"]),
                             ({YOU_ARE: 1}, ["εἰ"]), toks)

    def test_a_lone_function_form_still_takes_the_homograph_lemma(self):
        """The documented same-spelling rule for a function form with a content word's letters in another
        reading (accents editorial: ``ην`` / ``ἦν``, ``ἠ`` / ``ᾖ``) is kept: here ``ει`` is the only candidate.
        Round 4: the proclitic ``εἰ``, written with its breathing and no accent, is 'if' and does not borrow
        (``test_the_proclitic_does_not_borrow``); the unaccented transcription ``ει`` still does."""
        r = self.rel([("ει", None)], [("εἶ", YOU_ARE)])
        self.assertEqual((r["relation"], r["function_words_differ"]), (C.LEX_SAME, False))
        self.assertEqual(r["readings"][0]["spelling_resolved"],
                         [{"token": "ει", "lemma_id": YOU_ARE, "from_reading": 1}])
        r = self.rel([("εἰ", None)], [("εἶ", YOU_ARE)])
        self.assertEqual((r["relation"], r["readings"][0]["spelling_resolved"]), (C.LEX_UNDETERMINED, []))
        # an accent the editor wrote that differs from the content word's is evidence (review of 5 Dec 2026):
        # ἤ / ἢ ('or', acute) is not ᾖ (circumflex), εἴ (before an enclitic) is not εἶ: at most the same letters
        for fw, cw, lid in (("ἤ", "ᾖ", BE), ("ἢ", "ᾖ", BE), ("εἴ", "εἶ", YOU_ARE)):
            r = self.rel([(fw, None)], [(cw, lid)])
            self.assertEqual((r["relation"], r["difference_confirmed"], r["readings"][0]["spelling_resolved"]),
                             (C.LEX_UNDETERMINED, None, []), fw)
            self.assertEqual(r["orthographic_pairs"], [{"reading": 1, "token": cw, "lemma_id": lid, "other_reading": 0,
                                                        "other_token": fw, "basis": "same_letters"}], fw)
        # no accent (a proclitic, a transcription with a breathing only) is no evidence: ἠ / ᾖ, ἦ / ᾖ stay 'same'
        for fw in ("ἠ", "ἦ", "η"):
            self.assertEqual(self.rel([(fw, None)], [("ᾖ", BE)])["relation"], C.LEX_SAME, fw)
        # two unaccented ει against εἰ ... εἶ: one is 'you are', the other stays 'if'
        r = self.rel([("εἰ", None), ("σὺ", None), ("οὐκ", 70), ("εἶ", YOU_ARE)],
                     [("ει", None), ("συ", None), ("ουκ", 70), ("ει", None)])
        self.assertEqual((r["relation"], r["function_words_differ"]), (C.LEX_SAME, False))
        self.assertEqual([x["lemma_counts"] for x in r["readings"]], [{YOU_ARE: 1, 70: 1}, {YOU_ARE: 1, 70: 1}])
        self.assertEqual([len(x["spelling_resolved"]) for x in r["readings"]], [0, 1])

    def test_the_bound_does_not_depend_on_the_order_of_the_readings(self):
        """Function-word forms are bounded by the CONTENT counts of the other readings, so three readings give
        the same per-reading result in every order."""
        readings = {"a": [("ει", None), ("ει", None)], "b": [("εἶ", YOU_ARE), ("ει", None)],
                    "c": [("εἶ", YOU_ARE), ("εἶ", YOU_ARE)]}
        seen = set()
        for order in itertools.permutations("abc"):
            r = self.rel(*[readings[k] for k in order])
            seen.add(tuple(sorted((k, json.dumps(x["lemma_counts"]), tuple(x["unresolved"]))
                                  for k, x in zip(order, r["readings"]))))
            self.assertEqual(r["relation"], C.LEX_SAME, order)
        self.assertEqual(len(seen), 1)

    def test_owner_case_2_no_lemma_from_the_tokens_own_reading(self):
        """``ᾔδει Ἤδει`` against ``γῆ``: Ἤδει has the spelling of ᾔδει, but only in its OWN reading, so it takes no
        lemma: no repeated count for that lemma; it stays unresolved content."""
        r = self.rel([("ᾔδει", KNEW), ("Ἤδει", None)], [("γῆ", EARTH)])
        self.assertEqual((r["relation"], r["difference_confirmed"], r["function_words_differ"],
                          r["orthographic_pairs"]), (C.LEX_DIFFERENT, True, False, []))
        self.assertEqual(self.reading(r, 0), self.plain([KNEW], {KNEW: 1}, ["Ἤδει"], ["Ἤδει"]))
        self.assertEqual(self.reading(r, 1), self.plain([EARTH], {EARTH: 1}))
        self.assertNotIn("more often", r["reason"])
        for readings in (([("γῆ", EARTH)], [("ᾔδει", KNEW), ("Ἤδει", None)]),
                         ([("Ἤδει", None), ("ᾔδει", KNEW)], [("γῆ", EARTH)])):
            r = self.rel(*readings)
            self.assertEqual([x["spelling_resolved"] for x in r["readings"]], [[], []], readings)
            self.assertEqual(sorted(c for x in r["readings"] for c in x["lemma_counts"].values()), [1, 1], readings)
        # from another reading it may, but not past the count that reading has: its own reading already has ᾔδει
        # once, as the other reading does, so Ἤδει stays unresolved content (it may repeat ᾔδει or be another
        # word): 'undetermined', not a confirmed repeat (review of 5 Dec 2026; round 1 asserted a repeat here)
        r = self.rel([("ᾔδει", KNEW), ("Ἤδει", None)], [("ᾔδει", KNEW)])
        self.assertEqual(self.reading(r, 0), self.plain([KNEW], {KNEW: 1}, ["Ἤδει"], ["Ἤδει"]))
        self.assertEqual((r["relation"], r["undetermined_tokens"]),
                         (C.LEX_UNDETERMINED, [{"reading": 0, "tokens": ["Ἤδει"]}]))
        # where the other reading has it twice, the second is lent: then the word really is there twice in both
        r = self.rel([("ᾔδει", KNEW), ("Ἤδει", None)], [("ᾔδει", KNEW), ("ᾔδει", KNEW)])
        self.assertEqual(r["readings"][0]["spelling_resolved"], [{"token": "Ἤδει", "lemma_id": KNEW,
                                                                   "from_reading": 1}])
        self.assertEqual((r["relation"], r["readings"][0]["lemma_counts"]), (C.LEX_SAME, {KNEW: 2}))

    def test_content_homograph_in_its_own_reading_is_not_a_repeat(self):
        """Review of 5 Dec 2026: ``ὄρος ὅρος`` against ``ὄρος``.  ὅρος ('boundary') has the bare spelling of ὄρος
        ('mountain'), which its own reading already has as often as the other reading: it takes no lemma and
        stays unresolved content, so the unit is 'undetermined', not a repeated 'mountain'; in every order."""
        MOUNTAIN = 40
        for readings, k in ((([("ὄρος", MOUNTAIN), ("ὅρος", None)], [("ὄρος", MOUNTAIN)]), 0),
                            (([("ὅρος", None), ("ὄρος", MOUNTAIN)], [("ὄρος", MOUNTAIN)]), 0),
                            (([("ὄρος", MOUNTAIN)], [("ὄρος", MOUNTAIN), ("ὅρος", None)]), 1)):
            r = self.rel(*readings)
            self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_UNDETERMINED, None), readings)
            self.assertNotIn("more often", r["reason"])
            self.assertEqual([x["lemma_counts"] for x in r["readings"]], [{MOUNTAIN: 1}, {MOUNTAIN: 1}], readings)
            self.assertEqual([x["spelling_resolved"] for x in r["readings"]], [[], []], readings)
            self.assertEqual(r["readings"][k]["unresolved_content"], ["ὅρος"], readings)
        # against a reading that lacks the lemma: unresolved, so the difference is not confirmed
        r = self.rel([("ὄρος", MOUNTAIN), ("ὅρος", None)], [("ὄρος", MOUNTAIN), ("γῆ", EARTH)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, False))
        # a reading that does not have the spelling yet still takes the lemma (owner case 3)
        r = self.rel([("ὄρος", MOUNTAIN)], [("ὅρος", None)])
        self.assertEqual((r["relation"], r["readings"][1]["spelling_resolved"]),
                         (C.LEX_SAME, [{"token": "ὅρος", "lemma_id": MOUNTAIN, "from_reading": 0}]))

    def test_owner_case_3_cross_reading_propagation_stays(self):
        r = self.rel([("λόγος", LOGOS)], [("Λόγος", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"], r["function_words_differ"]),
                         (C.LEX_SAME, None, False))
        self.assertEqual(self.reading(r, 0), self.plain([LOGOS], {LOGOS: 1}))
        self.assertEqual(self.reading(r, 1), self.plain([LOGOS], {LOGOS: 1}, spelled=[
            {"token": "Λόγος", "lemma_id": LOGOS, "from_reading": 0}]))
        r = self.rel([("Λόγος", None)], [("λόγος", LOGOS)])
        self.assertEqual((r["relation"], r["readings"][0]["spelling_resolved"]),
                         (C.LEX_SAME, [{"token": "Λόγος", "lemma_id": LOGOS, "from_reading": 1}]))


class _FakeLemmatizer:
    def __init__(self, ids):
        self.ids = ids

    def resolve(self, lang, token):
        return self.ids.get(L.greek_bare(token))


def _fake_apparatus(unit, ids, names, slug="john"):
    """``compare._apparatus`` on one synthetic unit with a stub lemmatizer and pack (no bridge needed: the
    Hebrew and Latin lemma sets are 'not available')."""
    pack = SimpleNamespace(lang=lambda lang: SimpleNamespace(
        lemma=lambda i: SimpleNamespace(id=i, lemma=names.get(i, "?"), gloss="", pos="N")))
    ctx = SimpleNamespace(include_nt_apparatus=True, lemmatizer=_FakeLemmatizer(ids), open_only=False, pack=pack)
    na = {"lemma_scope": C.SCOPE_UNAVAILABLE, "lemma_scope_reason": "synthetic", "reason": "synthetic"}
    views = {"greek": {"text_scope": "verse", "reason": "ok"}, "hebrew": na, "latin": na}
    look = SimpleNamespace(status=C.PRESENT, record=SimpleNamespace(apparatus=[unit]), chapter=6, verse=34)
    with mock.patch.object(C, "_allowed_sigla", return_value=(set(), set(), {})):
        return C._apparatus(ctx, slug, views, SimpleNamespace(lookups=[look]), {"hebrew": set(), "latin": set()})


class ExpansionReadingTests(unittest.TestCase):
    """A reading 'raw (= expansion)' is one reading: its words count once, in the expansion (review of 5 Dec
    2026, John 6:34 shape)."""

    def test_reading_for_compare(self):
        for text, want in (("χυ̅ ιυ̅ (= χριστοῦ ἰησοῦ)", "χριστοῦ ἰησοῦ"), ("ΑΒ γδ (= αβ γδ)", "αβ γδ"),
                           ("ΑΒ γδ (= αβ (γδ))", "αβ (γδ)"), ("ΑΒ (ΑΓ)", "ΑΒ (ΑΓ)"), ("(διάψαλμα).", "(διάψαλμα)."),
                           ("αβ(??)", "αβ(??)"), ("om.", "om."), ("", ""), (None, "")):
            self.assertEqual(L.reading_for_compare(text), want, text)
        for text in ("χυ̅ ιυ̅ (= χριστοῦ ἰησοῦ)", "ΑΒ γδ (= αβ γδ)", "ΑΒ (ΑΓ)", "om."):
            self.assertEqual(L.reading_for_compare(text), E.reading_for_compare(text), text)

    def test_abbreviated_reading_is_not_a_repeated_word(self):
        unit = {"lemma": "Κύριε πάντοτε", "lemma_witnesses": ["Wit-A"], "slot_index": 1, "word_index": 1,
                "variants": [{"reading": "παντοτε κε̅ (= παντοτε κύριε)", "witnesses": ["Wit-B"]}]}
        ap = _fake_apparatus(unit, {"κυριε": 1, "παντοτε": 2}, {1: "κύριος", 2: "πάντοτε"})
        u, = ap["units"]
        self.assertEqual((u["lexical_relation"], u["difference_confirmed"]), (C.LEX_SAME, None))
        self.assertEqual([r["lemma_ids"] for r in u["readings"]], [[1, 2], [1, 2]])
        self.assertEqual([r["repeated_lemmas"] for r in u["readings"]], [[], []])
        self.assertEqual(u["readings"][1]["reading"], "παντοτε κε̅ (= παντοτε κύριε)")     # reported verbatim
        unit = {"lemma": "αβ γδ", "lemma_witnesses": ["Wit-A"], "slot_index": 2, "word_index": 2,
                "variants": [{"reading": "ΑΒ γδ (= αβ γδ)", "witnesses": ["Wit-B"]}]}
        u, = _fake_apparatus(unit, {"αβ": 1, "γδ": 2}, {1: "αβ", 2: "γδ"})["units"]
        self.assertEqual(u["lexical_relation"], C.LEX_SAME)
        # a real repeat in the expansion is still one
        unit["variants"] = [{"reading": "ΑΒ γδ γδ (= αβ γδ γδ)", "witnesses": ["Wit-B"]}]
        u, = _fake_apparatus(unit, {"αβ": 1, "γδ": 2}, {1: "αβ", 2: "γδ"})["units"]
        self.assertEqual((u["lexical_relation"], u["readings"][1]["repeated_lemmas"]),
                         (C.LEX_DIFFERENT, [{"lemma": "γδ", "count": 2}]))


class ApparatusPairBasisTests(unittest.TestCase):
    def test_the_unit_reports_each_pair_with_its_basis(self):
        """Review of 5 Dec 2026, round 4: an apparatus unit's ``orthographic_pairs`` carry their ``basis``, and the
        field contract of ``test_trilingual_compare.check_apparatus_invariants`` holds for the new bases (a word
        division, a lone preposition) as for the others."""
        import test_trilingual_compare as cmp_tests        # light: its sandbox is one empty temporary folder
        atexit.register(shutil.rmtree, cmp_tests._SANDBOX, True)
        ids = {"πρωτον": 1, "ενα": 2, "προφασει": 3, "ιεσσαι": 4, "εν": 5}
        names = {1: "πρῶτος", 2: "εἷς", 3: "πρόφασις", 4: "Ἰεσσαί", 5: "ἐν"}
        for lemma, reading, basis in (("πρῶτον", "προ τον", "word_division"), ("ἕνα", "ανα", "near_spelling"),
                                      ("προφάσει", "προ", "near_spelling"), ("Ἰεσσαὶ", "ιεσσε", "orthographic_key")):
            unit = {"lemma": lemma, "lemma_witnesses": ["Wit-A"], "slot_index": 1, "word_index": 1,
                    "variants": [{"reading": reading, "witnesses": ["Wit-B"]}]}
            ids_here = dict(ids, **({"ιεσσε": None} if basis == "orthographic_key" else {}))
            ap = _fake_apparatus(unit, ids_here, names, slug="luke")
            cmp_tests.check_apparatus_invariants(self, ap, (lemma,))
            u, = ap["units"]
            self.assertEqual((u["lexical_relation"], u["difference_confirmed"]), (C.LEX_UNDETERMINED, None), lemma)
            self.assertEqual([(x["token"], x["other_token"], x["basis"]) for x in u["orthographic_pairs"]],
                             [(lemma, reading, basis)], lemma)


def _cli(argv):
    """``cli.main(argv)`` in-process with the CTS_TRILINGUAL_* variables masked; (code, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("CTS_TRILINGUAL_")}
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = CLI.main([str(a) for a in argv])
    finally:
        os.environ.update(saved)
    return code, err.getvalue()


CORRECTED = "Grc-Ear-Corrected"            # synthetic marker: the corrected headword of Greek lemma 2


class LemmatizerPackPayloadCacheTests(unittest.TestCase):
    """Owner's cache check of 5 Dec 2026: the lemmatizer cache fingerprint holds the pack files' DECOMPRESSED
    payload digests (as ``bridge.source_info`` does), so a Greek headword corrected in both pack files under a
    byte-identical manifest retrains a warm cache to exactly the cold result; line endings and gzip bytes still
    do not matter."""

    class World(_cli_tests.World):
        pass

    @classmethod
    def setUpClass(cls):
        with mock.patch.object(_cli_tests, "_SANDBOX", _SANDBOX):
            cls.World.build()

    def setUp(self):
        # the world holds Psalms only: train the lemmatizer and learn the bridge on that book alone (the other
        # books have no text in it), which keeps each training to a fraction of a second
        psalms = [b for b in L.all_books() if b.slug == "psalms"]
        for patch in (mock.patch.object(L, "all_books", return_value=psalms),
                      mock.patch.object(B, "pair_books", return_value=["psalms"])):
            patch.start()
            self.addCleanup(patch.stop)

    def fresh_pack(self, name):
        pk = Path(tempfile.mkdtemp(prefix=name + "_", dir=_SANDBOX)) / "pack"
        shutil.copytree(self.World.pack, pk)
        return pk

    @staticmethod
    def correct_headword(pk):
        """Correct the headword of Greek lemma 2 in the main and the -lex file; manifest.json is not touched."""
        man = (pk / "manifest.json").read_bytes()
        for name in ("saints-concordance-grc.json.gz", "saints-concordance-grc-lex.json.gz"):
            p = pk / name
            st = p.stat()
            d = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
            (lem,) = [x for x in d["lemmas"] if x[0] == 2]
            lem[2] = CORRECTED
            p.write_bytes(gzip.compress(json.dumps(d, ensure_ascii=False).encode("utf-8"), mtime=0))
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))     # past a coarse file clock
        assert (pk / "manifest.json").read_bytes() == man

    def build(self, pk, cache):
        return L.Lemmatizer.build_or_load(ExportsReader(self.World.exports), ConcordancePack(pk), cache)

    def test_corrected_headword_retrains_the_warm_cache(self):
        pk = self.fresh_pack("corrected")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        before = self.build(pk, cache)
        key = L.greek_accented(CORRECTED)
        self.assertNotIn(key, before.headwords["greek"]["accented"])
        sha = hashlib.sha256(cache.read_bytes()).hexdigest()
        self.correct_headword(pk)
        with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
            warm = self.build(pk, cache)
            self.assertTrue(tr.called, "a cache trained on the uncorrected pack was reused")
        cold = self.build(pk, None)
        self.assertEqual(warm.to_dict(), cold.to_dict())
        self.assertEqual(warm.headwords["greek"]["accented"][key], [2])
        self.assertNotIn(L.greek_accented("grc-ear"), warm.headwords["greek"]["accented"])
        for token in (CORRECTED, "Grc-Ear", "Grc-Body"):
            self.assertEqual(warm.resolve_detail("greek", token), cold.resolve_detail("greek", token), token)
        self.assertEqual(warm.resolve("greek", CORRECTED), 2)
        self.assertNotEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), sha)          # rewritten
        self.assertEqual(L.Lemmatizer.load(cache).to_dict(), cold.to_dict())
        fp_before, fp_after = before.fingerprint, warm.fingerprint
        self.assertEqual(fp_before["pack_manifest_sha256"], fp_after["pack_manifest_sha256"])
        self.assertNotEqual(fp_before["pack_files"]["saints-concordance-grc.json.gz"],
                            fp_after["pack_files"]["saints-concordance-grc.json.gz"])
        self.assertEqual(fp_before["pack_files"]["saints-concordance-heb.json.gz"],
                         fp_after["pack_files"]["saints-concordance-heb.json.gz"])
        # a further warm build reuses the rebuilt cache
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            self.assertEqual(self.build(pk, cache).to_dict(), cold.to_dict())

    @staticmethod
    def gzip_of_size(payload, size):
        """A gzip member of exactly ``size`` bytes holding ``payload``: the header gets a comment (FCOMMENT) of
        spaces that pads it, so a corrected file can keep the old file's size."""
        raw = gzip.compress(payload, mtime=0)
        pad = size - len(raw) - 1
        assert pad >= 0 and raw[3] == 0, (size, len(raw))
        out = raw[:3] + bytes([0x10]) + raw[4:10] + b" " * pad + b"\0" + raw[10:]
        assert len(out) == size and gzip.decompress(out) == payload
        return out

    def test_same_size_and_mtime_correction_in_one_process(self):
        """Review of 5 Dec 2026: in ONE process, a pack file corrected in place with the same size and an
        unchanged mtime (a 2-second file clock, or a copy that keeps file times) must still retrain: the
        fingerprint reads the payloads afresh instead of a digest cached by path, mtime and size."""
        pk = self.fresh_pack("same_size")
        names = ("saints-concordance-grc.json.gz", "saints-concordance-grc-lex.json.gz")
        sizes = {}
        for name in names:                                  # padded, so the corrected file can match the size
            p = pk / name
            payload = gzip.decompress(p.read_bytes())
            sizes[name] = len(gzip.compress(payload, mtime=0)) + 256
            p.write_bytes(self.gzip_of_size(payload, sizes[name]))
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        before = self.build(pk, cache)
        B.source_info(ConcordancePack(pk))                  # the per-process digest cache now holds these files
        stats = {name: os.stat(pk / name) for name in names}
        for name in names:
            p = pk / name
            d = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
            (lem,) = [x for x in d["lemmas"] if x[0] == 2]
            lem[2] = CORRECTED
            p.write_bytes(self.gzip_of_size(json.dumps(d, ensure_ascii=False).encode("utf-8"), sizes[name]))
            os.utime(p, ns=(stats[name].st_atime_ns, stats[name].st_mtime_ns))
            st = os.stat(p)
            if (st.st_size, st.st_mtime_ns) != (stats[name].st_size, stats[name].st_mtime_ns):
                self.skipTest("this file system cannot restore the size and mtime")
        with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
            warm = self.build(pk, cache)
            self.assertTrue(tr.called, "a cache trained on the uncorrected pack was reused")
        cold = self.build(pk, None)
        self.assertEqual(warm.to_dict(), cold.to_dict())
        self.assertEqual(warm.resolve("greek", CORRECTED), 2)
        self.assertNotEqual(before.fingerprint["pack_files"], warm.fingerprint["pack_files"])
        for name in names:
            self.assertEqual(warm.fingerprint["pack_files"][name],
                             hashlib.sha256(gzip.decompress((pk / name).read_bytes())).hexdigest(), name)

    def test_cache_status_says_loaded_or_rebuilt(self):
        """``Lemmatizer.cache_status`` after ``build_or_load`` (review of 5 Dec 2026): ``built`` / ``loaded`` /
        ``built_no_cache``, and ``built_not_saved`` when the new cache cannot be written (a file held open on
        Windows): the old file stays on disk unchanged, so its sha256 alone would wrongly say 'reused'."""
        pk = self.fresh_pack("status")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        self.assertEqual(self.build(pk, cache).cache_status, L.CACHE_BUILT)
        self.assertEqual(self.build(pk, cache).cache_status, L.CACHE_LOADED)
        self.assertEqual(self.build(pk, None).cache_status, L.CACHE_BUILT_NO_CACHE)
        sha = hashlib.sha256(cache.read_bytes()).hexdigest()
        self.correct_headword(pk)
        with mock.patch.object(L.Lemmatizer, "save", side_effect=PermissionError("in use")):
            model = self.build(pk, cache)
        self.assertEqual(model.cache_status, L.CACHE_BUILT_NOT_SAVED)
        self.assertEqual(model.resolve("greek", CORRECTED), 2)
        self.assertEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), sha)      # the stale file is still there
        self.assertEqual(self.build(pk, cache).cache_status, L.CACHE_BUILT)
        self.assertEqual(self.build(pk, cache).cache_status, L.CACHE_LOADED)
        self.assertNotIn("cache_status", L.Lemmatizer.load(cache).to_dict())
        self.assertIsNone(L.Lemmatizer.load(cache).cache_status)

    def test_an_unreadable_cache_is_rebuilt_like_a_cold_one(self):
        """Cross-stream item L-C1 (stats-cache review of 5 Dec 2026): a cache that cannot be read -- a corrupt
        deflate stream (``zlib.error``), JSON nested too deeply (``RecursionError``), a payload of the wrong shape
        (``AttributeError`` / ``TypeError``) -- is retrained and rewritten byte-equal to a cold cache."""
        pk = self.fresh_pack("unreadable")
        good_path = pk.parent / "cold" / "lemmatizer.json.gz"
        cold = self.build(pk, good_path)
        good = good_path.read_bytes()
        shaped = lambda d: gzip.compress(json.dumps(d).encode("utf-8"), mtime=0)
        bad = {"corrupt deflate": good[:10] + bytes([0x07]) + good[11:],       # deflate block type 3 (reserved)
               "nested too deeply": gzip.compress(b"[" * 200000 + b"]" * 200000, mtime=0),
               "a list": shaped([1, 2]),
               "tables of the wrong type": shaped({"schema": L.SCHEMA, "tables": 5}),
               "fingerprint of the wrong type": shaped({"schema": L.SCHEMA, "fingerprint": [1, 2]})}
        for name, data in bad.items():
            with self.subTest(name):
                cache = Path(tempfile.mkdtemp(dir=pk.parent)) / "lemmatizer.json.gz"
                cache.write_bytes(data)
                model = self.build(pk, cache)
                self.assertEqual(model.cache_status, L.CACHE_BUILT)
                self.assertEqual(model.to_dict(), cold.to_dict())
                self.assertEqual(cache.read_bytes(), good)

    def test_a_cache_with_malformed_entries_is_rebuilt(self):
        """Review of 5 Dec 2026: a cache whose fingerprint matches but whose table entries or headword ids have
        the wrong shape (an edited cache: random damage fails the gzip check) was reused and then failed in
        ``resolve`` (TypeError / ValueError / IndexError).  ``from_dict`` now checks every entry, so it is
        retrained and rewritten byte-equal to a cold cache."""
        pk = self.fresh_pack("malformed")
        good_path = pk.parent / "cold" / "lemmatizer.json.gz"
        cold = self.build(pk, good_path)
        good = good_path.read_bytes()
        # the world's trained forms are Latin; its Greek has headwords only
        lang, level = next((lg, lv) for lg, levels in cold.tables.items() for lv, t in levels.items() if t)
        form = sorted(cold.tables[lang][level])[0]
        head = sorted(cold.headwords["greek"]["accented"])[0]

        def edited(change):
            d = json.loads(json.dumps(cold.to_dict(), ensure_ascii=False))
            change(d)
            return gzip.compress(json.dumps(d, ensure_ascii=False).encode("utf-8"), mtime=0)

        def put(path, value):
            def change(d):
                *keys, last = path
                for k in keys:
                    d = d[k]
                d[last] = value
            return change

        bad = {"entry a number": put(("tables", lang, level, form), 5),
               "entry with a text lemma id": put(("tables", lang, level, form), ["x", 1.0, 1, "prefix"]),
               "entry too short": put(("tables", lang, level, form), [1]),
               "entry with a bool lemma id": put(("tables", lang, level, form), [True, 1.0, 1, "prefix"]),
               "headword ids not ints": put(("headwords", "greek", "accented", head), ["a"]),
               "an unknown level": put(("tables", "greek", "klingon"), {}),
               "an unknown language": put(("tables", "klingon"), {"accented": {}}),
               "params a list": put(("params",), [1, 2]),
               "stats a number": put(("stats",), 5)}
        for name, change in bad.items():
            with self.subTest(name):
                cache = Path(tempfile.mkdtemp(dir=pk.parent)) / "lemmatizer.json.gz"
                cache.write_bytes(edited(change))
                with self.assertRaises(ValueError):
                    L.Lemmatizer.load(cache)
                model = self.build(pk, cache)
                self.assertEqual(model.cache_status, L.CACHE_BUILT)
                self.assertEqual(model.to_dict(), cold.to_dict())
                self.assertEqual(cache.read_bytes(), good)
                self.assertEqual(model.resolve_detail(lang, form), cold.resolve_detail(lang, form))
        # the unedited cache passes the check and is reused
        self.assertEqual(L.Lemmatizer.load(good_path).to_dict(), cold.to_dict())
        self.assertEqual(self.build(pk, good_path).cache_status, L.CACHE_LOADED)

    def test_a_cache_that_lost_tables_or_headwords_is_rebuilt(self):
        """Review of 5 Dec 2026, round 4: ``tables`` or ``headwords`` empty (``{}``), null, a list or missing, or a
        language, a level or an entry dropped from them, or the training stats removed: the cache is not reused
        as an empty or smaller model (it was: cache_status 'loaded', and the language resolved nothing) but
        retrained and rewritten byte-equal to a cold cache (``from_dict`` and ``_covers``)."""
        pk = self.fresh_pack("lost_tables")
        good_path = pk.parent / "cold" / "lemmatizer.json.gz"
        cold = self.build(pk, good_path)
        good = good_path.read_bytes()
        lang, level = next((lg, lv) for lg, levels in cold.tables.items() for lv, t in levels.items() if t)
        form = sorted(cold.tables[lang][level])[0]
        self.assertEqual(set(cold.tables), set(cold.headwords))
        self.assertGreater(len(cold.tables), 1)
        other = sorted(set(cold.tables) - {lang})[0]

        def drop(*path):
            def change(d):
                *keys, last = path
                for k in keys:
                    d = d[k]
                del d[last]
            return change

        def put(key, value):
            return lambda d: d.__setitem__(key, value)

        bad = {"tables {}": put("tables", {}), "headwords {}": put("headwords", {}),
               "tables null": put("tables", None), "tables a list": put("tables", []),
               "tables missing": drop("tables"), "headwords missing": drop("headwords"),
               "a language dropped from tables": drop("tables", other),
               "a language dropped from headwords": drop("headwords", other),
               "a language dropped from both": lambda d: (drop("tables", other)(d), drop("headwords", other)(d)),
               "a level dropped": drop("tables", lang, level),
               "a headword level dropped": drop("headwords", lang, sorted(cold.headwords[lang])[0]),
               "an entry dropped": drop("tables", lang, level, form),
               "the stats removed": drop("stats"),
               "a language's stats removed": drop("stats", lang)}
        for name, change in bad.items():
            with self.subTest(name):
                d = json.loads(json.dumps(cold.to_dict(), ensure_ascii=False))
                change(d)
                cache = Path(tempfile.mkdtemp(dir=pk.parent)) / "lemmatizer.json.gz"
                cache.write_bytes(gzip.compress(json.dumps(d, ensure_ascii=False).encode("utf-8"), mtime=0))
                with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
                    model = self.build(pk, cache)
                    self.assertTrue(tr.called, name)
                self.assertEqual(model.cache_status, L.CACHE_BUILT)
                self.assertEqual(model.to_dict(), cold.to_dict())
                self.assertEqual(cache.read_bytes(), good)
                self.assertEqual(model.resolve_detail(lang, form), cold.resolve_detail(lang, form))
        for name in ("tables {}", "tables null", "tables missing", "headwords missing"):
            d = json.loads(json.dumps(cold.to_dict(), ensure_ascii=False))
            bad[name](d)
            if name == "tables {}":
                self.assertEqual(L.Lemmatizer.from_dict(d).tables, {})     # an object: _covers refuses it
            else:
                with self.assertRaises(ValueError):
                    L.Lemmatizer.from_dict(d)
        self.assertEqual(self.build(pk, good_path).cache_status, L.CACHE_LOADED)  # the whole cache is reused

    def test_an_unreadable_pack_file_is_recorded_not_raised(self):
        """Review of 5 Dec 2026, round 4: a pack file with a corrupt deflate block (``zlib.error``) is recorded in
        the fingerprint as ``unreadable:error``; it does not stop a lemmatizer that does not read it (english's
        Greek lemmatizer: a corrupt Latin -lex file made it 'unavailable').  Repairing the file changes the
        digest, so the cache is retrained."""
        pk = self.fresh_pack("corrupt_pack_file")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        cold = L.Lemmatizer.build_or_load(ExportsReader(self.World.exports), ConcordancePack(pk), None, langs=["greek"])
        victim = pk / "saints-concordance-lat-lex.json.gz"
        raw = gzip.compress(gzip.decompress(victim.read_bytes()), mtime=0)   # no FNAME: deflate starts at 10
        victim.write_bytes(raw[:10] + bytes([0x07]) + raw[11:])     # block type 3 (reserved)
        with self.assertRaises(Exception):
            gzip.decompress(victim.read_bytes())
        digests = L._pack_payload_digests(pk)
        self.assertEqual(digests["saints-concordance-lat-lex.json.gz"], "unreadable:error")
        self.assertTrue(digests["saints-concordance-grc.json.gz"])
        model = L.Lemmatizer.build_or_load(ExportsReader(self.World.exports), ConcordancePack(pk), cache,
                                           langs=["greek"])
        self.assertEqual(model.cache_status, L.CACHE_BUILT)
        self.assertEqual((model.tables, model.headwords), (cold.tables, cold.headwords))
        self.assertEqual(model.fingerprint["pack_files"]["saints-concordance-lat-lex.json.gz"], "unreadable:error")
        again = L.Lemmatizer.build_or_load(ExportsReader(self.World.exports), ConcordancePack(pk), cache,
                                           langs=["greek"])
        self.assertEqual(again.cache_status, L.CACHE_LOADED)
        victim.write_bytes(raw)
        repaired = L.Lemmatizer.build_or_load(ExportsReader(self.World.exports), ConcordancePack(pk), cache,
                                              langs=["greek"])
        self.assertEqual(repaired.cache_status, L.CACHE_BUILT)
        self.assertEqual(repaired.to_dict(), cold.to_dict())

    def test_a_pack_corrected_during_training_retrains_the_next_run(self):
        """Review of 5 Dec 2026, round 4: the fingerprint is taken BEFORE training.  A pack corrected on disk while
        a run trains (simulated: the correction is written when training reads its first verses, after the run
        loaded the pack) gave a cache that recorded the corrected files' digests with tables of the old payload,
        reused by every later run; now the cache records what the training read, so the next run retrains."""
        pk = self.fresh_pack("midrun")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        pack = ConcordancePack(pk)
        orig, done = L.training_verses, []

        def training_verses(*a, **k):
            if not done:
                self.correct_headword(pk)
                done.append(True)
            return orig(*a, **k)

        with mock.patch.object(L, "training_verses", training_verses):
            first = L.Lemmatizer.build_or_load(ExportsReader(self.World.exports), pack, cache)
        self.assertTrue(done)
        key = L.greek_accented(CORRECTED)
        self.assertNotIn(key, first.headwords["greek"]["accented"])          # trained on the pack it had loaded
        with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
            warm = self.build(pk, cache)
            self.assertTrue(tr.called, "a cache trained on the uncorrected pack was reused")
        cold = self.build(pk, None)
        self.assertEqual(warm.to_dict(), cold.to_dict())
        self.assertIn(key, warm.headwords["greek"]["accented"])

    def test_a_stale_pack_object_is_not_cached_as_current(self):
        """Review of 5 Dec 2026, round 4: a ``ConcordancePack`` parses its files when it is made.  One kept by a
        long-lived caller across a correction on disk trains on the old payload; the fingerprint's ``pack_data``
        (the pack data as the object holds it) records that, so a later run with a fresh pack object retrains
        instead of reusing old tables under the new files' digests."""
        pk = self.fresh_pack("stale_object")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        reader = ExportsReader(self.World.exports)
        pack = ConcordancePack(pk)
        first = L.Lemmatizer.build_or_load(reader, pack, cache)
        self.correct_headword(pk)
        stale = L.Lemmatizer.build_or_load(reader, pack, cache)              # the same object, loaded before
        key = L.greek_accented(CORRECTED)
        self.assertNotIn(key, stale.headwords["greek"]["accented"])
        self.assertEqual(stale.fingerprint["pack_data"], first.fingerprint["pack_data"])
        self.assertNotEqual(stale.fingerprint["pack_files"], first.fingerprint["pack_files"])
        with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
            warm = self.build(pk, cache)
            self.assertTrue(tr.called, "tables of a stale pack object were reused")
        cold = self.build(pk, None)
        self.assertEqual(warm.to_dict(), cold.to_dict())
        self.assertIn(key, warm.headwords["greek"]["accented"])
        self.assertNotEqual(warm.fingerprint["pack_data"]["greek"], first.fingerprint["pack_data"]["greek"])
        self.assertEqual(warm.fingerprint["pack_data"]["hebrew"], first.fingerprint["pack_data"]["hebrew"])

    def test_a_reused_cache_carries_the_current_fingerprint(self):
        """Cross-stream item L-C2 (stats-cache review of 5 Dec 2026): a cache written before ``pack_rights``
        existed matches an all-open pack (``same_cache_source`` ignores trivial rights) and is reused, but the
        reused model carries the fingerprint a fresh training records, so a warm run equals a cold one."""
        pk = self.fresh_pack("old_fingerprint")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        built = self.build(pk, cache)
        self.assertIn("pack_rights", built.fingerprint)
        old = json.loads(json.dumps(built.to_dict(), ensure_ascii=False))
        del old["fingerprint"]["pack_rights"]
        L.write_cache_bytes(cache, json.dumps(old, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            warm = self.build(pk, cache)
        self.assertEqual(warm.cache_status, L.CACHE_LOADED)
        self.assertNotIn("pack_rights", L.Lemmatizer.load(cache).fingerprint)      # the file is left as it was
        self.assertEqual(warm.fingerprint, built.fingerprint)
        self.assertEqual(warm.to_dict(), built.to_dict())

    def test_a_cache_whose_headword_index_differs_from_the_pack_is_rebuilt(self):
        """Round 5 (review of 6 Dec 2026): a cache whose headword index lost an entry or a whole level, names other
        ids or holds an extra key, with its fingerprint, tables and stats intact, was reused (cache_status
        'loaded'; with the level emptied ``Grc-Ear`` resolved to None, 2 cold).  The headword index is the
        pack's, so a cached one must equal it (``_covers``); else the cache is retrained and rewritten byte-equal
        to a cold one."""
        pk = self.fresh_pack("headword_index")
        good_path = pk.parent / "cold" / "lemmatizer.json.gz"
        cold = self.build(pk, good_path)
        good = good_path.read_bytes()
        k0 = sorted(cold.headwords["greek"]["accented"])[0]
        b0 = sorted(cold.headwords["greek"]["bare"])[0]
        self.assertEqual(cold.resolve_detail("greek", "Grc-Ear").method, "headword:accented")
        bad = {"an entry dropped": lambda h: h["greek"]["accented"].pop(k0),
               "a level emptied": lambda h: h["greek"]["accented"].clear(),
               "the ids changed": lambda h: h["greek"]["accented"].__setitem__(k0, [999999]),
               "an entry added": lambda h: h["greek"]["accented"].__setitem__("zz-synthetic-marker", [1]),
               "a fallback level changed": lambda h: h["greek"]["bare"].__setitem__(b0, [999999]),
               "another language emptied": lambda h: h["latin"]["norm"].clear()}
        for name, change in bad.items():
            with self.subTest(name):
                d = json.loads(json.dumps(cold.to_dict(), ensure_ascii=False))
                change(d["headwords"])
                cache = Path(tempfile.mkdtemp(dir=pk.parent)) / "lemmatizer.json.gz"
                cache.write_bytes(gzip.compress(json.dumps(d, ensure_ascii=False).encode("utf-8"), mtime=0))
                with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
                    model = self.build(pk, cache)
                    self.assertTrue(tr.called, name)
                self.assertEqual(model.cache_status, L.CACHE_BUILT)
                self.assertEqual(model.to_dict(), cold.to_dict())
                self.assertEqual(cache.read_bytes(), good)
                self.assertEqual(model.resolve_detail("greek", "Grc-Ear"), cold.resolve_detail("greek", "Grc-Ear"))
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            self.assertEqual(self.build(pk, good_path).cache_status, L.CACHE_LOADED)    # the good cache is reused

    def test_a_stale_folder_listing_is_fingerprinted_as_read(self):
        """Round 5 (review of 6 Dec 2026): the fingerprint lists the export files through the reader's own folder
        listing, which is cached per process (``exports._scan``), not through a fresh glob.  A long-lived process
        that listed the Latin Psalms while chapter 9 was away trains without it; its fingerprint counted the file
        all the same, so a new process reused that cache (warm != cold).  Now the fingerprint leaves the file out
        as the training did, the same process still reuses its cache, and a new process retrains to the cold
        result."""
        ex = Path(tempfile.mkdtemp(prefix="stale_listing_", dir=_SANDBOX)) / "exports"
        shutil.copytree(self.World.exports, ex)
        pk = self.fresh_pack("stale_listing")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        latin = ex / X.EXPORT_DIRS["latin"]
        (ch9,) = sorted(latin.glob("*/*/*_09_Critical_Text.json"))
        on_disk = len(list(latin.glob("*/*/*_Critical_Text.json")))
        X.clear_cache()
        self.addCleanup(X.clear_cache)
        away = ch9.with_name(ch9.name + ".away")
        ch9.rename(away)
        reader = ExportsReader(ex)
        self.assertNotEqual(reader.chapter("latin", "psalms", 9).status, PRESENT)     # listed without it
        away.rename(ch9)                                                   # the file is back (an export finished)
        stale = L.Lemmatizer.build_or_load(reader, ConcordancePack(pk), cache)
        self.assertEqual(stale.cache_status, L.CACHE_BUILT)
        self.assertEqual(stale.stats["latin"]["training_verses"], 0)
        self.assertEqual(stale.fingerprint["exports"]["latin"]["files"], on_disk - 1)
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            self.assertEqual(L.Lemmatizer.build_or_load(reader, ConcordancePack(pk), cache).cache_status,
                             L.CACHE_LOADED)                               # the same listing: reused
        X.clear_cache()                                                    # a new process lists the folder afresh
        fresh = ExportsReader(ex)
        warm = L.Lemmatizer.build_or_load(fresh, ConcordancePack(pk), cache)
        cold = L.Lemmatizer.build_or_load(fresh, ConcordancePack(pk), None)
        self.assertEqual(warm.cache_status, L.CACHE_BUILT, "a cache trained without the chapter was reused")
        self.assertGreater(cold.stats["latin"]["training_verses"], 0)
        self.assertEqual(warm.fingerprint["exports"]["latin"]["files"], on_disk)
        self.assertEqual(warm.to_dict(), cold.to_dict())

    def test_a_trained_and_a_loaded_model_serialise_alike(self):
        """Round 5 (byte identity, review of 6 Dec 2026): a model trained in this run and the same model loaded
        from its cache hold their params in one order (sorted, as the cache writes them), so a product that
        records them (``CompareContext.describe``, the English report's resolver block) has the same bytes
        either way.  Before, a trained model kept ``DEFAULT_PARAMS`` order and a loaded one the sorted order."""
        pk = self.fresh_pack("params_order")
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        trained = self.build(pk, cache)
        loaded = self.build(pk, cache)
        self.assertEqual((trained.cache_status, loaded.cache_status), (L.CACHE_BUILT, L.CACHE_LOADED))
        self.assertEqual(list(trained.params), sorted(L.DEFAULT_PARAMS))
        self.assertEqual(list(loaded.params), list(trained.params))
        self.assertEqual(list(L.Lemmatizer({}, {}).params), sorted(L.DEFAULT_PARAMS))
        rd, pack = ExportsReader(self.World.exports), ConcordancePack(pk)
        bridge = B.Bridge.build(pack)

        def recorded(model):
            ctx = C.CompareContext(rd, pack, bridge, model, keyed=[], opinions={})
            eng = E.EnglishCheckContext(rd, pack, lemmatizer=model)
            return (json.dumps(ctx.describe()["lemmatizer"], ensure_ascii=False),
                    json.dumps(eng.lemmatizer_status, ensure_ascii=False))

        self.assertEqual(recorded(trained), recorded(loaded))

    def test_line_endings_and_gzip_bytes_still_reuse_the_cache(self):
        """Negative control: a CR LF manifest and a re-compressed pack file with the same payload change no
        digest, so the cache is reused."""
        pk = self.fresh_pack("same_payload")
        text = json.dumps(json.loads((pk / "manifest.json").read_text(encoding="utf-8")), ensure_ascii=False,
                          indent=1)
        (pk / "manifest.json").write_bytes(text.encode("utf-8"))           # with line ends to convert
        cache = pk.parent / "cache" / "lemmatizer.json.gz"
        built = self.build(pk, cache)
        sha = hashlib.sha256(cache.read_bytes()).hexdigest()
        (pk / "manifest.json").write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        for name in ("saints-concordance-grc.json.gz", "saints-concordance-grc-lex.json.gz"):
            p = pk / name
            raw = p.read_bytes()
            again = gzip.compress(gzip.decompress(raw), compresslevel=1, mtime=12345)
            self.assertNotEqual(again, raw)
            p.write_bytes(again)
        self.assertIn(b"\r\n", (pk / "manifest.json").read_bytes())
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            reused = self.build(pk, cache)
        self.assertEqual(reused.to_dict(), built.to_dict())
        self.assertEqual(hashlib.sha256(cache.read_bytes()).hexdigest(), sha)

    def test_cli_reports_the_rebuilt_cache_and_matches_a_cold_run(self):
        """``bridge build`` with a cache folder: after the correction the run's lemmatizer cache is rebuilt
        (``reused`` false) and its bridge summary and cache file equal those of a cold run."""
        pk = self.fresh_pack("cli")
        base = pk.parent
        args = ["bridge", "build", "--exports-root", self.World.exports, "--pack-dir", pk, "--quiet"]

        def run(name, cache):
            code, err = _cli(args + ["--cache-dir", base / cache, "--out", base / name])
            self.assertEqual(code, 0, err)
            man = json.loads((base / name / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
            summary = json.loads((base / name / RP.BRIDGE_SUMMARY_JSON).read_text(encoding="utf-8"))
            return man["caches"]["lemmatizer"], summary["lemmatizer"]

        first, _ = run("run1", "cache")
        self.assertFalse(first["reused"])
        self.correct_headword(pk)
        warm, warm_summary = run("run2", "cache")
        self.assertFalse(warm["reused"], "the run reported a stale lemmatizer cache as reused")
        cold, cold_summary = run("run3", "cache-cold")
        self.assertEqual(warm_summary, cold_summary)
        self.assertEqual(warm["sha256"], cold["sha256"])                 # the same cache file, byte for byte
        self.assertIn(L.greek_accented(CORRECTED), L.Lemmatizer.load(base / "cache" / "lemmatizer-open.json.gz")
                      .headwords["greek"]["accented"])
        again, again_summary = run("run4", "cache")
        self.assertTrue(again["reused"])
        self.assertEqual(again_summary, cold_summary)

    def test_compare_with_an_unreadable_cache_matches_a_cold_run(self):
        """Cross-stream item L-C1 through the CLI: ``compare`` with a corrupt or too deeply nested lemmatizer
        cache exits 0, rewrites the cache byte-equal to a cold one, and writes what a cold run writes (all files
        but the run manifest)."""
        pk = self.fresh_pack("cli_unreadable")
        base = pk.parent
        args = ["compare", "--book", "psalms", "--exports-root", self.World.exports, "--pack-dir", pk, "--quiet"]

        def run(name, cache):
            code, err = _cli(args + ["--cache-dir", base / cache, "--out", base / name])
            self.assertEqual(code, 0, err)
            return {p.relative_to(base / name).as_posix():
                    gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
                    for p in sorted((base / name).rglob("*")) if p.is_file() and p.name != RP.MANIFEST_NAME}

        cold = run("cold", "cache-cold")
        good = (base / "cache-cold" / "lemmatizer-open.json.gz").read_bytes()
        for name, data in (("deflate", good[:10] + bytes([0x07]) + good[11:]),
                           ("deep", gzip.compress(b"[" * 200000 + b"]" * 200000, mtime=0))):
            with self.subTest(name):
                cache = base / ("cache-" + name)
                cache.mkdir()
                shutil.copy2(base / "cache-cold" / "bridge.json.gz", cache / "bridge.json.gz")
                (cache / "lemmatizer-open.json.gz").write_bytes(data)
                self.assertEqual(run("run-" + name, "cache-" + name), cold)
                self.assertEqual((cache / "lemmatizer-open.json.gz").read_bytes(), good)


if __name__ == "__main__":
    unittest.main()
