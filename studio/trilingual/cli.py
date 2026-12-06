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

Exit codes: 0 done; 2 usage error or refused (an output folder or a write the rules do not allow, an --out or
--cache-dir below a file, earlier open output this open run does not keep or vouch for -- see below --,
versional inputs that ``bridge build`` / ``english`` cannot load for that check, network without
--allow-network, offline lock when something must be downloaded, a download whose SHA-256 differs from the
pinned one), and a run that stopped after it began writing (a full disk, a file held open by another program, a
lost drive: ``main`` prints one line -- no traceback -- saying what stopped it and whether the folder was left as
it was or marked incomplete, and which rerun completes it); 3 a required input is missing (a given path that
does not exist, a versional input that cannot be read, a file the kept list of a Targum licence manifest names
that is absent or cannot be loaded -- any manifest governing the folder, in a sub-folder too; a present file that
is not a version file is a warning --, a download that fails).  No other exit code is intended (a bug or an
interrupt still ends with a traceback, after the folder is marked incomplete).  Refusals and missing inputs are
decided before anything in --out changes, in local runs too.

Console output: every line printed goes through ``_print``, which encodes it the way the console stream can
take it (a character its encoding lacks becomes a backslash escape such as ``\\u05d0``), so a Windows cp1252
console never crashes on Hebrew, Syriac or a supplementary character; the stream's settings are never changed.
``versions list --json`` prints ASCII JSON (``\\uXXXX`` escapes) that parses to the same text everywhere; it holds
``invalid_manifests`` (both modes): each licence manifest of the Targum folder that cannot be used, its name and
reasons (paths scrubbed, about 300 characters) -- stderr prints the same, one line per manifest.
Warnings (``Run.warn``: licence-manifest problems, unreadable Targum files, kept-list rows that keep no loaded
file -- a sha256 pin that differs, an ambiguous row --, a quarantined TVTMS file left out, output taken out)
are printed on stderr even with --quiet and noted in the run manifest; in open mode the note names only what
open output may name (counts of files and rows, a licence manifest at the top of the licence evidence with its
reasons by class), while stderr gives row paths, file names and sub-folders.

Output folders (``report`` module docstring): every run records its mode (open / local_only) and every file
it wrote with its sha256 in the run marker ``.trilingual-output.json``.  A run refuses (nothing written) a
folder of the other mode, a folder holding trilingual output without a marker (legacy output; local-only
output is named as such), product files the marker does not list, and listed files changed since.  Files
of the scopes a run claims that it does not rewrite (e.g. a book's chapter files after a whole-book run,
English reports after the English opt-in is withdrawn) are removed only when unchanged; otherwise the run
fails and asks for a fresh --out.  ``compare --chapter`` refuses a folder holding the whole-book comparison
of that book.  A run into a folder holding earlier output logs each file before it writes it
(``.trilingual-pending.jsonl``, removed when the run finishes): after a run killed outright (no clean failure
path), the changed or unlisted files it logged under a scope both it and the next run claim (or one that scope
covers: a whole-book rerun over chapter output) are rewritten by that run, never read (``_Writer``) -- the records
export too: its writes are logged under ``versions-records`` before the registry makes them, the registry takes
the ones a killed run left as ``resume``, and the run marker is written again after them; any other changed or
unlisted file is still refused.  The exact rerun of the command that stopped (the same command words, kinds of
input and owner opt-ins, as its journal records them) claims again what that run left pending.  A take-out of
version records (``versions.registry.withdraw_records``) that stopped part way is completed by the next ``all`` /
``versions list --out`` (its journal says so; a record file it already removed counts as removed); an ``all``
that rewrites the export and takes nothing out of it rewrites it whole instead.  Not completed in place (restore
the files, or use a fresh --out): a write cut short inside a file (power loss) of the run marker, the export
marker, the index or ``manifest.json``; a kill while a take-out rewrites the export's notes; a kill in a folder
that had no run marker yet.  Advice names only commands that pass on the folder as it is (``Run._offerable``).
``versions import`` writes the records through ``versions.registry.write_records`` (plain JSON per record, with
the registry's own isolation marker).  Outputs carry portable provenance only
(``<label>/relative`` paths; no absolute path, drive letter or user name).

Earlier open output is never kept or vouched for unless this open run holds open what it holds
(``Run.check_previous_output``).  The record ledger ``versions/record-ledger.json`` (``LEDGER_REL``; run-marker
scope ``run``, so its sha256 is checked like any output file) ties every version record id the folder's open
output names to the source it was built from: input, kind, source path, title, versionTitle and the sha256 of the
source.  Every open run writes it again at the end for exactly the ids the folder then names (refreshed from the
records it loads open, carried forward otherwise -- a ``bridge build`` or ``english`` run included), so a record
id reused by another source (Sefaria ids follow load order) is always seen.  Each id earlier output names
(``versions/records`` by its index; the JSON files of every earlier scope, ``_record_files`` -- never Markdown) is
judged by the input given to this run for it (``Run._judge``):

* held: the input loads it open, from the source the ledger records (same sha256) -- kept;
* not open, known from the input (positive knowledge): an owner opt-in withdrawn (``--accept-crosswire-pd-label``
  / ``CTS_TRILINGUAL_HEBPS_ACCEPT_PD``), the source left out by the licence manifest (an excluded row or a kept
  list that does not keep it), under a quarantine folder or tier, local_only by its licence or kind, listed as
  not open -- ``all`` and ``versions list --out`` take such output out (checked dry before the first write;
  records:
  ``versions.registry.withdraw_records``, only unchanged files; index, notes and export marker rewritten;
  scopes: removed as stale files, only unchanged ones), a run that claims the scope rewrites it without the
  record, every other command refuses;
* cannot vouch for it: its source is gone from the input given, was changed in place, or loads under another id
  -- only a run that rewrites the scopes concerned goes on (it rebuilds them from the inputs as they are), every
  other command refuses, ``all`` / ``versions list --out`` included (``all`` rewrites the records export for a
  source changed in place or under another id, but never drops a record only because its source is absent from
  the input given: ``versions import`` is the explicit choice that does);
* cannot check it: the input it comes from is not given or cannot be trusted (a licence manifest that cannot be
  used), its source could not be read, the input given holds none of the sources the ledger records (another
  folder?) or loads nothing, the ledger has no entry for the id or is gone -- every command refuses (exit 2,
  nothing written), the ones that would rewrite or take out that output included.

A Targum id is judged by the file at the path the ledger records with the ledger's sha256 first, so a
byte-identical copy beside it ('x - Copy.json', not on the kept list) never stands for the source: output whose
source is held open is never taken out because a copy took its id; such output is refused (another id) until a
run rewrites it.  A folder written before record ledgers were kept (its run marker lists none) is judged from
the digest it pins (``Run._seeded_entry``, carried into the ledger the run writes): a CrossWire module's output
was built from the ZIP with the module's pinned SHA-256 (``sword.KNOWN_ZIP_SHA256``; any other ZIP is refused on
load, at 2bebbc3 too).  A Sefaria record (its id follows load order, so an id says nothing about the file) is
seeded per output, only from a digest that output itself records: the records export from the sha256 its index
records, a versions summary from the sha256 it lists for the record; a comparison, quotation index or witness
manifest records none, so the Sefaria ids it names stay unchecked (no_ledger) until a run that rewrites it --
its source may have left the input before a later ``versions import`` gave the id to another same-titled file.

English reports are judged by their Saints English source the same way (``CTS_TRILINGUAL_ENGLISH_OPEN``
withdrawn or the source quarantined: positive; no English folder, no readable file, a file without a verse --
cut short --, or a report that records no source digest: cannot check; a source whose sha256 differs from the one
the report's summary section records for ``english/<book>``: cannot vouch, only a run that rewrites the report
goes on).  An open records export written before open exports stopped naming skipped input files is rewritten
by ``all`` / ``versions list --out`` or refused.  ``bridge build`` and ``english`` load the versional inputs
given for this check only when the folder names a record, and are refused (exit 2) when those inputs cannot be
loaded.

An open ``all`` given versional inputs also claims the records export the folder holds (``Run.claim_export``)
and rewrites it through the registry writer, as ``versions import`` does: with every scope naming a record
rewritten, ``all --book <the books of the folder>`` with the inputs and opt-ins of the earlier runs brings a
folder up to date after a source was refreshed (and its licence-manifest row re-pinned) -- the migration path.
A record it knows is not open is still taken out first and said so; one it cannot check still refuses it.

Every run (both modes) also refuses earlier scopes whose file set it cannot vouch for, unless it claims (rewrites)
them (``Run._check_complete``): a scope a listed file of which is missing (deleted, or never written), and the
scopes an earlier run was rewriting when it stopped (run marker ``last_run_complete`` false; ``manifest.json``
then holds that run's journal, ``JOURNAL_KEY``: its command and the scopes it claims -- every scope when there is
no journal) -- the records export left out when it is whole by its own export marker (``Run._export_verified``:
every file the export marker lists present with its sha256, and every file the run marker lists there among
them), as an interrupted take-out leaves it; its records are then judged one by one.  ``all`` and ``versions
list --out`` check this after their take-out plan, so the scopes they take out count as rewritten.  The message
offers that run's rerun first when it rewrites every scope concerned, else the ``all`` that does.  A run writes
its journal and marks the folder
incomplete right before its first write (``Run.begin_writes``, called by ``_Writer``), and replaces both at the
end (the run manifest keeps what the run claimed, ``RUN_CLAIMS_KEY``, in case the last marker write fails); a run
that fails after that deletes nothing (``Run.mark_incomplete``): a summary or local-only marker it left half
written goes back to the bytes it found (or, when that fails, is listed with its current bytes); when nothing in
the folder changed -- every file it snapshotted holds the bytes it found -- it puts the run marker and manifest
back byte for byte, else it lists what it wrote with its sha256 and leaves the folder marked incomplete, so every
later run refuses those scopes until a rerun completes them.

A refusal names first the ways on that delete nothing (give the inputs and opt-ins the earlier runs used, per
input; restore or correct the sources; a fresh --out), then, as a separate choice, those that rewrite or delete
earlier output and work by themselves (the one rerun that rewrites everything concerned -- the narrowest
command, else ``all --book`` for the books concerned, else for every book of the folder, each re-judged against
this folder before it is offered (``Run._candidate_passes``) and said to rewrite whole books where the folder
holds chapters --; ``all`` / ``versions list --out`` with the inputs given, which take out only what those inputs
show is not open).
Consequence: runs accumulate in one open folder only while each run is given the versional inputs, English
folder and owner opt-ins of the records and English reports already there.  An open export names no other file
of an input folder (``registry.open_export_notes``).

TVTMS: ``--tvtms FILE`` / ``CTS_TRILINGUAL_TVTMS`` replaces the vendored tables for the numbering routes AND for
the comparison's TVTMS mapping opinion (``parameters.mapping_opinions``: ``source`` 'given', the file's display
path, sha256 and form, ``tables`` naming the option or variable); without it both use the vendored compact
tables.  A file under a quarantine folder (as given or resolved) is local_only: an open run leaves it out with
a warning (the vendored tables are used), a local run uses it (``Run.check_tvtms_rights``).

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
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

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
# Console output (every line printed goes through ``_print``)
# ---------------------------------------------------------------------------------------------------

def _safe_text(msg: str, stream: Any) -> str:
    """``msg`` as ``stream`` can encode it: a character its encoding lacks (Hebrew, Syriac or a supplementary
    character on a Windows cp1252 console) becomes a backslash escape (``\\u05d0``, ``\\U0001d538``) instead of a
    ``UnicodeEncodeError``.  The stream itself is never reconfigured and no environment variable is set; a
    stream without an encoding (``io.StringIO``) gets ``msg`` unchanged."""
    enc = getattr(stream, "encoding", None)
    if not enc:
        return msg
    try:
        return msg.encode(enc, "backslashreplace").decode(enc, "replace")
    except LookupError:
        return msg.encode("ascii", "backslashreplace").decode("ascii")


def _print(msg: Any = "", file: Any = None, flush: bool = False) -> None:
    """``print`` through ``_safe_text`` (stdout unless ``file``)."""
    stream = sys.stdout if file is None else file
    print(_safe_text(str(msg), stream), file=stream, flush=flush)


class _Parser(argparse.ArgumentParser):
    """``argparse.ArgumentParser`` whose help, usage and error text goes through ``_safe_text`` (an argument
    the console cannot encode, echoed in an error, is escaped rather than crashing).  Sub-parsers inherit it."""

    def _print_message(self, message: str, file: Any = None) -> None:
        if message:
            file = file or sys.stderr
            try:
                file.write(_safe_text(message, file))
            except (AttributeError, OSError):
                pass


def _file_in_the_way(path: Path) -> Optional[str]:
    """What stops a folder ``path`` from being created: the nearest existing entry at or above it (as spelt, made
    absolute; '..' kept and also removed) when that is not a folder -- "X exists and is not a folder" (a file),
    or "X is a symbolic link that does not lead to a folder".  None when nothing is in the way.  Called after the
    output-folder rules (``report.check_output_dir`` / ``ReportWriter``), whose refusals are more specific."""
    for start in (Path(path).absolute(), Path(os.path.abspath(str(path)))):
        for q in [start] + list(start.parents):
            if os.path.lexists(q):
                if not q.is_dir():
                    return ("%s is a symbolic link that does not lead to a folder" % q if q.is_symlink() else
                            "%s exists and is not a folder" % q)
                break
    return None


#: Commands that load the versional inputs (the registry); the others never read them.
REGISTRY_COMMANDS = ("compare", "quotations", "all", "versions list", "versions import", "manifest")

#: The versional input each version record comes from, by its id (``registry.KNOWN_MODULES``; every record of
#: the Targum folder is a Sefaria record, 'sefaria-...'): the ``Run.paths`` key, option, environment variable and
#: a name for messages (``_record_input``).
_MODULE_INPUTS = {"vulgate_hebps": ("hebps_zip", "--hebps-zip", ENV_HEBPS_ZIP, "Vulgate_HebPs"),
                  "peshitta": ("peshitta_zip", "--peshitta-zip", ENV_PESHITTA_ZIP, "Peshitta")}
_TARGUM_INPUT = ("targum_dir", "--targum-dir", ENV_TARGUM_DIR, "Targum folder")


def _record_input(rid: str) -> Optional[Tuple[str, str, str, str]]:
    """``(paths key, option, environment variable, name)`` of the versional input the record ``rid`` comes from,
    or None when no input of this command line gives such an id."""
    from .versions import registry as R
    for module, inp in _MODULE_INPUTS.items():
        if (R.KNOWN_MODULES.get(module) or {}).get("id") == rid:
            return inp
    return _TARGUM_INPUT if rid.startswith("sefaria-") else None


#: JSON keys through which an output file names version records (``record_ids_named``), for a quick pre-check
_RECORD_ID_KEYS = (b'"version_id"', b'"version_records"', b'"open_records"', b'"records"', b'"siglum"')

#: The record ledger of an open output folder (run-marker scope ``run``: the marker records its sha256, so a later
#: run refuses it changed, and it is never stale): for every version record the folder's open output names, the
#: source that output was built from -- the input (``Run.paths`` key), the record kind, the source path (relative
#: to the input root, as the record stores it), title, versionTitle and the sha256 of the source loaded.  Every
#: open run reads it before anything is written (``Run.check_previous_output``) and writes it again at the end for
#: exactly the ids the folder's output then names (``Run.write_ledger``): the entries of records this run loads
#: open are refreshed, the others are carried forward unchanged, so no command -- one that loads no versional input
#: included -- loses what ties an id to its source.  An id earlier output names that has no entry cannot be checked.
LEDGER_REL = "versions/record-ledger.json"
LEDGER_SCHEMA = "saints-trilingual-record-ledger/v1"

#: The key of ``manifest.json`` under which a run that has begun writing records what it is rewriting (its
#: command and the scopes it claims) until its own run manifest replaces it (``Run.begin_writes``).
JOURNAL_KEY = "run_in_progress"
#: The key of the final run manifest that keeps what the run claimed (command, rerun words, scopes): read only when
#: the run marker says the run did not finish -- its final marker write failed after the manifest replaced the journal.
RUN_CLAIMS_KEY = "run_claims"


def _record_entries(obj: Any) -> Tuple[Set[str], Dict[str, Set[str]]]:
    """``(ids, digests)`` of a parsed output file: the version record ids it names (``record_ids_named``) and
    ``{id: sha256 values}`` it records for them (the ``sha256`` of an ``open_records`` / ``records`` entry:
    ``manifest.registry_inputs``, the records export's index)."""
    ids: Set[str] = set()
    digests: Dict[str, Set[str]] = {}
    stack = [obj]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            v = x.get("version_id")
            if isinstance(v, str) and v:
                ids.add(v)
            vr = x.get("version_records")
            if isinstance(vr, dict):
                ids.update(k for k in vr if isinstance(k, str) and k)
            for key in ("open_records", "records"):
                lst = x.get(key)
                if not isinstance(lst, list):
                    continue
                for e in lst:
                    if not (isinstance(e, dict) and isinstance(e.get("id"), str)):
                        continue
                    if key == "open_records" or x.get("schema") == RP.SCHEMA_VERSIONS:
                        ids.add(e["id"])
                    if isinstance(e.get("sha256"), str) and e["sha256"]:
                        digests.setdefault(e["id"], set()).add(e["sha256"].lower())
            if x.get("role") == M.ROLE_VERSIONAL and isinstance(x.get("siglum"), str):
                ids.add(x["siglum"])
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    return ids, digests


def record_ids_named(obj: Any) -> Set[str]:
    """The version record ids a parsed output file names: every string ``version_id`` (compare rows, the
    quotation index), the keys of every ``version_records`` object (compare sections), the ``id`` of every entry
    of an ``open_records`` list (the registry inputs a payload or run manifest describes,
    ``manifest.registry_inputs``) and of the ``records`` of a versions summary (``report.SCHEMA_VERSIONS``), and
    the ``siglum`` of every versional witness row (``manifest.ROLE_VERSIONAL``: the witness manifest)."""
    return _record_entries(obj)[0]


#: Run-marker scopes whose files never name a version record: the run's own files (summary, manifest, local-only
#: marker, record ledger), the records export (checked through its own index, ``Run._records_export``), English
#: reports (checked through their Saints English source, ``Run._english_not_held``) and the bridge.
_SCOPES_WITHOUT_RECORDS = (RP.SCOPE_RUN, "versions-records", "bridge", "bridge-links", "english")


def _record_files(scope: str, rels: Sequence[str]) -> Optional[List[str]]:
    """The files of the run-marker scope ``scope`` (``rels``: every file the marker lists for it) through which its
    output names version records; None for a scope whose files never name one (``_SCOPES_WITHOUT_RECORDS``,
    ``english:<slug>``).  A compare scope names every record a compared verse used in its summary section(s)
    (``data.version_records``, ``report.compare_stats``) as in its JSON.gz: the section is read when the marker
    lists one (a small file), else the JSON.gz.  Every other scope (the quotation index, the versions summary, the
    witness manifest, a scope of another name) names them in its JSON files, all of which are read.  Never its
    Markdown, whose version rows name records by title only: a scope is judged by the files the marker lists for
    it, all present (``Run._scan_scopes``), never by what is left."""
    if scope in _SCOPES_WITHOUT_RECORDS or scope.startswith("english:"):
        return None
    jsons = [r for r in rels if r.endswith((".json", ".json.gz"))]
    if scope.startswith("compare:"):
        sections = [r for r in jsons if r.startswith(RP.SECTIONS_DIR + "/")]
        if sections:
            return sections
    return jsons


def _positive_reasons(reasons: Sequence[str]) -> List[str]:
    """The reason codes of a local_only decision (``licence_decision['local_only_reasons']``) that are positive
    knowledge that a record is not open -- the input loaded says so: a row leaving the file out, a manifest whose
    kept list does not keep it (unless the row's pinned sha256 contradicts the file), a licence label, a quarantine
    path or tier, an owner opt-in not held, a composite export, a source kind never published, a caller's request.
    [] when the decision rests only on an input that cannot be trusted (no licence evidence, a licence manifest that
    cannot be used, a pinned sha256 the file contradicts): then this run cannot check the record."""
    from .versions import registry as R
    pos = [x for x in reasons if x in (R.RIGHTS_LEFT_OUT, R.RIGHTS_LICENCE, R.RIGHTS_PATH, R.RIGHTS_RESTRICTED_TEXT,
                                       R.RIGHTS_MERGED, R.RIGHTS_ALWAYS_LOCAL, R.RIGHTS_CALLER)]
    if R.RIGHTS_NOT_KEPT in reasons and R.RIGHTS_DIGEST_MISMATCH not in reasons:
        pos.append(R.RIGHTS_NOT_KEPT)
    return pos


@dataclasses.dataclass(frozen=True)
class _NotHeld:
    """Why this open run does not vouch for a version record (or the Saints English of a report) that earlier open
    output holds or names (``Run._judge``, ``Run._english_not_held``):

    * ``removable``: positive knowledge -- the input this run loads says the record (or English source) is not
      open: an owner opt-in withdrawn, the source left out by the licence manifest, under a quarantine folder,
      local_only by its licence or kind, or listed as not open.  Only then may ``all`` / ``versions list --out``
      take that output out, and a run that rewrites it rewrites it without the record;
    * ``certain`` False: this run cannot check it at all -- an input it comes from is not given or cannot be
      trusted (a licence manifest that cannot be used), its source could not be read, the input given holds none of
      the sources earlier output was built from, the record ledger has no entry for it: every command refuses, the
      ones that would rewrite it included;
    * otherwise this run knows only that it cannot vouch for it -- its source is gone from the input given, was
      changed in place, or loads under another id: every command refuses except one that rewrites the scopes
      concerned (from the inputs as they are now).

    ``opt_in``: the owner opt-in to repeat ("the opt-in (...)"); ``needs``: the inputs to give ("--targum-dir or
    ..."); ``kind``: what happened, for ``Run._remedies`` -- ``input`` (not given), ``opt_in``, ``local``,
    ``listed``, ``untrusted``, ``unreadable``, ``wrong_input``, ``no_ledger``, ``no_input``, ``absent``,
    ``changed``, ``other_id``, ``english_missing``."""
    why: str
    opt_in: Optional[str] = None
    certain: bool = True
    needs: Tuple[str, ...] = ()
    removable: bool = False
    kind: str = ""


def _graver(a: Optional[_NotHeld], b: _NotHeld) -> _NotHeld:
    """Of two verdicts on one record (its outputs judged apart, ``Run._verdict``), the one that stops a run first:
    cannot check before cannot vouch before positive knowledge; the first of equals."""
    if a is None:
        return b
    rank = lambda y: (0 if not y.certain else 1 if not y.removable else 2)   # noqa: E731
    return b if rank(b) < rank(a) else a


#: kinds of ``_NotHeld`` that ``all`` rewriting the records export settles by rewriting a record from its source as
#: the input gives it now (``Run._export_rewrite_verdict``): the source changed in place, or now under another id
_EXPORT_REWRITE_SETTLES = ("changed", "other_id")

#: kinds of ``_NotHeld`` that a run rewriting the scopes concerned settles (it rebuilds them from the inputs given)
_REWRITE_SETTLES = ("opt_in", "local", "listed", "absent", "changed", "other_id", "no_ledger")
#: kinds of ``_NotHeld`` the owner settles by restoring or correcting a source or its licence manifest
_SOURCE_FIXES = ("untrusted", "unreadable", "wrong_input", "absent", "changed", "english_missing")


# ---------------------------------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------------------------------

def _common_parser() -> argparse.ArgumentParser:
    p = _Parser(add_help=False)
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
    parser = _Parser(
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


def _first_reason(details: Sequence[Any], limit: int) -> Optional[str]:
    """The text of the first reason in ``details`` (``{"code", "detail"}`` items: what was found and the owner's
    remedy), local paths scrubbed, at most ``limit`` characters; None when none gives a text.  Console only (it
    may quote manifest text: printed through ``_print``, cp1252-safe)."""
    from .versions.registry import scrub_paths
    for d in details or ():
        if isinstance(d, Mapping) and d.get("detail"):
            return scrub_paths(str(d["detail"]))[:limit]
    return None


def _local_only_reason(records: Sequence[Any]) -> Optional[str]:
    """The most common reason code of the local-only ``records`` with the reason text of the first record that has
    it (``licence_decision["local_only_details"]``, at most 600 characters), or None.  Per record the code is the one
    of an owner opt-in not held (``restricted_text``) when it has one, else its first.  Console only."""
    from collections import Counter
    count: Counter = Counter()
    first: Dict[str, str] = {}
    for r in records:
        if getattr(r, "distribution", None) == DISTRIBUTION_OPEN:
            continue
        details = [d for d in (getattr(r, "licence_decision", None) or {}).get("local_only_details") or ()
                   if isinstance(d, Mapping) and d.get("detail")]
        # the cause the owner can act on first: an owner opt-in not held (``restricted_text``) names the opt-in,
        # where a quarantine or tier detail of the same record would read as "the input is quarantined"
        details.sort(key=lambda d: d.get("code") != "restricted_text")
        text = _first_reason(details, 600)
        if text:
            code = str(details[0].get("code") or "")
            rights = Run._restricted_rights(str(getattr(r, "id", "")))
            if code == "restricted_text" and rights:
                text = "open only by the owner's opt-in (%s), which this run does not hold -- %s" % (
                    Run._opt_in_words(rights), text)
            count[code] += 1
            first.setdefault(code, text)
    if not count:
        return None
    code, n = count.most_common(1)[0]
    return "%d record(s) %s: %s" % (n, code or "local_only", first[code])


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
        #: the given TVTMS file the comparison's TVTMS opinion uses (``--tvtms``): display path, sha256, form
        self.tvtms_opinion_file: Optional[Dict[str, Any]] = None
        #: a --tvtms file under a quarantine folder that an open run left out (``check_tvtms_rights``)
        self.tvtms_left_out: Optional[Path] = None
        #: files of --targum-dir that could not be read or loaded and were left out (no kept list names them)
        self.targum_left_out = 0
        #: what ``check_previous_output`` decided to take out of the --out folder (``begin_writes`` does it)
        self._withdraw: Optional[Dict[str, Any]] = None
        #: the record ledger the run found (``_read_ledger``): (entries, problem)
        self._ledger0: Tuple[Dict[str, Dict[str, Any]], Optional[str]] = ({}, None)
        #: ``begin_writes`` ran (journal written, run marker marked incomplete); what it snapshotted to put back
        self._writes_begun = False
        self._journal_written = False
        self._journal_claims: Optional[List[str]] = None
        self._snapshot: Optional[Dict[str, Optional[bytes]]] = None
        #: ``begin_writes`` took records out of the export (``registry.withdraw_records``)
        self._took_out = False
        #: the writer ``check_previous_output`` is checking (``self.writer`` is set once it passed)
        self.writer_checked: Optional[RP.ReportWriter] = None
        #: ``all`` rewrites the records export the folder holds (``claim_export``)
        self._rewrite_export = False
        #: the scopes a run must rewrite to go on (``_pending_scopes``)
        self._pending: Set[str] = set()

    # -- messages ---------------------------------------------------------------------------------
    def log(self, msg: str) -> None:
        if not self.quiet:
            _print(msg, file=sys.stderr, flush=True)

    def warn(self, msg: str, note: Optional[str] = None) -> None:
        """A warning: on stderr even with --quiet, and in the run manifest's notes -- ``msg`` itself, or ``note``
        when the stderr text names what open output must not name (``note=""``: no note at all)."""
        _print("warning: %s" % msg, file=sys.stderr, flush=True)
        note = msg if note is None else note
        if note:
            self.notes.append("warning: %s" % note)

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
        blocker = _file_in_the_way(cd)
        if blocker is not None:
            raise UsageError("--cache-dir %s cannot be created: %s" % (cd, blocker))
        return cd.resolve()

    def check_tvtms_rights(self) -> None:
        """A ``--tvtms`` / ``CTS_TRILINGUAL_TVTMS`` file under a quarantine folder (``05_Tier5_*`` / ``Quarantined``
        / ``.local-nc-only``, as supplied or resolved: a symlink into one counts) is local_only by its location,
        like any other quarantined input.  An open run leaves it out before anything reads it: the vendored
        compact tables serve the numbering routes and the comparison's TVTMS opinion, stderr names the file and
        the run manifest notes that a quarantined TVTMS file was left out (without naming it).  Commands that do
        not use TVTMS (bridge, english) leave it out without a word.  A local run uses it and notes it."""
        p = self.paths.get("tvtms")
        if p is None:
            return
        from .exports import gate_paths, path_local_only_reason
        where = path_local_only_reason(gate_paths(p))
        if where is None:
            return
        if not self.open_only:
            if self.command in REGISTRY_COMMANDS:
                self.notes.append("local_only TVTMS file (%s): it lies under a quarantine folder (%s)"
                                  % (self._tvtms_given_by(), where))
            return
        from .versions import registry as R
        self.tvtms_left_out, self.paths["tvtms"] = p, None
        if R.tvtms_source() != "vendored":
            R.use_tvtms(None)
        if self.command in REGISTRY_COMMANDS:
            self.warn("%s: the TVTMS file %s lies under a quarantine folder (05_Tier5_* / Quarantined / "
                      ".local-nc-only) -- on the %s -- so it is local_only, and this open run leaves it out: the "
                      "vendored compact tables serve the numbering routes and the comparison's TVTMS opinion.  Pass "
                      "--include-local-only with --out outside the repository to use it for a local report."
                      % (self._tvtms_given_by(), M.display_path(p, "tvtms"), where),
                      note="a TVTMS file given by %s lies under a quarantine folder, so it is local_only and this "
                           "open run left it out: the vendored compact tables were used (the file is named on the "
                           "console, not in open output)" % self._tvtms_given_by())

    def _tvtms_given_by(self) -> str:
        """``--tvtms`` or ``CTS_TRILINGUAL_TVTMS``: where the TVTMS file of this run was given."""
        return ENV_TVTMS if str(self.sources.get("tvtms") or "").startswith("env") else "--tvtms"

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
            try:
                pk = ConcordancePack(self.paths.get("pack_dir"), open_only=self.open_only)
            except ValueError as exc:
                # a pack file of another format ('unsupported pack schema'): refused, no traceback, nothing read
                raise UsageError("the Concordance pack cannot be read (%s).  Point --pack-dir at a pack of schema "
                                 "saints-concordance-pack/v3." % exc)
            local = pk.local_only_streams()
            if local and self.open_only:
                why = next((t for t in (_first_reason(x.get("details") or (), 600) for x in local) if t), None)
                raise UsageError(
                    "the Concordance pack (%s) has local-only language stream(s): %s.  An open run refuses it "
                    "before anything is derived from it (bridge, lemmatizer, caches, reports).  Point --pack-dir at "
                    "an open pack, or pass --include-local-only with --out outside the repository for a local "
                    "report.%s" % (M.display_path(pk.pack_dir, "pack-dir", self.paths.get("pack_dir")),
                                   "; ".join(_describe_local_stream(x) for x in local),
                                   ("  First reason: %s" % why) if why else ""))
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
                self.check_targum_report(reg)
                self._registry = reg
        return self._registry

    def check_targum_report(self, reg: Any) -> None:
        """What loading ``--targum-dir`` left out, said aloud (never silently dropped):

        * a file the licence manifest's kept list names that is absent or could not be loaded (unreadable,
          truncated, a version file that failed to load) -> ``MissingInput`` (exit 3): the owner said it is part of
          the input.
          Every manifest governing the folder counts (``registry.kept_rows_not_loaded``: the topmost one, one in
          a sub-folder, one beside it), so the verdict does not depend on which folder --targum-dir names;
        * a kept row that keeps no loaded file although its file is there (its sha256 differs from the row's pin,
          the row is ambiguous, another row already matched the file, or the file is readable but not a version
          file -- a Sefaria index / schema file, ``registry.KEPT_ROW_NOT_A_VERSION_FILE``) -> a warning: the input
          loads, but a file only such a row names is not kept, so its record is local_only (fail closed) and open
          output loses it (a file that is not a version file gives no record);
        * a licence manifest that cannot be used, or several in one folder (``registry.licence_manifest_problems``)
          -> a warning (the VERSIONS-SUMMARY input row carries it too); the kept list of a manifest that cannot
          be used is not enforced (its records are local_only);
        * a JSON file that cannot be read, or a version file that failed to load, with no kept row naming it ->
          a warning.

        stderr gives the details (row paths, file names, sub-folders) even with --quiet.  In open mode the run
        manifest gets only what open output may hold: counts of files and rows, and the open-safe manifest lines
        (``registry.licence_manifest_problems(open_only=True)``: a manifest named only at the top of the evidence,
        reasons by class, no row path, key or sub-folder); a local run's manifest gets the full text."""
        from types import SimpleNamespace
        from .versions.registry import (KEPT_ROW_MISSING_REASONS, kept_rows_not_loaded, licence_manifest_problem_lines,
                                        licence_manifest_problems)
        info = (getattr(reg, "inputs", None) or {}).get("targum_dir") or {}
        rep = info.get("load_report")
        if rep is None:
            for msg in licence_manifest_problem_lines(info, open_only=False):
                self.warn("--targum-dir: %s" % msg, note="" if self.open_only else None)
        else:
            # one stderr line per manifest that cannot be used (``_invalid_manifest_entries``: its name and the
            # reasons, paths scrubbed, about 300 characters), then the folders holding several
            for e in _invalid_manifest_entries(rep):
                self.warn("--targum-dir: licence manifest %s cannot be used: %s -- every record below its folder is "
                          "local_only" % (e["manifest"], e["reason"]), note="")
            for msg in licence_manifest_problems(SimpleNamespace(invalid_manifests=[], several_manifests=getattr(
                    rep, "several_manifests", None) or []), open_only=False):
                self.warn("--targum-dir: %s" % msg, note="")
            if not self.open_only:                  # a local run's manifest: the full text
                for msg in licence_manifest_problem_lines(info, open_only=False):
                    self.notes.append("warning: --targum-dir: %s" % msg)
        if self.open_only:
            for msg in licence_manifest_problem_lines(info, open_only=True):
                self.notes.append("warning: --targum-dir: %s" % msg)
        if rep is None:
            return
        unreadable = [dict(x) for x in getattr(rep, "skipped", []) or []
                      if str(x.get("reason") or "").startswith("unreadable")]
        failed = [dict(x) for x in getattr(rep, "load_errors", []) or []]
        kept_rows = kept_rows_not_loaded(rep)
        missing_kept = [r for r in kept_rows if str(r.get("reason") or "").startswith(KEPT_ROW_MISSING_REASONS)]
        unusable_kept = [r for r in kept_rows if r not in missing_kept]
        bad_files = ["%s (%s)" % (x.get("path"), x.get("reason")) for x in unreadable + failed]

        def rows_text(rows: Sequence[Mapping[str, Any]]) -> List[str]:
            return ["%s row %s (%s) %s: %s" % (r.get("manifest") or "licence manifest", r.get("index"),
                                              r.get("section"), r.get("path") or "(no path)", r.get("reason"))
                    for r in rows]

        if missing_kept:
            rows = rows_text(missing_kept)
            raise MissingInput(
                "--targum-dir: the licence manifest's kept list names %d file(s) that are absent or could not be "
                "loaded: %s%s.  Restore them (or correct the manifest); %s"
                % (len(rows), "; ".join(rows),
                   ("; files that could not be read: %s" % "; ".join(bad_files)) if bad_files else "",
                   "nothing was written." if self.writer is None else "the run stops here."))
        if unusable_kept:
            rows = rows_text(unusable_kept)
            self.warn("--targum-dir: the licence manifest's kept list has %d row(s) that keep no loaded file: %s.  A "
                      "file that only such a row names is not kept, so its record is local_only (a file that is not "
                      "a version file gives no record at all); re-pin the row (sha256) or correct the manifest if the "
                      "file is the one the owner kept" % (len(rows), "; ".join(rows)),
                      note=("--targum-dir: the licence manifest's kept list has %d row(s) that keep no loaded file (a "
                            "sha256 that differs from the row's pin, an ambiguous row, a file another row matched, or "
                            "a file that is not a version file; named on the console, not in open output)"
                            % len(rows)) if self.open_only else None)
        self.targum_left_out = len(bad_files)
        if bad_files:
            self.warn("--targum-dir: %d file(s) could not be read or loaded and were left out: %s"
                      % (len(bad_files), "; ".join(bad_files)),
                      note=("--targum-dir: %d file(s) could not be read or loaded and were left out (named on "
                            "stderr; open output does not name them)" % len(bad_files)) if self.open_only else None)

    def context(self):
        if self._ctx is None:
            from .compare import CompareContext
            if getattr(self.args, "no_tvtms_opinion", False) and getattr(self.args, "tvtms_opinion", False):
                raise UsageError("give --no-tvtms-opinion or --tvtms-opinion (a no-op alias of the default), "
                                 "not both")
            # None = the context's default opinions (TVTMS, vendored tables); {} = none; a given --tvtms file
            # replaces the vendored tables for the opinion too (the same tables as the numbering routes)
            opinions: Optional[Dict[str, Any]] = {} if getattr(self.args, "no_tvtms_opinion", False) else None
            reg = self.registry()
            tv = getattr(reg, "tvtms", None) if reg is not None and self.paths.get("tvtms") is not None else None
            if opinions is None and tv is not None:
                from .compare import DEFAULT_OPINION
                from .versions import tvtms as T
                opinions = {DEFAULT_OPINION: T.mapping_opinion(tv)}
                p = self.paths["tvtms"]
                self.tvtms_opinion_file = {"path": M.display_path(p, "tvtms"), "sha256": M.sha256_file(p),
                                           "form": (getattr(tv, "meta", None) or {}).get("form"),
                                           "given_by": self._tvtms_given_by()}
            self._ctx = CompareContext(self.reader(), self.pack(), self.bridge(), self.lemmatizer(),
                                       registry=reg, keyed=None, open_only=self.open_only,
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
                                              "peshitta_zip", "tvtms")] + [self.tvtms_left_out]
        try:
            w = _Writer(out, self.open_only, exports_root=self.exports_root,
                        pack_dir=self.paths.get("pack_dir") or _default_pack_dir(),
                        inputs=[x for x in inputs if x is not None], claims=list(claims),
                        export_claim=self.open_only and self.command == "all" and self.versional_given(),
                        takeout=self.open_only and self.command in ("all", "versions list"),
                        rerun=self._rerun_words(), identity=self._journal_identity())
        except RP.OutputRefused as exc:
            raise UsageError(str(exc))
        blocker = _file_in_the_way(out)        # before any write: else the run fails at its first write
        if blocker is not None:
            raise UsageError("--out %s cannot be created: %s (nothing was written)" % (out, blocker))
        if check is not None:
            check(w)
        self.check_previous_output(w)       # decides only: nothing is written before ``begin_writes``
        if self.command in REGISTRY_COMMANDS:
            self.registry()                 # its refusals (a kept Targum file missing: exit 3) before any write,
                                            # in a local run too (``mark_local_only`` below writes)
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
        w.before_first_write = self.begin_writes     # journal and take-out right before the first write
        return w

    # -- earlier output this run must not keep or vouch for ------------------------------------------
    def _opt_in_held(self, rights: Mapping[str, Any]) -> bool:
        """True when this run holds the owner opt-in of a restricted module (``--accept-crosswire-pd-label`` or
        the module's environment variable, e.g. ``CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1``)."""
        env = str(rights.get("env") or "")
        return self.accept_pd is True or (
            bool(env) and (os.environ.get(env) or "").strip().lower() in ("1", "true", "yes", "on"))

    @staticmethod
    def _opt_in_words(rights: Mapping[str, Any]) -> str:
        env = str(rights.get("env") or "")
        return "--accept-crosswire-pd-label" + (" or %s=1" % env if env else "")

    @staticmethod
    def _restricted_rights(rid: str) -> Dict[str, Any]:
        """The ``restricted_text`` rights of the known module whose record id is ``rid`` ({} for any other)."""
        from .versions import registry as R
        for module, prof in R.KNOWN_MODULES.items():
            if prof.get("id") == rid:
                return dict((R.KNOWN_MODULE_RIGHTS.get(module) or {}).get("restricted_text") or {})
        return {}

    def _registry_for_check(self, w: RP.ReportWriter) -> Any:
        """The registry of the versional inputs given, for the check of earlier output (None when none is given:
        such a run cannot check any record).  The commands that use the versional inputs load them anyway (a
        missing input is exit 3 there).  ``bridge build`` and ``english`` load them only for this check, and only
        when the --out folder names a record; when they cannot be loaded the check cannot be made, so the run is
        refused (``UsageError``, exit 2, nothing written) -- whatever folder it is, never a silent pass."""
        if not self.versional_given():
            return None
        if self.command in REGISTRY_COMMANDS:
            return self.registry()
        try:
            return self.registry()
        except MissingInput as exc:
            raise UsageError(
                "%s holds earlier open output that names version records, and this open run cannot check whether "
                "it holds them open: the versional inputs given cannot be loaded (%s).  `%s` does not use them "
                "otherwise.  Correct those inputs (or their environment variables), or use a fresh --out "
                "(nothing was written)" % (w.out, exc, self.command))

    def _held_ids(self) -> Set[str]:
        """The ids of the version records this open run holds open: the open records of the versional inputs
        given (an owner opt-in only when this run holds it); none when no registry is loaded."""
        reg = self._registry if self._registry_done else None
        if reg is None:
            return set()
        cached = getattr(self, "_held_cache", None)
        if cached is None or cached[0] is not reg:
            cached = (reg, {r.id for r in reg.records(open_only=True)})
            self._held_cache = cached
        return set(cached[1])

    def _records_of_input(self, pkey: str) -> List[Any]:
        """Every record (open or not) the versional input ``pkey`` (a ``Run.paths`` key) given to this run loads."""
        reg = self._registry if self._registry_done else None
        if reg is None:
            return []
        return [r for r in reg.records(open_only=False) if (_record_input(r.id) or ("",))[0] == pkey]

    def _targum_report(self) -> Any:
        """The ``sefaria.LoadReport`` of the Targum folder given (None when there is none)."""
        reg = self._registry if self._registry_done else None
        info = ((getattr(reg, "inputs", None) or {}).get("targum_dir") or {}) if reg is not None else {}
        return info.get("load_report")

    def _ambiguous_kept_row(self, src: Any) -> Optional[str]:
        """The path of a kept row of the Targum folder's licence manifests that names the file ``src`` (a source
        path as a record stores it) and keeps nothing because several files match it (``registry.
        kept_rows_not_loaded``, reason ``ambiguous``): a copy whose name differs only in letter case or Unicode
        normalisation (or by a trailing dot or space) beside the kept file.  None otherwise.  Such a file loads
        local_only because of the copy, not because the owner left it out: this run cannot tell (V6)."""
        from .versions.registry import kept_rows_not_loaded
        from .versions.sefaria import norm_relpath
        rep = self._targum_report()
        key = norm_relpath(src or "")
        if rep is None or not key:
            return None
        try:
            rows = kept_rows_not_loaded(rep)
        except Exception:                    # never a reason to take output out
            return None
        for row in rows:
            rk = norm_relpath(row.get("path") or "")
            if rk and str(row.get("reason") or "").startswith("ambiguous") and (key == rk or key.endswith("/" + rk)):
                return str(row.get("path"))
        return None

    def _unreadable_source(self, src: str) -> Optional[str]:
        """Why the Targum folder given could not load the file ``src`` (a source path as a record stores it:
        relative to the evidence root, which may lie above the folder), or None when it is not among the files it
        could not read or load."""
        from .versions.sefaria import norm_relpath
        rep = self._targum_report()
        key = norm_relpath(src or "")
        if rep is None or not key:
            return None
        for x in list(getattr(rep, "skipped", None) or []) + list(getattr(rep, "load_errors", None) or []):
            k = norm_relpath(x.get("path") or "")
            if k and (k == key or key.endswith("/" + k)):
                return str(x.get("reason") or "not loaded")
        return None

    def _left_out_by_manifest(self, src: str) -> bool:
        """True when the licence manifest of the Targum folder given -- one that can be used, the only one -- lists
        the file ``src`` as left out (a row with kept false naming exactly that path, and no row keeping it):
        positive knowledge that a source no longer in the folder (moved to a quarantine folder, say) is not open."""
        from .versions.sefaria import norm_relpath
        rep = self._targum_report()
        man = getattr(rep, "manifest", None) if rep is not None else None
        if (man is None or not getattr(man, "found", False) or getattr(man, "is_invalid", True)
                or getattr(rep, "invalid_manifests", None) or getattr(rep, "several_manifests", None)):
            return False
        key = norm_relpath(src or "")
        rows = [row for row in getattr(man, "rows", None) or [] if key and key in row.keys]
        return any(row.kept is False for row in rows) and not any(row.kept is True for row in rows)

    def _input_holds_sources(self, pkey: str, ledger: Sequence[Mapping[str, Any]]) -> bool:
        """True when the versional input ``pkey`` given loads at least one source the record ledger entries
        ``ledger`` name for that input (at its path, or anywhere with its sha256): it is the input earlier output
        came from, not an empty, broken or other folder."""
        from .versions.sefaria import norm_relpath
        recs = self._records_of_input(pkey)
        paths = {norm_relpath(r.source_path) for r in recs if r.source_path}
        shas = {str(r.sha256 or "").lower() for r in recs if r.sha256}
        for e in ledger:
            if e.get("input") != pkey:
                continue
            if norm_relpath(str(e.get("source") or "")) in paths or str(e.get("sha256") or "").lower() in shas:
                return True
        return False

    def _seeded_entry(self, rid: str, pkey: str, rec: Any, scope: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """The ledger entry of ``rid`` for the output of the run-marker scope ``scope`` of a folder written before
        record ledgers were kept (its run marker lists none), from the digest the folder itself pins for the
        source of that output -- None when it pins none this run can use (the id then cannot be checked there,
        ``_judge``):

        * a CrossWire module (``registry.KNOWN_MODULES``): every ZIP the layer loads must match the module's
          pinned SHA-256 (``sword.KNOWN_ZIP_SHA256``; a ZIP that differs is refused, at 2bebbc3 too), so output
          under the module's id was built from that ZIP -- unless the folder's marker-checked files record another
          digest for the id (one digest: that one, so a ZIP pinned since is judged as changed; several: none);
        * a Sefaria record (ids follow load order, so an id says nothing about the file): only the digest the
          output of ``scope`` itself records for it -- for the records export (``versions-records``) the sha256 its
          index records (marker-checked: run-marker scope ``versions-records`` and the export's own marker), for any
          other scope the one sha256 its own files record (a versions summary lists each record with its sha256; a
          2bebbc3 comparison records none).  A comparison, quotation index or witness manifest whose files record no
          digest is never vouched for through the export: its source may have left the input before a later
          ``versions import`` gave its id to another same-titled file (``scope`` None: no seed).

        The entries seeded are kept (``write_ledger`` carries them forward when the run passes and they agree)."""
        cache = self.__dict__.setdefault("_seeded", {})
        key = (rid, scope if pkey == "targum_dir" else None)
        if key in cache:
            return cache[key]
        w = self.writer_checked
        entry: Optional[Dict[str, Any]] = None
        if w is not None and LEDGER_REL not in w.previous:
            scan = self._scan_scopes(w)
            pins = set((scan.get("pins") or {}).get(rid) or ())
            meta = dict(self._export_entries(w).get(rid) or {})
            msha = meta["sha256"].lower() if isinstance(meta.get("sha256"), str) and meta["sha256"] else ""
            if msha:
                pins.add(msha)
            ed = meta.get("edition") if isinstance(meta.get("edition"), dict) else {}
            base = {"input": pkey, "kind": meta.get("kind") or getattr(rec, "kind", None),
                    "source": meta.get("source_path") or None, "title": meta.get("title"),
                    "version_title": ed.get("versionTitle"), "seeded": "digest the folder pins (no record ledger)"}
            if pkey == "targum_dir":
                own = ({msha} if msha else set()) if scope == "versions-records" else \
                    set(((scan.get("scope_pins") or {}).get(scope or "") or {}).get(rid) or ())
                if len(own) == 1:
                    digest = next(iter(own))
                    if digest != msha:       # the export's source path and titles belong to another digest
                        base.update(source=None, title=None, version_title=None, kind=getattr(rec, "kind", None))
                    entry = dict(base, sha256=digest)
            else:
                from .versions import sword as S
                module = next((m for m, inp in _MODULE_INPUTS.items() if inp[0] == pkey), None)
                pinned = str(S.KNOWN_ZIP_SHA256.get(module or "") or "").lower()
                digest = next(iter(pins)) if len(pins) == 1 else (pinned if not pins else "")
                if digest:
                    if not base["source"] and rec is not None:
                        base.update(source=rec.source_path, title=base["title"] or rec.title)
                    entry = dict(base, sha256=digest)
        cache[key] = entry
        return entry

    def _seeds(self) -> List[Dict[str, Any]]:
        """Every ledger entry ``_seeded_entry`` seeded so far."""
        return [v for v in (getattr(self, "_seeded", None) or {}).values() if v]

    def _seed_for_ledger(self, rid: str) -> Optional[Dict[str, Any]]:
        """The seeded entry ``write_ledger`` carries forward for ``rid``: one only when every entry seeded for it
        (per scope) names the same sha256 -- the export's one first (it names the source path)."""
        found = [(k[1], v) for k, v in (getattr(self, "_seeded", None) or {}).items() if k[0] == rid and v]
        if not found or len({str(v.get("sha256") or "") for _s, v in found}) != 1:
            return None
        found.sort(key=lambda kv: (kv[0] != "versions-records", not kv[1].get("source")))
        return dict(found[0][1])

    def _export_entries(self, w: RP.ReportWriter) -> Dict[str, Dict[str, Any]]:
        """{id: index entry} of the records export the folder holds (``registry.export_index``); {} when there is
        none or it cannot be read (its own check refuses it elsewhere)."""
        cached = getattr(self, "_export_cache", None)
        if cached is not None and cached[0] is w:
            return cached[1]
        from .versions import registry as R
        out: Dict[str, Dict[str, Any]] = {}
        if "versions-records" in w.previous_scopes():
            try:
                for _n, meta in R.export_index(w.out / RP.VERSION_RECORDS_DIR) or []:
                    out[str(meta.get("id"))] = dict(meta)
            except (R.ExportIsolationError, OSError):
                out = {}
        self._export_cache = (w, out)
        return out

    def _export_verified(self, w: RP.ReportWriter) -> bool:
        """True when the records export in ``versions/records`` is whole by its own export marker: the index lists
        records, every file the export marker lists is a regular file with the sha256 it records
        (``report.digest_matches``), every record file the index names is listed there, and every file the run
        marker lists under scope ``versions-records`` is one of them or the export marker.  Then the export is
        not a mix of two runs, whatever run stopped while rewriting it (``registry.write_records`` and
        ``withdraw_records`` write the export marker last), and its records are judged one by one."""
        from .versions import registry as R
        target = w.out / RP.VERSION_RECORDS_DIR
        try:
            if R.export_index(target) is None:
                return False
            marker = R.read_export_marker(target) or {}
        except (R.ExportIsolationError, OSError):
            return False
        names = set()
        for e in marker.get("files") or []:
            name = e.get("name") if isinstance(e, dict) else None
            sha = e.get("sha256") if isinstance(e, dict) else None
            if not (isinstance(name, str) and name and isinstance(sha, str) and sha) or "/" in name or "\\" in name:
                return False
            p = target / name
            try:
                if R._not_a_regular_file(p) is not None or not os.path.lexists(p) or not RP.digest_matches(p, sha):
                    return False
            except OSError:
                return False
            names.add(name)
        prefix = RP.VERSION_RECORDS_DIR + "/"
        for rel, e in w.previous.items():
            if e.get("scope") == "versions-records" and rel.startswith(prefix) \
                    and rel[len(prefix):] not in names | {R.EXPORT_MARKER}:
                return False
        return bool(names)

    def _verdict(self, rid: str, claimed: bool, scope: Optional[str] = None) -> Optional[_NotHeld]:
        """``_judge`` once per record, kind of output and -- for a Targum record of a folder without a record ledger,
        whose seed depends on the output that names it (``_seeded_entry``) -- run-marker scope (cached)."""
        cache = self.__dict__.setdefault("_verdicts", {})
        ledger, problem = getattr(self, "_ledger0", None) or ({}, None)
        inp = _record_input(rid)
        if not (inp and inp[0] == "targum_dir" and rid not in ledger and problem is None):
            scope = None
        key = (rid, bool(claimed), scope)
        if key not in cache:
            cache[key] = self._judge(rid, bool(claimed), scope)
        return cache[key]

    def _judge(self, rid: str, claimed: bool, scope: Optional[str] = None) -> Optional[_NotHeld]:
        """Why this open run cannot vouch for the version record ``rid`` that earlier open output names (None when
        it can).  ``claimed``: only output this run rewrites names it -- then only what this run cannot check is a
        problem (it rebuilds that output from the inputs given) -- else the record must be held.

        Held: the versional input given loads the record open (an owner opt-in only when this run holds it) with
        the sha256 the record ledger recorded for the source earlier output was built from (``LEDGER_REL``; an id
        is not an identity -- same-titled Targum files get ids in load order).  Otherwise, judged from that source:

        * cannot check (``certain`` False): the input is not given; the ledger has no entry for the id (or cannot be
          read); the source loads local_only only because the input cannot be trusted (a licence manifest that
          cannot be used, a pinned sha256 the file contradicts, no licence evidence); the source could not be read;
          the input given holds none of the sources the ledger names for it (an empty, broken or other folder);
        * positive knowledge (``removable``): the source (by its sha256) loads local_only for a reason the input
          states -- an owner opt-in not held, a licence label, a quarantine path, a row leaving it out -- or the
          licence manifest lists it as left out after it left the folder;
        * neither: the source was changed in place, loads under another id, or is not in the input given."""
        from .versions.sefaria import norm_relpath
        inp = _record_input(rid)
        rights = self._restricted_rights(rid)
        words = self._opt_in_words(rights) if rights and not self._opt_in_held(rights) else None
        opt_in = "the opt-in (%s)" % words if words else None
        if inp is None:
            return _NotHeld("no versional input of this command line gives such a record, so this run cannot "
                            "check it", certain=False, kind="no_input")
        pkey, opt, env, name = inp
        if self.paths.get(pkey) is None:
            why = ("this run is not given the %s input it comes from (%s or %s), so it cannot check whether that "
                   "input still holds it open" % (name, opt, env))
            if words:
                why += "; it is also open only by an owner opt-in (%s) that this run does not hold" % words
            return _NotHeld(why, opt_in=opt_in, certain=False, needs=("%s or %s" % (opt, env),), kind="input")
        reg = self._registry if self._registry_done else None
        if reg is None:
            return _NotHeld("the %s input given was not loaded, so this run cannot check it" % name, certain=False,
                            kind="untrusted")
        ledger, problem = getattr(self, "_ledger0", None) or ({}, None)
        entry = ledger.get(rid)
        if entry is None and problem is None:
            entry = self._seeded_entry(rid, pkey, reg.get(rid), scope)
        held = self._held_ids()
        rec = reg.get(rid)

        def sha(r: Any) -> str:
            return str(getattr(r, "sha256", None) or "").lower()

        def local_why(r: Any, what: str) -> _NotHeld:
            reasons = list((getattr(r, "licence_decision", None) or {}).get("local_only_reasons") or [])
            if words and "restricted_text" in reasons:
                return _NotHeld("open only by an owner opt-in (%s) that this run does not hold" % words,
                                opt_in=opt_in, removable=True, kind="opt_in")
            row = self._ambiguous_kept_row(getattr(r, "source_path", None)) if pkey == "targum_dir" else None
            if row is not None:
                # the kept row matches several files (a copy differing only in case or Unicode normalisation):
                # closed, but no positive knowledge -- it is never taken out for that
                return _NotHeld("this run loads %s as local_only only because the licence manifest's kept row %s "
                                "matches several files (a copy whose name differs only in letter case or Unicode "
                                "normalisation beside it?), so it cannot check whether it is still open -- remove "
                                "the copy or re-pin the row (sha256)" % (what, row), certain=False,
                                kind="untrusted")
            pos = _positive_reasons(reasons)
            if pos:
                return _NotHeld("this run loads %s as local_only (%s)" % (what, ", ".join(pos)), removable=True,
                                kind="local")
            return _NotHeld("this run loads %s as local_only only because the input cannot be trusted (%s), so it "
                            "cannot check whether it is still open" % (what, ", ".join(reasons) or
                                                                       "no reason recorded"),
                            certain=False, kind="untrusted")

        if entry is None:
            if not claimed:
                return _NotHeld(
                    ("the folder's record ledger (%s) %s, so this run cannot tell which source earlier output was "
                     "built from" % (LEDGER_REL, problem)) if problem else
                    ("the folder's record ledger (%s) has no entry for it (output written before record ledgers were "
                     "kept), so this run cannot tell which source earlier output was built from" % LEDGER_REL),
                    certain=False, kind="no_ledger")
            # only output this run rewrites names it, and no ledger entry: judged by the id alone
            if rec is not None and rec.id in held:
                return None
            if rec is not None:
                y = local_why(rec, "it")
                return None if y.removable else y
            if not self._records_of_input(pkey) or (pkey == "targum_dir" and self.targum_left_out):
                return _NotHeld("the %s input given does not load it%s, so this run cannot check it"
                                % (name, " and %d of its file(s) could not be read" % self.targum_left_out
                                   if pkey == "targum_dir" and self.targum_left_out else " (it loads no record)"),
                                certain=False, kind="wrong_input")
            return None
        esha = str(entry.get("sha256") or "").lower()
        esrc = str(entry.get("source") or "")
        if rec is not None and rec.id in held and esha and sha(rec) == esha:
            return None                                  # held: the same source, open
        if pkey != "targum_dir":                         # a CrossWire module: the record id is the module's
            if rec is None:
                return _NotHeld("the %s input given does not hold that module (another file given?), so this run "
                                "cannot check it" % name, certain=False, kind="wrong_input")
            if rec.id in held:
                if claimed:
                    return None
                return _NotHeld("the %s input given is another file than the one earlier output was built from "
                                "(sha256 %s now, %s then)" % (name, sha(rec)[:12] or "none", esha[:12] or "none"),
                                kind="changed")
            y = local_why(rec, "it")
            return None if (claimed and y.removable) else y
        # a Targum record: its id follows load order, so the source the ledger names decides -- the file at the
        # ledger's path with the ledger's sha256 when there is one (a byte-identical copy beside it, such as
        # 'x - Copy.json', is another file: what this run knows about the copy says nothing about the source);
        # else the files anywhere with that sha256, which are held open if any one of them is
        mine = self._records_of_input(pkey)
        key = norm_relpath(esrc)
        same = sorted((r for r in mine if esha and sha(r) == esha),
                      key=lambda r: (norm_relpath(r.source_path) != key, r.id != rid, r.id))
        there = [r for r in same if key and norm_relpath(r.source_path) == key]
        if there:
            same = there[:1]
        if same and all(r.id not in held for r in same):
            r = same[0]
            y = local_why(r, "it" if r.id == rid else "its source (%s, now %s)" % (r.source_path, r.id))
            return None if (claimed and y.removable) else y
        if same:
            if claimed:
                return None
            r = next(r for r in same if r.id in held)
            if r.id == rid:
                return None
            return _NotHeld("its source (%s) now loads under another id, %s (same-titled Targum files get their ids "
                            "in load order), so earlier output names it under an id that is no longer its own"
                            % (r.source_path, r.id), kind="other_id")
        at_path = [r for r in mine if norm_relpath(r.source_path) == key]
        for r in at_path:                                # changed in place, and the file now says it is not open
            if r.id not in held:
                y = local_why(r, "it" if r.id == rid else "its source (%s, now %s)" % (r.source_path, r.id))
                return None if (claimed and y.removable) else y
        if self._left_out_by_manifest(esrc):
            if claimed:
                return None
            return _NotHeld("the licence manifest of the %s given lists its source (%s) as left out" % (name, esrc),
                            removable=True, kind="local")
        unread = self._unreadable_source(esrc)
        if unread:
            return _NotHeld("its source %s could not be read (%s), so this run cannot check it" % (esrc, unread),
                            certain=False, kind="unreadable")
        if not mine or not self._input_holds_sources(pkey, list(ledger.values()) + self._seeds()):
            return _NotHeld("the %s given %s, so this run cannot check it"
                            % (name, "loads no version file" if not mine else
                               "holds none of the sources earlier output was built from (another folder given?)"),
                            certain=False, kind="wrong_input")
        if claimed:
            return None
        if at_path:
            return _NotHeld("its source %s was changed in place (sha256 %s now, %s when earlier output was built "
                            "from it)" % (esrc, sha(at_path[0])[:12] or "none", esha[:12] or "none"), kind="changed")
        if self.targum_left_out:
            return _NotHeld("its source %s is not among the files the %s given loads, and %d file(s) of that folder "
                            "could not be read or loaded -- it may be one of them, so this run cannot check it"
                            % (esrc, name, self.targum_left_out), certain=False, kind="unreadable")
        if rec is not None:
            return _NotHeld("its source %s is not in the %s given, and another source (%s) now loads under that id"
                            % (esrc, name, rec.source_path), kind="absent")
        return _NotHeld("its source %s is not in the %s given (moved or removed)" % (esrc, name), kind="absent")

    def _records_export(self, w: RP.ReportWriter, even_for_import: bool = False) -> List[Tuple[str, Dict[str, Any]]]:
        """``[(file name, index entry)]`` of the records an earlier ``versions import`` left in ``versions/records``
        (run marker scope ``versions-records``); [] when there is none.  ``UsageError`` (nothing written) when the
        export cannot be checked (index or export marker unreadable, missing or not matching).  ``versions import``
        rewrites the export itself, so it is not read for it (``even_for_import``: read all the same)."""
        if (self.command == "versions import" and not even_for_import) or \
                "versions-records" not in w.previous_scopes():
            return []
        from .versions import registry as R
        target = w.out / RP.VERSION_RECORDS_DIR
        fresh = "use a fresh --out, or run `versions import` with the current inputs there"
        try:
            entries = R.export_index(target)
        except R.ExportIsolationError as exc:
            raise UsageError("%s: the version records an earlier `versions import` wrote cannot be checked (%s); "
                             "this run would vouch for them -- %s (nothing was written)"
                             % (RP.VERSION_RECORDS_DIR, exc, fresh))
        if entries is None:
            left = [rel for rel, e in w.previous.items() if e.get("scope") == "versions-records"
                    and os.path.lexists(w.out / rel)]
            if not left:
                return []
            raise UsageError("%s: the run marker lists version records but their export marker is gone, so which "
                             "records they are cannot be checked -- %s (nothing was written)"
                             % (RP.VERSION_RECORDS_DIR, fresh))
        return [(n, dict(m)) for n, m in entries]

    def _read_listed(self, w: RP.ReportWriter, rel: str) -> bytes:
        """The content of a file of the --out folder (gzip undone), for ``_scan_scopes`` and the record ledger;
        ``UsageError`` when it cannot be read (the scope cannot be checked, so the run would vouch for it
        unseen)."""
        import gzip
        import stat as _stat
        p = w.out / rel
        try:
            if RP.unsafe_marker_path(rel) is not None or not _stat.S_ISREG(os.lstat(p).st_mode):
                raise OSError("not a regular file inside the folder")
            data = p.read_bytes()
            return gzip.decompress(data) if rel.endswith(".gz") else data
        except (OSError, EOFError, ValueError) as exc:
            raise UsageError("%s: %s cannot be read to check which version records it holds (%s); this run would "
                             "vouch for it unseen -- use a fresh --out (nothing was written)"
                             % (w.out, rel, type(exc).__name__))

    def _ids_in(self, w: RP.ReportWriter, rels: Sequence[str],
                digests: Optional[Dict[str, Set[str]]] = None) -> Set[str]:
        """The version record ids the files ``rels`` of the --out folder name (``record_ids_named``); a file that
        cannot be read or parsed is refused (``UsageError``): this run would vouch for it unseen.  ``digests``
        (when given) collects the source sha256 values those files record per id (``_record_entries``)."""
        import json
        ids: Set[str] = set()
        for rel in rels:
            data = self._read_listed(w, rel)
            if not any(k in data for k in _RECORD_ID_KEYS):
                continue
            try:
                found, dig = _record_entries(json.loads(data.decode("utf-8-sig")))
            except ValueError as exc:
                raise UsageError("%s: %s cannot be parsed to check which version records it holds (%s); this run "
                                 "would vouch for it unseen -- use a fresh --out (nothing was written)"
                                 % (w.out, rel, type(exc).__name__))
            ids |= found
            if digests is not None:
                for k, v in dig.items():
                    digests.setdefault(k, set()).update(v)
        return ids

    def _read_ledger(self, w: RP.ReportWriter) -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
        """``(entries, problem)`` of the folder's record ledger (``LEDGER_REL``) as the previous run marker lists it
        (its sha256 checked by ``ReportWriter.begin``): ``{record id: {input, kind, source, title, version_title,
        sha256}}``, and why it cannot be used when the marker lists it but it is missing or not a valid ledger
        (None otherwise; ``({}, None)`` when the marker lists none: output written before record ledgers, or no
        record named)."""
        import json
        if LEDGER_REL not in w.previous:
            return {}, None
        if LEDGER_REL in (getattr(w, "suspects", None) or ()):
            return {}, "was being rewritten by a run that stopped before it finished"
        if not os.path.lexists(w.out / LEDGER_REL):
            return {}, "is listed by the run marker but missing"
        try:
            obj = json.loads(self._read_listed(w, LEDGER_REL).decode("utf-8-sig"))
        except (UsageError, ValueError):
            return {}, "cannot be read"
        recs = obj.get("records") if isinstance(obj, dict) and obj.get("schema") == LEDGER_SCHEMA else None
        if not isinstance(recs, dict) or not all(isinstance(k, str) and isinstance(v, dict) for k, v in recs.items()):
            return {}, "is not a valid record ledger"
        return {k: dict(v) for k, v in recs.items()}, None

    def _interrupted(self, w: RP.ReportWriter) -> Optional[Dict[str, Any]]:
        """None when the previous run into the folder finished (run marker ``last_run_complete`` true); else what
        its journal in ``manifest.json`` says it was rewriting (``begin_writes``): ``{"claims": [scopes] or None
        when no journal can be read (every scope then counts), "rerun": its command words or None}``."""
        import json
        import stat as _stat
        m = w.previous_marker or {}
        if m.get("last_run_complete") is True:
            return None
        info: Dict[str, Any] = {"claims": None, "rerun": None}
        p = w.out / RP.MANIFEST_NAME
        if RP.MANIFEST_NAME in w.previous:
            try:
                if not _stat.S_ISREG(os.lstat(p).st_mode):
                    raise OSError("not a regular file")
                obj = json.loads(p.read_bytes().decode("utf-8-sig"))
            except (OSError, ValueError):
                obj = None
            j = (obj.get(JOURNAL_KEY) or obj.get(RUN_CLAIMS_KEY)) if isinstance(obj, dict) else None
            if isinstance(j, dict) and isinstance(j.get("claims"), list) and \
                    all(isinstance(c, str) for c in j["claims"]):
                info = {"claims": list(j["claims"]),
                        "rerun": j.get("rerun") if isinstance(j.get("rerun"), str) else None,
                        "export": j.get("export") if j.get("export") == "withdraw" else None,
                        "identity": j.get("identity") if isinstance(j.get("identity"), dict) else None}
        return info

    def _journal_withdraw(self, w: RP.ReportWriter) -> bool:
        """The previous run into the folder stopped while it was taking records out of the records export
        (``registry.withdraw_records``; its journal claims ``versions-records`` with ``export: withdraw``), so a
        take-out by this open run (``all``, ``versions list --out``) completes it (``withdraw_records(resume=True)``:
        what that function had done so far is checkable) instead of being refused for the export."""
        it = self._interrupted(w)
        return bool(it and it.get("export") == "withdraw" and "versions-records" in (it.get("claims") or ()))

    def _resumes_withdraw(self, w: RP.ReportWriter) -> bool:
        """This run completes an interrupted take-out of the records export (``_journal_withdraw``): an open
        ``all`` / ``versions list --out`` (``all`` completes it before it rewrites the export, ``claim_export``:
        the take-out comes first so that the rewritten export never names the records taken out)."""
        return bool(self.open_only and self.command in ("all", "versions list") and self._journal_withdraw(w))

    def _scan_scopes(self, w: RP.ReportWriter) -> Dict[str, Any]:
        """What the files the previous run marker lists say, read once per run (claimed scopes too: a run that
        rewrites or removes them must be able to check what it drops):

        * ``incomplete``: {scope: [what is wrong]} of every scope (the run's own files aside) whose file set is not
          the one the marker lists -- a listed file missing (deleted, or never rewritten by an interrupted run), or
          Markdown listed without the JSON that names its records (``_record_files``).  Such a scope cannot be
          checked, so no run vouches for it (``_check_complete``);
        * ``ids``: {scope: ids of the version records its record files name} (``_record_files``, the files present);
        * ``uncertain``: scopes among them a record file of which is missing (only what is left was read);
        * ``pins``: {id: the source sha256 values those files record for it} (``_record_entries``: a versions
          summary or an index that lists records with their sha256), for ``_seeded_entry``;
        * ``scope_pins``: {scope: {id: the sha256 values that scope's own files record for it}} -- what ties the
          output of one scope to a source when the folder has no record ledger (``_seeded_entry``).

        A file an interrupted run was writing (``_Writer.suspects``) counts as missing: it is never read."""
        cached = getattr(self, "_scan_cache", None)
        if cached is not None and cached[0] is w:
            return cached[1]
        suspects = set(getattr(w, "suspects", None) or ())
        by_scope: Dict[str, List[str]] = {}
        for rel, e in sorted(w.previous.items()):
            scope = str(e.get("scope") or "")
            if scope != RP.SCOPE_RUN:
                by_scope.setdefault(scope, []).append(rel)
        found: Dict[str, Set[str]] = {}
        pins: Dict[str, Set[str]] = {}
        scope_pins: Dict[str, Dict[str, Set[str]]] = {}
        incomplete: Dict[str, List[str]] = {}
        uncertain: Set[str] = set()
        for scope, rels in sorted(by_scope.items()):
            missing = [r for r in rels if not os.path.lexists(w.out / r) or r in suspects]
            if missing:
                incomplete[scope] = ["%s is missing" % r for r in missing]
            files = _record_files(scope, rels)
            if files is None:
                continue
            main = [r for r in rels if r.endswith((".json", ".json.gz")) and not r.startswith(RP.SECTIONS_DIR + "/")]
            mds = [r for r in rels if r.endswith(".md")]
            if mds and not main:
                incomplete.setdefault(scope, []).append(
                    "%s is listed without the JSON that names its records" % mds[0])
            if any(r in missing for r in files) or (mds and not main):
                uncertain.add(scope)
            own: Dict[str, Set[str]] = {}
            found[scope] = self._ids_in(w, [r for r in files if r not in missing], own)
            scope_pins[scope] = own
            for k, v in own.items():
                pins.setdefault(k, set()).update(v)
        res = {"ids": found, "incomplete": incomplete, "uncertain": uncertain, "pins": pins,
               "scope_pins": scope_pins}
        self._scan_cache = (w, res)
        return res

    def _pending_scopes(self, w: RP.ReportWriter,
                        scan: Mapping[str, Any]) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        """``(interrupted, suspects)``: what ``_interrupted`` says about the previous run, and the scopes it was
        rewriting when it stopped (``versions-records`` left out when the export is whole by its own marker,
        ``_export_verified``).  Also sets ``self._pending``: those scopes and every incomplete one -- what a run
        must rewrite to go on, whatever it claims (``_remedies`` re-judges its advice against them)."""
        cached = getattr(self, "_pending_cache", None)
        if cached is not None and cached[0] is w:
            return cached[1]
        interrupted = self._interrupted(w)
        suspects: List[str] = []
        if interrupted is not None:
            claims = interrupted["claims"]
            suspects = [sc for sc in w.previous_scopes() if sc != RP.SCOPE_RUN
                        and (claims is None or RP.scope_matches(sc, claims))]
            if "versions-records" in suspects and self._export_verified(w):
                suspects.remove("versions-records")
        self._pending = set(suspects) | set(scan["incomplete"])
        self._pending_cache = (w, (interrupted, suspects))
        return interrupted, suspects

    def _check_complete(self, w: RP.ReportWriter, scan: Mapping[str, Any]) -> None:
        """Refuse (``UsageError``, exit 2, nothing written) a folder holding earlier scopes this run does not
        rewrite whose file set cannot be vouched for: a scope an interrupted run was rewriting (run marker
        ``last_run_complete`` false: the scopes its journal claims, or every scope when there is no journal) and a
        scope a listed file of which is missing (``_scan_scopes``).  Both modes.  A run that claims such a scope
        rewrites it, so it is not refused for it; nor is the records export (``versions-records``) when it is whole
        by its own export marker (``_export_verified``: the interrupted run finished it, or never began it -- its
        records are then judged one by one).  ``all`` and ``versions list --out`` call this after deciding what
        they take out (the scopes they take out are claimed then).  The message names the scopes and offers the
        rerun first: the interrupted command when it settles everything, else the ``all`` that does
        (``_settling_runs``)."""
        interrupted, suspects_all = self._pending_scopes(w, scan)
        suspects = [sc for sc in suspects_all if not RP.scope_matches(sc, w.claims)]
        missing = {sc: why for sc, why in scan["incomplete"].items()
                   if not RP.scope_matches(sc, w.claims) and sc not in suspects}
        if self._resumes_withdraw(w):
            # this take-out completes the interrupted one (``withdraw_records(resume=True)``, checked dry before
            # anything is written: ``_plan_withdraw``); a record kept that is gone is still refused there
            suspects = [sc for sc in suspects if sc != "versions-records"]
            missing.pop("versions-records", None)
        if not suspects and not missing:
            return
        export = "versions-records" in self._pending
        scopes = set(self._pending)
        runs = _runs_for({s for s in scopes if s != "versions-records"}, export)
        one = _one_run_for({s for s in scopes if s != "versions-records"}, export, w.previous_scopes())
        what, steps = [], []
        if suspects:
            rerun = interrupted.get("rerun") if interrupted else None
            what.append("the last run into this folder%s stopped before it finished (run marker: last_run_complete "
                        "false), so %d scope(s) it was rewriting may hold files of both runs, and this run does not "
                        "vouch for them: %s" % (" (`%s`)" % rerun if rerun else "", len(suspects), ", ".join(suspects)))
            settle = _settling_runs(self._pending, rerun, (interrupted or {}).get("claims"), export=self.open_only,
                                    withdraw=self.open_only and self._journal_withdraw(w))
            same = self._same_identity(interrupted)
            # every run offered is judged on this folder first (``_offerable``: an open run re-judges it with this
            # run's inputs and opt-ins), so that the advice never names a command that is itself refused
            offered = [c for c in settle if self._offerable(w, c, resumed=c == rerun and same)]
            for cand in offered:
                if cand == rerun and same:
                    steps.append("rerun `%s` with the same inputs and owner opt-ins as this run (the ones it was "
                                 "given): it completes them" % rerun)
                elif cand == rerun and not self.open_only:
                    steps.append("rerun `%s` with the inputs it was given: it completes them" % rerun)
                else:
                    steps.append("run `%s` %s: it rewrites every scope concerned%s%s%s"
                                 % (cand, self._advice_inputs(),
                                    " and the records export" if "versions-records" in self._pending else "",
                                    " (`%s` alone cannot: it does not rewrite %s)"
                                    % (rerun, "the records export" if "versions-records" in self._pending else
                                       "them all") if rerun and rerun not in settle else "",
                                    _whole_books_note(cand, self._pending)))
            as_run = self._stopped_as_run(interrupted)
            if as_run and not same and rerun not in offered:
                # the stopped run held other inputs or opt-ins: its exact rerun completes what it was doing
                # (``_claim_resumed``); this run cannot judge it with inputs or opt-ins it does not hold
                steps.append("rerun the command that stopped exactly as it was run, %s: it completes them; then "
                             "run this command again" % as_run)
            elif not offered and not as_run:
                # a journal that records no identity (written before it did): the command words alone
                steps.append("rerun %s with the inputs and owner opt-ins it was given (its journal does not record "
                             "them, so this run cannot check that it passes): it completes them"
                             % ("`%s`" % rerun if rerun else "the command that stopped"))
        if missing:
            what.append("%d earlier scope(s) are incomplete -- the run marker lists files that are gone -- so this "
                        "run cannot check what they hold and does not vouch for them: %s"
                        % (len(missing), "; ".join("%s: %s" % (sc, ", ".join(y)) for sc, y in sorted(missing.items()))))
            steps.append("restore those files as they were written and run again")
            if not suspects:
                cands = ([one] if one else []) + [c for c in _settling_runs(self._pending, None, None,
                                                                            export=self.open_only) if c != one]
                offered = [c for c in cands if self._offerable(w, c)]
                if offered:
                    steps.append("%s `%s` %s: it rewrites them%s"
                                 % ("rerun" if offered[0] == one else "run", offered[0], self._advice_inputs(),
                                    "" if offered[0] == one else " all" + _whole_books_note(offered[0], scopes)))
                elif not cands:
                    steps.append("rerun the commands that wrote them (%s) with the inputs the earlier runs "
                                 "used: no single command rewrites them all, and each alone is refused while the "
                                 "others remain" % ", ".join("`%s`" % c for c in runs))
        need = self._inputs_not_given(w) if self.open_only else []
        if need and not any(x.startswith(("run `", "rerun `")) for x in steps):
            # this run cannot judge any command that rewrites them without those inputs (``_offerable``)
            steps.append("give this run the inputs the earlier runs used (%s) and the owner opt-ins they held, and "
                         "run it again: it then names the command that completes them, if one passes"
                         % "; ".join(need))
        steps.append("use a fresh --out")
        raise UsageError("%s: %s.  To go on without deleting anything, any one of these: %s (nothing was written)"
                         % (w.out, "; and ".join(what), "; ".join(steps)))

    def _inputs_not_given(self, w: RP.ReportWriter) -> List[str]:
        """The versional inputs (``--opt or ENV``) of the version records the folder's output names -- record files
        of every scope (``_scan_scopes``) and the records export's index, read even when its export marker cannot
        be -- that this run is not given."""
        from .versions import registry as R
        ids: Set[str] = set()
        for found in self._scan_scopes(w)["ids"].values():
            ids |= set(found)
        if "versions-records" in w.previous_scopes():
            ids |= {str(m.get("id")) for m in R.export_index_entries(w.out / RP.VERSION_RECORDS_DIR) or []}
        need: List[str] = []
        for rid in sorted(ids):
            inp = _record_input(rid)
            if inp and self.paths.get(inp[0]) is None and "%s or %s" % (inp[1], inp[2]) not in need:
                need.append("%s or %s" % (inp[1], inp[2]))
        return need

    def _advice_inputs(self) -> str:
        """How the advice says which inputs a command it offers is run with: an open run judged it with its own
        (``_offerable``); a local run, which judges no record, names the ones the earlier runs used."""
        return ("with the same inputs and owner opt-ins as this run" if self.open_only else
                "with the inputs the earlier runs used")

    def _offerable(self, w: RP.ReportWriter, words: Optional[str], resumed: bool = False) -> bool:
        """Whether advice may offer the command ``words`` on this folder (U3): never this very command (it has just
        been refused); for an open run, only when it passes ``check_previous_output`` with this run's inputs and
        opt-ins (``_candidate_passes``; ``resumed``: as the exact rerun of the command that stopped, which claims
        again what that run left pending, ``_claim_resumed``).  The record ledger and the versional inputs are read
        for that first when this run has not judged the folder yet (``_check_complete`` before ``_judge_previous``);
        an input that cannot be loaded leaves every record it gives unchecked, so nothing that needs it is offered.
        A local run judges no record: what rewrites every scope concerned is offered."""
        if not words or words == self._rerun_words():
            return False
        if not self.open_only:
            return True
        if getattr(self, "_advice_w", None) is not w:
            # on a refusal path only: what a verdict computed before the ledger or the inputs were read said is
            # dropped (``_verdict`` caches)
            self._advice_w = w
            if getattr(self, "_ledger_w", None) is not w:
                self._ledger_w = w
                self._ledger0 = self._read_ledger(w)
                self.__dict__.pop("_verdicts", None)
            if not self._registry_done and self.versional_given():
                try:
                    self._registry_for_check(w)
                except (UsageError, MissingInput, OSError, ValueError):
                    pass
                self.__dict__.pop("_verdicts", None)
        try:
            return self._candidate_passes(w, words, resumed=resumed)
        except (UsageError, MissingInput, OSError, ValueError):
            return False

    def _same_identity(self, interrupted: Optional[Mapping[str, Any]]) -> bool:
        """True when the run that stopped was given the same kinds of input and held the same owner opt-ins as this
        run (its journal's ``identity``, ``_journal_identity``)."""
        ident = (interrupted or {}).get("identity")
        return isinstance(ident, dict) and ident == self._journal_identity()

    def _stopped_as_run(self, interrupted: Optional[Mapping[str, Any]]) -> Optional[str]:
        """``_spell_stopped_run`` of the run that stopped, against this run's inputs and opt-ins."""
        return _spell_stopped_run(interrupted, self._journal_identity())

    def _english_recorded_sha(self, w: RP.ReportWriter, slug: str) -> Optional[str]:
        """The sha256 of the Saints English source the report of ``slug`` was built from, as its summary section
        records it (``summary/english-NN-<slug>.json``, run-marker scope ``english:<slug>``, its sha256 checked by
        ``ReportWriter.begin``: input ``english/<slug>``); None when the folder records none."""
        import json
        rel = RP.section_rel(RP.english_section_name(slug))
        if str((w.previous.get(rel) or {}).get("scope") or "") != "english:%s" % slug or \
                not os.path.lexists(w.out / rel):
            return None
        try:
            obj = json.loads(self._read_listed(w, rel).decode("utf-8-sig"))
        except (UsageError, ValueError):
            return None
        for x in (obj.get("inputs") if isinstance(obj, dict) else None) or []:
            if isinstance(x, dict) and x.get("name") == "english/%s" % slug and isinstance(x.get("sha256"), str):
                return x["sha256"].lower()
        return None

    def _english_not_held(self, slug: str, w: Optional[RP.ReportWriter] = None,
                          claimed: bool = False) -> Optional[_NotHeld]:
        """None when this open run holds the Saints English of ``slug`` open (the owner's opt-in
        ``CTS_TRILINGUAL_ENGLISH_OPEN`` held, the source found and under no quarantine folder) and -- for a report
        this run does not rewrite (``claimed`` False; ``w`` the folder) -- the source is the one the report was
        built from (``_english_recorded_sha``); else why not:

        * cannot check (``certain`` False): no English folder given; no readable file for the book there (a wrong
          folder, a file gone), or a file that holds no verse (cut short); the report records no source digest;
        * positive knowledge (``removable``): the opt-in withdrawn, the source under a quarantine folder or
          local_only;
        * cannot vouch (kind ``changed``): the source was changed since the report was built from it -- only a
          run that rewrites the report (``english``, ``all`` with the English folder) goes on."""
        from . import english as E
        opt_in = "%s=1" % E.ENV_ENGLISH_OPEN
        held_opt_in = (os.environ.get(E.ENV_ENGLISH_OPEN) or "").strip().lower() in ("1", "true", "yes")
        d = self.paths.get("english_dir")
        if d is None:
            why = ("this run is not given the Saints English folder (--english-dir or %s), so it cannot check its "
                   "Saints English source" % ENV_ENGLISH_DIR)
            if not held_opt_in:
                why += "; it is also open only by the owner's opt-in (%s), which this run does not hold" % opt_in
            return _NotHeld(why, opt_in=None if held_opt_in else "the opt-in (%s)" % opt_in, certain=False,
                            needs=("--english-dir or %s" % ENV_ENGLISH_DIR,), kind="input")
        try:
            path = E.find_english_file(d, slug)
            eb = E.load_english(d, slug) if path is not None else None
        except (E.EnglishSourceMissing, OSError, ValueError, KeyError):
            eb = None
        if eb is None:
            return _NotHeld("this run finds no readable Saints English file for it in the English folder given, so "
                            "it cannot check its source", certain=False, kind="english_missing")
        if not getattr(eb, "verses", None):
            return _NotHeld("the Saints English file this run finds for it holds no verse of the book (cut short?), "
                            "so it cannot check its source", certain=False, kind="english_missing")
        dec = distribution_for_path([d, path], None, owner_opt_in=True)
        if eb.distribution == DISTRIBUTION_OPEN and dec["distribution"] == DISTRIBUTION_OPEN:
            if claimed or w is None:
                return None
            then = self._english_recorded_sha(w, slug)
            now = str(getattr(eb, "sha256", "") or "").lower()
            if then is None:
                return _NotHeld("its report records no digest of the Saints English source it was built from, so this "
                                "run cannot check that the source is the same", certain=False,
                                kind="english_missing")
            if now != then:
                return _NotHeld("its Saints English source was changed since the report was built from it (sha256 %s "
                                "now, %s then)" % (now[:12] or "none", then[:12]), kind="changed")
            return None
        if dec["distribution"] != DISTRIBUTION_OPEN:
            return _NotHeld("its Saints English source is local_only (%s)"
                            % "; ".join(x["detail"] for x in dec["details"]), removable=True, kind="local")
        if not held_opt_in:
            return _NotHeld("its Saints English is open only by the owner's opt-in (%s), which this run does not "
                            "hold" % opt_in, opt_in="the opt-in (%s)" % opt_in, removable=True, kind="opt_in")
        return _NotHeld("this run holds its Saints English source local_only", removable=True, kind="local")

    def _english_scopes_not_held(self, w: RP.ReportWriter) -> Dict[str, Tuple[_NotHeld, bool]]:
        """{scope ``english:<slug>``: (why, claimed)} of the English report scopes of the previous run marker whose
        Saints English this open run does not hold open (``_english_not_held``): an English report an earlier run
        wrote under the owner's opt-in (``CTS_TRILINGUAL_ENGLISH_OPEN``) after that opt-in was withdrawn, or from a
        source now under a quarantine folder or gone, or one this run cannot check (no English folder given).
        ``claimed``: this run claims the scope (it rewrites or removes its files)."""
        out: Dict[str, Tuple[_NotHeld, bool]] = {}
        for scope in sorted({str(e.get("scope") or "") for rel, e in w.previous.items()
                             if os.path.lexists(w.out / rel)}):
            if not scope.startswith("english:") or scope.endswith("*"):
                continue
            claimed = RP.scope_matches(scope, w.claims)
            why = self._english_verdict(w, scope.split(":", 1)[1], claimed)
            if why is not None:
                out[scope] = (why, claimed)
        return out

    def _english_verdict(self, w: RP.ReportWriter, slug: str, claimed: bool) -> Optional[_NotHeld]:
        """``_english_not_held`` once per book and kind of output (cached)."""
        cache = self.__dict__.setdefault("_english_verdicts", {})
        key = (slug, bool(claimed))
        if key not in cache:
            cache[key] = self._english_not_held(slug, w, bool(claimed))
        return cache[key]

    def check_previous_output(self, w: RP.ReportWriter) -> None:
        """Decide, before anything in --out changes, whether this run may keep, rewrite or take out what the folder
        holds; refuse (``UsageError``, exit 2, nothing written) otherwise.  Only decides: ``begin_writes`` acts.

        1. Both modes (``_check_complete``): a scope an interrupted run was rewriting, or one a listed file of which
           is missing, is refused unless this run rewrites it.
        2. Open runs: every version record earlier open output holds or names -- the records export
           (``versions/records``, by its index), the record files of every earlier scope (``_record_files``) -- is
           judged (``_judge``) against the record ledger (``LEDGER_REL``) and the versional inputs given, and every
           English report scope against the Saints English given (``_english_not_held``):

           * held: kept (unclaimed) or rewritten (claimed);
           * cannot check (an input not given or not trusted, a source that could not be read, another folder, no
             ledger entry): every command refuses, ``all`` / ``versions list --out`` and the runs that would rewrite
             the output included -- a run never drops, keeps or rewrites output because an input or an environment
             variable is missing;
           * positive knowledge that it is not open (an owner opt-in withdrawn, the source left out, quarantined or
             local_only, listed as not open): a run that rewrites the scope rewrites it without the record; ``all``
             and ``versions list --out`` take the rest out -- the records through ``registry.withdraw_records`` (the
             export's notes rewritten too) and the scopes by claiming them (``remove_stale`` removes their files,
             which the run marker check has just found unchanged); every other command refuses;
           * otherwise (a source changed in place, gone from the input given, or under another id): refused, except
             by a run that rewrites the scopes concerned.

        The message names what and why and the ways on (``_remedies``): first the ones that delete nothing.  Local
        output keeps everything (it is local-only anyway)."""
        self._withdraw = None
        self._ledger0 = ({}, None)
        self.writer_checked = w
        if w.previous_marker is None:
            return
        scan = self._scan_scopes(w)
        self._pending_scopes(w, scan)
        self._claim_resumed(w)
        takeout = self.open_only and self.command in ("all", "versions list")
        if not takeout:
            self._check_complete(w, scan)
        if self.open_only:
            try:
                self._judge_previous(w, scan)
            except UsageError:
                if takeout:              # an incomplete folder is named first, as for every other command
                    self._check_complete(w, scan)
                raise
        if takeout:                      # after the take-out plan: the scopes it takes out are claimed now
            self._check_complete(w, scan)
            self._plan_withdraw(w)

    def _claim_resumed(self, w: RP.ReportWriter) -> None:
        """A rerun of the very command that stopped -- its journal names the same command words, versional inputs (by
        kind) and owner opt-ins (``_journal_identity``) -- completes what that run was doing: it claims the scopes that
        run claimed and left pending (being rewritten, or incomplete because it had begun removing their files: a
        take-out's scopes, removed as stale).  Claimed, they are judged as output this run rewrites, and the files
        of theirs left unchanged are removed as stale, as that run was doing.  Any other run is judged as before."""
        it = self._interrupted(w)
        if not it or not it.get("claims") or it.get("rerun") != self._rerun_words() \
                or it.get("identity") != self._journal_identity():
            return
        for sc in sorted(self._pending):
            if sc != "versions-records" and RP.scope_matches(sc, it["claims"]) and not RP.scope_matches(sc, w.claims):
                w.claims.append(sc)

    def _plan_withdraw(self, w: RP.ReportWriter) -> None:
        """For an open take-out (``all``, ``versions list --out``; ``all`` before it rewrites the records export):
        whether ``begin_writes`` takes records out of it -- the ones ``_judge_previous`` judged not open, the notes to
        rewrite, or an interrupted take-out to complete (``_resumes_withdraw``, the export not whole by its own
        marker) -- and the checks ``registry.withdraw_records`` makes, run dry here: a take-out it would refuse is
        refused now, before anything is written (no journal, no incomplete marker, nothing re-claimed)."""
        from .versions import registry as R
        plan = getattr(self, "_withdraw", None) or {}
        ids = [i for _n, i, _y in plan.get("records") or []]
        # ``all`` rewriting the export with nothing to take out (the owner opt-in granted again after a stopped
        # take-out, say) does not complete the take-out: ``registry.write_records`` rewrites the export whole,
        # checked against its export marker, so a record kept that the stopped take-out had already removed is
        # written again from its input instead of refusing the run
        self._resume_withdraw = (self._resumes_withdraw(w) and not self._export_verified(w)
                                 and not (getattr(self, "_rewrite_export", False) and not ids
                                          and not plan.get("notes")))
        if not (ids or plan.get("notes") or self._resume_withdraw):
            return
        try:
            R.withdraw_records(w.out / RP.VERSION_RECORDS_DIR, ids, open_only=True, resume=self._resume_withdraw,
                               dry_run=True)
        except R.ExportIsolationError as exc:
            raise UsageError("%s: %s%s" % (RP.VERSION_RECORDS_DIR, exc, self._withdraw_ways(w)))

    def _withdraw_ways(self, w: RP.ReportWriter) -> str:
        """For a take-out ``registry.withdraw_records`` refuses (``_plan_withdraw``): the ways on that pass on this
        folder, besides a fresh --out -- the command that stopped rerun exactly as it was run when it held other
        inputs or opt-ins (it completes its take-out), and a command that rewrites the export whole from the inputs
        (``_offerable``): ``all`` when it would take nothing out of it, else ``versions import`` (an explicit
        choice: it drops every record the inputs do not load open)."""
        from .versions import registry as R
        steps: List[str] = []
        it = self._interrupted(w)
        as_run = self._stopped_as_run(it) if self._resume_withdraw else None
        if as_run and not self._same_identity(it):
            steps.append("rerun the command that stopped exactly as it was run, %s: it completes the take-out; then "
                         "run this command again" % as_run)
        metas = R.export_index_entries(w.out / RP.VERSION_RECORDS_DIR) or []
        takes_out = bool(R.export_notes_to_rewrite([(None, m) for m in metas])) or any(
            (self._export_rewrite_verdict(str(m.get("id"))) or _NotHeld("")).removable for m in metas)
        cand = _all_run(_scope_books(w.previous_scopes()))
        if not takes_out and self._offerable(w, cand):
            steps.append("run `%s` %s: it rewrites the records export whole from those inputs" % (
                cand, self._advice_inputs()))
        elif self._offerable(w, "versions import"):
            steps.append("run `versions import` %s: it rewrites the records export from those inputs and drops "
                         "every record they do not load open (an explicit choice)" % self._advice_inputs())
        return ("  Ways on that pass on this folder as it is: %s." % "; ".join(steps)) if steps else ""

    def claim_export(self, w: RP.ReportWriter) -> None:
        """``all`` (the one command that settles a folder): when the folder holds a records export
        (``versions-records``) and this open run is given versional inputs, claim the export and rewrite it through
        the registry writer (``report.write_version_records`` in ``cmd_all``), so that every scope naming a record
        -- the export included -- is rewritten from the inputs as they are.  Each record of the export is then
        judged as output this run rewrites (``check_previous_output``): one this run cannot check (its input not
        given or not trusted, its source unreadable) still refuses the run; one known not open is taken out first
        (and said so).  A local run leaves the export as it is (local output keeps everything; it judges no
        record, so a rewrite there could drop the records of an input it is not given)."""
        self._rewrite_export = bool(self.open_only and "versions-records" in w.previous_scopes()
                                    and self.versional_given())
        if self._rewrite_export and "versions-records" not in w.claims:
            w.claims.append("versions-records")

    def _export_rewrite_verdict(self, rid: str) -> Optional[_NotHeld]:
        """For ``all`` rewriting the records export (``claim_export``), a record of that export that its rewrite
        would settle (claimed verdict None): what its unclaimed verdict says.  None when the rewrite replaces it
        from its source as the input gives it now (held, changed in place, now under another id:
        ``_EXPORT_REWRITE_SETTLES``); the verdict when this run knows it is not open (taken out first, and said so)
        and when it is only absent from the input given or cannot be checked -- ``all`` never drops a record
        without positive knowledge (I4): it refuses, and ``versions import`` is the explicit way to rewrite the
        export from the inputs given."""
        y0 = self._verdict(rid, False, "versions-records")
        if y0 is None or (y0.certain and not y0.removable and y0.kind in _EXPORT_REWRITE_SETTLES):
            return None
        return y0

    def _judge_previous(self, w: RP.ReportWriter, scan: Mapping[str, Any]) -> None:
        """The open-run part of ``check_previous_output`` (see there)."""
        from .versions import registry as R
        self._ledger0 = self._read_ledger(w)
        self._ledger_w = w
        ledger = self._ledger0[0]
        importing = self.command == "versions import" or bool(getattr(self, "_rewrite_export", False))
        if importing:
            try:
                export = self._records_export(w, even_for_import=True)
            except UsageError as exc:
                # ``write_records`` rewrites it and refuses what it cannot check.  The records its index lists are
                # judged all the same (a run stopped between writing the index and the export marker leaves an
                # index the old marker does not list): ``all`` never drops a record it has not judged (V2), so it
                # refuses an export whose index cannot be read at all; ``versions import`` is the explicit choice
                metas = R.export_index_entries(w.out / RP.VERSION_RECORDS_DIR)
                if metas is None and self.command == "all" and any(
                        rel.startswith(RP.VERSION_RECORDS_DIR + "/") for rel in w.previous):
                    raise UsageError(
                        "%s; `all` rewrites the records export but never drops a record it has not judged, and which "
                        "records that export holds cannot be read.  To go on without deleting anything: restore the "
                        "export as it was written, or use a fresh --out.  Or, to rewrite it from the inputs given (an "
                        "explicit choice: it drops every record those inputs do not load open): run `versions import` "
                        "with the current inputs, then `%s` (nothing was written)"
                        % (str(exc).split(" (nothing was written)")[0], self._rerun_words()))
                ids = [str(m.get("id")) for m in metas or []]
                export = list(zip(R._export_names(ids), metas or []))
        else:
            export = self._records_export(w)
        claimed = {sc: RP.scope_matches(sc, w.claims) for sc in scan["ids"]}
        named: Dict[str, Set[str]] = {}
        for sc, ids in scan["ids"].items():
            todo = set(ids) | (set(ledger) if claimed[sc] and sc in scan["uncertain"] else set())
            named[sc] = todo
        unclaimed_ids = set().union(*[ids for sc, ids in named.items() if not claimed[sc]]) if named else set()
        claimed_ids = set().union(*[ids for sc, ids in named.items() if claimed[sc]]) if named else set()
        for _n, meta in export:
            (claimed_ids if importing else unclaimed_ids).add(str(meta.get("id")))
        english = self._english_scopes_not_held(w)
        if unclaimed_ids or claimed_ids:
            self._registry_for_check(w)
        # the verdicts per record and output (``_verdict``: a folder without a record ledger seeds a Targum record
        # per scope); ``whys`` keeps, per record, the one to show -- the one that stops the run first
        whys: Dict[str, _NotHeld] = {}
        records: List[Tuple[str, str, _NotHeld]] = []
        rewrite_all = self.command == "all" and importing
        for name, meta in export:
            rid = str(meta.get("id"))
            if meta.get("distribution") != DISTRIBUTION_OPEN and (not importing or rewrite_all):
                y: Optional[_NotHeld] = _NotHeld("listed as %s" % meta.get("distribution"), removable=True,
                                                 kind="listed")
            else:
                y = self._verdict(rid, importing, "versions-records")
                if y is None and rewrite_all:
                    y = self._export_rewrite_verdict(rid)
            if y is not None:
                whys[rid] = _graver(whys.get(rid), y)
                records.append((name, rid, y))
        scopes: Dict[str, List[str]] = {}
        scope_ys: List[_NotHeld] = []
        for sc, ids in sorted(named.items()):
            bad = []
            for i in sorted(ids):
                y = self._verdict(i, claimed[sc], sc)
                if y is not None:
                    bad.append(i)
                    scope_ys.append(y)
                    whys[i] = _graver(whys.get(i), y)
            if bad:
                scopes[sc] = bad
        eng = {sc: y for sc, (y, cl) in english.items() if not cl or not y.removable}
        taken = {i for _n, i, _y in records}
        notes = [] if importing else [i for i in R.export_notes_to_rewrite(export) if i not in taken]
        if not records and not scopes and not eng and not notes:
            return
        listed_whys = [y for _n, _i, y in records] + scope_ys + list(eng.values())

        def how(ys: Sequence[_NotHeld]) -> str:
            if all(not y.certain for y in ys):
                return "this open run cannot check"
            if all(y.removable for y in ys):
                return "this open run does not hold open"
            return "this open run cannot vouch for"
        what = []
        named_above: Set[str] = set()        # a long list of ids is named once; later clauses count them
        if records:
            ys = [y for _n, _i, y in records]
            named_above.update(i for _n, i, _y in records)
            what.append("%s holds %d version record(s) %s (%s)"
                        % (RP.VERSION_RECORDS_DIR, len(records), how(ys),
                           "; ".join("%s: %s" % (n, i) for n, i, _y in records) if all(y.removable for y in ys)
                           else ", ".join(i for _n, i, _y in records)))
        if scopes:
            ys = scope_ys
            parts = []
            for sc, ids in scopes.items():
                if len(ids) > 3 and named_above.issuperset(ids):
                    parts.append("%s: %d of the records named above" % (sc, len(ids)))
                else:
                    parts.append("%s: %s" % (sc, ", ".join(ids)))
                    named_above.update(ids)
            what.append("%d earlier scope(s) whose files hold or name version records %s (%s)"
                        % (len(scopes), how(ys), "; ".join(parts)))
        if eng:
            what.append("%d earlier English report scope(s) whose Saints English %s (%s)"
                        % (len(eng), how(list(eng.values())),
                           "; ".join("%s: %s" % (sc, y.why) for sc, y in eng.items())))
        if notes:
            what.append("%s is an open export written before open exports stopped naming the input folder's skipped "
                        "files: the notes of %d record(s) name them (%s)"
                        % (RP.VERSION_RECORDS_DIR, len(notes), ", ".join(notes)))
        described = "; and ".join(what)
        shown = {i: y for i, y in whys.items() if i in taken or any(i in ids for ids in scopes.values())}
        if shown:
            by_why: Dict[str, List[str]] = {}
            for i, y in sorted(shown.items()):
                by_why.setdefault(y.why, []).append(i)
            large = [y for y, ids in by_why.items() if len(ids) > 3 and named_above.issuperset(ids)]
            other = large[0] if len(large) == 1 else None    # one long list already named: counted, not repeated

            def who(y: str, ids: List[str]) -> str:
                if y != other:
                    return ", ".join(ids)
                return "all %d of them" % len(ids) if len(by_why) == 1 else "the other %d" % len(ids)
            described += " -- " + "; ".join("%s: %s" % (who(y, ids), y)
                                            for y, ids in sorted(by_why.items(), key=lambda kv: kv[0] == other))
        unchecked = any(not y.certain for y in listed_whys)
        unremovable = any(not y.removable for y in listed_whys)
        if unremovable or self.command not in ("all", "versions list"):
            lead = ("This open run cannot check them all, and it does not keep, rewrite or remove output it cannot "
                    "check." if unchecked else
                    "This open run would keep and vouch for them." if not unremovable else
                    "This open run cannot vouch for them, and it takes earlier output out only when the input it "
                    "loads says it is not open (an owner opt-in withdrawn, a source left out, quarantined or "
                    "local_only).")
            raise UsageError("%s.  %s  %s (nothing was written)"
                             % (described, lead, self._remedies(w, shown, records, eng, notes)))
        self._withdraw = {"records": records, "notes": notes, "scopes": scopes, "english": eng,
                          "described": described}
        for scope in list(scopes) + list(eng) + (["english"] if eng else []):
            if not RP.scope_matches(scope, w.claims):      # their unchanged files are removed as stale
                w.claims.append(scope)

    def _remedies(self, w: RP.ReportWriter, whys: Mapping[str, _NotHeld], records: Sequence[Tuple[str, str, Any]],
                  english: Mapping[str, _NotHeld], notes: Sequence[str]) -> str:
        """The ways on after ``check_previous_output`` refused ``w``.  First the ones that delete nothing (give the
        inputs and opt-ins the earlier runs used, per input; restore or correct the sources; a fresh --out), then --
        named apart -- the ones that rewrite or delete earlier output (the rerun that rewrites every scope concerned;
        ``versions list --out`` / ``all``), each only when it works by itself; a step that clears only part of the
        refusal is named as such."""
        items = sorted(list(whys.items()) + list(english.items()))
        ys = [y for _i, y in items]
        need_ids: Dict[str, List[str]] = {}
        optin_ids: Dict[str, List[str]] = {}
        for i, y in items:
            for n in y.needs:
                need_ids.setdefault(n, []).append(i)
            if y.opt_in:
                optin_ids.setdefault(y.opt_in, []).append(i)
        needs, optins = sorted(need_ids), sorted(optin_ids)
        settled = [i for i, y in items if y.needs or y.opt_in]
        rest = [i for i, y in items if not (y.needs or y.opt_in)]
        rest_whys = sorted({y.why for i, y in items if i in rest})
        fixable = any(y.kind in _SOURCE_FIXES for y in ys)
        # every scope that holds a record this run does not hold open -- the scopes it claims included (they are
        # settled only because it claims them) -- and the English reports it cannot vouch for: what a rerun
        # must rewrite
        scan_ids = self._scan_scopes(w)["ids"]
        every = {sc for sc, ids in scan_ids.items() if any(self._verdict(i, False, sc) is not None for i in ids)}
        every |= {sc for sc in w.previous_scopes() if sc.startswith("english:") and not sc.endswith("*")
                  and self._english_verdict(w, sc.split(":", 1)[1], False) is not None}
        export_all = list(self._export_entries(w).values())
        export = bool(records) or bool(notes) or any(self._verdict(
            str(meta.get("id")), False, "versions-records") is not None or meta.get("distribution") != DISTRIBUTION_OPEN
            for meta in export_all)
        absent = sorted(i for i, y in whys.items() if y.kind == "absent")
        keep_steps, change_steps = [], []
        if settled and not rest and not notes:
            if needs:
                keep_steps.append("give this run the inputs the earlier runs used (%s)%s and run again: it keeps "
                                  "them if those inputs still hold them open"
                                  % ("; ".join("%s%s" % (n, (" for %s" % ", ".join(need_ids[n]) if len(need_ids[n]) <= 3
                                                          else " for the %d record(s) named above that come from it"
                                                          % len(need_ids[n])) if len(needs) > 1 else "")
                                               for n in needs),
                                     " and repeat %s" % " and ".join(optins) if optins else ""))
            else:
                keep_steps.append("if the owner still accepts it, repeat %s and run again" % " and ".join(optins))
        if fixable:
            keep_steps.append("restore or correct the sources named above (or their licence manifest) as they were "
                              "when earlier output was built from them, give this run the input folder or file they "
                              "are in, and run again")
        keep_steps.append("use a fresh --out")
        # a rerun is offered only when it would pass this check itself (``_candidate_passes``): the narrowest
        # command that rewrites every scope concerned, else ``all`` for the books concerned, else for every book
        # the folder holds
        rerun = None
        tried: List[str] = []
        eng_scopes = {s for s in every if s.startswith("english:")}
        if not eng_scopes:
            narrow = _one_run_for(every, export, w.previous_scopes())
        elif eng_scopes == every and not export and all(
                self._english_not_held(b, None, True) is None for b in _scope_books(eng_scopes)):
            # an open ``english`` run refuses a source it does not hold open (``english_refusal``): offered only
            # when this run holds every English source concerned open
            narrow = "english" + "".join(" --book %s" % b for b in _scope_books(eng_scopes))
        else:
            narrow = None
        for cand in (narrow, _all_run(_scope_books(every | self._pending)) if _scope_books(every | self._pending)
                     else None, _all_run(_scope_books(w.previous_scopes())) if _scope_books(w.previous_scopes())
                     else None):
            if cand and cand not in tried:
                tried.append(cand)
                if self._candidate_passes(w, cand):
                    rerun = cand
                    break
        if rerun:
            change_steps.append("run `%s` with the current inputs: it rewrites %s%s%s%s" % (
                rerun, ("the record export" + (" and the versions summary" if every else "")) if export and
                rerun == "versions import" else "every scope that holds them" + (" and the record export" if export
                                                                                  else ""),
                _whole_books_note(rerun, every),
                (" -- and drops %s, whose source is not in the input given (an explicit choice: `all` never drops "
                 "a record only because its source is absent)" % ", ".join(absent))
                if absent and rerun.startswith("versions import") else "",
                # a folder written before record ledgers were kept: one rerun gives it a ledger (legacy3)
                " (once: the folder was written before record ledgers were kept; from then on its ledger ties "
                "that output to its sources)"
                if any(y.kind == "no_ledger" for _i, y in items) and LEDGER_REL not in w.previous else ""))
        if records or whys or english or notes:
            if all(y.removable for y in ys) and self._candidate_passes(w, "versions list"):
                done = ("take those files out%s (only unchanged ones), and the open output then no longer holds them"
                        % (" and rewrite the export's notes" if notes else "")) if ys else \
                    "rewrite the export's notes (only unchanged files), and the open output then no longer names them"
                books = _scope_books(w.previous_scopes())
                if self._candidate_passes(w, _all_run(books)):
                    change_steps.append("run `versions list --out` or `all` on this folder with the same inputs and "
                                        "opt-ins as this run: they %s" % done)
                else:
                    change_steps.append("run `versions list --out` on this folder with the same inputs and opt-ins "
                                        "as this run: it %s" % done.replace("take those files out", "takes those "
                                                                            "files out").replace("rewrite the",
                                                                                                 "rewrites the"))
            elif needs and all(y.removable or y.kind == "input" for y in ys):
                change_steps.append("run `versions list --out` or `all` on this folder with those inputs given (and "
                                    "without any opt-in the owner withdraws): they take out what those inputs show is "
                                    "no longer open -- an owner opt-in withdrawn, a source left out, quarantined or "
                                    "local_only (only unchanged files) -- and refuse anything else")
        text = "To go on without deleting anything%s: %s." % (
            ", any one of these" if len(keep_steps) > 1 else "", "; ".join(keep_steps))
        if change_steps:
            text += ("  Or, to rewrite or delete those files in this folder instead (only files unchanged since they "
                     "were written)%s: %s." % (", any one of these" if len(change_steps) > 1 else "",
                                              "; ".join(change_steps)))
        if settled and (rest or notes):
            gives = (["giving this run %s" % "; ".join(needs)] if needs else []) + \
                    (["repeating %s" % " and ".join(optins)] if optins else [])
            buts = (["not %s (%s)" % (", ".join(rest), "; ".join(rest_whys))] if rest else []) + \
                   (["the export's notes would still name skipped input files"] if notes else [])
            gives_text = " and ".join(gives)
            text += "  %s would keep %s%s, but %s." % (
                gives_text[:1].upper() + gives_text[1:], ", ".join(settled),
                " (if those inputs still hold them open)" if needs else "", " and ".join(buts))
        if not rerun and all(y.kind in _REWRITE_SETTLES for y in ys) and tried:
            text += ("  No single command rewrites all of them with the inputs and opt-ins given to this run (%s "
                     "would each be refused)." % " and ".join("`%s`" % c for c in tried))
        return text

    def _candidate_passes(self, w: RP.ReportWriter, words: str, resumed: bool = False) -> bool:
        """Whether the command ``words``, run on this folder with this run's inputs and opt-ins, would pass
        ``check_previous_output`` -- what ``_remedies`` checks before it offers a rerun (so that advice never
        offers a run that is itself refused): every record a scope it does not rewrite names is held (or, for
        ``all`` / ``versions list --out``, known not open: taken out), every record a scope it rewrites names is
        settled by the rewrite, the same for the records export (rewritten by ``versions import`` and by ``all``
        when this run is given versional inputs) and the English reports, every scope an interrupted run left or
        a missing file made incomplete is rewritten, and a ``--chapter`` run does not fall on a whole-book
        comparison.  ``resumed``: ``words`` is the exact rerun of the command that stopped, with the same inputs and
        opt-ins (``_claim_resumed``), so it claims again the scopes that run claimed and left pending."""
        export_present = "versions-records" in w.previous_scopes()
        claims = _command_claims(words, export=export_present and self.open_only and self.versional_given())
        if claims is None:
            return False
        if resumed:                       # the exact rerun of the command that stopped (``_claim_resumed``)
            journal = (self._interrupted(w) or {}).get("claims") or []
            claims = claims + [sc for sc in sorted(self._pending) if sc != "versions-records"
                               and RP.scope_matches(sc, journal) and not RP.scope_matches(sc, claims)]
        takeout = words.startswith(("versions list", "all"))
        rewrites_export = "versions-records" in claims
        if words.startswith("compare") and "--chapter" in words:
            if any(RP.compare_scope(b) in w.previous_scopes() for b in _scope_books(claims)):
                return False
        plan: Set[str] = set()
        for sc, ids in self._scan_scopes(w)["ids"].items():
            cl = RP.scope_matches(sc, claims)
            for i in ids:
                y = self._verdict(i, cl, sc)
                if y is None:
                    continue
                if not cl and takeout and y.removable:
                    plan.add(sc)
                    continue
                return False
        metas = list(self._export_entries(w).values())
        rewrite_all = words.startswith("all") and rewrites_export
        if export_present and not metas and not rewrites_export:
            try:
                self._records_export(w, even_for_import=True)
            except UsageError:
                return False
        for meta in metas:
            rid = str(meta.get("id"))
            if rewrites_export:
                if self._verdict(rid, True, "versions-records") is not None:
                    return False
                # ``all`` rewrites the export but never drops a record only because its source is not held
                # (absent, not checkable): ``versions import`` is the explicit choice (V2)
                if rewrite_all:
                    y = self._export_rewrite_verdict(rid)
                    if y is not None and not y.removable:
                        return False
                continue
            if meta.get("distribution") != DISTRIBUTION_OPEN:
                if not takeout:
                    return False
                continue
            y = self._verdict(rid, False, "versions-records")
            if y is not None and not (takeout and y.removable):
                return False
        from .versions import registry as R
        if not rewrites_export and not takeout and R.export_notes_to_rewrite([(None, m) for m in metas]):
            return False
        for sc in w.previous_scopes():
            if not sc.startswith("english:") or sc.endswith("*"):
                continue
            cl = RP.scope_matches(sc, claims)
            y = self._english_verdict(w, sc.split(":", 1)[1], cl)
            if y is None:
                continue
            if y.removable and (cl or takeout):
                plan.add(sc)
                continue
            return False
        resumes = takeout and self._journal_withdraw(w)
        return all(RP.scope_matches(sc, claims) or sc in plan
                   or (sc == "versions-records" and (rewrites_export or resumes)) for sc in self._pending)

    def _rerun_words(self) -> str:
        """This run's command with its selection (books, chapters), for messages: ``compare --book psalms
        --chapter 9-10``.  Inputs and opt-ins are named apart ("with the same inputs and opt-ins")."""
        a = self.args
        words = [self.command]
        for b in getattr(a, "book", None) or []:
            words += ["--book", str(b)]
        if getattr(a, "chapter", None):
            words += ["--chapter", str(a.chapter)]
        if getattr(a, "all", False):
            words.append("--all")
        return " ".join(words)

    def _journal_identity(self) -> Dict[str, List[str]]:
        """What a rerun must share with this run to complete what it was doing (``_claim_resumed``): the versional
        inputs and English folder given (by kind, never a path) and the owner opt-ins held."""
        from . import english as E
        inputs = sorted(k for k in ("hebps_zip", "peshitta_zip", "targum_dir", "tvtms", "english_dir")
                        if self.paths.get(k) is not None)
        opt_ins = []
        if self._opt_in_held({"env": ENV_HEBPS_ACCEPT_PD}):
            opt_ins.append("accept-crosswire-pd-label")
        if (os.environ.get(E.ENV_ENGLISH_OPEN) or "").strip().lower() in ("1", "true", "yes"):
            opt_ins.append("english-open")
        return {"inputs": inputs, "opt_ins": opt_ins}

    def _write_journal(self, w: RP.ReportWriter) -> None:
        """Record in ``manifest.json`` (``JOURNAL_KEY``) what this run is rewriting -- its command and the scopes it
        claims (the records export when it takes records out) -- until its own run manifest replaces it at the
        end; a later run reads it when the run marker says this run did not finish (``_interrupted``)."""
        plan = getattr(self, "_withdraw", None) or {}
        claims = set(w.claims)
        withdraw = bool(plan.get("records") or plan.get("notes") or getattr(self, "_resume_withdraw", False))
        if plan.get("records") or plan.get("notes") or withdraw:
            claims.add("versions-records")
        journal = {"command": self.command, "rerun": self._rerun_words(), "claims": sorted(claims),
                   "identity": self._journal_identity(), "started": M.utc_now(), "open_only": self.open_only,
                   "note": "this run had not finished: the run marker says last_run_complete false until it does; "
                           "a later run refuses the scopes listed here until a run rewrites them"}
        if withdraw:
            # ``registry.withdraw_records`` takes records out of the export: a later take-out completes it
            # (``_journal_withdraw``)
            journal["export"] = "withdraw"
        RP.write_manifest(w, w.scrub({"schema": "saints-trilingual-run-in-progress/v1", JOURNAL_KEY: journal}))
        self._journal_claims = sorted(claims)
        self._journal_written = True

    def _journal_readable(self, w: RP.ReportWriter) -> bool:
        """Whether ``manifest.json`` names what this run claims (its journal, or the run manifest it ended with)."""
        import json
        try:
            obj = json.loads((w.out / RP.MANIFEST_NAME).read_bytes().decode("utf-8-sig"))
        except (OSError, ValueError):
            return False
        j = (obj.get(JOURNAL_KEY) or obj.get(RUN_CLAIMS_KEY)) if isinstance(obj, dict) else None
        return isinstance(j, dict) and j.get("claims") == sorted(self._journal_claims or [])

    def begin_writes(self) -> None:
        """Right before the first write of this run (``_Writer`` calls it; the commands call it too, after their
        up-front loading): in a folder holding an earlier run, snapshot its run marker and manifest, write the
        journal (``_write_journal``) and the run marker with ``last_run_complete`` false -- from here on an
        interruption leaves the folder marked incomplete, never half-vouched for, and a failure that changed nothing
        puts both back (``mark_incomplete``); then the local-only marker (local runs); then carry out what
        ``check_previous_output`` decided for ``all`` / ``versions list --out``: take the records out of
        ``versions/records`` and rewrite the export's notes naming skipped input files
        (``registry.withdraw_records``: only unchanged files; the files it rewrites, the new index and export
        marker are registered in the run marker) and say so -- stderr names the records and scopes; the run
        manifest's note neither names nor counts the records (the scopes' files are removed as stale in ``finish``
        and listed under ``removed_stale``).  Safe to call more than once."""
        w = self.writer
        if w is None or self._writes_begun:
            return
        self._writes_begun = True
        if isinstance(w, _Writer):
            w.before_first_write = None
        if w.previous_marker is not None:
            snap: Dict[str, Optional[bytes]] = {}
            for rel in (RP.RUN_MARKER, RP.MANIFEST_NAME, LEDGER_REL, RP.SUMMARY_NAME, RP.LOCAL_MARKER, PENDING_REL):
                p = w.out / rel
                try:
                    snap[rel] = p.read_bytes() if p.is_file() and not p.is_symlink() else None
                except OSError:
                    snap[rel] = None
            self._snapshot = snap
            self._write_journal(w)
            w.write_marker(complete=False)
            if isinstance(w, _Writer):
                w.reset_pending()
        else:
            self._journal_claims = sorted(set(w.claims))
        w.mark_local_only()
        plan, self._withdraw = getattr(self, "_withdraw", None), None
        resume = bool(getattr(self, "_resume_withdraw", False))
        if not plan and not resume:
            return
        plan = plan or {"records": [], "scopes": {}, "english": {}, "notes": [], "described": ""}
        records, scopes, english, notes = plan["records"], plan["scopes"], plan["english"], plan["notes"]
        # also before ``all`` rewrites the export (``claim_export``): the rewritten export's marker then never
        # names the records taken out (``write_records`` lists the stale files it removes)
        if records or notes or resume:
            from .versions import registry as R
            self._took_out = True
            self._log_export_writes(w)
            try:
                res = R.withdraw_records(w.out / RP.VERSION_RECORDS_DIR, [i for _n, i, _y in records], open_only=True,
                                         resume=resume)
            except R.ExportIsolationError as exc:
                raise UsageError("%s: %s" % (RP.VERSION_RECORDS_DIR, exc))
            saved, w.scope = w.scope, "versions-records"
            try:
                for p in res["written"]:
                    w.register_external(p, "version_records_export")
            finally:
                w.scope = saved
            if res["written"] or res["removed"]:
                self._export_written(w)
        parts = [x for x in (
            "their files in %s" % RP.VERSION_RECORDS_DIR if records else "",
            "the files of %d earlier scope(s) (removed as stale; see removed_stale)" % len(scopes) if scopes else "",
            "the English reports of %d earlier scope(s) (removed as stale; see removed_stale)" % len(english)
            if english else "") if x]
        if parts:
            self.warn("taking out earlier open output this open run does not hold open: %s" % plan["described"],
                      note="earlier open output built from version records or Saints English this open run does "
                           "not hold open (an owner opt-in withdrawn, a source left out, quarantined or local_only) "
                           "was taken out: %s; open output neither names nor counts those records"
                           % " and ".join(parts))
        if notes:
            self.warn("rewriting the notes of the earlier open records export in %s: they named files of the input "
                      "folder that the loader skipped (%s)" % (RP.VERSION_RECORDS_DIR, ", ".join(notes)),
                      note="the notes of the earlier open records export in %s that named skipped input files were "
                           "rewritten (count-only)" % RP.VERSION_RECORDS_DIR)

    def _log_export_writes(self, w: RP.ReportWriter, names: Iterable[str] = ()) -> None:
        """Right before the registry touches ``versions/records`` (``withdraw_records``, ``write_records``), in a folder
        holding earlier output: log in the pending log (``_Writer.log_pending``, scope ``versions-records``) every file
        there it may write or remove -- the files the run marker lists there, the files the export marker lists, the
        ``names`` it is about to write (``registry.export_file_names``), the index and the export marker.  A run stopped
        outright while the registry writes then leaves files the next run that rewrites the export (or completes the
        take-out) accepts as suspects (``_Writer._pending_suspects``), never vouches for, and rewrites or removes."""
        if not isinstance(w, _Writer) or w.previous_marker is None:
            return
        from .versions import registry as R
        prefix = RP.VERSION_RECORDS_DIR + "/"
        rels = {rel for rel in w.previous if rel.startswith(prefix)}
        rels |= {prefix + n for n in list(names) + [R.INDEX_NAME, R.EXPORT_MARKER]}
        target = w.out / RP.VERSION_RECORDS_DIR
        try:
            marker = R.read_export_marker(target) if target.is_dir() else None
        except (R.ExportIsolationError, OSError):
            marker = None
        for e in (marker or {}).get("files") or []:
            if isinstance(e, dict) and isinstance(e.get("name"), str):
                rels.add(prefix + e["name"])
        for rel in sorted(rels):
            if RP.unsafe_marker_path(rel) is None and rel.count("/") == prefix.count("/"):
                w.log_pending(rel, "versions-records")

    def _export_written(self, w: RP.ReportWriter) -> None:
        """After the registry wrote or took records out of ``versions/records`` and the run registered those files: the
        run marker (``last_run_complete`` still false) is written again, so that it lists the export as it now is.  A
        run stopped outright after this point leaves an export the run marker vouches for, whatever it writes next
        (each of those writes is logged: ``_Writer``)."""
        if w.previous_marker is not None:
            w.write_marker(complete=False)

    def _write_version_records(self, w: RP.ReportWriter) -> List[str]:
        """``report.write_version_records`` for ``versions import`` and ``all`` (``claim_export``): the records with
        text under ``versions/records`` through ``registry.write_records`` -- every file it may write or remove logged
        first (``_log_export_writes``), the files there that this run accepted as an interrupted export's
        (``_Writer.suspects``) passed as ``resume`` (overwritten, or removed when not rewritten), and the run marker
        written again after (``_export_written``).  ``versions import`` says which records it dropped
        (``_import_drops``).  Returns the relative paths written."""
        from .versions import registry as R
        reg = self.registry()
        target = w.path(RP.VERSION_RECORDS_DIR)
        if not M.is_within(target, w.out):
            raise RP.OutputRefused("%s leaves the output folder" % RP.VERSION_RECORDS_DIR)
        w._ensure_begun()
        records = reg.records(open_only=False)
        self._log_export_writes(w, R.export_file_names(records, open_only=w.open_only))
        prefix = RP.VERSION_RECORDS_DIR + "/"
        resume = sorted(rel[len(prefix):] for rel in (getattr(w, "suspects", None) or ())
                        if rel.startswith(prefix) and "/" not in rel[len(prefix):])
        before = [str(m.get("id")) for m in R.export_index_entries(target) or []] \
            if self.command == "versions import" else []
        paths = R.write_records(records, target, open_only=w.open_only, include_text=True, resume=resume)
        if before:
            self._import_drops(before, records)
        saved, w.scope = w.scope, "versions-records"
        try:
            for p in paths:
                w.register_external(p, "version_records_export")
        finally:
            w.scope = saved
        self._export_written(w)
        return sorted(Path(p).resolve().relative_to(w.out).as_posix() for p in paths)

    def _import_drops(self, before: Sequence[str], records: Sequence[Any]) -> None:
        """``versions import`` rewrote the records export from the inputs given: say (stderr, even with --quiet) which
        records of the earlier export it did not write again -- removed from the export -- and why (the record's
        verdict, ``_judge``).  The run manifest's note counts only those whose source is not in the inputs given (an
        explicit choice: ``all`` never drops them, V2) and names none: a record this open run does not hold open is
        neither named nor counted in open output."""
        from .versions import registry as R
        kept = {r.id for r in (R.filter_open(records) if self.open_only else records)}
        absent = 0
        for rid in [i for i in dict.fromkeys(before) if i not in kept]:
            y = self._verdict(rid, False, "versions-records") if self.open_only else None
            if not self.open_only or (y is not None and y.kind == "absent"):
                absent += 1
            why = y.why if y is not None else ("the inputs given do not load it" if not self.open_only else
                                                "this run does not load it open")
            self.warn("versions import: record %s of the earlier records export was not written again (removed "
                      "from %s): %s" % (rid, RP.VERSION_RECORDS_DIR, why), note="")
        if absent:
            self.notes.append("warning: versions import removed %d record(s) of the earlier records export whose "
                              "source is not in the inputs given (an explicit choice: `all` never drops a record "
                              "only because its source is absent)" % absent)

    def _final_named_ids(self, w: RP.ReportWriter) -> Set[str]:
        """The version record ids the folder's open output names once this run's writes and removals are done:
        the record files (``_record_files``) of every file the next run marker lists, and the records export's
        index."""
        from .versions import registry as R
        by_scope: Dict[str, List[str]] = {}
        for rel, e in list(w.previous.items()) + list(w.written.items()):
            if rel in w.removed or not os.path.lexists(w.out / rel):
                continue
            scope = str((w.written.get(rel) or e).get("scope") or "")
            if rel not in by_scope.get(scope, []):
                by_scope.setdefault(scope, []).append(rel)
        ids: Set[str] = set()
        for scope, rels in by_scope.items():
            files = _record_files(scope, sorted(rels))
            if files:
                ids |= self._ids_in(w, files)
        target = w.out / RP.VERSION_RECORDS_DIR
        if target.is_dir():
            ids |= {str(meta.get("id")) for _n, meta in (R.export_index(target) or [])}
        return ids

    def write_ledger(self) -> None:
        """Write the record ledger (``LEDGER_REL``) of an open run: an entry for every id the folder's output now
        names (``_final_named_ids``) -- from the source this run loads open under it, else carried forward from
        the ledger the run found -- and none for any other id, so a record taken out leaves no trace.  Nothing when
        no id is named and the folder holds no ledger (runs without version records stay byte-identical)."""
        w = self.writer
        if w is None or not self.open_only:
            return
        ids = self._final_named_ids(w)
        if not ids and LEDGER_REL not in w.previous and LEDGER_REL not in (getattr(w, "suspects", None) or ()):
            return
        old = (getattr(self, "_ledger0", None) or ({}, None))[0]
        reg = self._registry if self._registry_done else None
        held = self._held_ids()
        entries: Dict[str, Dict[str, Any]] = {}
        for rid in sorted(ids):
            rec = reg.get(rid) if reg is not None and rid in held else None
            if rec is not None:
                inp = _record_input(rid)
                ed = rec.edition or {}
                entries[rid] = {"input": inp[0] if inp else None, "kind": rec.kind, "source": rec.source_path,
                                "title": rec.title,
                                "version_title": ed.get("versionTitle") if isinstance(ed, dict) else None,
                                "sha256": rec.sha256}
            elif rid in old:
                entries[rid] = dict(old[rid])
            elif self._seed_for_ledger(rid):
                entries[rid] = self._seed_for_ledger(rid)   # a folder written before record ledgers were kept
        saved, w.scope = w.scope, RP.SCOPE_RUN
        try:
            w.write_json(LEDGER_REL, {
                "schema": LEDGER_SCHEMA,
                "note": "the source each version record named by this folder's open output was built from (input, "
                        "source path relative to the input root, title, versionTitle, sha256 of the source); a "
                        "later open run keeps or vouches for that output only when it loads the same source open",
                "records": entries}, "record_ledger")
        finally:
            w.scope = saved

    def mark_incomplete(self) -> Optional[str]:
        """After a run that began writing failed (``main``): never delete anything.  When nothing in the folder
        changed (no file written with other bytes, nothing removed or taken out), put the run marker and
        ``manifest.json`` back as they were.  Otherwise register what the failed run changed in the scopes it
        claims (a listed file it was rewriting, a new file it began) with its current bytes, keep the journal, and
        write the run marker with ``last_run_complete`` false: the folder stays verifiable, and every later run
        refuses those scopes until a run rewrites them (``_check_complete``).  Returns the clause the error
        message ends with (None when there is nothing to say)."""
        import stat as _stat
        w = self.writer
        if w is None or not getattr(w, "_begun", False) or not self._writes_begun:
            return None
        claims = list(getattr(self, "_journal_claims", None) or w.claims)
        attempt = getattr(w, "attempt", None)
        snap = getattr(self, "_snapshot", None)
        try:
            ledger_now = (w.out / LEDGER_REL).read_bytes() if (w.out / LEDGER_REL).is_file() else None
        except OSError:
            ledger_now = None
        changed = bool(w.removed) or bool(getattr(self, "_took_out", False))
        for rel, rec in w.written.items():
            prev = w.previous.get(rel)
            if prev is None or str(prev.get("sha256") or "").lower() != str(rec.get("sha256") or "").lower():
                changed = True
        register: List[Tuple[str, str, str]] = []
        for rel, e in sorted(w.previous.items()):
            scope = str(e.get("scope") or "")
            if rel in w.written or rel in w.removed or scope == RP.SCOPE_RUN or not RP.scope_matches(scope, claims):
                continue
            p = w.out / rel
            try:
                if (not _stat.S_ISREG(os.lstat(p).st_mode) or not w._listed_inside(rel) or not e.get("sha256")
                        or RP.digest_matches(p, e["sha256"])):
                    continue
            except OSError:
                continue
            register.append((rel, scope, str(e.get("kind") or "product")))
        for rel in RP.product_files(w.out):
            if rel in w.previous or rel in w.written or rel in (RP.SUMMARY_NAME, RP.MANIFEST_NAME, RP.LOCAL_MARKER,
                                                                LEDGER_REL):
                continue
            # a file the registry began under versions/records, or the one whose write failed (``_Writer``)
            scope = "versions-records" if rel.startswith(RP.VERSION_RECORDS_DIR + "/") else \
                (attempt[1] if attempt and attempt[0] == rel else None)
            if scope and scope != RP.SCOPE_RUN and RP.scope_matches(scope, claims):
                register.append((rel, scope, "unfinished"))
        # the summary and the local-only marker (scope ``run``): one this run began and did not finish goes back
        # to the bytes it found; when it cannot (or the file is new), it is registered with its current bytes, so
        # the run marker never lists bytes the folder no longer holds (the next run rewrites both anyway)
        for rel in (RP.SUMMARY_NAME, RP.LOCAL_MARKER):
            if rel in w.written:
                continue
            old = snap.get(rel) if snap is not None else None
            if _bytes_now(w.out / rel) == (True, old):
                continue
            if old is not None:
                try:
                    (w.out / rel).write_bytes(old)
                except OSError:
                    pass
                if _bytes_now(w.out / rel) == (True, old):
                    continue
            try:
                if _stat.S_ISREG(os.lstat(w.out / rel).st_mode):
                    register.append((rel, RP.SCOPE_RUN, "unfinished"))
            except OSError:
                pass
        if register:
            changed = True
        old_ledger = snap.get(LEDGER_REL) if snap is not None else None
        if LEDGER_REL not in w.written and ledger_now != old_ledger:
            try:                               # its own write of the ledger failed: the ledger it found goes back
                if old_ledger is None:
                    (w.out / LEDGER_REL).unlink()
                else:
                    (w.out / LEDGER_REL).write_bytes(old_ledger)
            except OSError:
                pass
        try:
            if not changed:
                if snap is None:                # a new folder: nothing was written there
                    return None
                for rel in (RP.RUN_MARKER, RP.MANIFEST_NAME, PENDING_REL):
                    if snap.get(rel) is None:   # the journal (pending log) this run wrote where there was none
                        if os.path.lexists(w.out / rel):
                            (w.out / rel).unlink()
                    else:
                        (w.out / rel).write_bytes(snap[rel])
                # said only when every file it snapshotted holds the bytes it found (by digest)
                if all(_bytes_now(w.out / rel) == (True, data) for rel, data in snap.items()):
                    return "nothing in %s was changed" % w.out
                changed = True
            saved = w.scope
            try:
                for rel, scope, kind in register:
                    w.scope = scope
                    w.register_external(w.out / rel, kind)
            finally:
                w.scope = saved
            if not getattr(self, "_journal_written", False) or not self._journal_readable(w):
                try:                           # best effort: without it every scope counts (fail closed)
                    if RP.MANIFEST_NAME not in w.previous and os.path.lexists(w.out / RP.MANIFEST_NAME):
                        (w.out / RP.MANIFEST_NAME).unlink()      # this run's own unfinished manifest
                    self._write_journal(w)
                except (OSError, RP.OutputRefused):
                    pass
            w.write_marker(complete=False)
        except OSError as exc:
            return ("the run marker could not be written (%s): %s cannot be vouched for -- use a fresh --out"
                    % (type(exc).__name__, w.out))
        return ("%s is marked incomplete (run marker last_run_complete false; the files written so far are kept and "
                "listed, nothing was deleted because of the failure): rerun `%s` with the same inputs and opt-ins to "
                "complete it, or use a fresh --out" % (w.out, self._rerun_words()))

    def parameters(self) -> Dict[str, Any]:
        """Parameters in effect.  ``mapping_opinions`` is read from the comparison context (the opinions it
        actually uses and where they came from), never from the flags."""
        out: Dict[str, Any] = {"open_only": self.open_only,
                               "include_nt_apparatus": bool(getattr(self.args, "include_nt_apparatus", False))}
        if self._ctx is not None:
            out["mapping_opinions"] = mapping_opinions_of(self._ctx, self.tvtms_opinion_file)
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
        """Remove the stale files of the claimed scopes (only when unchanged; else ``OutputRefused``), write the
        record ledger (``write_ledger``), rebuild the summary, write the run manifest (it replaces the journal) and
        then the run marker (``last_run_complete`` true)."""
        w = self.writer
        if w is None:
            return
        self.begin_writes()                  # a no-op when the command already did it before its first write
        removed = w.remove_stale()
        if removed:
            self.notes.append("removed %d stale file(s) of an earlier run (unchanged since written): %s"
                              % (len(removed), ", ".join(removed[:20]) + (" ..." if len(removed) > 20 else "")))
        self.write_ledger()                  # the ids the folder's output names now, each with its source
        if self._ctx is not None:
            for wd in getattr(self._ctx, "warnings", []) or []:
                self.notes.append("comparison warning %s: %s" % (wd.get("warning"), wd.get("reason")))
        self.timed("summary", lambda: _write_summary(w))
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
        man[RUN_CLAIMS_KEY] = {"command": self.command, "rerun": self._rerun_words(),
                               "claims": sorted(self._journal_claims or set(w.claims)),
                               "identity": self._journal_identity()}
        if self._journal_written and RP.MANIFEST_NAME not in w.previous:
            # the journal is this run's own file (the folder had no listed manifest.json, and an unlisted one is
            # refused before it is written): replaced by the run manifest, which report.write_manifest writes
            # only where no unlisted file lies (until then the run marker still says last_run_complete false)
            (w.out / RP.MANIFEST_NAME).unlink()
        RP.write_manifest(w, w.scrub(man))
        w.write_marker(complete=True)
        if isinstance(w, _Writer):
            w.end_pending()
        self.log("wrote %d file(s) under %s (manifest: %s; run marker: %s)" % (
            len(w.written) + 1, w.out, RP.MANIFEST_NAME, RP.RUN_MARKER))


def _summary_sizes(out: Path) -> Dict[str, Dict[str, int]]:
    """``report.output_sizes`` of ``out`` without the run's pending log (``PENDING_REL``): ``output_sizes`` counts any
    file it has no kind for as 'other', but the pending log is the run's own bookkeeping, removed when the run
    finishes -- so the summary describes only the files a finished run leaves, and two identical runs write the same
    summary."""
    sizes = {k: dict(v) for k, v in RP.output_sizes(out).items()}
    p = out / PENDING_REL
    other = sizes.get("other")
    try:
        n = p.stat().st_size if p.is_file() else None
    except OSError:
        n = None
    if n is not None and other and other.get("files", 0) >= 1 and other.get("bytes", 0) >= n:
        other["files"] -= 1
        other["bytes"] -= n
        if other["files"] <= 0:
            del sizes["other"]
    return sizes


def _write_summary(w: RP.ReportWriter) -> Path:
    """``report.write_summary`` with ``_summary_sizes`` (the pending log not counted)."""
    sections = RP.load_sections(w.out, w.open_only)
    saved, w.scope = w.scope, RP.SCOPE_RUN
    try:
        return w.write_text(RP.SUMMARY_NAME, RP.summary_markdown(sections, w.open_only, _summary_sizes(w.out)),
                            "summary_md")
    finally:
        w.scope = saved


def mapping_opinions_of(ctx: Any, given_file: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """The second mapping opinions a ``compare.CompareContext`` uses: ``names``, ``source`` (default /
    given / none) and the tables: for the default the vendored compact STEPBible TVTMS; for a file given by
    ``--tvtms`` or ``CTS_TRILINGUAL_TVTMS`` (``given_file``: display path, sha256, form, given_by) that file."""
    names = list(getattr(ctx, "opinion_names", []) or [])
    src = getattr(ctx, "opinion_source", None)
    out: Dict[str, Any] = {"names": names, "source": src}
    if src == "default" and names:
        out["tables"] = "vendored compact STEPBible TVTMS (versions/vendored/tvtms_compact.json.gz)"
    elif src == "given" and given_file:
        out["tables"] = "given TVTMS file (%s): %s" % (given_file.get("given_by") or "--tvtms",
                                                        given_file.get("path"))
        out["tvtms_file"] = {k: given_file.get(k) for k in ("path", "sha256", "form")}
    warn = [w for w in (getattr(ctx, "warnings", []) or []) if w.get("warning") == "mapping_opinion_unavailable"]
    if warn:
        out["unavailable"] = [{"opinion": w.get("opinion"), "reason": w.get("reason")} for w in warn]
    return out


def _runs_for(scopes: Set[str], export: bool) -> List[str]:
    """The commands that together rewrite the records export (``export``) and the run-marker scopes ``scopes``
    (for messages): ``versions import`` for the export and the versions summary, one ``compare`` per book (its
    chapters together), ``quotations``, ``manifest``; another scope by its name."""
    out: List[str] = ["versions import"] if export or "versions" in scopes else []
    chapters: Dict[str, List[str]] = {}
    for sc in sorted(scopes):
        parts = sc.split(":")
        if parts[0] == "compare" and len(parts) == 3:
            chapters.setdefault(parts[1], []).append(parts[2])
            continue
        cmd = ("compare --book %s" % parts[1] if parts[0] == "compare" and len(parts) == 2 else
               {"quotations": "quotations", "witnesses": "manifest", "versions": "versions import"}.get(sc, sc))
        if cmd not in out:
            out.append(cmd)
    for book, chs in sorted(chapters.items()):
        if "compare --book %s" % book not in out:
            out.append("compare --book %s --chapter %s" % (book, ",".join(sorted(chs, key=lambda c: (len(c), c)))))
    return out


def _one_run_for(scopes: Set[str], export: bool, previous: Mapping[str, Any]) -> Optional[str]:
    """One command that rewrites the records export (``export``) and every scope of ``scopes`` (so that it is
    not refused for any of them), or None when no single command does (``all`` aside).  ``previous``: the scopes
    of the folder's run marker (a chapter run is refused over a whole-book comparison of the same book)."""
    if export or scopes <= {"versions"}:
        return "versions import" if scopes <= {"versions"} else None
    if scopes == {"quotations"}:
        return "quotations"
    if scopes == {"witnesses"}:
        return "manifest"
    parts = [s.split(":") for s in sorted(scopes)]
    if not all(p[0] == "compare" and len(p) in (2, 3) and (len(p) == 2 or p[2].isdigit()) for p in parts):
        return None
    books = sorted({p[1] for p in parts})
    if all(len(p) == 3 for p in parts) and len(books) == 1 and RP.compare_scope(books[0]) not in previous:
        chapters = sorted({int(p[2]) for p in parts})
        return "compare --book %s --chapter %s" % (books[0], ",".join(str(c) for c in chapters))
    return "compare " + " ".join("--book %s" % b for b in books)       # a whole book claims its chapters too


def _command_claims(words: Optional[str], export: bool = True) -> Optional[List[str]]:
    """The run-marker scopes the command ``words`` (spelt as ``Run._rerun_words`` spells one) claims, for advice;
    None when they are not known.  ``all`` claims the records export (``versions-records``) with ``export``: it
    rewrites the export when the folder holds one and it is given versional inputs (``Run.claim_export``)."""
    toks = str(words or "").split()
    if not toks:
        return None
    cmd, rest = toks[0], toks[1:]
    if cmd in ("versions", "bridge") and rest:
        cmd, rest = cmd + " " + rest[0], rest[1:]
    books: List[str] = []
    chapter: Optional[str] = None
    every = False
    i = 0
    while i < len(rest):
        if rest[i] in ("--book", "--chapter") and i + 1 < len(rest):
            if rest[i] == "--book":
                books.append(rest[i + 1])
            else:
                chapter = rest[i + 1]
            i += 2
            continue
        every = every or rest[i] == "--all"
        i += 1
    try:
        slugs = [b.slug for b in all_books()] if every else [book_info(b).slug for b in books]
        if cmd == "compare":
            if chapter is not None:
                return RP.compare_claims(slugs[0], parse_chapters(chapter, slugs[0])) if len(slugs) == 1 else None
            return [c for s in slugs for c in RP.compare_claims(s)]
        if cmd == "english":
            return english_claims(slugs, every=every)
        if cmd == "all":
            slugs = slugs or [b.slug for b in all_books()]
            whole = len(slugs) == len(list(all_books()))
            return ([c for s in slugs for c in RP.compare_claims(s)] + english_claims(slugs, every=whole)
                    + (["quotations"] if any(book_info(s).testament == "NT" for s in slugs) else [])
                    + ["versions", "bridge", "witnesses"] + (["versions-records"] if export else []))
    except (KeyError, IndexError, UsageError):
        return None
    return {"versions import": ["versions", "versions-records"], "versions list": ["versions"],
            "quotations": ["quotations"], "manifest": ["witnesses"],
            "bridge build": ["bridge", "bridge-links"]}.get(cmd)


def _scope_books(scopes: Any) -> List[str]:
    """The books of the ``compare:<book>[:<chapter>]`` and ``english:<book>`` scopes among ``scopes`` (canon order)."""
    out: Set[str] = set()
    for sc in scopes:
        parts = str(sc).split(":")
        if parts[0] in ("compare", "english") and len(parts) >= 2 and parts[1] != "*":
            try:
                out.add(book_info(parts[1]).slug)
            except KeyError:
                pass
    return sorted(out, key=lambda s: book_info(s).order)


def _all_run(books: Sequence[str]) -> str:
    """``all --book B1 --book B2 ...`` (``all`` for every book)."""
    return "all" + "".join(" --book %s" % b for b in books)


def _settling_runs(pending: Set[str], rerun: Optional[str], journal: Optional[Sequence[str]],
                   export: bool = True, withdraw: bool = False) -> List[str]:
    """Commands that rewrite every scope of ``pending`` (what an interrupted run was rewriting and what is
    incomplete; claims only -- the inputs they need are named apart): ``rerun`` (the interrupted command) first
    when it does -- ``versions list`` / ``all`` claim again the scopes they were taking out (``journal``), but only
    ``versions import`` and an open ``all`` (``export``) rewrite the records export --, then ``all --book <the books
    concerned>``.  ``withdraw``: the interrupted run was taking records out of the export (``_journal_withdraw``),
    which an open ``versions list --out`` / ``all`` completes."""
    def covers(words: str, claims: Optional[Sequence[str]]) -> bool:
        resumes = withdraw and words.startswith(("versions list", "all"))
        return claims is not None and all(RP.scope_matches(sc, claims) or (resumes and sc == "versions-records")
                                          for sc in pending)
    out: List[str] = []
    if rerun:
        claims = _command_claims(rerun, export=export)
        if claims is not None and rerun.split()[0] in ("versions", "all") and journal and \
                not rerun.startswith("versions import"):
            claims = claims + [c for c in journal if c != "versions-records" or (export and rerun.startswith("all"))]
        if covers(rerun, claims):
            out.append(rerun)
    books = _scope_books(pending)
    if books:
        cand = _all_run(books)
        if cand not in out and covers(cand, _command_claims(cand, export=export)):
            out.append(cand)
    return out


def _spell_stopped_run(interrupted: Optional[Mapping[str, Any]], mine: Mapping[str, Any]) -> Optional[str]:
    """The command that stopped as it was run -- its command words, the options of the inputs it was given (never a
    path) and the owner opt-ins it held, by its journal (``Run._journal_identity``) -- with what ``mine`` (the
    identity of the run giving the advice) holds that it did not, for advice; None when its journal records no
    identity."""
    from . import english as E
    it = interrupted or {}
    ident = it.get("identity")
    rerun = it.get("rerun")
    if not (isinstance(ident, dict) and isinstance(rerun, str) and rerun):
        return None
    opts = {"hebps_zip": "--hebps-zip <zip>", "peshitta_zip": "--peshitta-zip <zip>",
            "targum_dir": "--targum-dir <folder>", "tvtms": "--tvtms <file>",
            "english_dir": "--english-dir <folder>"}
    flags = {"accept-crosswire-pd-label": "--accept-crosswire-pd-label",
             "english-open": "%s=1" % E.ENV_ENGLISH_OPEN}
    inputs = [str(k) for k in ident.get("inputs") or [] if k in opts]
    held = [str(k) for k in ident.get("opt_ins") or [] if k in flags]
    words = " ".join([rerun] + [opts[k] for k in inputs]
                     + [flags[k] for k in held if k != "english-open"])
    if "english-open" in held:
        words = "%s=1 %s" % (E.ENV_ENGLISH_OPEN, words)
    notes = []
    extra = [flags[k] for k in mine.get("opt_ins") or [] if k in flags and k not in held]
    if extra:
        notes.append("without %s, which it did not hold" % " or ".join(extra))
    missing = [flags[k] for k in held if k not in (mine.get("opt_ins") or [])]
    if missing:
        notes.append("with %s, which it held (if the owner still accepts it)" % " and ".join(missing))
    return "`%s`%s" % (words, " (%s)" % "; ".join(notes) if notes else "")


def _whole_books_note(words: str, scopes: Any) -> str:
    """'' or a clause saying that ``words`` (a command run as advice) rewrites whole books where the folder's scopes
    concerned are chapters only (``compare --chapter``), and that chapter-only runs of those books into the folder
    are refused after it (a fresh --out for those)."""
    if "--chapter" in str(words):
        return ""
    chapters: Dict[str, List[str]] = {}
    whole: Set[str] = set()
    for sc in scopes:
        parts = str(sc).split(":")
        if parts[0] == "compare" and len(parts) == 3:
            chapters.setdefault(parts[1], []).append(parts[2])
        elif parts[0] == "compare" and len(parts) == 2:
            whole.add(parts[1])
    only = {b: chs for b, chs in chapters.items() if b not in whole}
    if not only:
        return ""
    # after it the folder holds the whole-book comparison: a later ``compare --chapter`` of that book into this
    # folder is refused (it would fall on the whole-book comparison), so the owner is told before running it
    return " (it rewrites whole books: %s; after it, chapter-only runs (`compare --chapter`) of %s into this folder " \
           "are refused -- use a fresh --out for those)" % ("; ".join(
               "the whole of %s, where this folder holds chapter(s) %s"
               % (b, ", ".join(sorted(chs, key=lambda c: (len(c), c))))
               for b, chs in sorted(only.items())), ", ".join(sorted(only)))


#: Characters of a licence-manifest problem's reasons shown on the console (``_invalid_manifest_entries``).
INVALID_MANIFEST_REASON_CHARS = 300


def _invalid_manifest_entries(report: Any) -> List[Dict[str, str]]:
    """``[{"manifest": name, "reason": text}]`` of the licence manifests of a ``sefaria.LoadReport`` that cannot be
    used (``invalid_manifests``): the manifest by its path relative to the evidence root (with its folder when it
    is not the top one), the reasons joined, absolute paths scrubbed (``registry.scrub_paths``) and cut to about
    ``INVALID_MANIFEST_REASON_CHARS`` characters.  For the console (stderr, ``versions list --json``) only."""
    from .versions.registry import scrub_paths
    out: List[Dict[str, str]] = []
    for m in getattr(report, "invalid_manifests", None) or []:
        name = str(m.get("file") or "LICENCE_MANIFEST.json")
        folder = str(m.get("folder") or ".")
        if folder not in (".", ""):
            name = "%s (folder %s)" % (name, folder)
        reason = scrub_paths("; ".join(str(x) for x in m.get("invalid") or []) or "invalid")
        if len(reason) > INVALID_MANIFEST_REASON_CHARS:
            reason = reason[:INVALID_MANIFEST_REASON_CHARS - 3] + "..."
        out.append({"manifest": scrub_paths(name), "reason": reason})
    return out


def _bytes_now(p: Path) -> Tuple[bool, Optional[bytes]]:
    """``(True, bytes)`` of the regular file ``p``, ``(True, None)`` when there is nothing at ``p``, ``(False,
    None)`` when something is there that cannot be read as a regular file (``Run.mark_incomplete``)."""
    try:
        if not os.path.lexists(p):
            return True, None
        if p.is_symlink() or not p.is_file():
            return False, None
        return True, p.read_bytes()
    except OSError:
        return False, None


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


def english_withheld_reasons(found: Mapping[str, Any], quarantined: Optional[Mapping[str, str]] = None,
                             slugs: Optional[Sequence[str]] = None) -> List[str]:
    """The distinct reasons the English sources ``slugs`` (default: every local-only one in ``found``) are
    local_only, in words: the quarantine folder (as supplied or resolved) and / or no stated licence.  Book names
    are not given (open output names what it withholds only by reason)."""
    quarantined = quarantined or {}
    if slugs is None:
        slugs = [s for s, eb in found.items() if getattr(eb, "distribution", None) != DISTRIBUTION_OPEN]
    out: List[str] = []
    for slug in slugs:
        if slug in quarantined:
            # the detail is already a clause ("the resolved path (symlink or junction target) lies under a
            # quarantine folder (05_Tier5, Quarantined, .local-nc-only)"): used as it is
            why = ("%s, so the source stays local_only whatever CTS_TRILINGUAL_ENGLISH_OPEN says"
                   % quarantined[slug])
        else:
            why = "no stated licence (distribution local_only)"
        if why not in out:
            out.append(why)
    return out


#: The opt-in hint for an English source whose only obstacle is the missing licence statement.
_ENGLISH_OPT_IN_HINT = ("set CTS_TRILINGUAL_ENGLISH_OPEN=1 if the owner declares the English open (it never opens a "
                        "source under a quarantine folder)")


def english_refusal(found: Mapping[str, Any], quarantined: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """Why an open-licence run cannot write any English report (None when at least one source is open).  The
    reason is stated: a quarantine folder (``exports.distribution_for_path``) and / or no stated licence; the
    owner's opt-in (``CTS_TRILINGUAL_ENGLISH_OPEN``) is offered whenever a source has no other obstacle."""
    if not found:
        return None
    if any(eb.distribution == DISTRIBUTION_OPEN for eb in found.values()):
        return None
    quarantined = quarantined or {}
    reasons = english_withheld_reasons(found, quarantined)
    local = "Pass --include-local-only with an --out folder OUTSIDE the repository for a local report"
    if all(slug in quarantined for slug in found):
        return ("the Saints English source is local_only: %s; its fidelity reports are not written to open-licence "
                "output.  %s." % ("; ".join(reasons), local))
    if any(slug in quarantined for slug in found):
        return ("the Saints English sources are local_only (%s), so their fidelity reports are not written to "
                "open-licence output.  %s, or, for the sources without a licence statement, %s."
                % ("; ".join(reasons), local, _ENGLISH_OPT_IN_HINT))
    return ("the Saints English source carries no stated licence (distribution local_only), so its fidelity "
            "reports are not written to open-licence output.  %s, or %s." % (local, _ENGLISH_OPT_IN_HINT))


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
    withheld_slugs: List[str] = []
    for slug in sorted(found, key=lambda s: book_info(s).order):
        eb = found[slug]
        if run.open_only and eb.distribution != DISTRIBUTION_OPEN:
            withheld += 1
            withheld_slugs.append(slug)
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
        info["withheld"] = ("local-only English source(s) not written to open-licence output (%s); run with "
                            "--include-local-only for a local report"
                            % "; ".join(english_withheld_reasons(found, run.english_quarantined, withheld_slugs)))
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
    section = dict(stats)
    # what the Targum folder left out, for the run summary (keys present only when there is something to say):
    # the licence-manifest problem lines fit for the mode (open: ``registry.licence_manifest_problems`` with
    # open_only -- no row path, key name or sub-folder) and a count of unreadable files
    from .versions.registry import licence_manifest_problem_lines
    problems = licence_manifest_problem_lines((reg.inputs or {}).get("targum_dir") or {}, run.open_only) \
        if reg is not None else []
    if problems:
        section["licence_manifest_problems"] = problems
    if run.targum_left_out:
        section["targum_files_left_out"] = run.targum_left_out
    RP.write_section(run.writer, "versions", section, inputs=inputs, parameters={"open_only": run.open_only})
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
    run.check_cache_dir()                  # refusals before anything in --out changes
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
    run.check_cache_dir()                  # refusals before anything in --out changes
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
    run.check_cache_dir()                  # refusals before anything in --out changes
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
        # ASCII JSON (\uXXXX escapes, surrogate pairs for supplementary characters): any console encoding takes
        # it and it parses to the same text everywhere.  ``invalid_manifests``: the licence manifests of the Targum
        # folder that cannot be used (every record below their folder is local_only), in both modes -- the console
        # only, never an output file
        _print(json.dumps({"open_only": run.open_only, "records": recs,
                           "invalid_manifests": _invalid_manifest_entries(run._targum_report())},
                          ensure_ascii=True, indent=1))
    else:
        if not recs:
            _print("no version records%s" % (" with an open licence" if run.open_only else ""))
        for r in recs:
            _print("%-28s %-10s %-9s %-11s %-24s %6s verses  %s" % (
                r.get("id"), r.get("classification") or r.get("language"), r.get("distribution"),
                ("tier %s" % r.get("tier")) if r.get("tier") is not None else "", r.get("licence"),
                r.get("verse_count"), r.get("title")))
    if reg is not None and run.open_only:
        hidden = len(reg.records(open_only=False)) - len(reg.records(open_only=True))
        if hidden:
            _print("(%d local-only record(s) not listed; --include-local-only lists them)" % hidden, file=sys.stderr)
            why = _local_only_reason(reg.records(open_only=False))
            if why:
                _print("(most common reason: %s)" % why, file=sys.stderr)
    if reg is None:
        _print("(no versional input given: --hebps-zip / --peshitta-zip / --targum-dir / --tvtms or their "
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
    run.begin_writes()                                # every check passed: take out what the run must not keep
    if sub == "import":                               # the registry's isolation first: nothing else written yet
        written = run._write_version_records(run.writer)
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
    if RP.fs_within(cd, M.repo_root()):
        raise UsageError("--cache-dir must lie outside the repository for downloads (got %s)" % cd.resolve())
    run.check_cache_dir(outside_repo=True)
    from .versions import sword as S
    mods = args.module or list(KNOWN_FETCH_MODULES)
    eng = list(args.english or [])
    slugs: List[str] = []
    if eng:
        from . import english as E
        pinned = sorted((E.pinned_sources().get("books") or {}).keys(), key=lambda s: book_info(s).order)
        slugs = pinned if "all" in eng else [_book_slug(b) for b in eng]
    # the offline lock guards the network: a file already in --cache-dir with its pinned digest is reused
    # without it (as the library does), so the lock refuses only when something must be downloaded
    if _fetch_needs_network(cd, mods, slugs) and S.offline_locked():
        from ..catalog import DATA_DIR
        settings = Path(DATA_DIR) / "settings.json"
        raise UsageError(
            "Strict Offline Mode is LOCKED: the Studio settings file %s %s, and the Studio reads that as locked.  "
            "To fetch, unlock Strict Offline Mode in the Studio settings, or set \"offline_locked\": false in that "
            "file (a JSON object; the folder is CTS_DATA_DIR, default <studio>/data).  Nothing was downloaded."
            % (settings, "does not exist" if not settings.exists() else
               "does not set \"offline_locked\": false"))
    try:
        cd.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise UsageError("--cache-dir %s cannot be created (%s)" % (cd, type(exc).__name__))
    for m in mods:
        p = _fetch_one("module %s" % m, lambda: S.fetch_known_module(m, cd, allow_network=True))
        _print("%s: %s (sha256 %s)" % (m, p, M.sha256_file(p)))
    if slugs:
        from . import english as E
        for slug in slugs:
            p = _fetch_one("Saints English %s" % slug,
                           lambda: E.fetch_english(slug, cd / "english", allow_network=True))
            _print("english %s: %s" % (slug, p))
        _print("(set %s=%s to use them)" % (ENV_ENGLISH_DIR, cd / "english"), file=sys.stderr)
    return EXIT_OK


def _fetch_needs_network(cache_dir: Path, modules: Sequence[str], english_slugs: Sequence[str]) -> bool:
    """True unless every requested file is already in ``cache_dir`` with its pinned digest (the module ZIP's
    SHA-256, ``sword.KNOWN_ZIP_SHA256``; the English file's git blob SHA-1): what ``versions fetch`` would
    reuse without any network access."""
    from .versions import sword as S
    for m in modules:
        p = Path(cache_dir) / (m + ".zip")
        if not (p.is_file() and M.sha256_file(p) == S.KNOWN_ZIP_SHA256.get(m.lower())):
            return True
    if english_slugs:
        from . import english as E
        for slug in english_slugs:
            try:
                rec = E.pinned_file(slug, "txt")
                p = Path(cache_dir) / "english" / rec["path"]
                if not (p.is_file() and E.git_blob_sha1(p.read_bytes()) == rec["git_blob_sha1"]):
                    return True
            except (KeyError, OSError, ValueError):
                return True
    return False


def _fetch_one(what: str, fetch: Callable[[], Path]) -> Path:
    """Run one download and map its failures onto the exit codes: a file whose digest differs from the pinned
    one (``sword.ChecksumMismatch`` / the English blob check's ``ValueError``) is refused (``UsageError``, exit
    2; the part file is removed and nothing is kept); a refusal (offline lock, a retired path) stays a
    ``PermissionError`` (exit 2); a network or file-system failure (``urllib.error.URLError``, a timeout, any
    other ``OSError``) means the input could not be obtained (``MissingInput``, exit 3).  Never a traceback."""
    import http.client
    from .versions import sword as S
    try:
        return fetch()
    except PermissionError:
        raise
    except S.ChecksumMismatch as exc:
        raise UsageError("%s: the download does not match the pinned SHA-256 and was not kept (%s); the upstream "
                         "file changed -- the pin must be reviewed before it can be used" % (what, exc))
    except ValueError as exc:
        raise UsageError("%s: the download was refused (%s); nothing was kept" % (what, exc))
    except (OSError, http.client.HTTPException) as exc:   # URLError, a timeout, a cut-off transfer, disk errors
        reason = getattr(exc, "reason", None) or exc
        raise MissingInput("%s could not be downloaded (%s: %s); nothing was kept -- check the network and run "
                           "again" % (what, type(exc).__name__, reason))


def cmd_bridge(run: Run) -> int:
    if run.paths.get("out") is None and run.paths.get("cache_dir") is None:
        raise UsageError("bridge build: give --cache-dir (caches) and / or --out (summary and links)")
    run.reader(), run.pack()
    run.check_cache_dir()                  # refusals before anything in --out changes
    started = M.utc_now()
    if run.paths.get("out") is not None:
        run.make_writer(["bridge", "bridge-links"])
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
    run.check_cache_dir()                  # every up-front refusal before anything in --out changes
    run.make_writer(claims, check=run.claim_export)    # the records export too, when the folder holds one
    run.context()                          # bridge, lemmatizer, registry: loaded before the first write
    run.begin_writes()
    if run._rewrite_export:                # the registry's isolation first, as in ``versions import``
        written = run._write_version_records(run.writer)
        run.log("all: %d file(s) under %s (records, index, export marker)" % (len(written), RP.VERSION_RECORDS_DIR))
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

def _failure(exc: BaseException) -> Tuple[str, int]:
    """The message prefix and exit code of an exception ``main`` reports (no traceback): refusals and usage
    errors exit 2, a missing input exits 3, and any other ``OSError`` -- a full disk, a file held open by another
    program, a lost network drive -- exits 2 as a run that stopped."""
    from .versions.registry import ExportIsolationError
    if isinstance(exc, UsageError):
        return "error: %s" % exc, EXIT_USAGE
    if isinstance(exc, (RP.OutputRefused, ExportIsolationError, PermissionError)):
        return "refused: %s" % exc, EXIT_USAGE
    if isinstance(exc, (NotADirectoryError, IsADirectoryError)):
        # backstop: a path the run would write through or over is not what it must be (checked up front for
        # --out / --cache-dir; this catches the rest without a traceback)
        return "refused: %s (%s)" % (exc, type(exc).__name__), EXIT_USAGE
    if isinstance(exc, (MissingInput, FileNotFoundError)):
        return "missing input: %s" % exc, EXIT_MISSING
    return "error: the run stopped: %s (%s)" % (exc, type(exc).__name__), EXIT_USAGE


def main(argv: Optional[Sequence[str]] = None, prog: Optional[str] = None) -> int:
    """Run one command; return the exit code (0 ok, 2 usage / refused / a run that stopped, 3 missing input).

    A run that fails after it began writing (``Run.begin_writes``) deletes nothing: ``Run.mark_incomplete`` puts
    the folder back as it was when nothing changed, else marks it incomplete (the files written so far listed
    with their sha256, ``last_run_complete`` false, the journal naming the scopes it was rewriting); the one-line
    message says which, and which rerun completes it."""
    from .versions.registry import ExportIsolationError
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser(prog)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:              # argparse: --help (0) or a usage error (2)
        code = exc.code
        return int(code) if isinstance(code, int) else (EXIT_OK if code is None else EXIT_USAGE)
    run = Run(args, argv)
    from .versions import registry as _R
    if run.paths.get("tvtms") is None and _R.tvtms_source() != "vendored":
        _R.use_tvtms(None)       # a run without --tvtms uses the vendored tables (never an earlier in-process choice)
    code: Optional[int] = None
    try:
        if getattr(args, "no_tvtms_opinion", False) and getattr(args, "tvtms_opinion", False):
            raise UsageError("give --no-tvtms-opinion or --tvtms-opinion (a no-op alias of the default), not both")
        run.check_given_paths()
        run.check_tvtms_rights()
        if run.include_local_only and args.command != "versions":
            out = run.paths.get("out")
            if out is None:
                raise UsageError("--include-local-only needs --out (a folder outside the repository)")
        code = COMMANDS[args.command](run)
        return code
    except (UsageError, RP.OutputRefused, ExportIsolationError, MissingInput, OSError) as exc:
        msg, code = _failure(exc)
        tail = run.mark_incomplete()
        _print("%s%s" % (msg, ("; " + tail) if tail else ""), file=sys.stderr)
        return code
    finally:
        if code is None:                   # anything else (a bug, an interrupt): the traceback follows
            run.mark_incomplete()


#: the files a run into a folder holding earlier output is about to write, one JSON line each (``{"path", "scope"}``),
#: appended before each write and removed when the run finished: what a run killed outright (SIGKILL, power
#: loss: no ``mark_incomplete``) left changed or unlisted.  A top-level dotfile: not a product file.
PENDING_REL = ".trilingual-pending.jsonl"


def _journal_in(out: Path) -> Optional[Dict[str, Any]]:
    """The journal (or run claims) in ``out``'s ``manifest.json`` when it names its scopes; None when none can be
    read."""
    import json
    import stat as _stat
    p = out / RP.MANIFEST_NAME
    try:
        if not _stat.S_ISREG(os.lstat(p).st_mode):
            return None
        obj = json.loads(p.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError):
        return None
    j = (obj.get(JOURNAL_KEY) or obj.get(RUN_CLAIMS_KEY)) if isinstance(obj, dict) else None
    if isinstance(j, dict) and isinstance(j.get("claims"), list) and all(isinstance(c, str) for c in j["claims"]):
        return dict(j)
    return None


def _journal_claims_in(out: Path) -> Optional[List[str]]:
    """The scopes the journal (or run claims) in ``out``'s ``manifest.json`` names; None when none can be read."""
    j = _journal_in(out)
    return list(j["claims"]) if j is not None else None


def _pending_in(out: Path) -> Dict[str, str]:
    """{path: scope} of the pending log (``PENDING_REL``) of ``out``; a line that cannot be read (the last one, cut
    short by the kill) is skipped, and a path logged under two scopes is left out (fail closed: it is refused)."""
    import json
    import stat as _stat
    p = out / PENDING_REL
    try:
        if not _stat.S_ISREG(os.lstat(p).st_mode):
            return {}
        data = p.read_bytes()
    except OSError:
        return {}
    found: Dict[str, str] = {}
    bad: Set[str] = set()
    for line in data.splitlines():
        try:
            e = json.loads(line.decode("utf-8"))
        except ValueError:
            continue
        if not (isinstance(e, dict) and isinstance(e.get("path"), str) and isinstance(e.get("scope"), str)):
            continue
        if found.get(e["path"], e["scope"]) != e["scope"]:
            bad.add(e["path"])
        found[e["path"]] = e["scope"]
    return {k: v for k, v in found.items() if k not in bad}


class _Writer(RP.ReportWriter):
    """The run's ``ReportWriter``: right before its first write it calls ``before_first_write``
    (``Run.begin_writes``: journal, run marker marked incomplete, take-out), so no file is written before that by
    construction; and it remembers the file and scope of the write in progress (``attempt``), so a write that
    fails half way is listed under its scope (``Run.mark_incomplete``).

    A run killed outright (SIGKILL, power loss) never reaches ``mark_incomplete``: the files it was writing are
    changed or unlisted, which ``ReportWriter.begin`` refuses.  So in a folder holding earlier output every write
    is first logged (``PENDING_REL``), and ``begin`` accepts a changed or unlisted product file only when the log
    names it under the scope the run marker lists it in (if it does), the run marker says the last run did not
    finish, and that scope is claimed both by the journal of that run and by this run (the summary and the record
    ledger: scope ``run``, which every run rewrites): such a file is a *suspect* -- never read or vouched for
    (``Run._scan_scopes`` counts it as missing, ``Run._read_ledger`` as unusable), rewritten by this run, or
    removed as stale (its scope is claimed) when it does not rewrite it.  Any other changed or unlisted file is
    refused as before.  A logged scope may cover the listed one (``compare:psalms`` over ``compare:psalms:9``: a
    whole-book rerun over chapter output), never the run's own scope.  The records export (``versions/records``,
    written by the registry): ``Run`` logs every file the registry may write or remove there under
    ``versions-records`` before the registry touches it (``Run._log_export_writes``), it is accepted when this run
    rewrites the export (``export_claim``) or completes a take-out of it (``takeout``), and the run marker is
    written again after the registry's writes (``Run._export_written``), so a kill between two of its writes is
    completed by the same command.  Not covered: a write cut short inside a file (power loss), and a folder that
    had no run marker yet."""

    before_first_write: Optional[Callable[[], None]] = None
    attempt: Optional[Tuple[str, str]] = None
    suspects: FrozenSet[str] = frozenset()

    def __init__(self, *args: Any, export_claim: bool = False, takeout: bool = False, rerun: Optional[str] = None,
                 identity: Optional[Mapping[str, Any]] = None, **kw: Any) -> None:
        #: this run rewrites the records export when the folder holds one (``Run.claim_export``: an open ``all``
        #: given versional inputs; ``versions import`` claims it outright) -- its claim is made after ``begin``
        self.export_claim = bool(export_claim)
        #: an open take-out (``all``, ``versions list --out``): it completes an interrupted take-out of the records
        #: export (``Run._resumes_withdraw``)
        self.takeout = bool(takeout)
        #: this run's command words (``Run._rerun_words``) and kinds of input and owner opt-ins
        #: (``Run._journal_identity``), for ``_killed_run_hint``
        self.rerun = rerun
        self.identity = dict(identity or {})
        super().__init__(*args, **kw)

    def _suspect_claims(self, claims: Sequence[str], journal: Mapping[str, Any]) -> List[str]:
        """The scopes this run rewrites for ``_pending_suspects``: its claims, and the records export when it will
        claim it after ``begin`` (``export_claim``) or completes the interrupted take-out the journal names."""
        out = list(claims)
        if self.export_claim or (self.takeout and journal.get("export") == "withdraw"):
            out.append("versions-records")
        return out

    def _pending_suspects(self, claims: Sequence[str]) -> Dict[str, str]:
        """{path: scope} of the changed or unlisted product files a killed run left (see the class docstring)."""
        import stat as _stat
        out = self.out
        try:
            marker = RP.read_run_marker(out)
        except Exception:                    # ``begin`` refuses it with its own message
            return {}
        if not marker or marker.get("last_run_complete") is not False or marker.get("mode") != self.mode:
            return {}
        jdict = _journal_in(out)
        journal = list(jdict["claims"]) if jdict else None
        logged = _pending_in(out)
        if not journal or not logged:
            return {}
        claims = self._suspect_claims(claims, jdict or {})
        listed = {e["path"]: e for e in marker.get("files") or [] if isinstance(e, dict)
                  and isinstance(e.get("path"), str)}
        found: Dict[str, str] = {}
        for rel, scope in logged.items():
            if RP.unsafe_marker_path(rel) is not None or not RP.is_product_rel(rel) or rel == RP.MANIFEST_NAME:
                continue
            if scope == RP.SCOPE_RUN:
                if rel not in (RP.SUMMARY_NAME, LEDGER_REL):
                    continue
            elif not (RP.scope_matches(scope, journal) and RP.scope_matches(scope, list(claims))):
                continue
            e = listed.get(rel)
            ls = str(e.get("scope") or "") if e is not None else scope
            if ls != scope and (RP.SCOPE_RUN in (ls, scope) or not (
                    RP.scope_matches(ls, journal) and RP.scope_matches(ls, list(claims)))):
                # listed under another scope (a chapter file a whole-book run was rewriting: listed under
                # compare:psalms:9, logged under compare:psalms) -- accepted only when that listed scope too is
                # claimed by both the killed run and this one
                continue
            p = out / rel
            try:
                if not _stat.S_ISREG(os.lstat(p).st_mode) or not self._listed_inside(rel):
                    continue
                if e is not None and (not e.get("sha256") or RP.digest_matches(p, e["sha256"])):
                    continue                 # unchanged: nothing to accept
            except OSError:
                continue
            found[rel] = scope
        return found

    def _killed_run_hint(self) -> Optional[str]:
        """For a refusal of changed or unlisted files: when the last run into the folder was stopped outright while
        writing (run marker ``last_run_complete`` false, a pending log naming files), the command that completes it --
        the same command, which claims the same scopes -- else None."""
        try:
            marker = RP.read_run_marker(self.out)
        except Exception:
            return None
        if not marker or marker.get("last_run_complete") is not False or not _pending_in(self.out):
            return None
        j = _journal_in(self.out) or {}
        rerun = j.get("rerun") if isinstance(j.get("rerun"), str) else None
        if rerun is not None and rerun == self.rerun:
            return None                      # this run is that command: a file changed after the stop
        as_run = _spell_stopped_run(j, self.identity)
        return ("the last run into this folder%s was stopped before it finished (no clean failure path: power loss, "
                "a killed process) while it was writing files its pending log %s names; only a run that rewrites the "
                "same scopes accepts them: rerun %s to complete it; any other run refuses those files"
                % (" (`%s`)" % rerun if rerun else "", PENDING_REL,
                   "it exactly as it was run, %s," % as_run if as_run else
                   "`%s` with the inputs and owner opt-ins it was given" % rerun if rerun else
                   "the command that stopped with the inputs and owner opt-ins it was given"))

    def _checked_begin(self, claims: List[str]) -> None:
        try:
            super().begin(claims)
        except RP.OutputRefused as exc:
            hint = self._killed_run_hint() if "changed since" in str(exc) or "does not list" in str(exc) else None
            if hint is None:
                raise
            raise RP.OutputRefused("%s.  Note: %s" % (str(exc).rstrip("."), hint)) from None

    def begin(self, claims: Iterable[str] = ()) -> None:
        if self._begun:
            return super().begin(claims)
        claims = list(claims)
        self._pending_file()                 # a link or folder in its place is refused before anything is written
        found = self._pending_suspects(claims)
        if not found:
            return self._checked_begin(claims)
        out = self.out
        pf, dm = RP.product_files, RP.digest_matches

        def product_files(root: Any) -> List[str]:
            return [r for r in pf(root) if not (Path(root) == out and r in found)]

        def digest_matches(path: Any, sha: str) -> bool:
            try:
                rel = Path(path).relative_to(out).as_posix()
            except ValueError:
                rel = None
            return rel in found or dm(path, sha)
        RP.product_files, RP.digest_matches = product_files, digest_matches
        try:
            self._checked_begin(claims)
        finally:
            RP.product_files, RP.digest_matches = pf, dm
        self.suspects = frozenset(found)
        for rel, scope in sorted(found.items()):
            if rel == LEDGER_REL and rel not in self.previous:
                continue                     # read as no ledger; ``write_bytes`` overwrites it
            e = dict(self.previous.get(rel) or {"path": rel, "scope": scope, "kind": "unfinished"})
            e["sha256"] = RP.sha256_file(out / rel)       # removable as stale when this run does not rewrite it
            self.previous[rel] = e

    def _pending_file(self, mode: str = "") -> Any:
        """The pending log (``PENDING_REL``) opened for writing (``mode`` "ab" or "wb"; "" only checks it), never
        through a link: a name there that is not a regular file is refused (``OutputRefused``, exit 2), and the
        file is opened without following a link (``O_NOFOLLOW`` where the system has it)."""
        import stat as _stat
        p = self.out / PENDING_REL
        try:
            if not _stat.S_ISREG(os.lstat(p).st_mode):
                raise RP.OutputRefused("%s holds %s, which is not a regular file (a link or a folder?): this run does "
                                       "not write through it -- remove it, or use a fresh --out (nothing was written)"
                                       % (self.out, PENDING_REL))
        except (FileNotFoundError, NotADirectoryError):
            pass
        if not mode:
            return None
        flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if mode == "ab" else os.O_TRUNC) \
            | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        return os.fdopen(os.open(str(p), flags, 0o644), "wb" if mode == "wb" else "ab")

    def log_pending(self, rel: str, scope: str) -> None:
        """Append ``rel`` (under ``scope``) to the pending log, in a folder holding earlier output."""
        import json
        if self.previous_marker is None:
            return
        line = json.dumps({"path": rel, "scope": scope}, sort_keys=True).encode("utf-8") + b"\n"
        with self._pending_file("ab") as f:
            f.write(line)

    def reset_pending(self) -> None:
        """Start this run's pending log (``Run.begin_writes``, after the run marker says incomplete): the suspects
        an earlier killed run left that this run has not rewritten yet stay logged."""
        import json
        if self.previous_marker is None:
            return
        lines = [json.dumps({"path": rel, "scope": str((self.previous.get(rel) or {}).get("scope") or RP.SCOPE_RUN)},
                            sort_keys=True) for rel in sorted(self.suspects) if rel not in self.written]
        with self._pending_file("wb") as f:
            f.write("".join(x + "\n" for x in lines).encode("utf-8"))

    def end_pending(self) -> None:
        """The run finished (run marker ``last_run_complete`` true): its pending log goes."""
        try:
            (self.out / PENDING_REL).unlink()
        except OSError:
            pass

    def write_bytes(self, rel: str, data: bytes, kind: str) -> Path:
        hook, self.before_first_write = self.before_first_write, None
        if hook is not None:
            hook()
        rel = Path(rel).as_posix()
        self.attempt = (rel, self.scope)
        self.log_pending(rel, self.scope)
        if rel in self.suspects and rel not in self.previous and rel not in self.written:
            self.previous[rel] = {"path": rel, "scope": self.scope, "kind": "unfinished",
                                  "sha256": RP.sha256_file(self.out / rel)}
        return super().write_bytes(rel, data, kind)


__all__ = ["EXIT_OK", "EXIT_USAGE", "EXIT_MISSING", "ENV_FALLBACKS", "UsageError", "MissingInput",
           "build_parser", "parse_chapters", "select_books", "Run", "main"]
