# Direct local Codex review — 17 November 2026

The user authorized direct work in Saints Studio without its API connection. Studio is now configured with `provider_id: textual_analysis`, `offline_locked: true`, and `claude_review: false`. Its stored credentials and other configuration fields were preserved. The earlier settings, database, and Matthew exports were backed up under `data/backups/direct-offline-20261117T131456Z/`.

Matthew 1 was regenerated with the local engine while socket connection methods were blocked. No network connections or API requests were attempted. All 25 verse records were exported; that is a processing count, not a claim that every textual decision has been independently verified. Existing human locks were preserved.

Direct inspection covered:

- **Matthew 1:18:** Sinaiticus's first-hand `μνησστευθισησ` is retained in the witness evidence and correctly explained in the spelling log. The Christ/Jesus order, `γένεσις`/`γέννησις`, and presence/absence of `γάρ` remain three substantive units.
- **Matthew 1:25:** The shorter `υἱόν` and longer Byzantine/TR wording remain visible with their supporting sources. Vaticanus's omission of `οὗ` is represented separately. These observations concern the loaded transcriptions, not a certification of historical originality.

The [local evidence snapshot](LOCAL-CODEX-REVIEW-2026-11-17.json) contains the inspected verses, witness readings, apparatus, and run details. The desktop window was opened and inspected directly. It was left on Matthew 1:18 in the Witness Matrix & Disregarded Noise view, showing the combined single/double-consonant and ι/ει spelling explanation. The toolbar showed Textual Analysis Brain and Strict Offline Lock enabled.

This establishes the direct workflow: Codex reviews and edits through the active chat using local files, the engine, and desktop controls. Studio's offline engine can operate on its own; Codex is not installed as an unattended local model. The separate OpenAI API reviewer remains available if explicitly selected and unlocked later, after its account-credit issue is resolved.
