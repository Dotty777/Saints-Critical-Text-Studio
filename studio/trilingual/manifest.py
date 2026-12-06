"""Reproducibility manifest and witness manifest of the trilingual layer (non-voting).  Pure: writes nothing.

``report.py`` writes what this module builds; the CLI (``cli.py``) assembles one manifest per run.

Reproducibility manifest (``build_manifest``, written as ``<out>/manifest.json`` with every run)
    * the generator (``GENERATOR`` / ``GENERATOR_VERSION``, ``studio.__version__``), Python and platform;
    * the Studio checkout: git commit / branch read from ``.git`` (no network), and whether tracked files
      differ from that commit (``git status``; ``None`` when git is not available);
    * every input actually read, each with ``sha256`` (a file) or a rolled-up ``sha256`` (a tree: the
      sha256 of the sorted lines ``<relative path>\\t<sha256>\\t<bytes>``), its licence and distribution:
      chapter exports per language (``exports_inputs``), the Concordance pack (``pack_inputs``), versional
      inputs and TVTMS (``registry_inputs``), the Saints English files with the pinned commit
      (``english_inputs``) and the vendored data files (``vendored_inputs``);
    * the parameters and thresholds, the ``open_only`` flag, the caches used (built or loaded), the files
      written (path, bytes, sha256) and the wall times.  Timestamps and timings live ONLY in the manifest, so
      every other output of a run is byte-identical when the inputs are.

    Paths are given as ``display_path``: relative to the repository when inside it, else
    ``<label>/<relative>`` (the label names the input, e.g. ``<english-dir>/Joel.txt``), so a manifest
    does not depend on where a temporary folder was; the command line itself is recorded as given.

Licence gate (build spec section 6).  With ``open_only=True`` nothing local-only is named or counted: a
version record, a witness or an English file that is ``local_only`` is left out entirely (an input that
produced only local-only records is listed with ``open_records: []``).

Witness manifest (``witness_manifest`` / ``WitnessTally``)
    Every witness and version seen, with licence, tier, distribution, role and counts:

    * ``voting``          admitted witnesses of the chapter exports (``admitted_witnesses``);
    * ``apparatus-only``  apparatus witnesses of the chapter exports (``catalog.APPARATUS_ONLY`` editions,
                          e.g. the Old Greek of Daniel): recorded, never voting;
    * ``versional``       records of a ``versions.registry.VersionRegistry`` (Targums, Peshitta, Jerome's
                          Psalter iuxta Hebraeos): displayed, never voting;
    * ``keyed``           hand-keyed verified apparatus entries (``keyed_apparatus``): apparatus only;
    * ``undescribed``     (``open_only=False`` only) sigla that occur in readings without a witness entry.

    Counts per witness: chapter files listing it, books, verses with a reading by it
    (``witness_readings``), verses listing it as an apparatus witness, and apparatus readings it supports.
    Measured on whatever chapters the caller passes (the ``books`` / ``scope`` fields say which).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .. import catalog
from .exports import DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, classify_distribution, path_is_local_only
from .refs import LANGS, book as book_info, norm_lang

SCHEMA = "saints-trilingual-manifest/v1"
WITNESS_SCHEMA = "saints-trilingual-witness-manifest/v1"
GENERATOR = "studio.trilingual"
#: Bump when the layout or the format of the written outputs changes.
GENERATOR_VERSION = "1.0"

ROLE_VOTING = "voting"
ROLE_APPARATUS = "apparatus-only"
ROLE_VERSIONAL = "versional"
ROLE_KEYED = "keyed"
ROLE_UNDESCRIBED = "undescribed"
ROLES: Tuple[str, ...] = (ROLE_VOTING, ROLE_APPARATUS, ROLE_VERSIONAL, ROLE_KEYED, ROLE_UNDESCRIBED)

#: Licences of the committed critical texts (as ``compare.CRITICAL_TEXT_LICENCES``, README "Reconstructed
#: Critical Texts"), per language: the Greek Old Testament text is GPL-3.0, everything else CC BY-SA 4.0.
EXPORT_LICENCES: Dict[str, str] = {
    "greek": "GPL-3.0 (Old Testament); CC BY-SA 4.0 (New Testament)",
    "hebrew": "CC BY-SA 4.0",
    "latin": "CC BY-SA 4.0",
}

_VENDORED_DIR = Path(__file__).resolve().parent / "vendored"
_VERSIONS_VENDORED_DIR = Path(__file__).resolve().parent / "versions" / "vendored"
_EXPORT_GLOB = "*/*/*_Critical_Text.json"
_CHUNK = 1 << 20


# ---------------------------------------------------------------------------------------------------
# Hashing and paths
# ---------------------------------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Union[str, Path]) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(_CHUNK)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def repo_root() -> Path:
    """The Studio checkout (the folder holding ``studio/``)."""
    return Path(catalog.STUDIO_ROOT).resolve()


def is_within(path: Union[str, Path], parent: Union[str, Path]) -> bool:
    """True when ``path`` is ``parent`` or lies under it (symbolic links resolved)."""
    try:
        p = Path(path).resolve()
        q = Path(parent).resolve()
    except OSError:
        return False
    return p == q or q in p.parents


def display_path(path: Union[str, Path, None], label: Optional[str] = None,
                 base: Optional[Union[str, Path]] = None) -> Optional[str]:
    """A machine-independent name for a path: repository-relative (POSIX) when inside the checkout; else
    ``<label>/<path relative to base>`` (``base`` = the input folder the label names) or ``<label>/<name>``;
    else ``<outside-repo>/<name>``."""
    if path is None or str(path) == "":
        return None
    p = Path(path)
    try:
        rp = p.resolve()
    except OSError:
        rp = p
    root = repo_root()
    if rp == root or root in rp.parents:
        rel = rp.relative_to(root).as_posix()
        return rel or "."
    tag = "<%s>" % label if label else "<outside-repo>"
    if base is not None:
        try:
            rb = Path(base).resolve()
            if rp == rb:
                return tag
            if rb in rp.parents:
                return "%s/%s" % (tag, rp.relative_to(rb).as_posix())
        except OSError:
            pass
    return "%s/%s" % (tag, rp.name)


def tree_digest(files: Iterable[Union[str, Path]], base: Union[str, Path]) -> Dict[str, Any]:
    """Rolled-up digest of files under ``base``: sha256 over the sorted lines
    ``<relative path>\\t<sha256>\\t<bytes>\\n``; also the file count and total bytes."""
    b = Path(base)
    lines: List[str] = []
    total = 0
    for f in files:
        fp = Path(f)
        try:
            size = fp.stat().st_size
            digest = sha256_file(fp)
        except OSError:
            continue
        try:
            rel = fp.resolve().relative_to(b.resolve()).as_posix()
        except ValueError:
            rel = fp.name
        lines.append("%s\t%s\t%d\n" % (rel, digest, size))
        total += size
    lines.sort()
    return {"files": len(lines), "bytes": total, "sha256": sha256_bytes("".join(lines).encode("utf-8"))}


def file_record(path: Union[str, Path], *, name: str, kind: str, label: Optional[str] = None,
                base: Optional[Union[str, Path]] = None, licence: Optional[str] = None,
                distribution: Optional[str] = None, **extra: Any) -> Dict[str, Any]:
    """One input file: name, kind, display path, sha256, bytes, licence, distribution (+ extra fields)."""
    p = Path(path)
    rec: Dict[str, Any] = {"name": name, "kind": kind, "path": display_path(p, label, base)}
    try:
        rec["sha256"] = sha256_file(p)
        rec["bytes"] = p.stat().st_size
    except OSError as exc:
        rec["sha256"] = None
        rec["bytes"] = None
        rec["error"] = "%s: %s" % (type(exc).__name__, exc)
    rec["licence"] = licence
    rec["distribution"] = distribution
    rec.update(extra)
    return rec


# ---------------------------------------------------------------------------------------------------
# Studio checkout and environment
# ---------------------------------------------------------------------------------------------------

def _read_ref(git_dir: Path, ref: str) -> Optional[str]:
    p = git_dir / ref
    if p.is_file():
        return p.read_text(encoding="utf-8").strip() or None
    packed = git_dir / "packed-refs"
    if packed.is_file():
        for line in packed.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split(" ", 1)
            if len(parts) == 2 and parts[1] == ref and not parts[0].startswith("#"):
                return parts[0]
    return None


def git_info(root: Optional[Union[str, Path]] = None, check_dirty: bool = True) -> Dict[str, Any]:
    """``{commit, branch, tracked_changes, available}`` of the Studio checkout, read from ``.git`` (no network).

    ``tracked_changes`` is the number of tracked files that differ from the commit (``git status
    --porcelain --untracked-files=no``), ``None`` when git cannot be run."""
    r = Path(root) if root is not None else repo_root()
    git = r / ".git"
    out: Dict[str, Any] = {"available": False, "commit": None, "branch": None, "tracked_changes": None}
    try:
        if git.is_file():                     # a worktree: "gitdir: <path>"
            txt = git.read_text(encoding="utf-8").strip()
            if txt.startswith("gitdir:"):
                git = (r / txt.split(":", 1)[1].strip()).resolve()
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return out
    if head.startswith("ref:"):
        ref = head.split(":", 1)[1].strip()
        out["branch"] = ref.rsplit("refs/heads/", 1)[-1] if ref.startswith("refs/heads/") else ref
        commondir = git / "commondir"
        commit = _read_ref(git, ref)
        if commit is None and commondir.is_file():
            commit = _read_ref((git / commondir.read_text(encoding="utf-8").strip()).resolve(), ref)
        out["commit"] = commit
    else:
        out["commit"] = head or None
    out["available"] = out["commit"] is not None
    if check_dirty:
        try:
            res = subprocess.run(["git", "-C", str(r), "status", "--porcelain", "--untracked-files=no"],
                                 capture_output=True, text=True, timeout=30, check=False)
            if res.returncode == 0:
                out["tracked_changes"] = len([ln for ln in res.stdout.splitlines() if ln.strip()])
        except (OSError, subprocess.SubprocessError):
            pass
    return out


def environment_info() -> Dict[str, Any]:
    from .. import __version__ as studio_version
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": sys.platform,
        "studio_version": studio_version,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
    }


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------------

def export_files(reader: Any, lang: str, books: Optional[Iterable[str]] = None) -> List[Path]:
    """Chapter export files of ``lang`` under the reader's root: of the given books (as the reader picks
    them) or every ``*_Critical_Text.json`` two folders below the language folder.  Files under a
    local-only path (as supplied or resolved, the exports root included) are left out when the reader is in
    open mode (they are not read then)."""
    lang = norm_lang(lang)
    if getattr(reader, "open_only", True) and getattr(reader, "root_local_only", False):
        return []
    if books is not None:
        files: List[Path] = []
        for b in books:
            files.extend(reader.chapter_files(lang, b).values())
    else:
        base = reader.language_dir(lang)
        files = sorted(base.glob(_EXPORT_GLOB)) if base.is_dir() else []
    if getattr(reader, "open_only", True):
        files = [f for f in files if not path_is_local_only(f)]
    return files


def exports_inputs(reader: Any, books: Optional[Iterable[str]] = None,
                   langs: Sequence[str] = LANGS) -> List[Dict[str, Any]]:
    """One rolled-up record per language: the chapter export files of ``books`` (default: every file under
    the root, which is what the lemmatizer is trained on)."""
    blist = None if books is None else [book_info(b).slug for b in books]
    out = []
    root = Path(reader.root)
    for lang in langs:
        files = export_files(reader, lang, blist)
        dig = tree_digest(files, root)
        out.append({
            "name": "exports/%s" % norm_lang(lang), "kind": "chapter_exports",
            "path": display_path(reader.language_dir(lang), "exports-root", root),
            "scope": "all chapter files under the root" if blist is None else "books: %s" % ", ".join(blist),
            "files": dig["files"], "bytes": dig["bytes"], "sha256": dig["sha256"],
            "licence": EXPORT_LICENCES[norm_lang(lang)],
            "distribution": DISTRIBUTION_LOCAL if getattr(reader, "root_local_only", False) else DISTRIBUTION_OPEN,
            "open_gate": bool(getattr(reader, "open_only", True)),
        })
        if getattr(reader, "root_local_only", False):
            out[-1]["rights_reasons"] = ["exports_root_quarantined"]
    return out


def pack_inputs(pack: Any) -> List[Dict[str, Any]]:
    """The Concordance pack manifest and every language file the loader used, with the licence gate's
    distribution (``pack.LanguagePack.rights``).  A stream left out of an open-mode pack
    (``local_only_pack_excluded``) gets a status record only: no hash, no licence label, ``used`` False."""
    out = []
    base = Path(pack.pack_dir)
    man = base / "manifest.json"
    problem = getattr(pack, "manifest_problem", None)
    if man.is_file():
        rec = file_record(man, name="pack/manifest", kind="concordance_pack", label="pack-dir", base=base,
                          licence="see manifest attribution",
                          distribution=DISTRIBUTION_LOCAL if problem else DISTRIBUTION_OPEN)
        if problem:
            rec["rights_reasons"] = ["pack_manifest_unreadable"]
        out.append(rec)
    for lang in LANGS:
        lp = pack.lang(lang)
        rights = getattr(lp, "rights", None) or {}
        if lp.path is None or getattr(lp, "excluded", False):
            rec = {"name": "pack/%s" % lang, "kind": "concordance_pack",
                   "path": None if lp.path is None else display_path(lp.path, "pack-dir", base), "sha256": None,
                   "status": lp.status, "reason": lp.reason, "licence": None,
                   "distribution": rights.get("distribution") if lp.path is not None else None}
            if lp.path is not None:
                rec["used"] = False
                rec["rights_reasons"] = list(rights.get("reasons") or ())
            out.append(rec)
            continue
        lic = lp.licence or None
        dist = rights.get("distribution") or (classify_distribution(lic) if lic else None)
        rec = file_record(lp.path, name="pack/%s" % lang, kind="concordance_pack", label="pack-dir", base=base,
                          licence=lic, distribution=dist, postings=lp.postings_status)
        if rights.get("reasons"):
            rec["rights_reasons"] = list(rights["reasons"])
        out.append(rec)
    return out


def _record_files(rec: Any) -> List[Path]:
    """The local file a record was read from (``versions.registry.local_path_of``: runtime only, for hashing
    on this machine; record ``source_path`` is portable and relative)."""
    from .versions.registry import local_path_of
    p = local_path_of(rec)
    if p is None:
        return []
    if p.is_file():
        return [p]
    return []


def _record_source(rec: Any, label: str) -> Optional[str]:
    """Portable provenance of a record: its own portable ``source_label`` (``<evidence root name>/<relative
    path>``, set by ``versions.registry``) first, because ``source_path`` is relative to the record's evidence root
    (the topmost licence manifest's folder or a ``.trilingual-root`` folder), which may lie ABOVE the folder
    given on the command line; else ``<label>/<relative source_path>``.  Never an absolute path."""
    lab = str(getattr(rec, "source_label", "") or "").replace("\\", "/")
    if lab:
        if Path(lab).is_absolute() or (len(lab) > 1 and lab[1] == ":") or lab.startswith("//"):
            return display_path(lab, label)
        return lab.lstrip("/")
    sp = str(getattr(rec, "source_path", "") or "")
    if not sp:
        return None
    if Path(sp).is_absolute() or (len(sp) > 1 and sp[1] == ":") or sp.startswith("\\\\"):
        return display_path(sp, label)
    return "<%s>/%s" % (label, sp.replace("\\", "/").lstrip("/"))


def registry_inputs(registry: Any, open_only: bool = True) -> List[Dict[str, Any]]:
    """Versional inputs of a ``VersionRegistry`` (``registry.inputs``) and the TVTMS tables, with the open
    records each produced.  In open mode a local-only record is not named or counted."""
    out: List[Dict[str, Any]] = []
    if registry is None:
        return out
    open_ids = {r.id for r in registry.records(open_only=True)}
    shown = {r.id: r for r in registry.records(open_only=open_only)}
    labels = {"hebps_zip": "hebps-zip", "peshitta_zip": "peshitta-zip", "targum_dir": "targum-dir",
              "tvtms_path": "tvtms"}
    for name in sorted(registry.inputs):
        info = dict(registry.inputs[name])
        if name == "tvtms_path":
            continue
        label = labels.get(name, name)
        rec: Dict[str, Any] = {"name": "versions/%s" % name, "kind": "versional_input", "status": info.get("status")}
        path = info.get("path")
        if path:
            p = Path(path)
            rec["path"] = display_path(p, label)
            if p.is_file():
                rec["sha256"] = sha256_file(p)
                rec["bytes"] = p.stat().st_size
            elif p.is_dir():
                files = []
                for rid in info.get("records") or []:
                    r = registry.get(rid)
                    if r is not None and rid in shown:
                        files.extend(_record_files(r))
                dig = tree_digest(files, p)
                rec.update({"sha256": dig["sha256"], "files": dig["files"], "bytes": dig["bytes"],
                            "digest_scope": "files of the records listed (%s)" %
                                            ("open records only" if open_only else "all records")})
        if info.get("error"):
            from .versions.registry import scrub_paths
            rec["error"] = scrub_paths(info["error"], [(path, "<%s>" % label)] if path else [])
        if "coverage_complete" in info:
            rec["coverage_complete"] = bool(info["coverage_complete"])
        # licence-manifest problems (a manifest that cannot be used, several manifests in one folder): in open
        # output only the open-safe lines (``registry.licence_manifest_problems(open_only=True)``: no row path, key
        # name or sub-folder); the full lines in local output
        from .versions.registry import licence_manifest_problem_lines
        problems = licence_manifest_problem_lines(info, open_only)
        if problems:
            rec["licence_manifest_problems"] = problems
        # ``info['load_report']`` (a sefaria.LoadReport naming local-only files) is never copied here
        records = []
        for rid in info.get("records") or []:
            r = registry.get(rid)
            if r is None or rid not in shown:
                continue
            records.append({"id": r.id, "title": r.title, "licence": r.licence, "tier": r.tier,
                            "distribution": r.distribution, "sha256": r.sha256,
                            "source": _record_source(r, label),
                            "licence_decision": dict(r.licence_decision) or None})
        rec["licence"] = "per record (see %s)" % ("open_records" if open_only else "records")
        if problems:
            rec["licence"] += "; licence manifest problem: %s" % " | ".join(problems)
        rec["distribution"] = "per record"
        rec["open_records" if open_only else "records"] = records
        if not open_only:
            rec["open_record_ids"] = sorted(x["id"] for x in records if x["id"] in open_ids)
        out.append(rec)
    out.append(tvtms_input(registry, open_only=open_only))
    return out


def tvtms_input(registry: Any = None, open_only: bool = True) -> Dict[str, Any]:
    """The TVTMS tables the routes use: the file given (``--tvtms``) or the vendored compact file.

    A given file read from a quarantine location (``exports.path_local_only_reason`` of the path as given or
    resolved: ``05_Tier5_*``, ``Quarantined``, ``.local-nc-only``, a symlink into one included) is
    ``local_only`` whatever its licence label, with ``rights_reasons`` saying why; in an open manifest
    (``open_only``, the default, so a caller that omits it fails closed) such an input is named only as withheld
    (no file name, digest or source metadata); a local manifest (``open_only=False``) names it.  The CLI leaves
    such a file out of an open run before anything reads it; this is the library-level backstop."""
    from .versions import registry as R
    from .versions import tvtms as T
    from .exports import gate_paths, path_local_only_reason
    info = (getattr(registry, "inputs", None) or {}).get("tvtms_path") or {}
    given = info.get("path") if info.get("status") == "loaded" else None
    quarantine = None
    if given:
        quarantine = info.get("local_only_reason")
        if quarantine is None:
            where = path_local_only_reason(gate_paths(given))
            quarantine = ("quarantine path marker on the %s" % where) if where else None
    if quarantine and open_only:
        return {"name": "versions/tvtms", "kind": "tvtms", "status": "withheld",
                "distribution": DISTRIBUTION_LOCAL, "rights_reasons": ["quarantine_path"],
                "note": "a TVTMS file from a quarantine location (%s) was given; it is local-only and is "
                        "neither named nor described in open output" % quarantine,
                "routes_use": "given file" if R.tvtms_source() not in ("vendored",) else "vendored compact"}
    path = Path(given) if given else T.VENDORED_COMPACT
    rec = file_record(path, name="versions/tvtms", kind="tvtms", label="tvtms",
                      licence="CC BY 4.0 (STEPBible TVTMS)",
                      distribution=(DISTRIBUTION_LOCAL if quarantine else DISTRIBUTION_OPEN),
                      form=("given file" if given else "vendored compact"), status=info.get("status") or "vendored")
    if quarantine:
        rec["rights_reasons"] = ["quarantine_path"]
        rec["local_only_reason"] = quarantine
    meta: Dict[str, Any] = {}
    if not given:
        try:
            data = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
            meta = dict(data.get("_source") or {})
        except (OSError, ValueError):
            meta = {}
    else:
        tv = getattr(registry, "tvtms", None)
        meta = dict(getattr(tv, "meta", {}) or {}) if tv is not None else {}
    for k in ("repository", "commit", "sha256", "form", "format"):
        if meta.get(k) is not None:
            rec["source_" + k] = meta.get(k)
    rec["routes_use"] = "given file" if R.tvtms_source() not in ("vendored",) else "vendored compact"
    return rec


def english_inputs(books: Mapping[str, Any], open_only: bool = True,
                   english_dir: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """One record per Saints English file read (``english.EnglishBook``), with the pinned commit.
    In open mode only books whose distribution is open are listed."""
    from . import english as E
    try:
        pinned = E.pinned_sources()
    except (OSError, ValueError):
        pinned = {}
    out = []
    for slug in sorted(books, key=lambda s: book_info(s).order):
        eb = books[slug]
        if eb is None or (open_only and eb.distribution != DISTRIBUTION_OPEN):
            continue
        out.append({"name": "english/%s" % slug, "kind": "saints_english",
                    "path": display_path(eb.source, "english-dir", english_dir), "format": eb.source_format,
                    "sha256": eb.sha256, "git_blob_sha1": eb.git_blob_sha1, "pinned_match": eb.pinned_match,
                    "pinned_repository": pinned.get("repository"), "pinned_commit": pinned.get("commit"),
                    "licence": eb.licence, "distribution": eb.distribution})
    return out


def vendored_inputs(names: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """The vendored data files of the layer (hashes; licence / source of each)."""
    table = [
        ("vendored/keyed_apparatus", _VENDORED_DIR / "brooke_mclean_verified.json", "Public Domain (Brooke-McLean, "
         "hand-keyed verified entries)"),
        ("vendored/swete_quotations", _VENDORED_DIR / "swete_nt_quotations.json", "Public Domain (Swete 1902; "
         "extracted reference pairs)"),
        ("vendored/english_sources", _VENDORED_DIR / "english_sources.json", "metadata only (pinned paths and "
         "blob ids)"),
        ("vendored/number_words", _VENDORED_DIR / "number_words.json", "project data"),
        ("vendored/sefaria_known_licences", _VERSIONS_VENDORED_DIR / "sefaria_known_licences.json",
         "project data (licence decisions)"),
        ("vendored/sword_versification", _VERSIONS_VENDORED_DIR / "sword_v11n_kjv_vulg.json",
         "factual verse counts derived from CrossWire JSword (LGPL)"),
        ("vendored/tvtms_compact", _VERSIONS_VENDORED_DIR / "tvtms_compact.json.gz", "CC BY 4.0 (STEPBible TVTMS)"),
    ]
    wanted = set(names) if names is not None else None
    out = []
    for name, path, lic in table:
        if wanted is not None and name not in wanted:
            continue
        if path.is_file():
            out.append(file_record(path, name=name, kind="vendored", licence=lic, distribution=DISTRIBUTION_OPEN))
    return out


# ---------------------------------------------------------------------------------------------------
# The run manifest
# ---------------------------------------------------------------------------------------------------

def build_manifest(*, command: str, argv: Sequence[str], open_only: bool, include_local_only: bool,
                   inputs: Sequence[Mapping[str, Any]], parameters: Mapping[str, Any],
                   caches: Optional[Mapping[str, Any]] = None, outputs: Sequence[Mapping[str, Any]] = (),
                   timings: Optional[Mapping[str, float]] = None, started: Optional[str] = None,
                   finished: Optional[str] = None, notes: Sequence[str] = (),
                   options: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """The reproducibility manifest of one run (see the module docstring)."""
    return {
        "schema": SCHEMA,
        "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
        "label": "reproducibility manifest of a trilingual-layer run (informational; never a vote)",
        "command": command,
        "argv": list(argv),
        "options": dict(options or {}),
        "started": started,
        "finished": finished,
        "timings_seconds": {k: round(float(v), 2) for k, v in sorted((timings or {}).items())},
        "open_only": bool(open_only),
        "include_local_only": bool(include_local_only),
        "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
        "environment": environment_info(),
        "studio_checkout": git_info(),
        "inputs": [dict(x) for x in inputs],
        "parameters": dict(parameters),
        "caches": dict(caches or {}),
        "outputs": [dict(x) for x in outputs],
        "notes": list(notes),
    }


# ---------------------------------------------------------------------------------------------------
# Witness manifest
# ---------------------------------------------------------------------------------------------------

class WitnessTally:
    """Accumulates the witnesses of chapter exports, version records and keyed entries."""

    def __init__(self, open_only: bool = True) -> None:
        self.open_only = bool(open_only)
        self.rows: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        self.books: Dict[str, set] = {l: set() for l in LANGS}
        self.chapters: Dict[str, int] = {l: 0 for l in LANGS}

    def _row(self, lang: str, siglum: str, role: str, **meta: Any) -> Dict[str, Any]:
        key = (lang, siglum, role)
        row = self.rows.get(key)
        if row is None:
            row = {"language": lang, "siglum": siglum, "role": role, "title": meta.get("title") or "",
                   "licence": meta.get("licence"), "licences_seen": set(), "tier": meta.get("tier"),
                   "distribution": meta.get("distribution"), "chapters": 0, "books": set(),
                   "verses_with_reading": 0, "verses_as_apparatus_witness": 0, "apparatus_readings": 0}
            self.rows[key] = row
        if meta.get("licence"):
            row["licences_seen"].add(str(meta["licence"]))
        if meta.get("distribution") == DISTRIBUTION_LOCAL:
            row["distribution"] = DISTRIBUTION_LOCAL       # the stricter label wins
        return row

    def add_chapter(self, ch: Any) -> None:
        """Count one ``exports.ChapterExport`` (only what the reader's gate let through)."""
        if not getattr(ch, "present", False):
            return
        lang = ch.lang
        self.chapters[lang] += 1
        self.books[lang].add(ch.book)
        roles: Dict[str, str] = {}
        for role, ws in ((ROLE_VOTING, ch.admitted_witnesses), (ROLE_APPARATUS, ch.apparatus_witnesses)):
            for w in ws:
                if self.open_only and w.distribution != DISTRIBUTION_OPEN:
                    continue
                row = self._row(lang, w.siglum, role, title=w.title, licence=w.licence, tier=w.tier,
                                distribution=w.distribution)
                row["chapters"] += 1
                row["books"].add(ch.book)
                roles.setdefault(w.siglum, role)
        if not self.open_only:
            for s in ch.undescribed_sigla:
                row = self._row(lang, s, ROLE_UNDESCRIBED, title="(no witness entry in the export)",
                                licence="unknown", distribution=DISTRIBUTION_LOCAL)
                row["chapters"] += 1
                row["books"].add(ch.book)
                roles.setdefault(s, ROLE_UNDESCRIBED)

        def bump(siglum: str, field: str) -> None:
            role = roles.get(siglum)
            if role is not None:
                self.rows[(lang, siglum, role)][field] += 1

        for rec in ch.verses.values():
            for s in rec.witness_readings:
                bump(str(s), "verses_with_reading")
            for s in set(rec.apparatus_witnesses):
                bump(str(s), "verses_as_apparatus_witness")
            for unit in rec.apparatus or ():
                seen = set(unit.get("lemma_witnesses") or ())
                for var in unit.get("variants") or ():
                    seen.update(var.get("witnesses") or ())
                for s in seen:
                    bump(str(s), "apparatus_readings")

    def add_reader_books(self, reader: Any, books: Iterable[str], langs: Sequence[str] = LANGS) -> None:
        for lang in langs:
            for b in books:
                for c in reader.chapter_files(lang, b):
                    self.add_chapter(reader.chapter(lang, b, c))

    def add_registry(self, registry: Any) -> None:
        if registry is None:
            return
        for r in registry.records(open_only=self.open_only):
            row = self._row(r.classification or r.language or "", r.id, ROLE_VERSIONAL, title=r.title,
                            licence=r.licence, tier=r.tier, distribution=r.distribution)
            row["books"].update(r.books)
            row["verses_with_reading"] = r.nonempty_count()
            row["empty_slots"] = len(r.empty_refs)
            row["numbering"] = r.numbering
            row["kind"] = r.kind
            slots = r.stored_slots()
            if slots:
                row["stored_slots"] = slots.get("total")

    def add_keyed(self, entries: Iterable[Mapping[str, Any]]) -> None:
        for e in entries:
            if self.open_only and e.get("distribution") != DISTRIBUTION_OPEN:
                continue
            for s in e.get("sigla_as_printed") or ():
                row = self._row("greek", "%s: %s" % (e.get("short_title") or e.get("edition"), s), ROLE_KEYED,
                                title=e.get("edition_title") or e.get("edition") or "", licence=e.get("licence"),
                                tier=None, distribution=e.get("distribution"))
                row["apparatus_readings"] += 1
                row["books"].add(e.get("book"))

    def merge(self, other: "WitnessTally") -> None:
        for key, o in other.rows.items():
            row = self._row(o["language"], o["siglum"], o["role"], title=o["title"], licence=o["licence"],
                            tier=o["tier"], distribution=o["distribution"])
            row["licences_seen"] |= o["licences_seen"]
            row["books"] |= o["books"]
            for f in ("chapters", "verses_with_reading", "verses_as_apparatus_witness", "apparatus_readings"):
                row[f] += o[f]
            for f in ("empty_slots", "numbering", "kind", "stored_slots"):
                if f in o:
                    row[f] = o[f]
        for l in LANGS:
            self.books[l] |= other.books.get(l, set())
            self.chapters[l] += other.chapters.get(l, 0)

    def to_dict(self, scope: str = "") -> Dict[str, Any]:
        def order(r: Dict[str, Any]) -> Tuple[int, int, str]:
            lang_i = LANGS.index(r["language"]) if r["language"] in LANGS else len(LANGS)
            return (ROLES.index(r["role"]), lang_i, r["siglum"])

        rows = []
        for r in sorted(self.rows.values(), key=order):
            d = dict(r)
            d["books"] = len(r["books"])
            d["licences_seen"] = sorted(r["licences_seen"])
            rows.append(d)
        by_role: Dict[str, int] = {}
        for r in rows:
            by_role[r["role"]] = by_role.get(r["role"], 0) + 1
        return {
            "schema": WITNESS_SCHEMA,
            "label": "witness manifest (informational; only admitted witnesses vote in the critical texts; "
                     "apparatus-only, versional and keyed witnesses never vote)",
            "open_only": self.open_only,
            "scope": scope,
            "chapters_read": dict(self.chapters),
            "books_read": {l: len(self.books[l]) for l in LANGS},
            "witnesses_by_role": {k: by_role[k] for k in ROLES if k in by_role},
            "witnesses": rows,
            "notes": ([] if not self.open_only else
                      ["open-licence output: local-only witnesses and records are not listed or counted"]),
        }


def witness_manifest(reader: Any, books: Optional[Iterable[str]] = None, registry: Any = None,
                     keyed: Optional[Iterable[Mapping[str, Any]]] = None, open_only: bool = True) -> Dict[str, Any]:
    """Every witness / version seen in the chapter exports of ``books`` (default: every book with a file in
    any language), the registry and the keyed entries (default: the vendored file)."""
    from .keyed_apparatus import load_entries
    tally = WitnessTally(open_only)
    if books is None:
        slugs = sorted({b for l in LANGS for b in reader.books_available(l)}, key=lambda s: book_info(s).order)
        scope = "every chapter export under the root"
    else:
        slugs = [book_info(b).slug for b in books]
        scope = "books: %s" % ", ".join(slugs)
    tally.add_reader_books(reader, slugs)
    tally.add_registry(registry)
    tally.add_keyed(load_entries() if keyed is None else keyed)
    return tally.to_dict(scope)


__all__ = [
    "SCHEMA", "WITNESS_SCHEMA", "GENERATOR", "GENERATOR_VERSION", "ROLES", "ROLE_VOTING", "ROLE_APPARATUS",
    "ROLE_VERSIONAL", "ROLE_KEYED", "ROLE_UNDESCRIBED", "EXPORT_LICENCES", "sha256_bytes", "sha256_file",
    "repo_root", "is_within", "display_path", "tree_digest", "file_record", "git_info", "environment_info",
    "utc_now", "export_files", "exports_inputs", "pack_inputs", "registry_inputs", "tvtms_input",
    "english_inputs", "vendored_inputs", "build_manifest", "WitnessTally", "witness_manifest",
]
