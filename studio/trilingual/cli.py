"""Command line of the trilingual comparison layer (informational; never a vote).

    python -m studio.trilingual <command> [options]

(The entry point is the package; the Studio's root ``cli.py`` has no trilingual command -- whether to add one
is the owner's decision.)

Commands::

    compare     --book B [--book B2 ...] | --all                       per-chapter Markdown + per-book JSON.gz
    compare     --book B --chapter 9-10                                 those chapters only: Markdown + per-chapter
                                                                        JSON.gz (the book JSON is never rewritten
                                                                        with a subset of the book)
    quotations  [--book matthew ...]                                    NT -> OT quotation index (JSON.gz + Markdown)
    english     --book B ... | --all  [--english-dir D]                 Saints English fidelity reports
    versions    list | import | fetch                                   versional witnesses (displayed, never voting)
    bridge      build                                                   lemma bridge + lemmatizer (statistical)
    manifest    [--book B ...]                                          witness manifest (every witness, its role)
    all                                                                 every one of the above that has its inputs

Common options (each falls back to an environment variable where one is named)::

    --out DIR                    REQUIRED for every command that writes (no default output folder)
    --exports-root DIR           CTS_TRILINGUAL_EXPORTS_ROOT   (default: this checkout)
    --pack-dir DIR               CTS_TRILINGUAL_PACK_DIR       (default: Saints-Concordance-Pack/ of this checkout)
    --hebps-zip ZIP              CTS_TRILINGUAL_HEBPS_ZIP      CrossWire Vulgate_HebPs
    --peshitta-zip ZIP           CTS_TRILINGUAL_PESHITTA_ZIP   CrossWire Peshitta
    --targum-dir DIR             CTS_TRILINGUAL_TARGUM_DIR     Sefaria Targum files
    --tvtms FILE                 CTS_TRILINGUAL_TVTMS          TVTMS .txt (default: the vendored compact tables)
    --english-dir DIR            CTS_TRILINGUAL_ENGLISH_DIR    Saints English files
    --accept-crosswire-pd-label  CTS_TRILINGUAL_HEBPS_ACCEPT_PD  owner accepts CrossWire's PD label (Vulgate_HebPs)
    --include-local-only         local report: may hold local-only material; --out must lie OUTSIDE the repository
    --cache-dir DIR              bridge / lemmatizer caches (and `versions fetch` downloads)
    --no-tvtms-opinion           compare with the Studio's own versification only (TVTMS, the second mapping
                                 opinion, is ON by default: where it gives other source refs the language is
                                 `uncertain_alignment`); `--tvtms-opinion` is a no-op alias of the default
    --include-nt-apparatus       show the Greek apparatus for New Testament verses too (off by default)

Exit codes: 0 done; 2 usage error or refused (an output folder or a write the rules do not allow, network
without --allow-network, offline lock); 3 a required input is missing.

Output folders (``report`` module docstring): every run records its mode (open / local_only) and every file
it wrote with its sha256 in the run marker ``.trilingual-output.json``.  A run refuses (nothing written) a
folder of the other mode, a folder holding trilingual output without a marker (legacy output; local-only
output is named as such), product files the marker does not list, and listed files changed since.  Files
of the scopes a run claims that it does not rewrite (e.g. a book's chapter files after a whole-book run,
English reports after the English opt-in is withdrawn) are removed only when unchanged; otherwise the run
fails and asks for a fresh --out.  ``compare --chapter`` refuses a folder holding the whole-book comparison
of that book.  ``versions import`` writes the records through ``versions.registry.write_records`` (plain
JSON per record, with the registry's own isolation marker).  Outputs carry portable provenance only
(``<label>/relative`` paths; no absolute path, drive letter or user name).

The Saints English is ``local_only`` by default (no stated licence; owner decision): its reports are written
only with --include-local-only, unless the owner declares it open (``CTS_TRILINGUAL_ENGLISH_OPEN=1``).  That
opt-in never opens an English folder or file under a quarantine folder (``05_Tier5_*`` / ``Quarantined`` /
``.local-nc-only``) as supplied or as resolved (symlink, Windows junction): ``exports.distribution_for_path``.

Licence gate of the inputs (before anything is derived from them): an open run refuses (exit 2, nothing
written) a Concordance pack with a local-only language stream (NC / ND / closed / unknown licence in the file,
``manifest.json`` or an attribution entry; an unreadable or ill-shaped ``manifest.json``; a pack folder or file
under a quarantine folder, supplied or resolved) and an exports root under a quarantine folder; with
--include-local-only they are read, labelled ``local_only`` and noted in the run manifest.  Bridge / lemmatizer
caches record the pack's per-stream rights, so a cache built from a local-only stream is never reused by an open
run.  Version records follow ``versions.registry`` (path markers on supplied and resolved paths; a licence
manifest that is present but unreadable or ill-shaped makes the records below it local_only).

Rules (build spec): reads its inputs only; writes only under ``--out`` (never into ``data/``, a
``Saints-*-Critical-Text`` folder or the Concordance pack) and, for caches and fetches, ``--cache-dir``; needs
no database and never opens ``studio.db``; never imports the voting engine; touches the network only in
``versions fetch`` with ``--allow-network`` (and never while the Studio's offline lock is on).
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from . import manifest as M
from . import report as RP
from .exports import DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, ENV_EXPORTS_ROOT, ExportsReader, distribution_for_path
from .pack import ENV_PACK_DIR, ConcordancePack
from .refs import LANGS, book as book_info, books as all_books, saints_verses

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_MISSING = 3

ENV_HEBPS_ZIP = "CTS_TRILINGUAL_HEBPS_ZIP"
ENV_PESHITTA_ZIP = "CTS_TRILINGUAL_PESHITTA_ZIP"
ENV_TARGUM_DIR = "CTS_TRILINGUAL_TARGUM_DIR"
ENV_TVTMS = "CTS_TRILINGUAL_TVTMS"
ENV_ENGLISH_DIR = "CTS_TRILINGUAL_ENGLISH_DIR"
ENV_HEBPS_ACCEPT_PD = "CTS_TRILINGUAL_HEBPS_ACCEPT_PD"

#: option -> environment variable it falls back to.
ENV_FALLBACKS: Dict[str, str] = {
    "exports_root": ENV_EXPORTS_ROOT, "pack_dir": ENV_PACK_DIR, "hebps_zip": ENV_HEBPS_ZIP,
    "peshitta_zip": ENV_PESHITTA_ZIP, "targum_dir": ENV_TARGUM_DIR, "tvtms": ENV_TVTMS,
    "english_dir": ENV_ENGLISH_DIR,
}

#: Display labels of input folders / files in written payloads (``<label>/...``).
PATH_LABELS: Dict[str, str] = {
    "exports_root": "exports-root", "pack_dir": "pack-dir", "hebps_zip": "hebps-zip", "peshitta_zip": "peshitta-zip",
    "targum_dir": "targum-dir", "tvtms": "tvtms", "english_dir": "english-dir", "cache_dir": "cache-dir",
}

KNOWN_FETCH_MODULES = ("Vulgate_HebPs", "Peshitta")


class UsageError(Exception):
    """Bad arguments or a refused action (exit 2)."""


class MissingInput(Exception):
    """A required input is missing (exit 3)."""


# ---------------------------------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------------------------------

def _common_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    g = p.add_argument_group("inputs and output")
    g.add_argument("--out", help="output folder (required for every command that writes)")
    g.add_argument("--exports-root", help="folder holding the Saints-*-Critical-Text exports (env %s)" % ENV_EXPORTS_ROOT)
    g.add_argument("--pack-dir", help="Saints-Concordance-Pack folder (env %s)" % ENV_PACK_DIR)
    g.add_argument("--hebps-zip", help="CrossWire Vulgate_HebPs ZIP (env %s)" % ENV_HEBPS_ZIP)
    g.add_argument("--peshitta-zip", help="CrossWire Peshitta ZIP (env %s)" % ENV_PESHITTA_ZIP)
    g.add_argument("--targum-dir", help="folder of Sefaria Targum files (env %s)" % ENV_TARGUM_DIR)
    g.add_argument("--tvtms", help="TVTMS .txt file (env %s; default: the vendored compact tables)" % ENV_TVTMS)
    g.add_argument("--english-dir", help="folder of Saints English files (env %s)" % ENV_ENGLISH_DIR)
    g.add_argument("--accept-crosswire-pd-label", action="store_true", default=None,
                   help="the owner accepts CrossWire's Public Domain label for Vulgate_HebPs (env %s)"
                        % ENV_HEBPS_ACCEPT_PD)
    g.add_argument("--include-local-only", action="store_true",
                   help="local report: may include local-only material; --out must lie outside the repository")
    g.add_argument("--cache-dir", help="folder for the bridge / lemmatizer caches and for `versions fetch`")
    g.add_argument("--no-tvtms-opinion", action="store_true",
                   help="leave out the TVTMS second mapping opinion (on by default; disagreements with the Studio's "
                        "versification -> uncertain_alignment)")
    g.add_argument("--tvtms-opinion", action="store_true",
                   help="no-op alias of the default (TVTMS second mapping opinion on); kept for old scripts")
    g.add_argument("--include-nt-apparatus", action="store_true",
                   help="show the Greek apparatus for New Testament verses as well")
    g.add_argument("--quiet", action="store_true", help="no progress lines on stderr")
    return p


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    common = _common_parser()
    parser = argparse.ArgumentParser(
        prog=prog or "python -m studio.trilingual",
        description="Trilingual (Greek / Hebrew / Latin) comparison layer: informational, never a vote.",
        epilog="Exit codes: 0 ok, 2 usage / refused, 3 missing required input.")
    sub = parser.add_subparsers(dest="command", metavar="command")
    sub.required = True

    p = sub.add_parser("compare", parents=[common], help="compare chapters / books (Markdown + JSON.gz)")
    p.add_argument("--book", action="append", default=[], help="book slug or name (repeatable)")
    p.add_argument("--chapter", help="Saints chapters of the single --book: 9, 9-10, 1,3,5-7")
    p.add_argument("--all", action="store_true", help="every book of the 70-book canon")

    p = sub.add_parser("quotations", parents=[common], help="NT -> OT quotation index")
    p.add_argument("--book", action="append", default=[], help="New Testament book (repeatable; default all)")

    p = sub.add_parser("english", parents=[common], help="Saints English fidelity check")
    p.add_argument("--book", action="append", default=[], help="book slug or name (repeatable)")
    p.add_argument("--all", action="store_true", help="every book with an English file")

    p = sub.add_parser("versions", help="versional witnesses (displayed, never voting)")
    vsub = p.add_subparsers(dest="versions_command", metavar="list|import|fetch")
    vsub.required = True
    q = vsub.add_parser("list", parents=[common], help="list the version records (stdout; also written with --out)")
    q.add_argument("--json", action="store_true", help="print JSON instead of a table")
    vsub.add_parser("import", parents=[common], help="write the version records (with text) under --out")
    q = vsub.add_parser("fetch", parents=[common], help="download the known CrossWire modules into --cache-dir")
    q.add_argument("--allow-network", action="store_true", help="required: permits network access")
    q.add_argument("--module", action="append", default=[], choices=list(KNOWN_FETCH_MODULES),
                   help="module to fetch (repeatable; default both)")
    q.add_argument("--english", action="append", default=[], metavar="BOOK",
                   help="also fetch the pinned Saints English .txt of BOOK ('all' for every pinned book)")

    p = sub.add_parser("bridge", help="lemma bridge and lemmatizer (statistical)")
    bsub = p.add_subparsers(dest="bridge_command", metavar="build")
    bsub.required = True
    bsub.add_parser("build", parents=[common], help="build (or load) the bridge and the lemmatizer")

    p = sub.add_parser("manifest", parents=[common], help="witness manifest (every witness / version, its role)")
    p.add_argument("--book", action="append", default=[], help="restrict to these books (default: every book)")

    p = sub.add_parser("all", parents=[common], help="compare --all, quotations, english, versions, bridge, manifest")
    p.add_argument("--book", action="append", default=[], help="restrict compare / english / manifest to these books")
    return parser


# ---------------------------------------------------------------------------------------------------
# Resolved inputs
# ---------------------------------------------------------------------------------------------------

def _describe_local_stream(x: Mapping[str, Any]) -> str:
    """One local-only pack stream for a message: language, file name, licence label and reason codes."""
    return "%s (%s, licence %r, %s)" % (x.get("lang"), x.get("file"), x.get("licence"),
                                        ", ".join(x.get("reasons") or ()) or "local_only")


class Run:
    """Resolved options of one invocation plus what it loaded (lazily) and wrote."""

    def __init__(self, args: argparse.Namespace, argv: Sequence[str]) -> None:
        self.args = args
        self.argv = list(argv)
        self.command = args.command + (" " + getattr(args, "versions_command", "") if args.command == "versions" else "") \
            + (" " + getattr(args, "bridge_command", "") if args.command == "bridge" else "")
        self.quiet = bool(getattr(args, "quiet", False))
        self.paths: Dict[str, Optional[Path]] = {}
        self.sources: Dict[str, str] = {}
        for opt in ("exports_root", "pack_dir", "hebps_zip", "peshitta_zip", "targum_dir", "tvtms", "english_dir",
                    "cache_dir", "out"):
            val = getattr(args, opt, None)
            src = "option"
            if not val and opt in ENV_FALLBACKS:
                val = os.environ.get(ENV_FALLBACKS[opt]) or None
                src = "env %s" % ENV_FALLBACKS[opt]
            self.paths[opt] = Path(val).expanduser() if val else None
            if val:
                self.sources[opt] = src
        self.include_local_only = bool(getattr(args, "include_local_only", False))
        self.open_only = not self.include_local_only
        acc = getattr(args, "accept_crosswire_pd_label", None)
        self.accept_pd: Optional[bool] = True if acc else None
        self.timings: Dict[str, float] = {}
        self.notes: List[str] = []
        #: {book slug: why} of Saints English sources under a quarantine folder (supplied or resolved).
        self.english_quarantined: Dict[str, str] = {}
        self._reader: Optional[ExportsReader] = None
        self._pack: Optional[ConcordancePack] = None
        self._bridge = None
        self._lemmatizer = None
        self._registry: Any = None
        self._registry_done = False
        self._ctx = None
        self.caches: Dict[str, Any] = {}
        self.writer: Optional[RP.ReportWriter] = None

    # -- messages ---------------------------------------------------------------------------------
    def log(self, msg: str) -> None:
        if not self.quiet:
            print(msg, file=sys.stderr, flush=True)

    def timed(self, name: str, fn: Callable[[], Any]) -> Any:
        t0 = time.perf_counter()
        try:
            return fn()
        finally:
            self.timings[name] = self.timings.get(name, 0.0) + (time.perf_counter() - t0)

    # -- checks -----------------------------------------------------------------------------------
    def check_given_paths(self) -> None:
        """Every input path that was given must exist (exit 3 otherwise)."""
        kinds = {"exports_root": "dir", "pack_dir": "dir", "hebps_zip": "file", "peshitta_zip": "file",
                 "targum_dir": "dir", "tvtms": "file", "english_dir": "dir"}
        for opt, kind in kinds.items():
            p = self.paths.get(opt)
            if p is None:
                continue
            ok = p.is_dir() if kind == "dir" else p.is_file()
            if not ok:
                raise MissingInput("--%s (%s): %s %s not found" % (opt.replace("_", "-"), self.sources.get(opt),
                                                                   "folder" if kind == "dir" else "file", p))

    def check_cache_dir(self, outside_repo: bool = False) -> Optional[Path]:
        cd = self.paths.get("cache_dir")
        if cd is None:
            return None
        try:
            RP.check_output_dir(cd, open_only=self.open_only and not outside_repo,
                                exports_root=self.exports_root, pack_dir=self.paths.get("pack_dir"))
        except RP.OutputRefused as exc:
            raise UsageError("--cache-dir: %s" % exc)
        return cd.resolve()

    @property
    def exports_root(self) -> Path:
        p = self.paths.get("exports_root")
        return p.resolve() if p is not None else Path(ExportsReader(None).root)

    # -- loaders ----------------------------------------------------------------------------------
    def reader(self) -> ExportsReader:
        if self._reader is None:
            r = ExportsReader(self.paths.get("exports_root"), open_only=self.open_only)
            if not any(r.language_dir(l).is_dir() for l in LANGS):
                raise MissingInput("no Saints-*-Critical-Text folder under the exports root %s (--exports-root / %s)"
                                   % (r.root, ENV_EXPORTS_ROOT))
            if getattr(r, "root_local_only", False):
                if self.open_only:
                    raise UsageError("the exports root %s lies under a quarantine folder (05_Tier5_* / Quarantined / "
                                     ".local-nc-only), as supplied or resolved (symlink or junction): an open run "
                                     "cannot read it.  Pass --include-local-only with --out outside the repository "
                                     "for a local report." % M.display_path(r.root, "exports-root",
                                                                            self.paths.get("exports_root")))
                self.notes.append("local_only exports root: it lies under a quarantine folder (as supplied or "
                                  "resolved); every chapter read from it is local_only")
            self._reader = r
        return self._reader

    def pack(self) -> ConcordancePack:
        """The Concordance pack, licence-gated (``pack.ConcordancePack``).  An open run refuses (exit 2) a pack
        with a local-only language stream -- NC / ND / closed / unknown licence (file, manifest or attribution),
        an unreadable manifest.json, or a pack folder / file under a quarantine folder as supplied or resolved --
        BEFORE the bridge, the lemmatizer, a cache or a report reads it.  ``--include-local-only`` loads it,
        labelled ``local_only``, and notes each local-only stream in the run marker."""
        if self._pack is None:
            pk = ConcordancePack(self.paths.get("pack_dir"), open_only=self.open_only)
            local = pk.local_only_streams()
            if local and self.open_only:
                raise UsageError(
                    "the Concordance pack (%s) has local-only language stream(s): %s.  An open run refuses it "
                    "before anything is derived from it (bridge, lemmatizer, caches, reports).  Point --pack-dir at "
                    "an open pack, or pass --include-local-only with --out outside the repository for a local "
                    "report." % (M.display_path(pk.pack_dir, "pack-dir", self.paths.get("pack_dir")),
                                 "; ".join(_describe_local_stream(x) for x in local)))
            for x in local:
                self.notes.append("local_only Concordance pack stream: %s" % _describe_local_stream(x))
            if not pk.present_languages:
                raise MissingInput("no Concordance pack language file found in %s (--pack-dir / %s)"
                                   % (pk.pack_dir, ENV_PACK_DIR))
            self._pack = pk
        return self._pack

    def _cache_path(self, name: str) -> Optional[Path]:
        cd = self.check_cache_dir()
        if cd is None:
            return None
        cd.mkdir(parents=True, exist_ok=True)
        return cd / name

    def _cached_build(self, key: str, filename: str, build: Callable[[Optional[Path]], Any]) -> Any:
        path = self._cache_path(filename)
        before = M.sha256_file(path) if path is not None and path.is_file() else None
        obj = self.timed("build_or_load_" + key, lambda: build(path))
        info: Dict[str, Any] = {"cache": None if path is None else M.display_path(path, "cache-dir",
                                                                                   self.paths.get("cache_dir"))}
        if path is not None and path.is_file():
            after = M.sha256_file(path)
            info.update({"sha256": after, "reused": before == after, "bytes": path.stat().st_size})
        else:
            info["reused"] = False
        self.caches[key] = info
        return obj

    def bridge(self):
        if self._bridge is None:
            from .bridge import Bridge
            pk = self.pack()
            self.log("bridge: %s" % ("loading / building" if self.paths.get("cache_dir") else
                                     "building (no --cache-dir; pass one to reuse it)"))
            self._bridge = self._cached_build("bridge", "bridge.json.gz", lambda p: Bridge.build_or_load(pk, p))
        return self._bridge

    def lemmatizer(self):
        if self._lemmatizer is None:
            from .lemmatize import Lemmatizer
            rd, pk = self.reader(), self.pack()
            self.log("lemmatizer: %s" % ("loading / training" if self.paths.get("cache_dir") else "training"))
            name = "lemmatizer-%s.json.gz" % ("open" if self.open_only else "local")
            self._lemmatizer = self._cached_build("lemmatizer", name, lambda p: Lemmatizer.build_or_load(rd, pk, p))
        return self._lemmatizer

    def versional_given(self) -> bool:
        return any(self.paths.get(k) is not None for k in ("hebps_zip", "peshitta_zip", "targum_dir", "tvtms"))

    def registry(self):
        """The version registry of the given versional inputs (None when none was given)."""
        if not self._registry_done:
            self._registry_done = True
            if self.versional_given():
                from .versions.registry import VersionRegistry
                self.log("versions: loading the given versional inputs")
                reg = self.timed("versions_load", lambda: VersionRegistry.from_paths(
                    hebps_zip=self.paths.get("hebps_zip"), peshitta_zip=self.paths.get("peshitta_zip"),
                    targum_dir=self.paths.get("targum_dir"), tvtms_path=self.paths.get("tvtms"),
                    accept_crosswire_pd_label=self.accept_pd, strict=False))
                errors = {k: v.get("error") for k, v in (reg.inputs or {}).items() if v.get("status") == "error"}
                if errors:
                    raise MissingInput("versional input(s) could not be read: %s" % "; ".join(
                        "%s: %s" % (k, v) for k, v in sorted(errors.items())))
                self._registry = reg
        return self._registry

    def context(self):
        if self._ctx is None:
            from .compare import CompareContext
            if getattr(self.args, "no_tvtms_opinion", False) and getattr(self.args, "tvtms_opinion", False):
                raise UsageError("give --no-tvtms-opinion or --tvtms-opinion (a no-op alias of the default), "
                                 "not both")
            # None = the context's default opinions (TVTMS, vendored tables); {} = none
            opinions: Optional[Dict[str, Any]] = {} if getattr(self.args, "no_tvtms_opinion", False) else None
            self._ctx = CompareContext(self.reader(), self.pack(), self.bridge(), self.lemmatizer(),
                                       registry=self.registry(), keyed=None, open_only=self.open_only,
                                       opinions=opinions,
                                       include_nt_apparatus=bool(getattr(self.args, "include_nt_apparatus", False)))
        return self._ctx

    # -- output -----------------------------------------------------------------------------------
    def make_writer(self, claims: Sequence[str] = (),
                    check: Optional[Callable[[RP.ReportWriter], None]] = None) -> RP.ReportWriter:
        """The checked output folder (``ReportWriter`` with the run marker rules) for a run claiming the
        scopes ``claims``; ``check(writer)`` may refuse it (``UsageError``) before anything is written."""
        out = self.paths.get("out")
        if out is None:
            raise UsageError("%s writes files: --out DIR is required (there is no default output folder)"
                             % self.command)
        inputs = [self.paths.get(k) for k in ("english_dir", "targum_dir", "cache_dir", "hebps_zip",
                                              "peshitta_zip", "tvtms")]
        try:
            w = RP.ReportWriter(out, self.open_only, exports_root=self.exports_root,
                                pack_dir=self.paths.get("pack_dir") or _default_pack_dir(),
                                inputs=[x for x in inputs if x is not None], claims=list(claims))
        except RP.OutputRefused as exc:
            raise UsageError(str(exc))
        if check is not None:
            check(w)
        root = M.repo_root()
        w.add_label(root, "repo")
        for opt, label in PATH_LABELS.items():
            p = self.paths.get(opt)
            if p is not None and not M.is_within(p, root):
                w.add_label(p, label)
        w.add_label(w.out, "out")
        try:
            w.add_label(Path.home(), "home")
        except (RuntimeError, OSError, KeyError):
            pass
        self.writer = w
        w.mark_local_only()
        return w

    def parameters(self) -> Dict[str, Any]:
        """Parameters in effect.  ``mapping_opinions`` is read from the comparison context (the opinions it
        actually uses and where they came from), never from the flags."""
        out: Dict[str, Any] = {"open_only": self.open_only,
                               "include_nt_apparatus": bool(getattr(self.args, "include_nt_apparatus", False))}
        if self._ctx is not None:
            out["mapping_opinions"] = mapping_opinions_of(self._ctx)
            out["thresholds"] = self._ctx.thresholds
        if self._bridge is not None:
            out["bridge"] = dict(sorted((self._bridge.params or {}).items()))
        if self._lemmatizer is not None:
            out["lemmatizer"] = dict(sorted((self._lemmatizer.params or {}).items()))
        return out

    def global_inputs(self, exports: bool = True, pack: bool = True) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        if exports:
            out += M.exports_inputs(self.reader())
        if pack:
            out += M.pack_inputs(self.pack())
        reg = self.registry()
        if reg is not None:
            out += M.registry_inputs(reg, self.open_only)
        out += M.vendored_inputs()
        return out

    def options(self) -> Dict[str, Any]:
        opts: Dict[str, Any] = {}
        for opt, p in sorted(self.paths.items()):
            if p is None:
                continue
            label = PATH_LABELS.get(opt, opt)
            opts[opt] = {"path": M.display_path(p, label, p), "from": self.sources.get(opt, "option")}
        opts["accept_crosswire_pd_label"] = (True if self.accept_pd else
                                             (os.environ.get(ENV_HEBPS_ACCEPT_PD) or None))
        opts["english_owner_declares_open"] = os.environ.get("CTS_TRILINGUAL_ENGLISH_OPEN") or None
        for k in ("book", "chapter", "all", "no_tvtms_opinion", "tvtms_opinion", "include_nt_apparatus", "module",
                  "english", "allow_network"):
            if hasattr(self.args, k):
                opts[k] = getattr(self.args, k)
        return opts

    def finish(self, started: str, inputs: Sequence[Mapping[str, Any]]) -> None:
        """Remove the stale files of the claimed scopes (only when unchanged; else ``OutputRefused``),
        rebuild the summary, write the run manifest and then the run marker."""
        w = self.writer
        if w is None:
            return
        removed = w.remove_stale()
        if removed:
            self.notes.append("removed %d stale file(s) of an earlier run (unchanged since written): %s"
                              % (len(removed), ", ".join(removed[:20]) + (" ..." if len(removed) > 20 else "")))
        if self._ctx is not None:
            for wd in getattr(self._ctx, "warnings", []) or []:
                self.notes.append("comparison warning %s: %s" % (wd.get("warning"), wd.get("reason")))
        self.timed("summary", lambda: RP.write_summary(w))
        uniq: Dict[Tuple[Any, Any], Dict[str, Any]] = {}
        for x in inputs:
            uniq.setdefault((x.get("name"), x.get("sha256"), x.get("scope")), dict(x))
        man = M.build_manifest(command=self.command, argv=self.argv, open_only=self.open_only,
                               include_local_only=self.include_local_only, inputs=list(uniq.values()),
                               parameters=self.parameters(), caches=self.caches, outputs=w.outputs(),
                               timings=self.timings, started=started, finished=M.utc_now(), notes=self.notes,
                               options=self.options())
        man["outputs_by_kind"] = w.sizes_by_kind()
        if w.removed:
            man["removed_stale"] = list(w.removed)
        RP.write_manifest(w, w.scrub(man))
        w.write_marker(complete=True)
        self.log("wrote %d file(s) under %s (manifest: %s; run marker: %s)" % (
            len(w.written) + 1, w.out, RP.MANIFEST_NAME, RP.RUN_MARKER))


def mapping_opinions_of(ctx: Any) -> Dict[str, Any]:
    """The second mapping opinions a ``compare.CompareContext`` uses: ``names``, ``source`` (default /
    given / none) and, for the default, the tables (the vendored compact STEPBible TVTMS)."""
    names = list(getattr(ctx, "opinion_names", []) or [])
    src = getattr(ctx, "opinion_source", None)
    out: Dict[str, Any] = {"names": names, "source": src}
    if src == "default" and names:
        out["tables"] = "vendored compact STEPBible TVTMS (versions/vendored/tvtms_compact.json.gz)"
    warn = [w for w in (getattr(ctx, "warnings", []) or []) if w.get("warning") == "mapping_opinion_unavailable"]
    if warn:
        out["unavailable"] = [{"opinion": w.get("opinion"), "reason": w.get("reason")} for w in warn]
    return out


def _default_pack_dir() -> Path:
    from .pack import default_pack_dir
    return Path(default_pack_dir())


# ---------------------------------------------------------------------------------------------------
# Book / chapter selection
# ---------------------------------------------------------------------------------------------------

def _book_slug(key: str) -> str:
    try:
        return book_info(key).slug
    except KeyError:
        raise UsageError("unknown book %r (not in the 70-book Saints.Bible canon)" % key)


def parse_chapters(spec: str, slug: str) -> List[int]:
    have = sorted({c for c, _v in saints_verses(slug)})
    out: List[int] = []
    try:
        for part in str(spec).split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                rng = list(range(int(a), int(b) + 1))
            else:
                rng = [int(part)]
            for c in rng:
                if c not in out:
                    out.append(c)
    except ValueError:
        raise UsageError("--chapter: not a chapter list: %r (examples: 9, 9-10, 1,3,5-7)" % spec)
    bad = [c for c in out if c not in have]
    if bad or not out:
        raise UsageError("--chapter %s: %s has Saints chapters %d-%d" % (spec, slug, have[0], have[-1]))
    return sorted(out)


def select_books(args: argparse.Namespace, *, default_all: bool = False, nt_only: bool = False) -> Optional[List[str]]:
    """Slugs of ``--book`` (canon order, no repeats); every book with ``--all`` / ``default_all``; None
    when neither was given and ``default_all`` is False."""
    named = [_book_slug(b) for b in getattr(args, "book", []) or []]
    if getattr(args, "all", False):
        if named:
            raise UsageError("give either --book or --all, not both")
        return [b.slug for b in all_books() if not nt_only or b.testament == "NT"]
    if named:
        seen: List[str] = []
        for s in named:
            if s not in seen:
                seen.append(s)
        if nt_only:
            bad = [s for s in seen if book_info(s).testament != "NT"]
            if bad:
                raise UsageError("--book %s: quotations are indexed per New Testament book" % ", ".join(bad))
        return sorted(seen, key=lambda s: book_info(s).order)
    if default_all:
        return [b.slug for b in all_books() if not nt_only or b.testament == "NT"]
    return None


# ---------------------------------------------------------------------------------------------------
# Command bodies
# ---------------------------------------------------------------------------------------------------

def _book_inputs(run: Run, slug: str) -> List[Dict[str, Any]]:
    """Inputs recorded inside a book's JSON: that book's export files and the pack manifest."""
    out = M.exports_inputs(run.reader(), [slug])
    out += [x for x in M.pack_inputs(run.pack()) if x.get("name") == "pack/manifest"]
    return out


def do_compare(run: Run, books: Sequence[str], chapters: Optional[Sequence[int]] = None,
               tally: Optional[M.WitnessTally] = None) -> Dict[str, Any]:
    from .compare import compare_book
    w = run.writer
    ctx = run.context()
    params = run.parameters()
    ginputs = run.timed("hash_inputs", lambda: run.global_inputs())
    totals = {"books": 0, "chapters": 0, "saints_verses": 0}
    for slug in books:
        t0 = time.perf_counter()
        bc = run.timed("compare", lambda: compare_book(ctx, slug, chapters).to_dict())
        stats = run.timed("write_compare", lambda: RP.write_compare_book(
            w, bc, parameters=params, inputs=_book_inputs(run, slug), section_inputs=ginputs,
            whole_book=chapters is None))
        if tally is not None:
            run.timed("witness_tally", lambda: tally.add_reader_books(run.reader(), [slug]))
        totals["books"] += 1
        totals["chapters"] += stats["chapters"]
        totals["saints_verses"] += stats["saints_verses"]
        run.log("compare %-16s %3d chapter(s) %5d Saints verses  %.1fs" % (
            slug, stats["chapters"], stats["saints_verses"], time.perf_counter() - t0))
    return {"inputs": ginputs, "totals": totals}


def do_quotations(run: Run, nt_books: Optional[Sequence[str]]) -> Dict[str, Any]:
    from . import quotations as Q
    w = run.writer
    ctx = run.context()
    run.log("quotations: indexing the Greek Old Testament and reading the New Testament")
    recs = run.timed("quotations", lambda: Q.quotation_index(ctx, nt_books=nt_books))
    params = dict(run.parameters())
    params["quotations"] = dict(Q.DEFAULT_PARAMS)
    ginputs = run.global_inputs()
    w.scope = "quotations"
    stats = run.timed("write_quotations", lambda: RP.write_quotations(
        w, recs, parameters=params, swete=Q.SWETE_SOURCE, inputs=ginputs))
    RP.write_section(w, "quotations", stats, inputs=ginputs, parameters=params)
    w.scope = RP.SCOPE_RUN
    run.log("quotations: %s passage(s), %s candidate(s)" % (stats.get("passages"), stats.get("candidates")))
    return {"inputs": ginputs, "stats": stats}


def _english_dir(run: Run) -> Path:
    d = run.paths.get("english_dir")
    if d is None:
        raise MissingInput("no Saints English folder: pass --english-dir or set %s" % ENV_ENGLISH_DIR)
    return d


def load_english_books(run: Run, books: Optional[Sequence[str]]) -> Tuple[Dict[str, Any], List[str]]:
    """{slug: EnglishBook} of the books with a file, and the requested books without one."""
    from . import english as E
    d = _english_dir(run)
    slugs = list(books) if books is not None else [b.slug for b in all_books()]
    found: Dict[str, Any] = {}
    missing: List[str] = []
    for slug in slugs:
        path = E.find_english_file(d, slug)
        if path is None:
            missing.append(slug)
            continue
        eb = E.load_english(path, slug)
        # The folder given and the file read decide too, as supplied and resolved (a symlink or Windows junction
        # into 05_Tier5_* / Quarantined / .local-nc-only): such a source is local_only whatever the owner's
        # opt-in says (exports.distribution_for_path; the opt-in only replaces a missing licence).
        dec = distribution_for_path([d, path], None, owner_opt_in=True)
        if dec["distribution"] != DISTRIBUTION_OPEN and getattr(eb, "distribution", None) == DISTRIBUTION_OPEN:
            eb = dataclasses.replace(eb, distribution=DISTRIBUTION_LOCAL)
        if dec["distribution"] != DISTRIBUTION_OPEN:
            run.english_quarantined[slug] = "; ".join(x["detail"] for x in dec["details"])
            run.notes.append("local_only Saints English (%s): %s" % (slug, run.english_quarantined[slug]))
        found[slug] = eb
    return found, missing


def english_refusal(found: Mapping[str, Any], quarantined: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """Why an open-licence run cannot write any English report (None when at least one source is open)."""
    if not found:
        return None
    if any(eb.distribution == DISTRIBUTION_OPEN for eb in found.values()):
        return None
    if quarantined and all(slug in quarantined for slug in found):
        return ("the Saints English source lies under a quarantine folder (%s), so it is local_only whatever "
                "%s says and its fidelity reports are not written to open-licence output.  Pass "
                "--include-local-only with an --out folder OUTSIDE the repository for a local report."
                % (sorted(set(quarantined.values()))[0], "CTS_TRILINGUAL_ENGLISH_OPEN"))
    return ("the Saints English source carries no stated licence (distribution local_only), so its fidelity "
            "reports are not written to open-licence output.  Pass --include-local-only with an --out folder "
            "OUTSIDE the repository for a local report, or set CTS_TRILINGUAL_ENGLISH_OPEN=1 if the owner "
            "declares the English open.")


def do_english(run: Run, books: Optional[Sequence[str]], found: Optional[Dict[str, Any]] = None,
               missing: Optional[List[str]] = None) -> Dict[str, Any]:
    from . import english as E
    w = run.writer
    if found is None:
        found, missing = load_english_books(run, books)
    # Greek words: the statistical lemmatizer first (the run's own when compare already built it -- its Greek
    # tables equal a Greek-only one's -- else a Greek-only one, cached under --cache-dir), then the English
    # check's prefix rule for what it leaves unresolved (english.EnglishCheckContext).
    kw: Dict[str, Any] = {}
    if run._lemmatizer is not None:
        kw["lemmatizer"] = run._lemmatizer
        lem_from = "the run's lemmatizer (shared with compare)"
    else:
        cache = run._cache_path("lemmatizer-greek-%s.json.gz" % ("open" if run.open_only else "local"))
        if cache is not None:
            kw["lemmatizer_cache"] = cache
        lem_from = ("Greek-only lemmatizer, cache <cache-dir>/%s" % cache.name) if cache is not None else \
            "Greek-only lemmatizer built in memory (no --cache-dir)"
    if run._bridge is not None:
        kw["bridge"] = run._bridge
    ectx = E.EnglishCheckContext(run.reader(), run.pack(), open_only=run.open_only, **kw)
    params = {"open_only": run.open_only, "rules": "english.check_book defaults",
              "name_threshold": getattr(E, "NAME_THRESHOLD", None), "greek_lemmatizer": lem_from}
    base_inputs = (M.exports_inputs(run.reader(), langs=("greek",)) +
                   [x for x in M.pack_inputs(run.pack()) if x.get("name") in ("pack/manifest", "pack/greek")] +
                   M.vendored_inputs(["vendored/english_sources", "vendored/number_words"]))
    checked: List[str] = []
    withheld = 0
    for slug in sorted(found, key=lambda s: book_info(s).order):
        eb = found[slug]
        if run.open_only and eb.distribution != DISTRIBUTION_OPEN:
            withheld += 1
            continue
        t0 = time.perf_counter()
        rep = run.timed("english", lambda: E.check_book(ectx, slug, eb))
        w.scope = "english:%s" % slug
        stats = run.timed("write_english", lambda: RP.write_english_book(w, rep))
        RP.write_section(w, RP.english_section_name(slug), stats,
                         inputs=base_inputs + M.english_inputs({slug: eb}, run.open_only, run.paths.get("english_dir")),
                         parameters=params)
        checked.append(slug)
        run.log("english %-16s %4s finding(s)  %.1fs" % (
            slug, sum((stats.get("findings_by_kind") or {}).values()), time.perf_counter() - t0))
    info: Dict[str, Any] = {"books_checked": checked}
    if withheld:
        info["withheld"] = ("local-only English source(s) not written to open-licence output "
                            "(no stated licence); run with --include-local-only for a local report")
    if missing and books is not None:
        info["no_english_file"] = list(missing)
    if checked:
        st = ectx.lemmatizer_status
        info["greek_lemmatizer_status"] = {k: st.get(k) for k in ("status", "reason") if st.get(k) is not None}
    w.scope = "english"
    RP.write_section(w, "english", info, inputs=[], parameters=params)
    w.scope = RP.SCOPE_RUN
    return {"inputs": base_inputs + M.english_inputs(found, run.open_only, run.paths.get("english_dir")),
            "checked": checked, "withheld": withheld}


def do_versions_summary(run: Run) -> Dict[str, Any]:
    reg = run.registry()
    inputs = M.registry_inputs(reg, run.open_only) if reg is not None else [M.tvtms_input(None)]
    run.writer.scope = "versions"
    stats = RP.write_versions_summary(run.writer, reg, inputs=inputs)
    RP.write_section(run.writer, "versions", stats, inputs=inputs, parameters={"open_only": run.open_only})
    run.writer.scope = RP.SCOPE_RUN
    if reg is None:
        run.notes.append("no versional input given (--hebps-zip / --peshitta-zip / --targum-dir / --tvtms)")
    return {"inputs": inputs, "stats": stats}


def do_bridge(run: Run, include_links: bool) -> Dict[str, Any]:
    br, lem = run.bridge(), run.lemmatizer()
    inputs = M.pack_inputs(run.pack()) + M.exports_inputs(run.reader())
    run.writer.scope = "bridge"
    data = RP.write_bridge(run.writer, br, lem, include_links=include_links)
    params = {"bridge": dict(sorted((br.params or {}).items())), "lemmatizer": dict(sorted((lem.params or {}).items())),
              "open_only": run.open_only}
    RP.write_section(run.writer, "bridge", data, inputs=inputs, parameters=params)
    run.writer.scope = RP.SCOPE_RUN
    return {"inputs": inputs}


def do_witnesses(run: Run, books: Optional[Sequence[str]], tally: Optional[M.WitnessTally] = None) -> Dict[str, Any]:
    from .keyed_apparatus import load_entries
    reader = run.reader()
    reg = run.registry()
    if tally is None:
        wm = run.timed("witness_manifest", lambda: M.witness_manifest(reader, books, registry=reg,
                                                                      open_only=run.open_only))
    else:
        tally.add_registry(reg)
        try:
            tally.add_keyed(load_entries())
        except (OSError, ValueError) as exc:          # reported, not fatal: the rest of the run stands
            run.notes.append("witness manifest: keyed apparatus entries not loaded (%s)" % exc)
            run.log("warning: keyed apparatus entries not loaded (%s)" % exc)
        wm = tally.to_dict("books: %s" % ", ".join(books) if books is not None else
                           "every compared book")
    run.writer.scope = "witnesses"
    data = RP.write_witness_manifest(run.writer, wm)
    inputs = M.exports_inputs(reader, books) + (M.registry_inputs(reg, run.open_only) if reg is not None else []) \
        + M.vendored_inputs(["vendored/keyed_apparatus"])
    RP.write_section(run.writer, "witnesses", data, inputs=inputs, parameters={"open_only": run.open_only})
    run.writer.scope = RP.SCOPE_RUN
    return {"inputs": inputs}


# ---------------------------------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------------------------------

def cmd_compare(run: Run) -> int:
    args = run.args
    books = select_books(args)
    if not books:
        raise UsageError("compare: give --book BOOK (repeatable) or --all")
    chapters = None
    if args.chapter:
        if len(books) != 1:
            raise UsageError("--chapter needs exactly one --book")
        chapters = parse_chapters(args.chapter, books[0])
    run.reader(), run.pack()
    started = M.utc_now()
    claims = [c for slug in books for c in RP.compare_claims(slug, chapters)]
    run.make_writer(claims, check=(lambda w: refuse_chapter_run_over_book(w, books[0])) if chapters else None)
    res = do_compare(run, books, chapters)
    run.finish(started, res["inputs"])
    return EXIT_OK


def refuse_chapter_run_over_book(w: RP.ReportWriter, slug: str) -> None:
    """``compare --chapter`` into a folder holding the whole-book comparison of ``slug``: refused (the book
    JSON and section would no longer match the chapter files)."""
    if RP.compare_scope(slug) in w.previous_scopes():
        raise UsageError("%s holds the whole-book comparison of %s (run marker scope %s); a --chapter run would "
                         "leave it inconsistent. Rerun the whole book there, or write the chapters to a fresh --out"
                         % (w.out, slug, RP.compare_scope(slug)))


def cmd_quotations(run: Run) -> int:
    nt = select_books(run.args, nt_only=True)
    run.reader(), run.pack()
    started = M.utc_now()
    run.make_writer(["quotations"])
    res = do_quotations(run, nt)
    run.finish(started, res["inputs"])
    return EXIT_OK


def cmd_english(run: Run) -> int:
    books = select_books(run.args)
    if books is None:
        raise UsageError("english: give --book BOOK (repeatable) or --all")
    if run.paths.get("out") is None:
        raise UsageError("english writes files: --out DIR is required")
    run.reader(), run.pack()
    found, missing = load_english_books(run, None if run.args.all else books)
    if not found:
        raise MissingInput("no Saints English file for %s under %s" % (
            "any book" if run.args.all else ", ".join(books), run.paths.get("english_dir")))
    if run.open_only:
        why = english_refusal(found, run.english_quarantined)
        if why:
            raise UsageError(why)
    started = M.utc_now()
    run.make_writer(english_claims(books, every=bool(run.args.all)))
    res = do_english(run, None if run.args.all else books, found, missing)
    run.finish(started, res["inputs"])
    return EXIT_OK


def _print_versions(run: Run) -> None:
    import json
    reg = run.registry()
    recs = reg.records_summary(open_only=run.open_only) if reg is not None else []
    for r in recs:
        r["source_path"] = r.get("source_label") or r.get("source_path") or None    # portable, never absolute
    if getattr(run.args, "json", False):
        print(json.dumps({"open_only": run.open_only, "records": recs}, ensure_ascii=False, indent=1))
    else:
        if not recs:
            print("no version records%s" % (" with an open licence" if run.open_only else ""))
        for r in recs:
            print("%-28s %-10s %-9s %-11s %-24s %6s verses  %s" % (
                r.get("id"), r.get("classification") or r.get("language"), r.get("distribution"),
                ("tier %s" % r.get("tier")) if r.get("tier") is not None else "", r.get("licence"),
                r.get("verse_count"), r.get("title")))
    if reg is not None and run.open_only:
        hidden = len(reg.records(open_only=False)) - len(reg.records(open_only=True))
        if hidden:
            print("(%d local-only record(s) not listed; --include-local-only lists them)" % hidden, file=sys.stderr)
    if reg is None:
        print("(no versional input given: --hebps-zip / --peshitta-zip / --targum-dir / --tvtms or their "
              "environment variables)", file=sys.stderr)


def cmd_versions(run: Run) -> int:
    sub = run.args.versions_command
    if sub == "fetch":
        return cmd_versions_fetch(run)
    if sub == "import" and run.paths.get("out") is None:
        raise UsageError("versions import writes files: --out DIR is required")
    if run.include_local_only and run.paths.get("out") is None:
        raise UsageError("--include-local-only needs --out (a folder outside the repository)")
    if sub == "import" and not run.versional_given():
        raise MissingInput("versions import: no versional input given (--hebps-zip / --peshitta-zip / "
                           "--targum-dir / --tvtms or their environment variables)")
    if run.paths.get("out") is not None:              # check the folder before loading anything
        run.make_writer(["versions", "versions-records"] if sub == "import" else ["versions"])
    if sub == "list":
        _print_versions(run)
    if run.writer is None:
        return EXIT_OK
    started = M.utc_now()
    if sub == "import":                               # the registry's isolation first: nothing else written yet
        written = RP.write_version_records(run.writer, run.registry())
        run.log("versions import: %d file(s) under %s (records, index, export marker)"
                % (len(written), RP.VERSION_RECORDS_DIR))
    res = do_versions_summary(run)
    inputs = list(res["inputs"])
    run.finish(started, inputs)
    return EXIT_OK


def cmd_versions_fetch(run: Run) -> int:
    args = run.args
    if not args.allow_network:
        raise UsageError("versions fetch touches the network: pass --allow-network (and keep the Studio's "
                         "offline lock off)")
    cd = run.paths.get("cache_dir")
    if cd is None:
        raise UsageError("versions fetch: --cache-dir DIR is required (downloads go there and nowhere else)")
    if M.is_within(cd, M.repo_root()):
        raise UsageError("--cache-dir must lie outside the repository for downloads (got %s)" % cd.resolve())
    run.check_cache_dir(outside_repo=True)
    from .versions import sword as S
    if S.offline_locked():
        raise UsageError("Strict Offline Mode is LOCKED in the Studio settings; unlock it to fetch")
    mods = args.module or list(KNOWN_FETCH_MODULES)
    cd.mkdir(parents=True, exist_ok=True)
    for m in mods:
        p = S.fetch_known_module(m, cd, allow_network=True)
        print("%s: %s (sha256 %s)" % (m, p, M.sha256_file(p)))
    eng = list(args.english or [])
    if eng:
        from . import english as E
        pinned = sorted((E.pinned_sources().get("books") or {}).keys(), key=lambda s: book_info(s).order)
        slugs = pinned if "all" in eng else [_book_slug(b) for b in eng]
        for slug in slugs:
            p = E.fetch_english(slug, cd / "english", allow_network=True)
            print("english %s: %s" % (slug, p))
        print("(set %s=%s to use them)" % (ENV_ENGLISH_DIR, cd / "english"), file=sys.stderr)
    return EXIT_OK


def cmd_bridge(run: Run) -> int:
    if run.paths.get("out") is None and run.paths.get("cache_dir") is None:
        raise UsageError("bridge build: give --cache-dir (caches) and / or --out (summary and links)")
    run.reader(), run.pack()
    started = M.utc_now()
    if run.paths.get("out") is not None:
        run.make_writer(["bridge", "bridge-links"])
    run.check_cache_dir()
    br, lem = run.bridge(), run.lemmatizer()
    if run.writer is None:
        run.log("bridge: %s; lemmatizer: %s" % (run.caches.get("bridge"), run.caches.get("lemmatizer")))
        return EXIT_OK
    res = do_bridge(run, include_links=True)
    run.finish(started, res["inputs"])
    return EXIT_OK


def cmd_manifest(run: Run) -> int:
    books = select_books(run.args)
    run.reader()
    started = M.utc_now()
    run.make_writer(["witnesses"])
    res = do_witnesses(run, books)
    inputs = list(res["inputs"])
    run.finish(started, inputs)
    return EXIT_OK


def cmd_all(run: Run) -> int:
    books = select_books(run.args, default_all=True)
    run.reader(), run.pack()
    found: Dict[str, Any] = {}
    missing: List[str] = []
    eng_skip = None
    if run.paths.get("english_dir") is not None:
        found, missing = load_english_books(run, books)
        eng_skip = english_refusal(found, run.english_quarantined) if run.open_only else None
        if not found:
            eng_skip = "no Saints English file for the selected books under the English folder"
    else:
        eng_skip = "no Saints English folder given (--english-dir / %s)" % ENV_ENGLISH_DIR
    started = M.utc_now()
    nt = [b for b in books if book_info(b).testament == "NT"]
    every = len(books) == len(list(all_books()))
    claims = [c for slug in books for c in RP.compare_claims(slug)] + english_claims(books, every=every) \
        + (["quotations"] if nt else []) + ["versions", "bridge", "witnesses"]
    run.make_writer(claims)
    run.check_cache_dir()
    inputs: List[Dict[str, Any]] = []
    tally = M.WitnessTally(run.open_only)
    res = do_compare(run, books, None, tally=tally)
    inputs += res["inputs"]
    if nt:
        inputs += do_quotations(run, nt if not every else None)["inputs"]
    if eng_skip:
        run.notes.append("english: skipped — " + eng_skip)
        run.writer.scope = "english"
        RP.write_section(run.writer, "english", {"books_checked": [], "withheld": eng_skip}, inputs=[],
                         parameters={"open_only": run.open_only})
        run.writer.scope = RP.SCOPE_RUN
        run.log("english: skipped — " + eng_skip)
    else:
        inputs += do_english(run, books, found, missing)["inputs"]
    inputs += do_versions_summary(run)["inputs"]
    inputs += do_bridge(run, include_links=False)["inputs"]
    inputs += do_witnesses(run, books if not every else None, tally=tally)["inputs"]
    run.finish(started, inputs)
    return EXIT_OK


def english_claims(books: Sequence[str], every: bool = False) -> List[str]:
    """Scopes of an English run: its info section and each book's report (every book's with ``every``), so
    that reports a run no longer writes (opt-in withdrawn, file gone) are removed when unchanged."""
    return ["english"] + (["english:*"] if every else ["english:%s" % book_info(s).slug for s in books])


COMMANDS: Dict[str, Callable[[Run], int]] = {
    "compare": cmd_compare, "quotations": cmd_quotations, "english": cmd_english, "versions": cmd_versions,
    "bridge": cmd_bridge, "manifest": cmd_manifest, "all": cmd_all,
}


# ---------------------------------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None, prog: Optional[str] = None) -> int:
    """Run one command; return the exit code (0 ok, 2 usage / refused, 3 missing input)."""
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser(prog)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:              # argparse: --help (0) or a usage error (2)
        code = exc.code
        return int(code) if isinstance(code, int) else (EXIT_OK if code is None else EXIT_USAGE)
    run = Run(args, argv)
    from .versions.registry import ExportIsolationError
    code: Optional[int] = None
    try:
        if getattr(args, "no_tvtms_opinion", False) and getattr(args, "tvtms_opinion", False):
            raise UsageError("give --no-tvtms-opinion or --tvtms-opinion (a no-op alias of the default), not both")
        run.check_given_paths()
        if run.include_local_only and args.command != "versions":
            out = run.paths.get("out")
            if out is None:
                raise UsageError("--include-local-only needs --out (a folder outside the repository)")
        code = COMMANDS[args.command](run)
        return code
    except UsageError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return EXIT_USAGE
    except RP.OutputRefused as exc:
        print("refused: %s" % exc, file=sys.stderr)
        return EXIT_USAGE
    except ExportIsolationError as exc:
        print("refused: %s" % exc, file=sys.stderr)
        return EXIT_USAGE
    except PermissionError as exc:
        print("refused: %s" % exc, file=sys.stderr)
        return EXIT_USAGE
    except MissingInput as exc:
        print("missing input: %s" % exc, file=sys.stderr)
        return EXIT_MISSING
    except FileNotFoundError as exc:
        print("missing input: %s" % exc, file=sys.stderr)
        return EXIT_MISSING
    finally:
        if code is None:
            _mark_incomplete(run)


def _mark_incomplete(run: Run) -> None:
    """After a failed run that wrote files: rewrite the run marker (``last_run_complete`` false) so the
    folder stays verifiable -- every file written is listed with its sha256, earlier files keep their
    recorded digests (a changed one is still refused next time).  Nothing when the folder was refused before
    a write or nothing was written."""
    w = run.writer
    if w is None or not getattr(w, "_begun", False) or not w.written:
        return
    try:
        w.write_marker(complete=False)
    except OSError as exc:
        print("warning: the run marker could not be written (%s); use a fresh --out next time"
              % type(exc).__name__, file=sys.stderr)


__all__ = ["EXIT_OK", "EXIT_USAGE", "EXIT_MISSING", "ENV_FALLBACKS", "UsageError", "MissingInput",
           "build_parser", "parse_chapters", "select_books", "Run", "main"]
