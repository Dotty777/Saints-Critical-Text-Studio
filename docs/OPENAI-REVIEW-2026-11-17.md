# Initial Codex review — 17 November 2026

**Later follow-up:** [Matthew 1:18 verification](TEXT-VERIFICATION-2026-11-17.md) resolves the spelling-classification item. The wider audit remains unfinished after the user narrowed this task while Claude continues editing. The Studio now has a saved OpenAI key; a live request returned HTTP 429, so no API review was completed. The account/key statements below describe the earlier integration check.

Codex added an OpenAI advisory reviewer and began checking the Studio against its local evidence. This audit covers the implementation and five selected verses, not the whole Bible. No live OpenAI API review was performed: neither the environment nor the Studio's local secrets contained an OpenAI key. Existing saved editions, human decisions, active provider, and Offline Lock settings were not changed by this audit. All collation and test writes went to temporary data/output folders.

## Reviewer integration

- Select `openai_review` in the GUI or CLI. It runs the existing Textual Analysis Brain and appends advisory findings. The deterministic wording and scores remain intact.
- OpenAI can choose a listed reading number with verifiable supporting sigla, or abstain. It cannot supply replacement wording, admit quarantined witnesses, or adjudicate whole-verse presence/absence.
- Strict Offline Lock is checked before the review transport and again before HTTP. Requests use the Responses API, strict JSON schema, `store: false`, bounded batches, and a fixed HTTPS endpoint with redirects disabled. No extra packages are needed.
- Invalid, missing, refused, and incomplete answers are recorded. Disagreement, abstention, and incomplete review produce review flags. Successful earlier batches survive a later request failure.
- API output is advisory evidence about the supplied transcriptions, not proof of historical originality. Its subjective confidence is recorded separately. The README's claim that the verse score measured the chance of an entirely correct text was corrected to match the more limited critical-edition-agreement target described in the code.

API contracts were checked against the official [Responses guide](https://developers.openai.com/api/docs/guides/text), [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs), and [GPT-6 Astra model documentation](https://developers.openai.com/api/docs/models/gpt-6-astra). Transport behavior is tested with local doubles; real account access, model availability for this account, and live answer quality remain untested.

## Initial passage inspection

The [evidence snapshot](OPENAI-INITIAL-SAMPLES-2026-11-17.json) contains the loaded witness texts, resulting apparatus, and engine scores. These were generated using the Textual Analysis Brain with network access locked; no manuscript images were inspected. Parallel-passage indexing was not supplied for these small isolated samples, so this inspection does not evaluate the harmonisation index.

| Passage | Observation from the loaded evidence | Review outcome |
| --- | --- | --- |
| Greek Matthew 1:18 | The selected `Ἰησοῦ χριστοῦ` and Vaticanus's reverse order are represented as one transposition. `γένεσις` versus `γέννησις` and the presence/absence of `γάρ` remain distinct units. | The major differences are represented and their supporting sigla match the loaded texts. **Follow-up:** Sinaiticus's `μνησστευθισησ` is labelled a lexical substitution against `μνηστευθείσης`; investigate spelling/transcription classification against the source before changing any rule. No wording was changed. |
| Greek Matthew 1:25 | The selected `υἱόν` is supported by both loaded early manuscript transcriptions and the four modern critical editions; RP/TR carry `τὸν υἱὸν αὐτῆς τὸν πρωτότοκον`. Vaticanus's omission of `οὗ` is separately recorded. | These local attestations and the separation of units check out. The four modern editions are not four independent ancient witnesses; this inspection does not establish which reading is original. |
| Greek John 1:18 | `μονογενὴς θεός` is attested in the loaded Vaticanus/Sinaiticus transcriptions and modern editions; RP/TR have `ὁ μονογενὴς υἱός`. Sinaiticus's omission of `ὁ ὤν` is also retained in the apparatus. | The substantive alternatives are visible and match the loaded evidence. The selected phrase remains a textual decision, not a verdict about how literally to translate it. |
| Hebrew Genesis 8:17 | Output retains MAM's `(הוצא) הַיְצֵ֣א`; the loaded WLC has the ketiv `הוצא`. | The display preserves written/read-form information instead of silently replacing it. No claim is made here about reconstruction before the Masoretic tradition. |
| Latin Genesis 1:9 | Amiatinus reads `factumque`; both Clementine digital copies read `Et factum`. Their combined variant weight is 0.88, not twice 0.88. | One edition counts once. The chosen Amiatinus form is locally attested. The approximately 53% score is explicitly uncalibrated, and the apparatus correctly identifies a two-source policy decision. Additional independent evidence is needed for a stronger conclusion. |

The spelling/classification item in Matthew 1:18 is a review lead, not a demonstrated manuscript error. A parser or normalization change needs a separate regression check before adoption. No original-language collation rule was changed in this integration.

## Verification

The pre-change suite passed all 69 tests, including real-corpus checks. The added tests exercise advisory agreement/disagreement/abstention; Offline Lock; missing credentials; invented witness support; invalid integer indices and confidence; duplicate, missing and cross-batch answers; refusals and incomplete JSON; batch limits and partial failures; request structure and safe errors; settings persistence; licence quarantine; exported review provenance; and human-lock preservation.

Final result: **82 tests passed** (22.646 seconds). The Tk settings form was constructed and its OpenAI fields saved/reloaded successfully in a separate temporary sandbox. CLI help exposes the new provider and per-run network option. Changed Python modules compile, and `git diff --check` reports no whitespace errors. The GUI check was programmatic; visual layout was not inspected.

Run the complete sandboxed suite with:

```powershell
python -m unittest discover -s tests -v
```

To begin live reviews, follow [Enable OpenAI review](../README.md#enable-openai-review). The current work does not schedule unattended reviews or certify the entire corpus.
