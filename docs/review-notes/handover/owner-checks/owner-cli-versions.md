# Owner checks for cli-versions (all mandatory), as the owner reported them

## 1. cp1252 console / JSON / LF (owner's native-Windows prototype on 2bebbc3, scratch only)
"A local scratch prototype on 2bebbc3 fixes the native Windows reproduction without changing process-wide stream
settings. The human-output helper encodes with the destination stream encoding and backslashreplace, then prints. JSON
stdout uses json.dumps(ensure_ascii=True) so even supplementary Unicode round-trips as valid JSON under cp1252. The three
registry record/index/marker Path.write_text calls use newline="\n". Both the actual cp1252 human/JSON subprocess tests
with Hebrew plus a supplementary character and the raw LF byte check passed, along with 13 renderer/exit-code tests."
Check on Linux (simulate cp1252 with a child process PYTHONIOENCODING=cp1252, and with io.TextIOWrapper(...,
encoding='cp1252', errors='strict')): human output and `--json` output with Hebrew plus a supplementary-plane character
neither crash nor print mojibake; the JSON parses and round-trips; process-wide stream settings are not changed; record,
index and marker files are written with LF bytes only (raw byte check), also when os.linesep is CR LF.

## 2. Legacy CRLF versions export (owner's native-Windows fixture; the owner retests it at the integrated SHA)
"A legacy CRLF versions export can be rewritten as LF: its unchanged stale record is removed by its raw-file digest,
unrelated notes stay byte-for-byte, and surviving record/index/marker digests all match."
Check on Linux: build a versions export, convert every record / index / marker file to CR LF (a legacy export), add an
unrelated notes file, then re-run the export so that one record has become stale. Expect: the stale record (unchanged
apart from CR LF) is removed; the notes file is byte-for-byte unchanged; every surviving record, the index and the marker
are LF and their recorded digests match the files.

## 3. Byte-for-byte snapshot fixture with the original versional input absent (owner's native-Windows fixture; MANDATORY
##    for the round-4 gate; the owner runs it at the gated SHA alongside the complete isolated Windows suite)
"I prepared a disposable byte-for-byte snapshot fixture with 168 initial open products, using the pinned Vulgate Hebraica
CrossWire input and generated Psalms comparisons. Public 2bebbc3 exits 0 and rewrites 6 products for versions list --out
and 160 for all --out when the original versional source is omitted. The plain list without --out still works. The next
SHA fixture will require both write commands to refuse with the original input absent and leave every one of the 168
products byte-for-byte unchanged."
Check on Linux (same shape): in a fresh folder F, produce open output from the pinned Vulgate_HebPs CrossWire ZIP with the
owner opt-in that makes it open (--hebps-zip $CTS_TRILINGUAL_HEBPS_ZIP --accept-crosswire-pd-label): Psalms comparisons
(e.g. compare --book psalms, or several chapters) plus `versions list --out F` / `versions import`, so that F holds version
records and comparison products. Record sha256 of EVERY file in F (run marker included). Then, with the original input
absent (no --hebps-zip and no CTS_TRILINGUAL_HEBPS_ZIP; keep everything else the same), run:
  (a) `versions list --out F` -> must REFUSE (non-zero exit, exit 2 by the CLI's convention for refusals), write nothing,
      and leave every file in F byte-for-byte unchanged (same file set, same sha256);
  (b) `all --out F` (same book scope) -> same: refuse, nothing written, every file unchanged;
  (c) plain `versions list` (no --out) -> still works (exit 0) and prints the listing.
The refusal must name the missing input and offer the NON-destructive step first (give the same versional inputs and
opt-ins again); any destructive take-out may only be offered as an explicit, separately named choice. Also run the
round-3 verifier's major repro (a folder with compare + versions import, then `versions list --out` / `all` with no
inputs): every file unchanged. Keep take-out working where the run DOES load the input and the record is no longer open
(opt-in withdrawn, quarantined / excluded, local_only): those cases are the round-2 blocker and must stay closed.
Main-session note: at 2bebbc3 the owner saw exit 0 with 6 / 160 rewritten products; at cli-versions sp-r3 (44133015) a
verifier saw `versions list --out` with no inputs delete 53 of 61 files (round-3 major). Both are failures of this check.
