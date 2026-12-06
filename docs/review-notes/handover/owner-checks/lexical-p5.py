"""Owner P5 probe: high-confidence co-occurrence ('hc') path. usage: p5.py (run with PYTHONPATH=<tree>)"""
from studio.trilingual import lemmatize as L
from studio.trilingual.pack import ConcordancePack
pk = ConcordancePack("/home/user/saints-critical-text-studio/Saints-Concordance-Pack")
lp = pk.lang("greek")
en, luo = lp.lemma("G1722"), lp.lemma("G3089")
print("G1722", en.id, en.lemma, en.pos, "content", en.content, "| G3089", luo.id, luo.lemma, luo.pos)
rows = [(["τάχει"], {en.id})] * 5 + [(["ἔλυσεν"], {luo.id})] * 5
verses = [(1_000_000 + i, list(t), frozenset(ids)) for i, (t, ids) in enumerate(rows)]
acc = L._train_language("greek", lp, verses, dict(L.DEFAULT_PARAMS))["accented"]
print("P5 τάχει x5 {G1722} + ἔλυσεν x5 {G3089}: τάχει ->", acc.get(L.greek_accented("τάχει")),
      "| ἔλυσεν ->", acc.get(L.greek_accented("ἔλυσεν")))
