"""Pinned fingerprint of the public chapter exports and Concordance pack (the "public snapshot").

Real-data tests of the trilingual layer assert exact numbers that were measured on the committed exports and
Concordance pack of GitHub main 8cba0d5 (1,291 Greek / 929 Hebrew / 1,298 Latin chapter files, the pack's
208,028 / 353,687 / 311,390 lemma-verse pairs ...).  The owner's local Studio may hold newer exports (on 5 Dec 2026:
Greek Daniel 13-14 (Susanna, Bel), Tobit, readings of the Codex Sinaiticus Project OT witness "א (01) [CSP-OT]").
Those numbers are facts about one snapshot, not invariants, so a test that asserts them first checks that the
inputs ARE that snapshot (``matches_public``) and otherwise skips the exact assertions, naming what differs,
while the invariant checks still run ("local mode", see ``tests/trilingual_fixtures.py``).

The expected values are vendored in ``vendored/public_snapshot.json`` together with how they were computed.
Nothing here writes a file; ``python -m studio.trilingual.snapshot`` prints a fingerprint (JSON) to stdout.

Fingerprint rules (``METHOD_VERSION`` 1)
---------------------------------------
Exports, per language (``<exports root>/Saints-<Lang>-Critical-Text``):

* files: every regular file whose name ends in ``.json`` anywhere below the language folder (recursively).  The
  layer reads only ``<division>/<NN_Book>/<NN_Book>_<CC>_Critical_Text.json``; pinning every JSON file is a
  superset, so a stray copy that a reader could pick up also changes the fingerprint.  The ``.md`` / ``.tsv``
  renderings and ``README.md`` are NOT included: the layer never reads them (a documentation-only change must not
  switch the exact-count tests off);
* file digest ("text digest"): sha256 of the file's bytes with every CR LF replaced by LF.  JSON cannot hold a raw
  CR inside a string, so this only removes line-ending differences: a Windows checkout with
  ``core.autocrlf=true`` (or an exporter that wrote CR LF) gives the same digest as the committed LF bytes;
* relative path: relative to the exports root, ``/`` separators, NFC (``Saints-Greek-Critical-Text/01_Law/...``);
* book group: the file's folder relative to the language folder (``01_Law/01_Genesis``; a file at another depth
  is grouped under its own folder);
* rollups: ``names`` = sha256 of the UTF-8 lines ``<relative path>\\n``; ``digest`` = sha256 of the lines
  ``<relative path>\\t<text digest>\\n``; both over the files sorted by relative path (code-point order, never
  the operating system's listing order).  Per book group and per language.

Concordance pack (``<pack dir>``, top level only): exactly the files ``studio.trilingual.pack`` reads --
``manifest.json`` and ``saints-concordance-{heb,grc,lat}.json.gz`` / ``-lex.json.gz``.  ``manifest.json`` gets the
text digest; a ``.json.gz`` gets the text digest of its DECOMPRESSED bytes (never the gzip bytes: zlib
implementations, levels and gzip headers differ while the payload is the same).  ``manifest_sha256`` is the
manifest's text digest; the pack ``digest`` is sha256 of ``<file name>\\t<digest>\\n`` over the files present,
sorted by name (an absent file contributes ``<file name>\\t-\\n``).  ``saints-concordance-decoder.js``, the hubs
file, the CSV and ``CONCORDANCE_REPORT.md`` are not read by the layer and are not pinned.

Speed: per-file digests are cached within a process by (absolute path, mtime_ns, size).  ``matches_public`` first
compares the file listings (names and counts per book group, no file read); only when every listing agrees does it
hash file contents -- so newer local exports (extra chapters or books) are told apart without reading them, and the
public snapshot costs one pass over its JSON (about 0.5 GB; 1.0 s measured on the Linux container on 5 Dec 2026).

Every path that leaves this module is relative (``/`` separators) or a label (``exports.portable_location``).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .refs import LANGS, norm_lang

METHOD_VERSION = 1
SCHEMA = "saints-trilingual-public-snapshot/v1"
VENDORED_PATH = Path(__file__).resolve().parent / "vendored" / "public_snapshot.json"

#: Files of the Concordance pack that ``studio.trilingual.pack`` reads (and that the fingerprint pins).
PACK_FILES: Tuple[str, ...] = tuple(
    ["manifest.json"]
    + ["saints-concordance-%s%s.json.gz" % (code, suffix) for code in ("heb", "grc", "lat") for suffix in ("", "-lex")]
)

#: How many individual differences a summary names before it says "... and N more".
SUMMARY_LIMIT = 6

_DIGEST_CACHE: Dict[Tuple[str, int, int, str], str] = {}
STATS: Dict[str, int] = {"hashed": 0, "cache_hits": 0}


# ---------------------------------------------------------------------------------------------------
# Digests
# ---------------------------------------------------------------------------------------------------

def text_digest_bytes(data: bytes) -> str:
    """sha256 (hex) of ``data`` with CR LF replaced by LF (the "text digest" of the module docstring)."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _file_digest(path: Union[str, Path], kind: str = "text", st: Optional[os.stat_result] = None) -> str:
    """Text digest of a file (``kind='text'``) or of its decompressed gzip payload (``kind='gzip'``), cached by
    (absolute path, mtime_ns, size)."""
    p = str(path)
    if st is None:
        st = os.stat(p)
    key = (os.path.abspath(p), int(st.st_mtime_ns), int(st.st_size), kind)
    hit = _DIGEST_CACHE.get(key)
    if hit is not None:
        STATS["cache_hits"] += 1
        return hit
    if kind == "gzip":
        with gzip.open(p, "rb") as fh:
            data = fh.read()
    else:
        with open(p, "rb") as fh:
            data = fh.read()
    digest = text_digest_bytes(data)
    _DIGEST_CACHE[key] = digest
    STATS["hashed"] += 1
    return digest


def file_text_digest(path: Union[str, Path]) -> str:
    """The text digest of one file (CR LF -> LF; ``text_digest_bytes``), cached like the fingerprint's own
    digests.  Used by the lemmatizer cache fingerprint, so a cache built from LF files is reused on a checkout
    with CR LF line endings."""
    return _file_digest(path, "text")


def clear_cache() -> None:
    """Forget cached file digests (they are keyed by mtime and size, so this is rarely needed)."""
    _DIGEST_CACHE.clear()
    _load.cache_clear()
    STATS["hashed"] = STATS["cache_hits"] = 0


def _rollup(lines: Iterable[str]) -> str:
    h = hashlib.sha256()
    for line in lines:
        h.update(line.encode("utf-8"))
    return h.hexdigest()


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


# ---------------------------------------------------------------------------------------------------
# Listings
# ---------------------------------------------------------------------------------------------------

def _walk_json(base: Path) -> List[Tuple[str, str, os.stat_result]]:
    """(path relative to ``base`` with '/', absolute path, stat) of every ``*.json`` file below ``base``, sorted by
    the relative path.  Uses ``os.scandir`` (stat comes with the listing on Windows).  Follows folder links like
    the exports reader does, visiting each real folder once (no loop)."""
    out: List[Tuple[str, str, os.stat_result]] = []
    stack: List[Tuple[str, str]] = [(str(base), "")]
    seen = set()
    while stack:
        folder, prefix = stack.pop()
        real = os.path.normcase(os.path.realpath(folder))
        if real in seen:
            continue
        seen.add(real)
        try:
            with os.scandir(folder) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            rel = prefix + _nfc(e.name)
            try:
                if e.is_dir():
                    stack.append((e.path, rel + "/"))
                elif e.is_file() and e.name.lower().endswith(".json"):
                    out.append((rel, e.path, e.stat()))
            except OSError:
                continue
    out.sort(key=lambda t: t[0])
    return out


def _group_of(rel_in_lang: str) -> str:
    """Book group of a path relative to the language folder: its folder ('01_Law/01_Genesis'; '' at the top)."""
    return rel_in_lang.rsplit("/", 1)[0] if "/" in rel_in_lang else ""


def _language_listing(exports_root: Path, lang: str) -> Dict[str, Any]:
    from .exports import EXPORT_DIRS
    dirname = EXPORT_DIRS[lang]
    base = exports_root / dirname
    if not base.is_dir():
        return {"dir": dirname, "present": False, "groups": {}}
    groups: Dict[str, List[Tuple[str, str, os.stat_result]]] = {}
    for rel, abspath, st in _walk_json(base):
        groups.setdefault(_group_of(rel), []).append(("%s/%s" % (dirname, rel), abspath, st))
    return {"dir": dirname, "present": True, "groups": groups}


def _names_digest(files: Sequence[Tuple[str, str, Any]]) -> str:
    return _rollup("%s\n" % rel for rel, _a, _s in files)


def _content_digest(files: Sequence[Tuple[str, str, Any]]) -> str:
    return _rollup("%s\t%s\n" % (rel, _file_digest(abspath, "text", st)) for rel, abspath, st in files)


# ---------------------------------------------------------------------------------------------------
# Fingerprints
# ---------------------------------------------------------------------------------------------------

def exports_fingerprint(exports_root: Optional[Any] = None, langs: Sequence[str] = LANGS, *,
                        hash_contents: bool = True) -> Dict[str, Any]:
    """Fingerprint of the chapter exports under ``exports_root`` (default: ``exports.default_exports_root()``).

    ``{lang: {"dir", "present", "files", "names", "digest", "groups": {group: {"files", "names", "digest"}}}}``;
    ``digest`` values are ``None`` when ``hash_contents`` is false.
    """
    from .exports import default_exports_root
    root = Path(exports_root) if exports_root is not None else default_exports_root()
    out: Dict[str, Any] = {}
    for lang in langs:
        lang = norm_lang(lang)
        listing = _language_listing(root, lang)
        groups = listing["groups"]
        all_files = sorted((f for fs in groups.values() for f in fs), key=lambda t: t[0])
        entry: Dict[str, Any] = {"dir": listing["dir"], "present": listing["present"], "files": len(all_files),
                                 "names": _names_digest(all_files),
                                 "digest": _content_digest(all_files) if hash_contents else None, "groups": {}}
        for g in sorted(groups):
            fs = groups[g]
            entry["groups"][g] = {"files": len(fs), "names": _names_digest(fs),
                                  "digest": _content_digest(fs) if hash_contents else None}
        out[lang] = entry
    return out


def pack_fingerprint(pack_dir: Optional[Any] = None) -> Dict[str, Any]:
    """Fingerprint of the Concordance pack files the layer reads (``PACK_FILES``) under ``pack_dir`` (default:
    ``pack.default_pack_dir()``): ``{"present", "files": {name: digest | None}, "manifest_sha256", "digest"}``."""
    from .pack import default_pack_dir
    base = Path(pack_dir) if pack_dir is not None else default_pack_dir()
    files: Dict[str, Optional[str]] = {}
    for name in PACK_FILES:
        p = base / name
        try:
            st = os.stat(p)
        except OSError:
            files[name] = None
            continue
        if not os.path.isfile(p):
            files[name] = None
            continue
        try:
            files[name] = _file_digest(p, "gzip" if name.endswith(".gz") else "text", st)
        except (OSError, EOFError, gzip.BadGzipFile) as exc:
            files[name] = "unreadable:%s" % type(exc).__name__
    digest = _rollup("%s\t%s\n" % (n, files[n] or "-") for n in sorted(files))
    return {"present": base.is_dir(), "files": files, "manifest_sha256": files.get("manifest.json"),
            "digest": digest}


def compute_public_snapshot(exports_root: Optional[Any] = None, pack_dir: Optional[Any] = None, *,
                            repo_commit: str = "", measured: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """The structure stored in ``vendored/public_snapshot.json`` (computed from the given inputs)."""
    ex = exports_fingerprint(exports_root)
    pk = pack_fingerprint(pack_dir)
    return {
        "schema": SCHEMA,
        "method_version": METHOD_VERSION,
        "repo_commit": repo_commit,
        "measured": dict(measured or {}),
        "method": method_description(),
        "exports": ex,
        "pack": {"files": pk["files"], "manifest_sha256": pk["manifest_sha256"], "digest": pk["digest"]},
        "public_counts": {"chapter_json_files": {l: ex[l]["files"] for l in ex}},
        "provenance": provenance_note(repo_commit),
        "licence": LICENCE_NOTE,
    }


#: Licence of ``vendored/public_snapshot.json``: project data of this repository (digests and counts of its own
#: committed files; no edition text).
LICENCE_NOTE = ("MIT, as the rest of this repository (LICENSE); the file holds only sha256 digests and counts of "
                "this repository's committed chapter exports and Concordance pack, never their text")


def provenance_note(repo_commit: str = "") -> Dict[str, str]:
    """Where the stored fingerprint comes from (stored next to the expected values; ``measured`` says who ran it,
    on which checkout and when)."""
    return {
        "inputs": "Saints-Greek-Critical-Text, Saints-Hebrew-Critical-Text, Saints-Latin-Critical-Text and "
                  "Saints-Concordance-Pack of this repository at %s" % (repo_commit or "the given checkout"),
        "computed_by": "studio/trilingual/snapshot.py compute_public_snapshot (method_version %d; the rules are in "
                       "'method')" % METHOD_VERSION,
        "verify": "python -m studio.trilingual.snapshot --check",
    }


def method_description() -> Dict[str, str]:
    """The fingerprint rules in words (stored next to the expected values)."""
    return {
        "exports_files": "every *.json file below <exports root>/Saints-<Lang>-Critical-Text (recursive); .md, .tsv "
                         "and README.md excluded (the comparison layer never reads them)",
        "file_digest": "sha256 of the file bytes with CR LF replaced by LF (line-ending independent)",
        "relative_path": "relative to the exports root, '/' separators, NFC",
        "group": "folder of the file relative to the language folder ('01_Law/01_Genesis')",
        "names": "sha256 of the UTF-8 lines '<relative path> LF' sorted by relative path (code-point order)",
        "digest": "sha256 of the UTF-8 lines '<relative path> TAB <file digest> LF' sorted by relative path",
        "pack_files": ", ".join(PACK_FILES) + " (top level of the pack folder; the files studio.trilingual.pack reads)",
        "pack_file_digest": "manifest.json: file digest; *.json.gz: file digest of the DECOMPRESSED bytes "
                            "(never gzip bytes)",
        "pack_digest": "sha256 of the UTF-8 lines '<file name> TAB <digest, or - when absent> LF' sorted by file name",
        "code": "studio/trilingual/snapshot.py (exports_fingerprint, pack_fingerprint)",
    }


# ---------------------------------------------------------------------------------------------------
# The vendored public snapshot
# ---------------------------------------------------------------------------------------------------

@lru_cache(maxsize=4)
def _load(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if data.get("schema") != SCHEMA:
        raise ValueError("%s: unsupported snapshot schema %r" % (Path(path).name, data.get("schema")))
    if int(data.get("method_version", 0)) != METHOD_VERSION:
        raise ValueError("%s: fingerprint method %r, this code computes %d"
                         % (Path(path).name, data.get("method_version"), METHOD_VERSION))
    return data


def load_public_snapshot(path: Optional[Any] = None) -> Dict[str, Any]:
    """The vendored expected values (``vendored/public_snapshot.json`` unless ``path`` is given)."""
    return _load(str(path) if path is not None else str(VENDORED_PATH))


def _public(public: Optional[Union[Mapping[str, Any], str, Path]]) -> Mapping[str, Any]:
    if public is None:
        return load_public_snapshot()
    if isinstance(public, Mapping):
        return public
    return load_public_snapshot(public)


def _short(d: Optional[str]) -> str:
    return (d or "-")[:12]


def _compare_language(lang: str, root: Path, want: Mapping[str, Any], full: bool) -> Dict[str, Any]:
    listing = _language_listing(root, lang)
    groups = listing["groups"]
    res: Dict[str, Any] = {"dir": listing["dir"], "present": listing["present"],
                           "files": sum(len(v) for v in groups.values()), "public_files": want.get("files"),
                           "match": False, "contents_compared": False, "differences": []}
    diffs: List[str] = res["differences"]
    if not listing["present"]:
        diffs.append("%s: folder %s absent (public snapshot: %s JSON files)" % (lang, listing["dir"], want.get("files")))
        return res
    want_groups: Mapping[str, Any] = want.get("groups") or {}
    listing_diff = False
    for g in sorted(set(groups) | set(want_groups)):
        have, exp = groups.get(g), want_groups.get(g)
        label = "%s %s" % (lang, g or "(top level)")
        if have is None:
            diffs.append("%s: absent (public snapshot: %d JSON files)" % (label, exp["files"]))
            listing_diff = True
        elif exp is None:
            diffs.append("%s: %d JSON files not in the public snapshot" % (label, len(have)))
            listing_diff = True
        elif len(have) != exp["files"] or _names_digest(have) != exp["names"]:
            diffs.append("%s: %d JSON files (public snapshot %d; file names differ)" % (label, len(have), exp["files"])
                         if len(have) == exp["files"] else
                         "%s: %d JSON files (public snapshot %d)" % (label, len(have), exp["files"]))
            listing_diff = True
    if listing_diff and not full:
        return res
    res["contents_compared"] = True
    for g in sorted(set(groups) & set(want_groups)):
        have, exp = groups[g], want_groups[g]
        if len(have) == exp["files"] and _names_digest(have) == exp["names"] and _content_digest(have) != exp["digest"]:
            diffs.append("%s %s: file contents differ from the public snapshot" % (lang, g or "(top level)"))
    if not diffs:
        all_files = sorted((f for fs in groups.values() for f in fs), key=lambda t: t[0])
        digest = _content_digest(all_files)
        res["digest"] = digest
        if digest != want.get("digest"):   # cannot happen when every group agrees; kept as a guard
            diffs.append("%s: rolled-up digest %s differs from the public %s" % (lang, _short(digest),
                                                                                 _short(want.get("digest"))))
    res["match"] = not diffs
    return res


def _compare_pack(pack_dir: Path, want: Mapping[str, Any]) -> Dict[str, Any]:
    got = pack_fingerprint(pack_dir)
    diffs: List[str] = []
    want_files: Mapping[str, Any] = want.get("files") or {}
    for name in sorted(set(got["files"]) | set(want_files)):
        have, exp = got["files"].get(name), want_files.get(name)
        if have == exp:
            continue
        if have is None:
            diffs.append("pack %s: absent (public snapshot has it)" % name)
        elif exp is None:
            diffs.append("pack %s: present but not in the public snapshot" % name)
        else:
            diffs.append("pack %s: content differs from the public snapshot (%s, public %s)"
                         % (name, _short(have), _short(exp)))
    if not diffs and got["digest"] != want.get("digest"):
        diffs.append("pack: rolled-up digest %s differs from the public %s" % (_short(got["digest"]),
                                                                              _short(want.get("digest"))))
    return {"match": not diffs, "manifest_sha256": got["manifest_sha256"],
            "public_manifest_sha256": want.get("manifest_sha256"), "digest": got["digest"], "differences": diffs}


def matches_public(exports_root: Optional[Any] = None, pack_dir: Optional[Any] = None, *,
                   langs: Optional[Sequence[str]] = None, exports: bool = True, pack: bool = True,
                   full: bool = False, public: Optional[Union[Mapping[str, Any], str, Path]] = None
                   ) -> Tuple[bool, Dict[str, Any]]:
    """Do the inputs equal the pinned public snapshot?  Returns ``(ok, details)``.

    ``exports_root`` / ``pack_dir`` default to the readers' defaults (repository or the ``CTS_TRILINGUAL_*`` env
    variables).  ``langs`` limits the export check (default: all three); ``exports=False`` / ``pack=False`` leave a
    part out.  With ``full=False`` (default) the file contents are hashed only when every file listing agrees;
    ``full=True`` also compares the contents of the book groups whose listing agrees.  ``public`` replaces the
    vendored snapshot (a mapping or a path; used by tests).

    ``details``: ``{"snapshot": {repo_commit, method_version}, "inputs": {exports_root, pack_dir} (portable labels),
    "exports": {lang: {...}}, "pack": {...}, "differences": [...], "summary": str}``.
    """
    from .exports import default_exports_root, portable_location
    from .pack import default_pack_dir

    snap = _public(public)
    root = Path(exports_root) if exports_root is not None else default_exports_root()
    pdir = Path(pack_dir) if pack_dir is not None else default_pack_dir()
    details: Dict[str, Any] = {
        "snapshot": {"repo_commit": snap.get("repo_commit"), "method_version": snap.get("method_version")},
        "inputs": {"exports_root": portable_location(root) if exports else None,
                   "pack_dir": portable_location(pdir) if pack else None},
        "exports": {}, "pack": None, "differences": [],
    }
    ok = True
    if exports:
        for lang in (langs or LANGS):
            lang = norm_lang(lang)
            res = _compare_language(lang, root, (snap.get("exports") or {}).get(lang) or {}, full)
            details["exports"][lang] = res
            details["differences"].extend(res["differences"])
            ok = ok and res["match"]
    if pack:
        res = _compare_pack(pdir, snap.get("pack") or {})
        details["pack"] = res
        details["differences"].extend(res["differences"])
        ok = ok and res["match"]
    details["match"] = ok
    details["summary"] = summarize(details)
    return ok, details


def summarize(details: Mapping[str, Any], limit: int = SUMMARY_LIMIT) -> str:
    """One line for a skip message: what was compared and what differs."""
    commit = str((details.get("snapshot") or {}).get("repo_commit") or "?")[:7]
    parts = []
    if details.get("exports"):
        parts.append("exports (%s)" % ", ".join(details["exports"]))
    if details.get("pack") is not None:
        parts.append("Concordance pack")
    what = " and ".join(parts) or "nothing"
    diffs = list(details.get("differences") or [])
    if not diffs:
        return "%s match the public snapshot %s" % (what, commit)
    shown = "; ".join(diffs[:limit])
    more = "" if len(diffs) <= limit else "; ... and %d more" % (len(diffs) - limit)
    return "%s differ from the public snapshot %s: %s%s" % (what, commit, shown, more)


# ---------------------------------------------------------------------------------------------------
# Command line (prints only)
# ---------------------------------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio.trilingual.snapshot",
                                 description="Print the export / pack fingerprint (JSON) or check it against the "
                                             "vendored public snapshot. Writes no file.")
    ap.add_argument("--exports-root", default=None)
    ap.add_argument("--pack-dir", default=None)
    ap.add_argument("--check", action="store_true", help="compare with vendored/public_snapshot.json")
    ap.add_argument("--full", action="store_true", help="with --check: also compare contents of matching listings")
    ap.add_argument("--repo-commit", default="", help="commit recorded in the printed snapshot")
    args = ap.parse_args(argv)
    if args.check:
        ok, details = matches_public(args.exports_root, args.pack_dir, full=args.full)
        json.dump(details, sys.stdout, ensure_ascii=False, indent=1, sort_keys=True)
        sys.stdout.write("\n")
        return 0 if ok else 1
    json.dump(compute_public_snapshot(args.exports_root, args.pack_dir, repo_commit=args.repo_commit),
              sys.stdout, ensure_ascii=False, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


__all__ = [
    "METHOD_VERSION", "SCHEMA", "VENDORED_PATH", "PACK_FILES", "STATS", "text_digest_bytes", "file_text_digest",
    "clear_cache",
    "exports_fingerprint", "pack_fingerprint", "compute_public_snapshot", "method_description", "provenance_note",
    "LICENCE_NOTE",
    "load_public_snapshot", "matches_public", "summarize", "main",
]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
