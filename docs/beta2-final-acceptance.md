# Beta.2 final acceptance record

Acceptance date: 2026-12-02. Tested release: [v1.0.0-beta.2](https://github.com/Boxzhi/Nexora/releases/tag/v1.0.0-beta.2).
Immutable release baseline: `4907d457dafc47c026cac1f0d1e5d4d1dad232e5`.
[Final validation CI #46849250745](https://github.com/Boxzhi/Nexora/actions/runs/46849250745);
[publish workflow #46849769718](https://github.com/Boxzhi/Nexora/actions/runs/46849769718).
Both succeeded. The release remains a pre-release.

## Automated evidence

| Check | Result |
| --- | --- |
| Python | 748/748 |
| JavaScript | 16/16 |
| Simulated Native execution | 441/441 (2 hidden) |
| Numeric menu scenes | 149/149 |
| Natural-language scenes | 149/149 |
| HACS and Hassfest | Passed |

443 registered capabilities and 150 designed scenes. HA Core minimum 2026.11.3.
The automation suite is not a substitute for a real installation test.

## Live acceptance

Maintainer-supplied console reports and actual message-channel screenshots from one HA OS installation, Core 2026.11.3. Results summarized here without publishing household identifiers, account names, balances, device IDs, raw diagnostics or screenshots.

| Stage | Result |
| --- | --- |
| Installation and startup | 16/16 |
| Configuration, binding and history source selectors | 16/16 |
| Follow-up regression | 29/29 |
| Numeric/natural scene and alias traversal | 302/302 |
| Native, AI and guard | 18/18 |
| Restart persistence and performance | 35/35 |
| Actual WeChat channel | 12/12 |

416 browser/backend checks plus 12 message-channel checks: 428/428.
These are check instances, not unique capabilities or independent installations.
The full traversal sent 590 requests including menu navigation, with 149 numeric
scenes, 149 matching natural-language scenes and four targeted aliases. Version
and execution gates passed. Value and visibility review remain distinct from
execution evidence. The visible scene counts were 65 utilities, 37 lights,
24 appliances and 23 home-state scenes. One designed scene was not visible.

The two formerly failing date/account refinements and four annual electricity
noun queries all returned the intended Native capability. The missing monthly
bill remained a data gap, not a zero amount; follow-up context survived it.
Numeric and natural queries matched their expected capabilities and parameters.
Prior-period coverage gaps and device availability limits were reported rather
than synthesized. The 29-case script did not use fixed numeric assertions;
maintainer review compared returned values to the previous baseline.

Restart: one loaded entry and agent; 83 binding groups (82 bound and one
excluded); original account labels, fallback agent and history selectors
retained; 443 registered, 411 visible, 9 temporary, 23 hidden after mapping.
Request statistics and recognizer index reset, with one index build on first
request. The hidden and temporary counts depend on this installation.

WeChat: 12 displayed replies matched expected behavior; diagnostic deltas
after the 17-request restart probe showed 12 additional complete requests,
six utility Native executions, one home Native execution, three menu replies,
one guard and one AI response. These are aggregate cross-checks, not
per-message trace records. Single-channel sequential continuity was tested;
this does not prove isolation across every external connector or sender.

## Performance reference (not an SLA)

| Metric | Observed |
| --- | --- |
| Cold request, browser / backend | 701 / 659 ms |
| One-time recognition index build | 542 ms |
| Five warm balance queries, browser average / max | 159.2 / 213 ms |
| Other 16 restart-probe backend requests, average | 104.4 ms |
| Historical reads, observed average | 2–4 ms |
| 11 WeChat local requests, backend mean (delta) | 99.7 ms |
| WeChat AI backend request / delegated time | 9448 / 9346 ms |

A 12624 ms browser-side outlier in the full traversal was not reflected in
the recorded backend timings (637 requests, max 681 ms before AI tests).
Five repeated summary queries averaged 151.4 ms, max 216 ms. The outlier was
not reproduced; root cause remains unknown. Do not claim transport resolution
or add caching based on this observation. AI latency depends on the delegated
agent. No backend failure was recorded in the supplied acceptance reports.

## Disposition

Beta.2 passed the planned maintainer acceptance, including the actual message
channel; no blocking regression was found. Retain existing pre-release status,
tag and code. This record does not assert universal device compatibility,
a completed security audit, permission isolation beyond the current design,
or verification of every possible natural-language phrase. Missing data,
unsupported devices, and external transport limitations remain explicit.
Use the verified release SHA as the RC.1 baseline.
