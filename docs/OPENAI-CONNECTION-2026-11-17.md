# OpenAI connection diagnosis — 17 November 2026

**The live reviewer is blocked by exhausted API credits.** The saved key is present, the OpenAI provider is selected, Strict Offline Lock is off, and the requested model is `gpt-6-astra` with effort `high`.

Two direct checks used the Studio's saved key without printing or copying it:

| Check | Result |
| --- | --- |
| `GET /v1/models/gpt-6-astra` | HTTP 200; the key can access the selected model. |
| Minimal `POST /v1/responses`, requesting only an OK response with a 128-token output limit and `store: false` | HTTP 429; `error.type = insufficient_quota`, `error.code = credit_balance_exhausted`. |

The failure occurs even with a tiny request. It is an account-credit problem, not evidence of excessive review batch size or a rejected key. No model review was completed, and no further live requests were made after the user chose to handle billing later.

## Software correction

The old transport discarded the structured API error and reduced all HTTP 429 responses to “rate limit or API quota reached.” It now reads a bounded error response and maps recognized codes to fixed, safe messages. It distinguishes exhausted credits, organization/project limits, and temporary request/token throttling. Unknown server text, credentials, and account identifiers are never copied into messages or exported findings.

HTTP status and recognized error code are recorded in failed review findings. A billing/access/429 failure stops the remaining batches of that chapter. Each unsent batch is explicitly marked `request_sent: false`; completed earlier batches remain intact. The deterministic text and confidence are preserved.

Sixteen OpenAI-focused tests pass, including code classification, malformed/unknown errors, secret-safe messages, stopping later batches, preserving earlier reviews, Offline Lock, accepted/rejected choices, settings, exports, and human locks.

The complete sandboxed suite passed **101 tests in 26.485 seconds** with `python -m unittest discover -s tests -v`. No collation algorithms, credentials, or saved chapter data were changed by this connection fix. Whitespace checks passed for the changed files.

## Resuming live reviews

Restore or activate API credits for the organization that owns the saved key in [OpenAI API Billing](https://platform.openai.com/settings/organization/billing/). Eligible Pro/Business accounts may be able to claim an [API credit benefit](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions); an eligible subscription alone does not establish that the grant has been activated for this organization. The diagnosis does not establish whether this account qualifies.

OpenAI documents that [`credit_balance_exhausted` requires restoring credits](https://help.openai.com/en/articles/6614457-troubleshooting-api-usage-and-spend-limits); retrying cannot resolve it. No credits were purchased, spend limits changed, credentials replaced, or billing settings modified during this work.

After the balance is available, restart Saints Studio to load the updated code. Select OpenAI Review Brain with Offline Lock off and re-collate the desired chapter. A saved chapter is not reviewed merely by selecting the provider. Inspect the resulting OpenAI review annotations and flags; the reviewer remains advisory.
