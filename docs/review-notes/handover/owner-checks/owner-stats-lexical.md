# Owner checks for stats-lexical (all mandatory)

# Owner's independent Windows lexical regression (reported for 2bebbc3)

Reported by the owner from native Windows, quoted:

> `C.lexical_relation([[ ("εἶ", 7), ("εἰ", None) ], [("εἶ", 7)]])` currently borrows lemma 7 onto `εἰ` ("if") and logs
> `from_reading: 0`. It should preserve the direct lemma on `εἶ` ("you are"), leave `εἰ` unresolved, report the differing
> function word, and retain the same content relation with no repeated-content finding. Both spellings share a
> function-shaped bare key, so blanket exclusion would also erase the valid direct lemma.
>
> Independent ordinary same-reading-only variant `[[ ("ᾔδει", 5), ("Ἤδει", None) ], [("γῆ", 6)]]` currently logs a borrow
> `from_reading: 0` despite the documented other-reading-only rule.
>
> Existing positive cross-reading propagation should stay intact.

(C = studio.trilingual.compare.)

Reproduced in the main session (Linux) — output of C.lexical_relation:

At 2bebbc3:
- case 1: relation "same", readings[0].spelling_resolved = [{"token": "εἰ", "lemma_id": 7, "from_reading": 0}], function_words_differ false.
- case 2: relation "different" (confirmed), readings[0].spelling_resolved = [{"token": "Ἤδει", "lemma_id": 5, "from_reading": 0}].
- positive [[("λόγος", 3)], [("Λόγος", None)]]: relation "same", readings[1].spelling_resolved from_reading 0. (correct)

With stats-lexical r0.patch applied:
- case 1: relation "different", difference_confirmed true, reason "... one occurs more often in one reading (a repeated word)",
  readings[0].lemma_counts {"7": 2}, εἰ still borrowed from reading 0.  (WORSE: false repeated-content finding)
- case 2: readings[0].lemma_counts {"5": 2}, Ἤδει borrowed from its own reading 0.
- positive case unchanged (correct).

Required outcome (the owner's acceptance):
1. case 1: εἶ keeps its direct lemma 7 in both readings; εἰ is NOT given a lemma (it stays unresolved and is a function word,
   not unresolved content); function_words_differ is true (reading 0 has the function word εἰ, reading 1 does not);
   relation "same"; no repeated-lemma / repeated-content finding; lemma counts 7:1 in both readings.
   Do not fix this by excluding every token whose bare key is function-shaped: εἶ shares the bare key ει with εἰ, and its
   direct lemma must be kept.
2. case 2: no spelling borrow from the token's own reading (the documented rule is "in ANOTHER reading"); Ἤδει is not
   given lemma 5 from reading 0; no repeated-lemma count for 5 in reading 0.
3. positive cross-reading propagation stays: [[("λόγος", 3)], [("Λόγος", None)]] -> reading 1 takes lemma 3 from reading 0, "same".

---

# Owner's independent lemmatizer cache check (reported for 2bebbc3), quoted

> With the existing synthetic CLI World, build one lemmatizer cache, then correct one Greek lemma headword in both
> `saints-concordance-grc.json.gz` and `saints-concordance-grc-lex.json.gz`, keeping the valid manifest and its
> counts/licences identical. At 2bebbc3 a new cold build picks up the correction, but a warm build returns the stale
> headword. The lemmatizer fingerprint omits the actual pack payload digests while bridge source_info changes.
> Please make the repaired warm result match the cold result.
> I also confirmed bridge-only cold / warm / independent cold give identical reports and correct reuse flags. Cold bridge
> cache hashes differ because they serialize pair timings. Comparing direct `bridge build` runs covers the cold path that
> the existing `all` then `bridge build` determinism test warms up first.

Main-session reading (2bebbc3): lemmatize.fingerprint() records algorithm_version, the pack manifest text sha256,
open_only, the export digests and pack_rights -- but NOT the decompressed payload digests of the pack files, which
bridge.source_info() takes from snapshot.pack_fingerprint(pack.pack_dir)["files"]. So a pack whose payload changes
while manifest.json stays byte-identical reuses a stale lemmatizer cache (Lemmatizer.build_or_load ->
pack.same_cache_source). The synthetic CLI World is class World in tests/test_trilingual_cli.py (line ~177).

Acceptance: after the headword correction, a warm Lemmatizer.build_or_load (and the CLI paths that use it: compare/all,
english) gives exactly the cold result (the corrected headword; same resolutions); the cache is rebuilt, and the run's
reuse flag says rebuilt, not loaded. A pack change that does not touch the payloads the lemmatizer reads may still rebuild
(conservative). Line-ending / gzip-byte independence must stay (a CR LF manifest or a re-compressed .gz with identical
payload still reuses the cache), as bridge.source_info already guarantees via snapshot.pack_fingerprint.

---

## Owner's real-corpus Windows bridge baseline (reported by the owner on 2bebbc3)
Fresh bridge + lemmatizer caches 87.6 s, reuse 8.2 s; manifest reuse flags false/false then true/true; SHA-256 matched cold vs warm for the bridge Markdown, summary JSON, decompressed link JSON and summary/bridge.json. Check on Linux that after the fingerprint change an UNCHANGED committed pack still reuses both caches and cold vs warm product files stay byte-identical.

---

## Owner's prefix-guard cases (reported for 2bebbc3 on Windows; MANDATORY for the next round's existing tests)
Quoted from the owner:
> On Windows at 2bebbc3 the real Greek pack plus one training row with `ἀπέστη` and only candidate G0575 (lemma 9621,
> `ἀπό`, POS PREP) returns a false `[9621,1.0,1,"prefix"]`. Luke 4:13 has the verb `ἀπέστη` immediately before elided
> `ἀπ’`, with both G0868 and G0575 filed at that anchor. Paired positive control: the same helper with `ἔλυσεν` and
> candidate G3089 (11283, λύω) must still resolve to that verb via the legitimate augment. Both prefix scores are 2.
> This distinguishes the needed preposition guard from globally raising the threshold. The pack's `content` flag is
> true even for G0575, so it cannot serve as the only check.

Checks (add both to the stream's EXISTING lexical tests, tests/test_trilingual_stats_lexical.py; real Greek pack):
P1. Negative: training on the real Greek pack plus one training row whose token is `ἀπέστη` and whose only candidate is
    G0575 (lemma 9621, ἀπό, POS PREP) must NOT resolve `ἀπέστη` to 9621 by prefix: no `[9621, 1.0, 1, "prefix"]`; the
    token stays unresolved (or resolves only to a non-preposition verb lemma by a legitimate rule).
P2. Positive control: the same helper with `ἔλυσεν` and only candidate G3089 (lemma 11283, λύω) must STILL resolve to
    11283 via the legitimate augment (prefix score 2, like P1).
P3. The fix must be a preposition guard (a prefix match whose candidate lemma is a preposition / function lemma is
    refused for a longer content form), NOT a global raise of the prefix threshold: P1 and P2 have the same prefix score.
    Do not rely on the pack's `content` flag alone (it is true for G0575): use the POS (PREP) and/or
    lemmatize.GREEK_FUNCTION_FORMS / is_greek_function_token on the candidate lemma's headword.
P4. Real anchor: Luke 4:13 (`ἀπέστη` immediately before elided `ἀπ’`, with both G0868 ἀφίστημι and G0575 ἀπό filed at
    that anchor): `ἀπέστη` must not take ἀπό; report what it resolves to.
Report the hold-out resolution / precision before and after the guard.

## Owner's P5 (high-confidence co-occurrence path; reported for 2bebbc3 on Windows; MANDATORY)
> In addition to P1–P4, there is a high-confidence co-occurrence path on 2bebbc3: with the real Greek pack, five training
> rows containing `τάχει` with G1722 (ἐν, lemma 9189) as the only candidate, plus five `ἔλυσεν` rows with G3089, emit
> `[9189,1.0,5,"hc"]` for `τάχει` despite zero prefix strength. Luke 18:8 and Acts 12:7 have `ἐν τάχει`, which explains
> the co-occurrence. Please check the same preposition guard covers `hc` while preserving the genuine `ἔλυσεν` analysis.

P5. With the same helper as P1/P2 (`L._train_language("greek", lp, verses, dict(L.DEFAULT_PARAMS))["accented"]`) and
    rows = 5 x (["τάχει"], {G1722 -> 9189}) + 5 x (["ἔλυσεν"], {G3089 -> 11283}):
    `τάχει` must NOT give [9189, 1.0, 5, "hc"] (no lemma via hc or prefix to a preposition / function lemma);
    `ἔλυσεν` must still give 11283 (λύω). Probe: /tmp/claude-0/s/053848108704/scratchpad/work/roundc/main-p5/p5.py
    (run with the tree on sys.path).
    Main-session measurement (Linux, same probe): 2bebbc3 -> τάχει [9189, 1.0, 5, 'hc'], ἔλυσεν [11283, 1.0, 5, 'prefix'];
    stats-lexical sp-r2 (9929618b) -> τάχει [None, 1.0, 5, ''], ἔλυσεν [11283, 1.0, 5, 'prefix']. Later rounds must keep it.
