# Beta.2 — follow-up and fallback repair

Base: published v1.0.0-beta.1 (8526c61084ba8f63cfa51bbf37f0b97e36a77091).
Live stage 6: 16/22. Explicit period ellipsis leaked to AI and timed out;
the subsequent account follow-up lacked context. Four annual noun queries
were unmatched (two guard, two AI). SGCC annual and monthly source values
matched the previous scene results. No native calculation change required.

## Phase 1 — explicit period ellipsis

Reuse the existing typed calendar parser and registered planner. An explicit
date-only question ending in 呢 may replace the period of a completed single
utility usage/cost query. Keep the account and metric; invalid/future dates
and unsupported metrics remain local. Without context, date-only ellipsis
is a missing-context boundary, never an AI request. Full questions/news
remain independent. Tests include actual independent agent account switching,
invalid periods and isolated conversations. CI pending. Do not release until
remaining phases and fixed-SHA validation are complete.

## Phase 2 — account, metric and period inheritance

Phase 1 CI #46842606309 passed 736 Python, 13 JS, 441 Native,
149+149 scenes, HACS and Hassfest. Preserve exact request-local account
alias switching. Add finite contextual metric refinements with explicit
那/那么 and 呢 markers, optionally a new date, and relative-period
follow-ups after a registered historical query. Keep the current account
unless the existing explicit account switch is invoked; no simultaneous
account-name-plus-date ellipsis is added by this phase. Validate the same
registered planner and reject cross-utility metrics, unsupported daily
costs, invalid/future dates, and stale relative anchors. Explicit newly
requested dates are anchored to the current turn. Contextless prefixed
refinements remain local. Full independent questions and general AI
conversation retain existing paths. CI pending.

## Phase 3 — utility noun alias audit

Phase 2 CI #46844368912 passed 739 Python, 13 JS, 441 Native,
149+149 scenes, HACS and Hassfest. Audit the utility catalog's current
supplier totals, formal yearly bill accumulation, latest bill, account
balance/debt, payment amount/count, and prior payment contracts. Add
a shared finite noun alias table to the legacy semantic index and the
registered Native recognizer, using its existing typed signature validation
and request-local account list. The SHA-pinned original grammar, catalogs,
provider computation and scenes remain unchanged. Explicitly keep water/gas
annual formal-bill totals apart from electricity supplier totals and gas
supplier annual usage, and never conflate actual gas payments with billed
fees. New account-prefixed water/gas aliases must reject unsupported secondary
accounts rather than reinterpret them as primary. Add full alias matrix,
collision checks and negative cases. This is a finite reviewed vocabulary,
not unrestricted natural-language coverage. CI pending.

### Phase 3 corrective review

CI #46845069879: 742 Python tests, one failure and one error;
HACS and Hassfest passed. Three repeated dictionary signatures silently
overwrote twelve reviewed nouns. Merge the affected water/gas rows,
validate uniqueness of signature keys and noun strings at construction,
and assert the exact expected inventory (18 distinct signatures, 50
base nouns, 150 expanded phrases, 450 default/alias matrix cases).
Add duplicate rejection tests and report per-query semantic assertion
failures explicitly. No production grammar or calculation changes outside
the alias table. Repeat full CI before phase 4.

## Phase 4 — household fallback boundary

Phase 3 corrective CI #46845794725 passed 743 Python, 13 JS, 441
Native, 149+149 scenes, HACS and Hassfest. Protect full terse noun
queries for actual account metrics (including unregistered annual,
quarterly and rolling ranges), and named device operational-history
metrics. Scope account prefixes to configured and request-local aliases;
do not treat account names as entity identifiers. Preserve general
policy, news, calculation, purchasing and educational queries. No change
to AI permissions, caller admission, native dispatch, or registered
capabilities. Add pure boundary tests and extend actual IndependentAgent
tests with zero-AI-call assertions and valid general delegation.
CI pending. A finite classifier cannot guarantee arbitrary free-form
utterance coverage and does not replace external Agent permissions.

Pre-CI review: support room-plus-device-category readings and retain
how-to viewing/querying instructions as general educational delegation.

## Phase 5 — context lifecycle

Phase 4 CI #46846413800 passed 745 Python, 13 JS, 441 Native,
149+149 scenes, HACS and Hassfest. Both semantic and legacy focus now
detach before profile loading. Legacy focus is restored only by its
current generation after profile validation, never after expiry or
supersession. A profile failure/cancellation consumes old focus instead
of leaving it available for the next request. A preflight rejection
also cancels a pending menu parameter prompt. Preserve intentional
clarifications and existing separate AI conversation TTL/timeout rules.
Add lease, expiry, clarification and actual concurrent Agent regression
tests. No caller admission, Native calculations or persistent settings
changes. CI pending. This is not a comprehensive transport concurrency
proof; final live validation remains required.

## Phase 6 — release candidate and regression package

Phase 5 CI #46847045182 passed 748 Python, 13 JS, 441 Native,
149+149 scenes, HACS and Hassfest. Set the candidate manifest to
1.0.0-beta.2; update README, changelog, full probe report keys and
release/acceptance docs. Add generic configurable live follow-up probe
with exact manifest/version, conversation ID, route and capability checks,
date/account text checks and optional expected text fragments; 29 default
cases, optional ordinary AI query, no control dispatch. Add Node tests for
wrong evidence and wrong version, wire into existing CI without relaxing
checks. Older specialized scripts remain historical. Live validation is
pending; no published tag or main update in phase 6.

Final corrective review: candidate CI #46848635578 passed. Make full_probe.js require the actual installed
manifest before conversation traversal, and test the version mismatch gate.
Use a fictional device in the live control guard test; no intentional AI
query by default (misrouting itself remains a failure). Final candidate
CI is required on the newest commit, not the superseded draft.
