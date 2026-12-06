# Review panel records, December 2026 (working records, not owner decisions)

These are the raw results of the review panels that the working ledger
([../2026-12-working-review-ledger.md](../2026-12-working-review-ledger.md)) summarises. Each panel looked at a
question from separate angles ("lenses"), and a final judge or synthesis weighed them. They are recommendations and
measurements, not owner decisions. Where the ledger records a later correction (for example the Matthew 21:29
recount, which the reviewer's engine run refuted), the ledger wins.

- `matthew-22-39-particle/`: whether the Studio's Greek of Matthew 22:39 should include δὲ. Contains the
  documentary, internal-evidence, policy and the two advocate lenses, the judge (`judge.json`) and the
  next-passage pick (Luke 7:27). PR #1 (merge 2dd3b49) has since adopted the omission as the owner's editorial
  decision. The follow-ups (showing the unit as contested; one written rule for Matt 21:29 / 22:39 / 25:22 and
  similar cases) are still open.
- `pr1-verification/`: the independent checks of PR #1 (code, data, parallels, integration with Round C, and
  Matthew 11:10) and their synthesis (`synthesis.json`).
- `translation-qa/`: the translation-QA verifications for Deuteronomy 6 / Matthew 22 and Mark 1 / Mark 7, the base
  findings, and one batch of lens notes.

Paths such as `R/...` or `/tmp/...` inside these files refer to the review session's scratch folder, not to files
in this repository.
