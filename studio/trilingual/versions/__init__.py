"""Versional witnesses for the trilingual comparison layer (displayed, never voting).

* ``sword``               SWORD zText / rawText reader (CrossWire ``Vulgate_HebPs``, ``Peshitta``) from a ZIP
                          or a directory, with SHA-256 checks for the known downloads;
* ``sword_versification`` KJV / Vulg slot tables (factual counts derived from CrossWire JSword, LGPL) and
                          OSIS / naming-tradition -> Studio slug mapping;
* ``tvtms``               STEPBible TVTMS (CC BY 4.0) versification correspondences (KJV, Hebrew, Latin,
                          Greek, Greek2; Studio streams; errata; cross-check against the Studio versification),
                          vendored as a compact derived JSON;
* ``sefaria``             Sefaria version JSON files (Targums), found recursively and recognised by content,
                          one record per file; the owner's LICENCE_MANIFEST.json (kept list) matched by
                          normalised relative path, with provenance and a ``LoadReport`` (coverage); most
                          restrictive licence label wins (file, owner manifest, vendored known-relabels table);
* ``textfabric``          minimal ETCBC Text-Fabric reader (always ``local_only``);
* ``tsv``                 generic ``ref<TAB>text`` importer;
* ``registry``            ``VersionRecord``, the licence gate (``filter_open``), numbering routes,
                          ``lookup_native`` / ``lookup_saints``, ``VersionRegistry.from_paths`` / ``from_env``
                          and ``write_records`` (open / local-only exports isolated by a product marker).
"""

from .registry import (  # noqa: F401
    EXPORT_MARKER,
    ExportIsolationError,
    KNOWN_MODULES,
    NUMBERINGS,
    NativeVerse,
    Override,
    VersionRecord,
    VersionRegistry,
    check_export_target,
    classify_licence,
    filter_open,
    is_local_only,
    load_version,
    load_versions,
    lookup_native,
    use_tvtms,
    lookup_saints,
    saints_index,
    unmapped_native_verses,
    write_records,
)

__all__ = [
    "EXPORT_MARKER", "ExportIsolationError", "KNOWN_MODULES", "NUMBERINGS", "NativeVerse", "Override", "VersionRecord", "VersionRegistry",
    "check_export_target", "classify_licence", "filter_open", "is_local_only", "load_version", "load_versions", "lookup_native",
    "lookup_saints", "saints_index", "unmapped_native_verses", "use_tvtms", "write_records",
]
