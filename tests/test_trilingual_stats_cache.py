"""Determinism of the statistical caches across cache states (``studio/trilingual/bridge.py``).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* partner rule: a Dice of exactly ``partner_dice_ratio`` x best counts (2/3 and 1/3 at 0.5; 7/12 and 7/40 at
  0.3, where float arithmetic misses the tie), and a Dice just below the cut does not count even when the
  4-decimal values of the cache would let it (0.15 and 38/507 at 0.5) -- review stats #0 / end-to-end #0;
* round trip: ``Bridge.load(save(b))`` and ``from_dict(to_dict(b))`` give the same links (scores recomputed
  from the stored integer counts) and the same partners as ``b``; partners never depend on the stored floats;
* stale or inconsistent caches: a stored score that does not match its counts, a cache without a pair's
  ``units``, a cache missing a pair, ``stats`` of another pair, parameters equal only in Python (``min_cooc``
  3.0, ``aligned_only`` 1) and parameters not all stored (``min_cooc`` missing, ``params`` {} / null / absent)
  are rebuilt by ``build_or_load``, never read; a reused cache takes the current ``source_info`` (an equivalent
  older source shows the same source as a fresh build); a cache whose source records no ``pack_rights`` for the
  pack's streams (written before the licence gate) is rebuilt and rewritten, never relabelled (K4 3.b / K5);
  a pack that loads its languages lazily (the English check's) reuses a cache written from the same pack files
  (r9);
* gzip is told by the file's bytes, not by the case of its name (``BRIDGE.JSON.GZ`` on a case-insensitive
  volume, simulated with separate names);
* ``Bridge.cache_status`` says what ``build_or_load`` did (built / loaded / built_not_saved / built_no_cache;
  K4 3.a), and never reaches ``to_dict``;
* unreadable caches: a corrupt deflate stream (``zlib.error``), a truncated or non-gzip ``.gz``, a file that is
  not JSON and payloads of the wrong shape (a top-level list, ``links`` as a list, a link row that is not an
  object, ``stats`` or ``params`` not a mapping) or of the wrong JSON types (``linked`` "false" or 0, ``cooc``
  5.7 or true, an id as a string, a missing ``linked``, a ``stats`` count as a string) are rebuilt and
  rewritten, never an error, a converted value or a half-read cache; so are caches whose JSON types are right
  but whose content the build never writes (``a_lang`` "Hebrew" or "heb" under ``heb-grc``, a row twice, a
  lemma in two 1:1 links, a rank below 1, ``stats`` that do not count the links, with another key, without
  ``kept_links`` or with a negative count);
* links the build cannot have written, with every type, language, stats count and score consistent: rows out of
  order, a 1:1 flag moved or dropped, ranks missing, repeated, with a gap or out of the candidates' order, a
  link below ``min_cooc`` / ``min_g2`` or not positively associated, a lemma with two counts, a link kept by no
  rule, stats below the links, a ``candidates`` count outside the bounds the ranks set (a pair emptied of its
  links, or left with its 1:1 links only, while its stats still count the candidates as built); and ids or lemma
  strings that are not the pack's (``build_or_load``);
* key order: a cache whose ``stats`` are stored in another key order (``sort_keys``, pairs or keys reversed, or
  ``Bridge.build`` for the pairs in another order) is reused and gives the cold bridge's summary and link product
  byte for byte;
* what ``Bridge.build`` writes always passes those checks (several parameter sets, pseudo-random units with
  exact ties, and 1500 seeded random small builds with ``top_k`` 0-20 and sides of different sizes) and is reused
  warm; each side's upper ``candidates`` bound is pinned by a case only it refuses; a ``Fraction`` ratio, which
  JSON cannot store, is used without a cache;
* cold and warm: ``build_or_load`` with an empty cache (build, write) and with the warm cache (load) give the
  same links and partners on a synthetic pack whose co-occurrence holds an exact tie, and on one with the counts
  of Ruth 1:5's flip on 2bebbc3 (a Dice of 20/187 below 1/2 x 64/299, but 0.107 = 0.5 x 0.214 as stored);
* real data (skipped when the committed Concordance pack is absent): a fresh build, its round trip and the
  cached bridge (``CTS_TRILINGUAL_TEST_CACHE`` when it names a folder outside the repository) have the same
  partner sets; on the public snapshot, 4-decimal values would have changed some of them (58 when measured,
  5 Dec 2026).

Run:  python3 -B -m unittest tests.test_trilingual_stats_cache -v
"""

from __future__ import annotations

import gzip
import json
import os
import random
import shutil
import sys
import tempfile
import unittest
import zlib
from fractions import Fraction
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_stats_cache_tests_")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio.trilingual import bridge as B  # noqa: E402
from studio.trilingual import pack as P  # noqa: E402
from studio.trilingual import report as RP  # noqa: E402

PS = fx.FIXTURE_BOOKS["psalms"][0]
N_UNITS = 1000


def _link(a_id, b_id, cooc, a_count, b_count, *, linked=False, rank=1, b_rank=1, n=N_UNITS, a="hebrew", b="greek"):
    """A kept link whose scores are computed from its counts (as ``_learn_pair`` computes them)."""
    return B.Link(a, a_id, "a%d" % a_id, b, b_id, "b%d" % b_id, cooc, a_count, b_count,
                  B.g2_score(cooc, a_count, b_count, n), B.dice_score(cooc, a_count, b_count), rank, b_rank, linked)


def _pair_stats(links, n=N_UNITS):
    """A pair's ``stats`` with the keys ``_learn_pair`` writes, consistent with ``links`` (``kept_links`` and
    ``linked`` count them, as ``Bridge.from_dict`` requires)."""
    return {"units": n, "a_lemmas": len({l.a_id for l in links}), "b_lemmas": len({l.b_id for l in links}),
            "pairs_counted": len(links), "candidates": len(links), "kept_links": len(links),
            "linked": sum(1 for l in links if l.linked), "seconds": 0.01}


def _restat(payload, name):
    """Make ``payload``'s stats of pair ``name`` count its (edited) link rows again, so that a test of another
    check is not answered by the stats check."""
    rows = payload["links"][name]
    payload["stats"][name]["kept_links"] = len(rows)
    payload["stats"][name]["linked"] = sum(1 for r in rows if r["linked"] is True)
    return payload


def _bridge(links_heb_grc, params=None, source=None, n=N_UNITS):
    links = {name: [] for name in B.PAIR_NAMES.values()}
    links["heb-grc"] = list(links_heb_grc)
    return B.Bridge(links, params, source or {}, {name: _pair_stats(ls, n) for name, ls in links.items()})


#: Greek 10 (count 20): Hebrew 1 Dice 20/30 = 2/3 (1:1 link), Hebrew 2 Dice 10/30 = 1/3 = exactly 0.5 x best.
#: Rounded to 4 decimals: 0.6667 and 0.3333 < 0.5 x 0.6667, so a rule on the cache's floats drops Hebrew 2.
TIE = [_link(1, 10, 10, 10, 20, linked=True), _link(2, 10, 5, 10, 20, rank=1, b_rank=2)]
#: Greek 20 (count 20): Hebrew 3 Dice 24/160 = 0.15 (1:1 link, G2 23.4), Hebrew 4 Dice 38/507 = 0.07495... < 0.075
#: exactly (G2 21.1), but 0.0750 >= 0.5 x 0.1500 after rounding, so a rule on the cache's floats would admit Hebrew 4.
BELOW = [_link(3, 20, 12, 140, 20, linked=True), _link(4, 20, 19, 487, 20, rank=1, b_rank=2)]
#: Greek 30 (count 10): Hebrew 5 Dice 14/24 = 7/12 (1:1 link), Hebrew 6 Dice 14/80 = 0.175 = exactly 0.3 x 7/12;
#: in floats 0.3 * (14/24) = 0.17500000000000002 > 0.175.
TIE_03 = [_link(5, 30, 7, 14, 10, linked=True), _link(6, 30, 7, 70, 10, rank=1, b_rank=2)]
#: Hebrew 1 with Greek 10 (1:1 link, G2 92.9) and Greek 20 (rank 2, G2 43.9; Greek 20's only candidate), Hebrew 2 with
#: Greek 30 (1:1 link): 3 candidates.  With top_k 2 the a side's upper bound allows 4 (Hebrew 1's highest rank is
#: top_k, so it may have had as many candidates as there are Greek lemmas) and the b side's 3 (each Greek lemma's
#: highest rank is below top_k, so each had exactly 1).
SIDES = [_link(1, 10, 10, 15, 10, linked=True), _link(1, 20, 5, 15, 5, rank=2, b_rank=1),
         _link(2, 30, 7, 7, 7, linked=True)]


def _round_trip(br):
    return B.Bridge.from_dict(json.loads(json.dumps(br.to_dict(), ensure_ascii=False)))


def _float_rule_on_cache(br, x_lang, x_id, y_lang):
    """The partner rule as it was decided before: on the floats of the bridge as given."""
    ls = br.links_of(x_lang, x_id, y_lang)
    ratio = float(br.params["partner_dice_ratio"])
    best = max(l.dice for l in ls)
    return frozenset((l.b_id if l.a_lang == x_lang else l.a_id) for l in ls if l.linked or l.dice >= ratio * best)


class PartnerRuleTests(unittest.TestCase):

    def test_exact_helpers(self):
        self.assertEqual(B.dice_exact(5, 10, 20), Fraction(1, 3))
        self.assertEqual(B.dice_exact(0, 0, 0), Fraction(0))
        self.assertEqual(B.exact_ratio(0.5), Fraction(1, 2))
        self.assertEqual(B.exact_ratio(0.3), Fraction(3, 10))          # the decimal, not the binary float
        self.assertEqual(B.exact_ratio(1), Fraction(1))
        self.assertEqual(B.exact_ratio(Fraction(2, 7)), Fraction(2, 7))
        for bad in (True, float("nan"), float("inf")):
            with self.assertRaises((ValueError, OverflowError)):
                B.exact_ratio(bad)

    def test_tie_at_exactly_ratio_times_best_counts_fresh_and_loaded(self):
        br = _bridge(TIE)
        self.assertEqual(B.dice_exact(5, 10, 20), Fraction(1, 2) * B.dice_exact(10, 10, 20))
        for b in (br, _round_trip(br)):
            self.assertEqual(b.partners("greek", 10, "hebrew"), frozenset({1, 2}))
            self.assertEqual(b.partners("hebrew", 2, "greek"), frozenset({10}))
        # what the rule on the cache's 4-decimal floats gave (the bug): the tie is lost
        rounded = json.loads(json.dumps(br.to_dict()))
        self.assertEqual([l["dice"] for l in rounded["links"]["heb-grc"]], [0.6667, 0.3333])

    def test_a_link_just_below_the_cut_never_counts(self):
        br = _bridge(BELOW)
        self.assertLess(B.dice_exact(19, 487, 20), Fraction(1, 2) * B.dice_exact(12, 140, 20))
        self.assertGreaterEqual(round(BELOW[1].dice, 4), 0.5 * round(BELOW[0].dice, 4))   # the rounding trap
        for b in (br, _round_trip(br)):
            self.assertEqual(b.partners("greek", 20, "hebrew"), frozenset({3}))

    def test_ratio_is_read_as_its_decimal(self):
        br = _bridge(TIE_03, params={"partner_dice_ratio": 0.3})
        self.assertFalse(TIE_03[1].dice >= 0.3 * TIE_03[0].dice)          # float arithmetic misses the tie
        for b in (br, _round_trip(br)):
            self.assertEqual(b.partners("greek", 30, "hebrew"), frozenset({5, 6}))

    def test_old_rule_on_the_cache_floats_differs_here(self):
        """The fixtures are sensitive: deciding on the cache's rounded floats changes both partner sets."""
        loaded = _round_trip(_bridge(TIE + BELOW))
        rounded = B.Bridge({name: [dataclass_replace(l, g2=round(l.g2, 4), dice=round(l.dice, 4)) for l in ls]
                            for name, ls in loaded.links.items()}, loaded.params, {}, loaded.stats)
        self.assertEqual(_float_rule_on_cache(rounded, "greek", 10, "hebrew"), frozenset({1}))
        self.assertEqual(_float_rule_on_cache(rounded, "greek", 20, "hebrew"), frozenset({3, 4}))
        self.assertEqual(loaded.partners("greek", 10, "hebrew"), frozenset({1, 2}))
        self.assertEqual(loaded.partners("greek", 20, "hebrew"), frozenset({3}))


def dataclass_replace(obj, **kw):
    import dataclasses
    return dataclasses.replace(obj, **kw)


class RoundTripTests(unittest.TestCase):

    def test_load_save_gives_the_same_links_and_partners(self):
        br = _bridge(TIE + BELOW + TIE_03)
        d = Path(tempfile.mkdtemp(prefix="rt_", dir=_SANDBOX))
        for name in ("bridge.json.gz", "bridge.json"):
            loaded = B.Bridge.load(br.save(d / name))
            self.assertEqual(loaded.links, br.links, name)                 # g2 and dice recomputed, not rounded
            self.assertEqual(loaded._partners, br._partners, name)
            self.assertEqual(loaded._index, br._index, name)
            self.assertEqual(loaded.to_dict(), br.to_dict(), name)
        self.assertEqual(_round_trip(br).links, br.links)

    def test_partners_do_not_depend_on_the_stored_floats(self):
        br = _bridge(TIE + BELOW)
        d = br.to_dict()
        for row, l in zip(d["links"]["heb-grc"], br.links["heb-grc"]):   # any value within the rounding is accepted
            row["dice"] = l.dice + 0.00004
            row["g2"] = l.g2 - 0.00004
        moved = B.Bridge.from_dict(d)
        self.assertEqual(moved.links, br.links)
        self.assertEqual(moved._partners, br._partners)

    def test_without_unit_counts_g2_stays_as_stored_and_partners_are_exact(self):
        br = _bridge(TIE + BELOW)
        d = json.loads(json.dumps(br.to_dict()))
        d["stats"] = {}
        bare = B.Bridge.from_dict(d)
        self.assertEqual([l.g2 for l in bare.links["heb-grc"]], [round(l.g2, 4) for l in br.links["heb-grc"]])
        self.assertEqual([l.dice for l in bare.links["heb-grc"]], [l.dice for l in br.links["heb-grc"]])
        self.assertEqual(bare._partners, br._partners)

    def test_inconsistent_stored_score_is_refused(self):
        d = _bridge(TIE).to_dict()
        d["links"]["heb-grc"][1]["dice"] = 0.4                          # not 2*5/(10+20)
        with self.assertRaises(ValueError):
            B.Bridge.from_dict(d)
        d = _bridge(TIE).to_dict()
        d["links"]["heb-grc"][0]["g2"] = d["links"]["heb-grc"][0]["g2"] + 0.01
        with self.assertRaises(ValueError):
            B.Bridge.from_dict(d)
        d = _bridge(TIE).to_dict()
        d["links"]["heb-grc"][0]["a_count"] = 1                         # cooc 10 > a_count 1
        with self.assertRaises(ValueError):
            B.Bridge.from_dict(d)

    def test_field_types_are_checked_not_converted(self):
        """A row with exactly the JSON types ``to_dict`` writes loads (a score written without a fraction;
        ``rank`` / ``b_rank`` None or absent in a pair without stats, which the build-invariant check does not
        cover); ``linked`` "false" or a float count is refused, never converted."""
        whole = _link(7, 40, 10, 10, 10, linked=True)                   # Dice exactly 1
        br = _bridge([TIE[0], TIE[1], whole])
        d = json.loads(json.dumps(br.to_dict()))
        self.assertEqual(B.Bridge.from_dict(d).links, br.links)
        rows = d["links"]["heb-grc"]
        self.assertEqual(rows[2]["dice"], 1.0)
        rows[2]["dice"] = 1                                             # a JSON number without a fraction
        loaded = B.Bridge.from_dict(d).links["heb-grc"]
        self.assertEqual(loaded[2], whole)
        self.assertEqual([l.linked for l in loaded], [True, False, True])
        bare = json.loads(json.dumps(br.to_dict()))
        bare["stats"] = {}
        bare["links"]["heb-grc"][0].update(rank=None, b_rank=None)
        del bare["links"]["heb-grc"][1]["rank"], bare["links"]["heb-grc"][1]["b_rank"]
        loaded = B.Bridge.from_dict(bare).links["heb-grc"]
        self.assertEqual([(l.rank, l.b_rank) for l in loaded], [(None, None), (None, None), (1, 1)])
        for key, value in (("linked", "false"), ("linked", 1), ("cooc", 5.7), ("cooc", False), ("b_id", "10")):
            bad = json.loads(json.dumps(br.to_dict()))
            bad["links"]["heb-grc"][1][key] = value
            with self.assertRaises(ValueError, msg="%s %r" % (key, value)):
                B.Bridge.from_dict(bad)

    def test_parameters_must_match_in_json_type(self):
        self.assertTrue(B.same_params(dict(B.DEFAULT_PARAMS), dict(B.DEFAULT_PARAMS)))
        for key, value in (("min_cooc", 3.0), ("aligned_only", 1), ("top_k", 5.0), ("min_g2", "10.83")):
            self.assertFalse(B.same_params(dict(B.DEFAULT_PARAMS, **{key: value}), B.DEFAULT_PARAMS), key)
        self.assertFalse(B.same_params(dict(B.DEFAULT_PARAMS, extra=1), B.DEFAULT_PARAMS))

    def test_parameters_must_be_stored_complete(self):
        """``Bridge.__init__`` fills missing parameters from ``DEFAULT_PARAMS``, so a cache missing one would pass
        ``same_params`` as a default-parameter bridge; ``from_dict`` refuses it (verify r3: params)."""
        good = json.loads(json.dumps(_bridge(TIE).to_dict()))
        self.assertEqual(B.Bridge.from_dict(good).params, B.DEFAULT_PARAMS)
        without = json.loads(json.dumps(good))
        del without["params"]["min_cooc"]
        absent = json.loads(json.dumps(good))
        del absent["params"]
        for label, payload in (("without min_cooc", without), ("params {}", dict(good, params={})),
                               ("params null", dict(good, params=None)), ("no params key", absent)):
            with self.assertRaises(ValueError, msg=label):
                B.Bridge.from_dict(payload)

    def test_links_and_stats_must_be_as_the_build_writes_them(self):
        """Each link between its pair's languages, by their canonical names; no lemma pair twice in a pair; no
        lemma in two 1:1 links; ``stats`` with exactly the build's keys, counts not negative, ``kept_links`` /
        ``linked`` equal to the pair's links / 1:1 links (verify r3: languages, duplicates, stats)."""
        good = json.loads(json.dumps(_bridge(TIE + BELOW).to_dict()))
        self.assertEqual(B.Bridge.from_dict(good).links, _bridge(TIE + BELOW).links)          # control
        self.assertEqual(set(good["stats"]["heb-grc"]) - {"seconds"}, B.STATS_KEYS)

        def edited(fn, restat=True):
            p = json.loads(json.dumps(good))
            fn(p)
            return _restat(p, "heb-grc") if restat else p

        rows = lambda p: p["links"]["heb-grc"]                                          # noqa: E731
        cases = [
            ("a_lang 'Hebrew'", edited(lambda p: [r.update(a_lang="Hebrew") for r in rows(p)])),
            ("a_lang 'heb', b_lang 'grc'", edited(lambda p: [r.update(a_lang="heb", b_lang="grc") for r in rows(p)])),
            ("one row a_lang 'latin'", edited(lambda p: rows(p)[1].update(a_lang="latin"))),
            ("a_lang and b_lang swapped", edited(lambda p: rows(p)[1].update(a_lang="greek", b_lang="hebrew"))),
            ("heb-grc rows under lat-grc", _restat(edited(lambda p: p["links"].update({"lat-grc": rows(p)})),
                                                   "lat-grc")),
            ("a row twice", edited(lambda p: rows(p).append(dict(rows(p)[1])))),
            ("the 1:1 link twice", edited(lambda p: rows(p).append(dict(rows(p)[0])))),
            ("a second 1:1 link on Greek 10", edited(lambda p: rows(p)[1].update(linked=True))),
            ("a second 1:1 link of Hebrew 3", edited(lambda p: rows(p)[1].update(a_id=3, b_id=30, linked=True))),
            ("rank 0", edited(lambda p: rows(p)[0].update(rank=0))),
            ("b_rank -3", edited(lambda p: rows(p)[0].update(b_rank=-3))),
            ("stats kept_links + 1", edited(lambda p: p["stats"]["heb-grc"].update(kept_links=5), restat=False)),
            ("stats linked + 1", edited(lambda p: p["stats"]["heb-grc"].update(linked=3), restat=False)),
            ("stats kept_links of a row removed", edited(lambda p: rows(p).pop(), restat=False)),
            ("stats with another key", edited(lambda p: p["stats"]["heb-grc"].update(extra=7))),
            ("stats without kept_links", edited(lambda p: p["stats"]["heb-grc"].pop("kept_links"), restat=False)),
            ("stats a_lemmas -1", edited(lambda p: p["stats"]["heb-grc"].update(a_lemmas=-1))),
            ("stats seconds NaN", edited(lambda p: p["stats"]["heb-grc"].update(seconds=float("nan")))),
            ("stats seconds -1", edited(lambda p: p["stats"]["heb-grc"].update(seconds=-1))),
        ]
        for label, payload in cases:
            with self.assertRaises(ValueError, msg=label):
                B.Bridge.from_dict(payload)
        # what was read before this check: the cache was reused and Greek 10 lost its Hebrew partners
        lenient = json.loads(json.dumps(good))
        for r in lenient["links"]["heb-grc"]:
            r["a_lang"] = "Hebrew"
        with mock.patch.object(B, "_check_pair_links"):
            self.assertEqual(B.Bridge.from_dict(lenient).partners("greek", 10, "hebrew"), frozenset())
        # seconds may be missing or an int (only the build time; reports leave it out)
        no_seconds = edited(lambda p: p["stats"]["heb-grc"].pop("seconds"))
        whole_seconds = edited(lambda p: p["stats"]["heb-grc"].update(seconds=3))
        for payload in (no_seconds, whole_seconds):
            self.assertEqual(B.Bridge.from_dict(payload).links, _bridge(TIE + BELOW).links)

    def test_links_must_be_what_the_build_can_write(self):
        """Edits that keep every JSON type, language, count of the stats and stored score consistent, but that
        ``_learn_pair`` cannot have written with the cache's parameters (verify r4): row order, 1:1 flags, ranks,
        candidate thresholds, per-lemma counts, the keep rule and stats below the links are refused."""
        good = json.loads(json.dumps(_bridge(TIE + BELOW).to_dict()))
        self.assertEqual(B.Bridge.from_dict(good).links, _bridge(TIE + BELOW).links)          # control
        rows = lambda p: p["links"]["heb-grc"]                                          # noqa: E731

        def edited(fn, restat=True):
            p = json.loads(json.dumps(good))
            fn(p)
            return _restat(p, "heb-grc") if restat else p

        def rescore(r, **counts):
            """Row ``r`` with other counts and its scores recomputed from them (as the stored scores are)."""
            r.update(counts)
            r["dice"] = round(B.dice_score(r["cooc"], r["a_count"], r["b_count"]), 4)
            r["g2"] = round(B.g2_score(r["cooc"], r["a_count"], r["b_count"], N_UNITS), 4)

        def flag_moved(p):
            rows(p)[0]["linked"], rows(p)[1]["linked"] = False, True

        def added(p):                                       # Hebrew 1 - Greek 20 with Hebrew 2 - Greek 10's counts
            rows(p).insert(1, dict(rows(p)[1], a_id=1, a_lemma="a1", b_id=20, b_lemma="b20"))

        def emptied(p):                                     # verify r5: candidates left as built (4)
            del rows(p)[:]

        def second_b_ranks_3(p):                            # 3 + 3 candidates needed, the stats count 4
            p["params"]["top_k"] = 1
            rows(p)[1]["b_rank"] = rows(p)[3]["b_rank"] = 3

        # rows: 0 Hebrew 1-Greek 10 (1:1), 1 Hebrew 2-Greek 10, 2 Hebrew 3-Greek 20 (1:1), 3 Hebrew 4-Greek 20
        cases = [
            ("rows in reverse order", edited(lambda p: rows(p).reverse())),
            ("1:1 flag moved from Hebrew 1 to Hebrew 2 (Greek 10)", edited(flag_moved)),
            ("1:1 flag dropped, stats restated", edited(lambda p: rows(p)[0].update(linked=False))),
            ("rank 10**400", edited(lambda p: rows(p)[1].update(rank=10 ** 400))),
            ("rank None", edited(lambda p: rows(p)[1].update(rank=None))),
            ("b_rank missing", edited(lambda p: rows(p)[1].pop("b_rank"))),
            ("Greek 10's b_ranks swapped",
             edited(lambda p: (rows(p)[0].update(b_rank=2), rows(p)[1].update(b_rank=1)))),
            ("Greek 20's b_ranks 1 and 3", edited(lambda p: rows(p)[3].update(b_rank=3))),
            ("Hebrew 2 rank 2 without a rank 1", edited(lambda p: rows(p)[1].update(rank=2))),
            ("a_id -2 in place", edited(lambda p: rows(p)[1].update(a_id=-2))),
            ("cooc 1 < min_cooc, scores recomputed", edited(lambda p: rescore(rows(p)[1], cooc=1))),
            ("Greek 10 b_count 21 in one row, scores recomputed", edited(lambda p: rescore(rows(p)[1], b_count=21))),
            ("not positively associated, scores recomputed",
             edited(lambda p: rescore(rows(p)[3], cooc=3, a_count=487))),
            ("a row added with another row's counts, stats restated", edited(added)),
            ("min_g2 25 (Hebrew 4 has 21.1)", edited(lambda p: p["params"].update(min_g2=25.0))),
            ("min_cooc 13 (Hebrew 3 has 12)", edited(lambda p: p["params"].update(min_cooc=13))),
            ("top_k 0 (links not 1:1 kept by no rule)", edited(lambda p: p["params"].update(top_k=0))),
            ("top_k 'five'", edited(lambda p: p["params"].update(top_k="five"))),
            ("stats candidates below kept_links", edited(lambda p: p["stats"]["heb-grc"].update(candidates=3))),
            ("stats pairs_counted below candidates", edited(lambda p: p["stats"]["heb-grc"].update(pairs_counted=3))),
            ("stats a_lemmas below the Hebrew lemmas", edited(lambda p: p["stats"]["heb-grc"].update(a_lemmas=3))),
            ("stats b_lemmas below the Greek lemmas", edited(lambda p: p["stats"]["heb-grc"].update(b_lemmas=1))),
            # candidates outside the bounds the ranks set (verify r5): no links but candidates; only the two
            # mutual-best (1:1) links left, which the ranks allow 2 candidates; top_k 0, where only the 1:1 rule
            # sees an emptied pair; more candidates needed by the highest ranks than the stats count
            ("emptied, kept_links / linked 0, candidates 4", edited(emptied)),
            ("emptied with top_k 0, candidates 4", edited(lambda p: (emptied(p), p["params"].update(top_k=0)))),
            ("only the 1:1 links left, candidates 4", edited(lambda p: (rows(p).pop(3), rows(p).pop(1)))),
            ("top_k 1, second b_ranks 3 (6 candidates needed, 4 counted)", edited(second_b_ranks_3)),
            # verify r6: only the a side's upper bound sees this one (each Hebrew lemma's highest rank is below
            # top_k 2, so 1 candidate each, 3 in all; Greek 10's b_rank 2 lets the b side allow 4)
            ("top_k 2, Hebrew 4 - Greek 20 removed, candidates 4 (a side allows 3, b side 4)",
             edited(lambda p: (rows(p).pop(3), p["params"].update(top_k=2)))),
        ]
        for label, payload in cases:
            with self.assertRaises(ValueError, msg=label):
                B.Bridge.from_dict(payload)
        # what these edits did before this check: the cache was read as written
        with mock.patch.object(B, "_check_pair_build"):
            self.assertEqual(B.Bridge.from_dict(cases[1][1]).link("greek", 10, "hebrew").a_id, 2)
            self.assertIsNone(B.Bridge.from_dict(cases[2][1]).link("greek", 10, "hebrew"))
            empty = B.Bridge.from_dict(dict(cases)["emptied, kept_links / linked 0, candidates 4"])
            self.assertEqual(empty.partners("greek", 10, "hebrew"), frozenset())       # [1, 2] in the cache's bridge
        # top_k 1 allows 4 to 8 candidates here and is accepted; the default top_k fixes them at 4
        self.assertEqual(B.Bridge.from_dict(edited(lambda p: p["params"].update(top_k=1))).links,
                         _bridge(TIE + BELOW).links)
        for count in (3, 5):
            with self.assertRaises(ValueError, msg="candidates %d" % count):
                B.Bridge.from_dict(edited(lambda p: p["stats"]["heb-grc"].update(candidates=count)))
        # each side's upper bound decides alone where it is the tighter one (verify r6): SIDES with top_k 2 and
        # candidates 4 is refused by the b side only (the a side allows 4); with its 3 candidates, and the top_k 2
        # case above with its candidates restated to 3, both are accepted
        self.assertEqual(len(B.Bridge.from_dict(edited(lambda p: (rows(p).pop(3), p["params"].update(top_k=2),
                                                                  p["stats"]["heb-grc"].update(candidates=3))))
                             .links["heb-grc"]), 3)
        sides = json.loads(json.dumps(_bridge(SIDES, {"top_k": 2}).to_dict()))
        self.assertEqual(B.Bridge.from_dict(sides).links, _bridge(SIDES, {"top_k": 2}).links)
        sides["stats"]["heb-grc"].update(candidates=4, pairs_counted=6)
        a_side = dict(cases)["top_k 2, Hebrew 4 - Greek 20 removed, candidates 4 (a side allows 3, b side 4)"]
        for label, payload in (("SIDES, top_k 2, candidates 4 (a side allows 4, b side 3)", sides),
                               ("TIE + BELOW, top_k 2, Hebrew 4 - Greek 20 removed", a_side)):
            with self.assertRaisesRegex(ValueError, "count 4 candidates; its links allow 3 to 3", msg=label):
                B.Bridge.from_dict(payload)
        # and no bound refuses what the build writes: with top_k 0 only 1:1 links are kept, so the links set no
        # upper bound (Greek 10's 2 candidates, 1 link); with top_k 1, each side's bound counts the lemmas of the
        # OTHER side (Hebrew 1 may have as many candidates as there are Greek lemmas: 2, not 1)
        for label, links, prm in (("top_k 0, the 1:1 link of 2 candidates", TIE[:1], {"top_k": 0}),
                                  ("top_k 1, 1 Hebrew and 2 Greek lemmas", SIDES[:2], {"top_k": 1})):
            payload = json.loads(json.dumps(_bridge(links, prm).to_dict()))
            payload["stats"]["heb-grc"].update(candidates=2, pairs_counted=2)
            self.assertEqual(B.Bridge.from_dict(payload).links["heb-grc"], list(links), label)
        # the same parameters may be stored in another, equivalent spelling; a pair without stats is not checked
        self.assertEqual(B.Bridge.from_dict(edited(lambda p: p["params"].update(top_k=5.0))).links,
                         _bridge(TIE + BELOW).links)
        unchecked = edited(lambda p: rows(p).reverse(), restat=False)
        unchecked["stats"] = {}
        self.assertEqual(len(B.Bridge.from_dict(unchecked).links["heb-grc"]), 4)


def _lemma_pack(root: Path, ids) -> P.ConcordancePack:
    """A synthetic pack whose lemma table holds ``ids`` ({language: lemma ids}; 1-3 always) under the fixtures'
    spelling ("a<id>" Hebrew, "b<id>" Greek, "c<id>" Latin, as ``_link`` writes them), one posting each."""
    spelling = {"hebrew": "a%d", "greek": "b%d", "latin": "c%d"}
    packs = {}
    for lang, code in fx.PACK_CODES.items():
        wanted = sorted(set(ids.get(lang, ())) | {1, 2, 3})
        lemmas = [[i, code, spelling[lang] % i, "%s:K%d" % (code, i), 1, "N", "gloss", "", 1, 1, ""] for i in wanted]
        packs[lang] = (lemmas, {i: [fx.anchor(PS, 9, 1 + i % 3)] for i in wanted})
    fx.write_pack(root, packs)
    return P.ConcordancePack(root)


#: The lemma ids of the hand-made links (TIE, BELOW, TIE_03 and the 'whole' link).
FIXTURE_IDS = {"hebrew": range(1, 8), "greek": (10, 20, 30, 40)}


class CacheStateTests(unittest.TestCase):
    """``build_or_load`` with ``Bridge.build`` replaced by a builder of the hand-made bridge (same source as the
    pack's, and the pack's lemma strings), so each test knows exactly what a rebuild returns."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="cache_", dir=_SANDBOX))
        cls.pack = _lemma_pack(cls.root / "pack", FIXTURE_IDS)

    def _builder(self):
        return lambda pack, params=None, **kw: _bridge(TIE + BELOW, params, B.source_info(pack))

    def _write(self, name, payload):
        p = Path(tempfile.mkdtemp(prefix="c_", dir=_SANDBOX)) / name
        B.write_cache_bytes(p, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        return p

    def test_cold_then_warm_give_the_same_bridge(self):
        cache = Path(tempfile.mkdtemp(prefix="cw_", dir=_SANDBOX)) / "bridge.json.gz"
        with mock.patch.object(B.Bridge, "build", side_effect=self._builder()) as bd:
            cold = B.Bridge.build_or_load(self.pack, cache)
            self.assertEqual(bd.call_count, 1)
            self.assertTrue(cache.is_file())
            warm = B.Bridge.build_or_load(self.pack, cache)
            self.assertEqual(bd.call_count, 1, "the warm cache was not reused")
        self.assertEqual(warm.links, cold.links)
        self.assertEqual(warm._partners, cold._partners)
        self.assertEqual(warm.partners("greek", 10, "hebrew"), frozenset({1, 2}))
        self.assertEqual(warm.partners("greek", 20, "hebrew"), frozenset({3}))
        self.assertEqual(warm.source, cold.source)

    def test_stale_or_incomplete_caches_are_rebuilt(self):
        good = _bridge(TIE + BELOW, None, B.source_info(self.pack)).to_dict()
        bad_score = json.loads(json.dumps(good))
        bad_score["links"]["heb-grc"][1]["dice"] = 0.5
        no_units = json.loads(json.dumps(good))
        del no_units["stats"]["heb-grc"]["units"]
        bool_units = json.loads(json.dumps(good))
        bool_units["stats"]["heb-grc"]["units"] = True
        no_pair = json.loads(json.dumps(good))
        del no_pair["links"]["lat-heb"]
        not_int = json.loads(json.dumps(good))
        not_int["links"]["heb-grc"][0]["cooc"] = None
        # parameters equal in Python but not in JSON type (3.0 == 3, 1 == True): a reused cache would write
        # its own spelling of them into the run's outputs, so the cache is rebuilt
        float_param, int_flag = json.loads(json.dumps(good)), json.loads(json.dumps(good))
        float_param["params"]["min_cooc"] = 3.0
        int_flag["params"]["aligned_only"] = 1
        extra_stats = json.loads(json.dumps(good))                  # stats of a pair the bridge does not have
        extra_stats["stats"]["grc-grc"] = dict(good["stats"]["lat-grc"])
        self.assertEqual(sorted(B.Bridge.from_dict(extra_stats).stats), ["grc-grc"] + sorted(B.PAIR_NAMES.values()))
        # parameters not all stored (verify r3): Bridge.__init__ would fill them in from DEFAULT_PARAMS, so the
        # cache would pass as a default-parameter bridge whatever it was built with
        no_min_cooc, no_params = json.loads(json.dumps(good)), json.loads(json.dumps(good))
        del no_min_cooc["params"]["min_cooc"], no_params["params"]
        # ids and lemma strings the pack does not give (verify r4): Bridge.from_dict reads them, build_or_load
        # compares them with the pack once the source matches; Hebrew -2 is not a lemma of the pack, and its row
        # (Hebrew 2's, moved first) keeps every other invariant
        renamed, emptied, foreign = (json.loads(json.dumps(good)) for _ in range(3))
        renamed["links"]["heb-grc"][0]["a_lemma"] = "a1 (edited)"
        emptied["links"]["heb-grc"][2]["b_lemma"] = ""
        rows = foreign["links"]["heb-grc"]
        rows.insert(0, dict(rows.pop(1), a_id=-2, a_lemma=""))
        for payload in (renamed, emptied, foreign):
            self.assertEqual(len(B.Bridge.from_dict(payload).links["heb-grc"]), 4)
        self.assertEqual(B.Bridge.from_dict(foreign).partners("greek", 10, "hebrew"), frozenset({-2, 1}))
        for label, payload in (("stored score off its counts", bad_score), ("no units", no_units),
                               ("units not a count", bool_units), ("a pair missing", no_pair),
                               ("a count that is not a number", not_int), ("min_cooc 3.0", float_param),
                               ("aligned_only 1", int_flag), ("stats of another pair", extra_stats),
                               ("params without min_cooc", no_min_cooc), ("params {}", dict(good, params={})),
                               ("params null", dict(good, params=None)), ("no params key", no_params),
                               ("a lemma string edited", renamed), ("a lemma string emptied", emptied),
                               ("Hebrew -2, not a lemma of the pack", foreign)):
            path = self._write("bridge.json.gz", payload)
            with mock.patch.object(B.Bridge, "build", side_effect=self._builder()) as bd:
                got = B.Bridge.build_or_load(self.pack, path)
                self.assertTrue(bd.called, label)
            self.assertEqual(got.partners("greek", 10, "hebrew"), frozenset({1, 2}), label)
            self.assertEqual(json.dumps(dict(sorted(got.params.items()))),
                             json.dumps(dict(sorted(B.DEFAULT_PARAMS.items()))), label)
            with gzip.open(path, "rt", encoding="utf-8") as fh:                   # rewritten complete
                self.assertEqual(json.load(fh)["links"]["heb-grc"][1]["dice"], 0.3333, label)
        path = self._write("bridge.json.gz", good)                                # the control: reused
        with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
            self.assertEqual(B.Bridge.build_or_load(self.pack, path)._partners, _bridge(TIE + BELOW)._partners)

    def test_unreadable_caches_are_rebuilt_and_rewritten(self):
        """end-to-end review (corrupt cache): every unreadable cache is rebuilt like a truncated one, and the
        rewritten file is then reused; none raises out of ``build_or_load``."""
        good = _bridge(TIE + BELOW, None, B.source_info(self.pack)).to_dict()
        gz = gzip.compress(json.dumps(good).encode("utf-8"), mtime=0)
        # byte 10 starts the deflate stream; 0x07 = last block, block type 3 (reserved): "invalid block type"
        bad_deflate = gz[:10] + bytes([0x07]) + gz[11:]
        with self.assertRaises(zlib.error):                 # the case the except clause did not catch before
            gzip.decompress(bad_deflate)
        links_list, row_not_object = dict(good, links=[1]), json.loads(json.dumps(good))
        row_not_object["links"]["heb-grc"][0] = [1, 2]
        deep = b"[" * 200000 + b"]" * 200000             # json raises RecursionError while decoding it
        cases = [("corrupt deflate stream", "bridge.json.gz", bad_deflate),
                 ("truncated gzip", "bridge.json.gz", gz[: len(gz) // 2]),
                 ("not gzip", "bridge.json.gz", b"not a gzip file"),
                 ("not JSON", "bridge.json", b"{\"schema\": "),
                 ("top-level list", "bridge.json", b"[1, 2]"),
                 ("deep nesting", "bridge.json", deep),
                 ("gzip of deep nesting", "bridge.json.gz", gzip.compress(deep, mtime=0))]
        cooc_inf, cooc_huge, units_huge = (json.loads(json.dumps(good)) for _ in range(3))
        cooc_inf["links"]["heb-grc"][1]["cooc"] = float("inf")          # JSON Infinity: not an int (ValueError)
        cooc_huge["links"]["heb-grc"][1]["cooc"] = 10 ** 400             # too large for a float: OverflowError
        units_huge["stats"]["heb-grc"]["units"] = 10 ** 400
        shapes = [("links a list", links_list), ("a link row not an object", row_not_object),
                  ("stats a list", dict(good, stats=[1])), ("params a list", dict(good, params=[1])),
                  ("cooc Infinity", cooc_inf), ("cooc 10**400", cooc_huge), ("units 10**400", units_huge)]
        # link fields of another JSON type than Link.to_dict writes (verify r2, S0 variant): read with bool() or
        # int(), "false" would mark every link linked and 5.7 would pass as 5; row 0 is the 1:1 link, row 1 not
        for row, key, value in ((0, "linked", "false"), (1, "linked", "false"), (1, "linked", 0), (1, "cooc", 5.7),
                                (1, "cooc", True), (1, "a_count", 10.0), (0, "a_id", "1"), (1, "b_id", None),
                                (1, "rank", 1.5), (1, "b_rank", "2"), (1, "dice", "0.3333"), (0, "a_lemma", None),
                                (0, "b_lang", ["greek"]), (1, "linked", None)):
            wrong = json.loads(json.dumps(good))
            wrong["links"]["heb-grc"][row][key] = value
            shapes.append(("row %d %s %r" % (row, key, value), wrong))
        missing = json.loads(json.dumps(good))
        del missing["links"]["heb-grc"][1]["linked"]
        shapes.append(("row 1 without linked", missing))
        # stats values reach the bridge summary of a run as the cache holds them: counts (seconds: a number)
        for key, value in (("kept_links", "2"), ("linked", 1.0), ("candidates", None), ("seconds", "0.01")):
            wrong = json.loads(json.dumps(good))
            wrong["stats"]["lat-grc"][key] = value
            shapes.append(("stats %s %r" % (key, value), wrong))
        shapes.append(("stats of a pair not a mapping", dict(good, stats=dict(good["stats"], **{"lat-heb": [1]}))))
        # every JSON type as the studio writes it, but not what the build writes (verify r3): link languages that
        # are not the pair's (read as written, Greek 10 had no Hebrew partner), a link held twice, a lemma in two
        # 1:1 links, a rank below 1, stats that do not count the links or hold other keys; the stats are made to
        # count the edited rows where another check is under test
        def edited(label, fn, name="heb-grc", restat=True):
            p = json.loads(json.dumps(good))
            fn(p["links"][name], p["stats"][name], p)
            shapes.append((label, _restat(p, name) if restat else p))

        edited("a_lang 'Hebrew'", lambda rows, st, p: [r.update(a_lang="Hebrew") for r in rows])
        edited("a_lang 'heb', b_lang 'grc'", lambda rows, st, p: [r.update(a_lang="heb", b_lang="grc") for r in rows])
        edited("row 1 a_lang 'latin'", lambda rows, st, p: rows[1].update(a_lang="latin"))
        edited("heb-grc rows copied into lat-grc",
               lambda rows, st, p: rows.extend(json.loads(json.dumps(p["links"]["heb-grc"]))), name="lat-grc")
        edited("row 1 twice", lambda rows, st, p: rows.append(dict(rows[1])))
        edited("row 1 linked true (a second 1:1 link on Greek 10)", lambda rows, st, p: rows[1].update(linked=True))
        edited("row 0 rank -3", lambda rows, st, p: rows[0].update(rank=-3))
        edited("stats kept_links and linked + 1",
               lambda rows, st, p: st.update(kept_links=st["kept_links"] + 1, linked=st["linked"] + 1), restat=False)
        edited("stats with another key", lambda rows, st, p: st.update(extra=7))
        edited("stats without kept_links", lambda rows, st, p: st.pop("kept_links"), restat=False)
        edited("stats kept_links -1", lambda rows, st, p: st.update(kept_links=-1), restat=False)
        # links the build cannot have written, every JSON type, language, stats count and score consistent (verify
        # r4: reused before, with other 1:1 links, partners and bridge link file)
        def rescored(r, **counts):
            r.update(counts)
            r.update(dice=round(B.dice_score(r["cooc"], r["a_count"], r["b_count"]), 4),
                     g2=round(B.g2_score(r["cooc"], r["a_count"], r["b_count"], N_UNITS), 4))

        edited("heb-grc rows in reverse order", lambda rows, st, p: rows.reverse())
        edited("the 1:1 flag of Greek 10 moved to Hebrew 2",
               lambda rows, st, p: (rows[0].update(linked=False), rows[1].update(linked=True)))
        edited("the 1:1 flag of Greek 10 dropped", lambda rows, st, p: rows[0].update(linked=False))
        edited("row 1 rank 10**400", lambda rows, st, p: rows[1].update(rank=10 ** 400))
        edited("row 1 cooc 1 < min_cooc, rescored", lambda rows, st, p: rescored(rows[1], cooc=1))
        edited("row 1 b_count 21 (row 0 says 20), rescored", lambda rows, st, p: rescored(rows[1], b_count=21))
        edited("Hebrew 1 - Greek 20 added with row 1's counts",
               lambda rows, st, p: rows.append(dict(rows[1], a_id=1, a_lemma="a1", b_id=20, b_lemma="b20")))
        # verify r5: a pair emptied of its links, kept_links / linked restated to 0, candidates left as built
        edited("heb-grc emptied, candidates as built", lambda rows, st, p: rows.clear())
        for label, payload in shapes:
            cases.append((label, "bridge.json", json.dumps(payload).encode("utf-8")))
        for label, name, data in cases:
            path = Path(tempfile.mkdtemp(prefix="u_", dir=_SANDBOX)) / name
            path.write_bytes(data)
            with self.assertRaises((OSError, EOFError, zlib.error, ValueError, RecursionError, OverflowError),
                                   msg=label):
                B.Bridge.load(path)                         # unreadable (wrong shapes: ValueError, not AttributeError)
            with mock.patch.object(B.Bridge, "build", side_effect=self._builder()) as bd:
                got = B.Bridge.build_or_load(self.pack, path)
                self.assertEqual(bd.call_count, 1, label)
            self.assertEqual(got.partners("greek", 10, "hebrew"), frozenset({1, 2}), label)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):   # rewritten, reused
                self.assertEqual(B.Bridge.build_or_load(self.pack, path)._partners, got._partners, label)

    def test_reused_cache_takes_the_current_source(self):
        """A cache whose source is equivalent to the current one (``pack.same_cache_source``: all-open rights
        written without ``used``) is reused and shows the current source, as a fresh build does."""
        current = B.source_info(self.pack)
        old = _bridge(TIE + BELOW, None, current).to_dict()
        old["source"] = dict(current, pack_rights={k: {"distribution": "open"} for k in current["pack_rights"]})
        path = self._write("bridge.json.gz", old)
        with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
            got = B.Bridge.build_or_load(self.pack, path)
        self.assertEqual(got.source, current)
        self.assertEqual(got.cache_status, B.CACHE_LOADED)

    def test_a_cache_without_pack_rights_is_rebuilt_not_relabelled(self):
        """K4 3.b / K5: a cache whose source records no ``pack_rights`` for the pack's streams (written before the
        licence gate, cb66353 and older, or with the record edited away) is rebuilt and rewritten with them, never
        reused under the current rights -- although ``pack.same_cache_source`` accepts it while the current rights
        are trivial, as they are here.  The rewritten cache is then reused."""
        current = B.source_info(self.pack)
        self.assertTrue(P._trivial_rights(current["pack_rights"]))
        good = _bridge(TIE + BELOW, None, current).to_dict()
        streams = sorted(current["pack_rights"])
        cases = [("no pack_rights", {k: v for k, v in current.items() if k != "pack_rights"}),
                 ("pack_rights null", dict(current, pack_rights=None)),
                 ("pack_rights a list", dict(current, pack_rights=[])),
                 ("pack_rights {}", dict(current, pack_rights={})),
                 ("a stream missing", dict(current, pack_rights={k: current["pack_rights"][k] for k in streams[1:]}))]
        for label, source in cases:
            self.assertTrue(P.same_cache_source(source, current) or label == "pack_rights a list", label)
            path = self._write("bridge.json.gz", dict(good, source=source))
            with mock.patch.object(B.Bridge, "build", side_effect=self._builder()) as bd:
                got = B.Bridge.build_or_load(self.pack, path)
                self.assertEqual(bd.call_count, 1, label)
            self.assertEqual((got.cache_status, got.source), (B.CACHE_BUILT, current), label)
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["source"]["pack_rights"], current["pack_rights"], label)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                self.assertEqual(B.Bridge.build_or_load(self.pack, path).cache_status, B.CACHE_LOADED, label)

    def test_cache_status_says_what_build_or_load_did(self):
        """K4 3.a: ``Bridge.cache_status`` after ``build_or_load``: ``built`` (written), ``loaded`` (reused),
        ``built_not_saved`` (the save failed: simulated PermissionError, as a Windows sharing violation gives; the
        old file keeps its bytes) and ``built_no_cache``; None for a bridge made otherwise.  Never in ``to_dict``,
        so never in a cache or an output."""
        cache = Path(tempfile.mkdtemp(prefix="st_", dir=_SANDBOX)) / "bridge.json.gz"
        with mock.patch.object(B.Bridge, "build", side_effect=self._builder()):
            self.assertEqual(B.Bridge.build_or_load(self.pack, cache).cache_status, B.CACHE_BUILT)
            loaded = B.Bridge.build_or_load(self.pack, cache)
            self.assertEqual(loaded.cache_status, B.CACHE_LOADED)
            self.assertEqual(B.Bridge.build_or_load(self.pack, None).cache_status, B.CACHE_BUILT_NO_CACHE)
            stale = self._write("bridge.json.gz", dict(_bridge(TIE, None, B.source_info(self.pack)).to_dict(),
                                                       params={}))
            before = stale.read_bytes()
            with mock.patch.object(B, "write_cache_bytes", side_effect=PermissionError("sharing violation")):
                failed = B.Bridge.build_or_load(self.pack, stale)
            self.assertEqual(failed.cache_status, B.CACHE_BUILT_NOT_SAVED)
            self.assertEqual(stale.read_bytes(), before)
        self.assertNotIn("cache_status", loaded.to_dict())
        self.assertIsNone(B.Bridge.load(cache).cache_status)
        self.assertIsNone(_bridge(TIE).cache_status)
        self.assertEqual(RP.dumps_json(RP.bridge_payload(loaded)), RP.dumps_json(RP.bridge_payload(failed)))

    def test_the_stats_order_of_a_cache_does_not_reach_outputs(self):
        """A cache whose ``stats`` are stored in another key order (re-saved with ``sort_keys``, pairs or keys
        reversed) is reused, and the bridge summary and link product are byte for byte the cold bridge's (verify
        r5: ``Bridge`` kept the cache's order and the reports wrote it)."""
        cold = _bridge(TIE + BELOW, None, B.source_info(self.pack))
        good = json.loads(json.dumps(cold.to_dict()))
        self.assertEqual([list(st) for st in good["stats"].values()], [list(B.STATS_ORDER)] * 3)

        def products(br):
            return (RP.dumps_json(RP.bridge_payload(br)),
                    RP.dumps_json(RP.strip_volatile(br.to_dict()), compact=True))

        reordered = [("sort_keys", json.loads(json.dumps(good, sort_keys=True))),
                     ("pairs reversed", dict(good, stats=dict(reversed(list(good["stats"].items()))))),
                     ("keys reversed", dict(good, stats={n: dict(reversed(list(st.items())))
                                                         for n, st in good["stats"].items()}))]
        for label, payload in reordered:
            self.assertNotEqual(json.dumps(payload["stats"]), json.dumps(good["stats"]), label)
            path = self._write("bridge.json.gz", payload)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                got = B.Bridge.build_or_load(self.pack, path)
            self.assertEqual(products(got), products(cold), label)
            self.assertEqual(json.dumps(got.stats), json.dumps(cold.stats), label)
        # what the reports wrote before: the cache's own order
        with mock.patch.object(B, "_stats_in_order", side_effect=dict):
            kept = B.Bridge.from_dict(reordered[0][1])
        self.assertNotEqual(products(kept)[0], products(cold)[0])

    def test_a_pack_that_loads_its_languages_lazily_reuses_the_cache(self):
        """r9 (E3): the English check loads its pack with Greek only; Hebrew and Latin are loaded on demand.  The
        streams ``source_info`` records then depended on when it was taken, so the cache (written after the build
        had loaded all three) never matched and was rebuilt on every run.  ``build_or_load`` loads the languages
        of ``PAIRS`` first: built then loaded, and a cache written from a pack holding all three is reused."""
        def lazy():
            return P.ConcordancePack(self.root / "pack", langs=("greek",))
        cache = Path(tempfile.mkdtemp(prefix="lz_", dir=_SANDBOX)) / "bridge.json.gz"
        with mock.patch.object(B.Bridge, "build", side_effect=self._builder()):
            self.assertEqual(B.Bridge.build_or_load(lazy(), cache).cache_status, B.CACHE_BUILT)
        full = Path(tempfile.mkdtemp(prefix="lz_", dir=_SANDBOX)) / "bridge.json.gz"
        with mock.patch.object(B.Bridge, "build", side_effect=self._builder()):
            self.assertEqual(B.Bridge.build_or_load(P.ConcordancePack(self.root / "pack"), full).cache_status,
                             B.CACHE_BUILT)
        for path in (cache, full):
            before = (path.read_bytes(), path.stat().st_mtime_ns)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                got = B.Bridge.build_or_load(lazy(), path)
            self.assertEqual((got.cache_status, sorted(got.source["pack_rights"])),
                             (B.CACHE_LOADED, ["greek", "hebrew", "latin"]))
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
        self.assertEqual(cache.read_bytes(), full.read_bytes())

    def test_gzip_is_told_by_its_bytes_not_by_the_case_of_the_name(self):
        """verify r8 (pre-existing): ``Bridge.load`` took a name ending in lower-case ``.gz`` for gzip, so on a
        case-insensitive volume (Windows) the same cache opened as ``BRIDGE.JSON.GZ`` was read as text, refused
        and rebuilt, and ``write_cache_bytes`` then wrote plain JSON over the gzip file.  Simulated here with
        separate names: gzip bytes under an upper-case name and plain JSON under a ``.gz`` name are both read
        and reused."""
        src = Path(tempfile.mkdtemp(prefix="gz_", dir=_SANDBOX)) / "bridge.json.gz"
        with mock.patch.object(B.Bridge, "build", side_effect=self._builder()):
            B.Bridge.build_or_load(self.pack, src)
        gz = src.read_bytes()
        self.assertEqual(gz[:2], b"\x1f\x8b")
        plain = gzip.decompress(gz)
        for name, data in (("BRIDGE.JSON.GZ", gz), ("Bridge.Json.Gz", gz), ("bridge.json", gz),
                           ("bridge.json.gz", plain), ("BRIDGE.JSON.GZ", plain)):
            path = Path(tempfile.mkdtemp(prefix="gz_", dir=_SANDBOX)) / name
            path.write_bytes(data)
            self.assertEqual(B.Bridge.load(path).links, B.Bridge.load(src).links, name)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                self.assertEqual(B.Bridge.build_or_load(self.pack, path).cache_status, B.CACHE_LOADED, name)
            self.assertEqual(path.read_bytes(), data, name)

    def test_a_ratio_json_cannot_hold_is_used_unsaved(self):
        """``exact_ratio`` takes a ``Fraction``; ``Bridge.save`` cannot write one as JSON (TypeError), so
        ``build_or_load`` returns the bridge without writing the cache, as on an unwritable cache folder (verify
        r4: the TypeError left ``build_or_load``)."""
        prm = {"partner_dice_ratio": Fraction(1, 2)}
        cache = Path(tempfile.mkdtemp(prefix="fr_", dir=_SANDBOX)) / "bridge.json.gz"
        with self.assertRaises(TypeError):
            _bridge(TIE, prm).save(cache)
        for _ in range(2):                                          # nothing written, so built each time
            with mock.patch.object(B.Bridge, "build", side_effect=self._builder()) as bd:
                got = B.Bridge.build_or_load(self.pack, cache, params=prm)
                self.assertEqual(bd.call_count, 1)
            self.assertEqual(got.partners("greek", 10, "hebrew"), frozenset({1, 2}))
            self.assertEqual(sorted(p.name for p in cache.parent.iterdir()), [])


class SyntheticBuildTests(unittest.TestCase):
    """``Bridge.build`` on units with an exact Dice tie (``pair_units`` replaced, so no mapping is involved):
    Greek 10 occurs in 20 units, Hebrew 1 in 10 of them only (Dice 2/3, the 1:1 link), Hebrew 2 in 5 of them and
    5 others (Dice 1/3 = 0.5 x 2/3); every other unit holds lemmas of its own."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="synth_", dir=_SANDBOX))
        cls.pack = _lemma_pack(cls.root / "pack", {"hebrew": range(500, 800), "greek": [10] + list(range(600, 900))})
        units = []
        for u in range(300):
            heb = {1} if u < 10 else ({2} if u < 15 or 200 <= u < 205 else {500 + u})
            grc = {10} if u < 20 else {600 + u}
            units.append((u + 1, frozenset(heb), frozenset(grc)))
        cls.units = units

    def _pair_units(self, pack, a, b, aligned_only=True, books=None):
        return list(self.units) if (a, b) == ("hebrew", "greek") else []

    def test_cold_and_warm_build_or_load_agree_on_a_tie(self):
        cache = self.root / "bridge.json.gz"
        with mock.patch.object(B, "pair_units", side_effect=self._pair_units):
            cold = B.Bridge.build_or_load(self.pack, cache)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                warm = B.Bridge.build_or_load(self.pack, cache)
        self.assertEqual(cold.stats["heb-grc"]["units"], 300)
        self.assertEqual([(l.a_id, l.cooc, l.a_count, l.b_count, l.linked)
                          for l in cold.links_of("greek", 10, "hebrew")],
                         [(1, 10, 10, 20, True), (2, 5, 10, 20, False)])
        self.assertEqual(cold.partners("greek", 10, "hebrew"), frozenset({1, 2}))
        self.assertEqual(warm.links, cold.links)
        self.assertEqual(warm._partners, cold._partners)

    def test_a_cache_built_for_the_pairs_in_another_order_gives_the_same_products(self):
        """``Bridge.build(pack, pairs=<PAIRS reversed>).save(cache)`` is a complete cache that ``build_or_load``
        reuses; its stats are held in the build's order, so the bridge summary and the link product are byte for
        byte those of a cold ``build_or_load`` (verify r5)."""
        d = Path(tempfile.mkdtemp(prefix="order_", dir=_SANDBOX))
        with mock.patch.object(B, "pair_units", side_effect=self._pair_units):
            cold = B.Bridge.build_or_load(self.pack, d / "cold.json.gz")
            other = B.Bridge.build(self.pack, pairs=tuple(reversed(B.PAIRS)))
            self.assertEqual(list(other.stats), sorted(B.PAIR_NAMES.values()))
            other.save(d / "bridge.json.gz")
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                warm = B.Bridge.build_or_load(self.pack, d / "bridge.json.gz")
        for br in (cold, warm):
            self.assertEqual([list(st) for st in br.stats.values()], [list(B.STATS_ORDER)] * 3)
        self.assertEqual(RP.dumps_json(RP.bridge_payload(warm)), RP.dumps_json(RP.bridge_payload(cold)))
        self.assertEqual(RP.dumps_json(RP.strip_volatile(warm.to_dict()), compact=True),
                         RP.dumps_json(RP.strip_volatile(cold.to_dict()), compact=True))


#: The counts of Ruth 1:5's cold / warm flip on 2bebbc3 (lat-heb, a Hebrew lemma and its kept Latin links, measured
#: 6 Dec 2026) as (Hebrew id, cooc, a_count) with Greek 50 (b_count 76) over 3000 units: Dice 64/299 (the best,
#: 1:1), 14/95, 20/187 and 6/49.  Exactly, 20/187 = 0.10695... is below 1/2 x 64/299 = 0.10702...; as the cache
#: stores them, 0.107 is exactly 0.5 x 0.214, so a rule on the stored floats admits Hebrew 13.
ROUNDED_CUT = ((11, 32, 223), (12, 7, 19), (13, 10, 111), (14, 6, 22))


class RoundedCutTests(unittest.TestCase):
    """``Bridge.build`` (``pair_units`` replaced) on units that give the counts of ``ROUNDED_CUT`` with the default
    parameters, then the same ``build_or_load`` warm: the cold and the warm bridge decide on the same exact numbers
    (stats-lexical r5 regress, Ruth 1:5: 2bebbc3 gave 3 partners cold and 4 warm)."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="cut_", dir=_SANDBOX))
        cls.pack = _lemma_pack(cls.root / "pack", {"hebrew": [h for h, _c, _n in ROUNDED_CUT], "greek": [50]})
        heb = {u: set() for u in range(3000)}
        inside, outside = 0, 76                              # Greek 50 is in units 0-75
        for h, cooc, count in ROUNDED_CUT:
            for u in list(range(inside, inside + cooc)) + list(range(outside, outside + count - cooc)):
                heb[u].add(h)
            inside, outside = inside + cooc, outside + count - cooc
        # a lemma of its own (in no pack, in one unit: never a candidate) where a side would be empty
        cls.units = [(u + 1, frozenset(heb[u] or {10000 + u}), frozenset({50} if u < 76 else {20000 + u}))
                     for u in range(3000)]

    def _pair_units(self, pack, a, b, aligned_only=True, books=None):
        return list(self.units) if (a, b) == ("hebrew", "greek") else []

    def test_a_dice_rounded_onto_the_cut_counts_neither_cold_nor_warm(self):
        cache = self.root / "bridge.json.gz"
        with mock.patch.object(B, "pair_units", side_effect=self._pair_units):
            cold = B.Bridge.build_or_load(self.pack, cache)                     # built, cache written
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                warm = B.Bridge.build_or_load(self.pack, cache)                 # read from the cache
        got = [(l.a_id, l.cooc, l.a_count, l.b_count, l.linked) for l in cold.links_of("greek", 50, "hebrew")]
        self.assertEqual(got, [(11, 32, 223, 76, True), (12, 7, 19, 76, False), (14, 6, 22, 76, False),
                               (13, 10, 111, 76, False)])
        self.assertLess(B.dice_exact(10, 111, 76), Fraction(1, 2) * B.dice_exact(32, 223, 76))
        with gzip.open(cache, "rt", encoding="utf-8") as fh:
            stored = {r["a_id"]: r["dice"] for r in json.load(fh)["links"]["heb-grc"]}
        self.assertEqual((stored[13], stored[11]), (0.107, 0.214))
        self.assertEqual(stored[13], 0.5 * stored[11])                          # on the cut, as stored
        for label, br in (("cold", cold), ("warm", warm)):
            self.assertEqual(br.partners("greek", 50, "hebrew"), frozenset({11, 12, 14}), label)
            self.assertEqual(br.partners("hebrew", 13, "greek"), frozenset({50}), label)
        self.assertEqual(warm.links, cold.links)
        self.assertEqual(warm._partners, cold._partners)
        self.assertEqual(RP.dumps_json(RP.bridge_payload(warm)), RP.dumps_json(RP.bridge_payload(cold)))
        # what the warm run decided on 2bebbc3 (the rule on the floats read from the cache): a 4th partner
        rounded = B.Bridge({n: [dataclass_replace(l, g2=round(l.g2, 4), dice=round(l.dice, 4)) for l in ls]
                            for n, ls in warm.links.items()}, warm.params, {}, warm.stats)
        self.assertEqual(_float_rule_on_cache(rounded, "greek", 50, "hebrew"), frozenset({11, 12, 13, 14}))
        self.assertEqual(_float_rule_on_cache(cold, "greek", 50, "hebrew"), frozenset({11, 12, 14}))


class BuildInvariantTests(unittest.TestCase):
    """What ``Bridge.build`` writes always passes the checks of a reused cache (``_check_pair_build``,
    ``_lemmas_match``), for several parameter sets, on pseudo-random units (``pair_units`` replaced) whose few,
    skewed lemmas give ties of G2, lemmas with more candidates than ``top_k`` and links kept from one side only."""

    PARAMS = ({}, {"top_k": 1}, {"top_k": 2, "min_cooc": 2, "min_g2": 0.0},
              {"top_k": 1, "min_cooc": 1, "min_g2": 0.0}, {"top_k": 3, "min_g2": 3.84})

    @classmethod
    def setUpClass(cls):
        rnd = random.Random(20261205)
        units = []
        for u in range(800):
            heb = {min(int(rnd.paretovariate(1.1)), 30) for _ in range(rnd.randint(1, 4))}
            grc = {100 + h + rnd.choice((0, 0, 0, 1, 2)) for h in heb if rnd.random() < 0.8}
            grc |= {100 + min(int(rnd.paretovariate(0.9)), 32) for _ in range(rnd.randint(0, 2))}
            units.append((u + 1, frozenset(heb), frozenset(grc or {101})))
        # exact ties: Hebrew 41 with Greek 141 and 142, Greek 143 with Hebrew 42 and 43 (equal counts, so equal
        # G2, Dice and cooc: the ids decide the ranks and the 1:1 link)
        tied = [({41}, {141 if i < 10 else 142}) for i in range(20)] + [({1}, {141}), ({1}, {142})] * 2
        tied += [({42 if i < 10 else 43}, {143}) for i in range(20)] + [({42}, {101}), ({43}, {101})] * 2
        units += [(len(units) + 1 + i, frozenset(h), frozenset(g)) for i, (h, g) in enumerate(tied)]
        cls.units = units
        cls.root = Path(tempfile.mkdtemp(prefix="inv_", dir=_SANDBOX))
        cls.pack = _lemma_pack(cls.root / "pack", {"hebrew": list(range(1, 31)) + [41, 42, 43],
                                                   "greek": list(range(101, 133)) + [141, 142, 143]})

    def _pair_units(self, pack, a, b, aligned_only=True, books=None):
        return list(self.units) if (a, b) == ("hebrew", "greek") else []

    def test_every_build_passes_the_cache_checks_and_is_reused(self):
        seen = {"rank above top_k": 0, "equal g2 of one lemma": 0, "linked": 0}
        for i, prm in enumerate(self.PARAMS):
            cache = self.root / ("bridge-%d.json.gz" % i)
            with mock.patch.object(B, "pair_units", side_effect=self._pair_units):
                built = B.Bridge.build_or_load(self.pack, cache, params=prm)
                with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                    warm = B.Bridge.build_or_load(self.pack, cache, params=prm)
            self.assertEqual(warm.links, built.links, prm)
            self.assertEqual(warm._partners, built._partners, prm)
            self.assertTrue(B._lemmas_match(built, self.pack), prm)
            links = built.links["heb-grc"]
            self.assertGreater(len(links), 20, prm)
            top_k = built.params["top_k"]
            seen["rank above top_k"] += sum(1 for l in links if l.rank > top_k)
            seen["linked"] += sum(1 for l in links if l.linked)
            for side in ("a_id", "b_id"):
                g2s = [(getattr(l, side), l.g2) for l in links]
                seen["equal g2 of one lemma"] += len(g2s) - len(set(g2s))
        self.assertTrue(all(seen.values()), seen)                   # the cases the checks must get right occur

    def test_random_small_builds_are_accepted_with_the_same_partners(self):
        """1500 seeded random builds (``_learn_pair`` as ``Bridge.build`` calls it; 1-12 lemmas a side, drawn with
        skew, part of the Greek ids copying the Hebrew ones; 1-120 units; ``top_k`` 0-20, ``min_cooc`` 0-3,
        ``min_g2`` -1 to 10.83) pass the cache checks after a JSON round trip, with the same partners: no
        candidate bound refuses what the build writes, also with ``top_k`` 0 and sides of different sizes (verify
        r6: a bound that counted a side's own lemmas, or applied to ``top_k`` 0, passed every other test)."""
        class NoLemmas:                                             # _learn_pair writes "" for a lemma string
            def lang(self, lang):
                return self

            def lemma(self, lemma_id):
                return None

        rnd = random.Random(20261206)
        seen = {"top_k 0 with an unkept candidate": 0, "sides of different sizes": 0, "rank above top_k": 0,
                "a rank of top_k": 0}
        for trial in range(1500):
            na, nb, skew = rnd.randint(1, 12), rnd.randint(1, 12), rnd.choice((0.6, 1.0, 1.5))
            units = []
            for u in range(rnd.randint(1, 120)):
                sa = {min(int(rnd.paretovariate(skew)), na) for _ in range(rnd.randint(1, 4))}
                sb = {100 + min(int(rnd.paretovariate(skew)), nb) for _ in range(rnd.randint(1, 4))}
                if rnd.random() < 0.6:
                    sb |= {100 + x for x in sa if x <= nb}
                units.append((u + 1, frozenset(sa), frozenset(sb)))
            prm = dict(B.DEFAULT_PARAMS, top_k=rnd.choice((0, 1, 2, 3, 5, 20)), min_cooc=rnd.randint(0, 3),
                       min_g2=rnd.choice((-1.0, 0.0, 3.84, 10.83)))
            links, st = B._learn_pair(NoLemmas(), "hebrew", "greek", units, prm)
            built = B.Bridge({"heb-grc": links}, prm, {}, {"heb-grc": st})
            try:
                loaded = B.Bridge.from_dict(json.loads(json.dumps(built.to_dict())))
            except ValueError as exc:
                self.fail("trial %d, top_k %d, min_cooc %d, min_g2 %r: %s"
                          % (trial, prm["top_k"], prm["min_cooc"], prm["min_g2"], exc))
            self.assertEqual(loaded._partners, built._partners, trial)
            top_k = prm["top_k"]
            seen["top_k 0 with an unkept candidate"] += top_k == 0 and st["candidates"] > len(links)
            seen["sides of different sizes"] += len({l.a_id for l in links}) != len({l.b_id for l in links})
            seen["rank above top_k"] += any(l.rank > top_k for l in links)
            seen["a rank of top_k"] += top_k > 0 and any(l.rank == top_k for l in links)
        self.assertTrue(all(v >= 20 for v in seen.values()), seen)


# ---------------------------------------------------------------------------------------------------
# real data
# ---------------------------------------------------------------------------------------------------

_REAL_PACK = P.default_pack_dir()
_HAVE_PACK = all((_REAL_PACK / P.pack_file(l)).is_file() for l in ("greek", "hebrew", "latin"))


def _cache_dir() -> Path:
    env = os.environ.get("CTS_TRILINGUAL_TEST_CACHE")
    if env:
        p = Path(env).resolve()
        if ROOT not in p.parents and p != ROOT:
            p.mkdir(parents=True, exist_ok=True)
            return p
    return Path(tempfile.mkdtemp(prefix="real_cache_", dir=_SANDBOX))


@unittest.skipUnless(_HAVE_PACK, "committed Concordance pack not found")
class RealBridgeTests(unittest.TestCase):
    """The committed pack (about 15 s to build the bridge)."""

    def test_fresh_round_trip_and_cached_bridge_have_the_same_partners(self):
        pk = P.ConcordancePack(None, open_only=True)
        fresh = B.Bridge.build(pk)
        cache = _cache_dir() / "bridge.json.gz"
        B.Bridge.build_or_load(pk, cache)                                 # reuses a matching test cache, else writes
        with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
            cached = B.Bridge.build_or_load(pk, cache)
        for label, other in (("round trip", _round_trip(fresh)), ("cache", cached)):
            # counts and names only: an assertEqual diff of ~68,000 links would take minutes to render
            self.assertEqual(sorted(other.links), sorted(fresh.links), label)
            links_differ = sum(1 for n in fresh.links for x, y in zip(fresh.links[n], other.links[n]) if x != y)
            self.assertEqual((links_differ, [len(other.links[n]) for n in sorted(fresh.links)]),
                             (0, [len(fresh.links[n]) for n in sorted(fresh.links)]), label)
            diff = [(k, i) for k in fresh._partners for i in fresh._partners[k]
                    if fresh._partners[k][i] != other._partners.get(k, {}).get(i)]
            self.assertEqual(len(diff), 0, (label, diff[:10]))
        with self.subTest("public snapshot"):
            fx.require_public_snapshot(self, exports=False, pack=True, what="the partner sets 4-decimal values flip")
            loaded = _round_trip(fresh)
            rounded = B.Bridge({n: [dataclass_replace(l, g2=round(l.g2, 4), dice=round(l.dice, 4)) for l in ls]
                                for n, ls in loaded.links.items()}, loaded.params, {}, loaded.stats)
            flipped = sum(1 for (x, y) in (("hebrew", "greek"), ("greek", "hebrew"), ("latin", "greek"),
                                           ("greek", "latin"), ("latin", "hebrew"), ("hebrew", "latin"))
                          for i in fresh._partners.get((x, y), {})
                          if _float_rule_on_cache(rounded, x, i, y) != fresh.partners(x, i, y))
            self.assertEqual(flipped, 58)


def setUpModule() -> None:
    os.makedirs(_SANDBOX, exist_ok=True)      # again when a run that mixes modules comes back to this one


def tearDownModule() -> None:
    shutil.rmtree(_SANDBOX, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
