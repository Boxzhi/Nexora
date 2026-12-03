# RC.1 — phase 7D pre-packaging acceptance

Review target: `dfeca90164c529b29cba91b201121c82d76a6113` (35 commits ahead of, zero behind, Beta.2).
Published baseline and main: `4907d457dafc47c026cac1f0d1e5d4d1dad232e5`.
Exact-target validation: [CI #47031173464](https://github.com/Boxzhi/Nexora/actions/runs/47031173464), all jobs successful.
This is offline pre-packaging acceptance, not a versioned RC.1 release or a live HA acceptance.

## Cumulative change review

Compare complete, non-truncated Git trees, not only the GitHub compare file list.
At the review target, 75 file paths differ from the published baseline
(17 added, 6 removed, 52 modified); 31 paths are under the integration
(25 modified, 6 removed), with 85 unchanged runtime files.
The 7D record itself is not part of that reviewed target's count.

| Area | Evidence |
| --- | --- |
| Four bundled capability catalogs | Identical Git blob SHAs |
| Core models (9 files) and data access (4 files) | Identical blob SHAs |
| Provider tree | 37 of 40 files identical; three reviewed exceptions below |
| Binding storage | Schema constant, codec and BindingStorage implementation identical; Store construction/removal changed |
| Role groups | _groups() definition identical; legacy discovery removed; 83-group bilingual form matrix passed |
| Core routing and independent runtime | agent.py, router.py, independent.py and menu.py identical |
| Branding, HACS metadata, CI workflow | Unchanged from Beta.2 |
| Runtime dependency manifest | Removed intent_script only; no new dependencies or package requirements; version still Beta.2 |

Provider exceptions: appliances/contract.py adds APP_FIELDS moved verbatim
from the retired extractor; utilities/bindings.py retains the Bindings
model and removes legacy template extraction/rebinding; utilities/history_audit.py
replaces legacy cache comparisons with direct source health verification.
The other provider files, including lights contracts/render, utility
history_sources.py and utility/home/appliance evaluators, are identical.
Do not infer that all runtime behavior is byte-identical: scene
composition, follow-up handling, configuration, discovery and lifecycle
are intentionally changed. Tests cover those changes.

Six historical discovery/extractor modules are removed from the installed
component; historical tests/reference code remain outside production.
Production boundary tests cover archived imports, retired HA intent
entrypoints, legacy executor and Jinja parser exclusion.
Review the prior phase-by-phase implementation and corrective records in
[development history](rc1-development.md); this is a cumulative scope
review and targeted code/byte comparison, not a new line-by-line audit
of all 35 commits.

## Verified regression evidence

| Gate | Result from exact-target CI |
| --- | --- |
| Python | 787 passed |
| JavaScript | 16 passed; required syntax checks passed |
| Native dispatch | 441 executed, 2 hidden; 443 registered |
| Module breakdown | Utilities 136, lights 144, appliances 78, home 83 executed (85 registered) |
| Scene navigation | 149 numeric and 149 natural, 1 hidden; 150 designed |
| Scene aliases | 771 visible and 6 hidden, 777 total; exact slots verified |
| Civil period requests | 40 |
| Partial scene matrix | 9 scenes, 15 bound groups, 1 injected failure; numeric/natural parity |
| Configuration | 83 groups x two languages; translated steps, zero writes in form matrix |
| Setup | Fresh, Beta.2-shaped 83-group snapshot, invalid source options; zero writes |
| Lifecycle | Reload/disable/re-enable, failed removal/retry, re-add, explicit bind/reload |
| Removal isolation | Missing/corrupt store, stale editor rejection, protected bytes unchanged |
| HACS | All 10 checks passed |
| Hassfest | Passed |

Hidden capabilities in the synthetic matrix are deliberate fixture
availability results, not failures or removal of catalog entries. A
visible scene can cover information without invoking every atomic capability
as a separate scene member; the coverage-link inventory and independent
dispatch tests passed. Counts are not a guarantee of live device coverage.

## Release boundary and remaining work

No newly demonstrated blocking regression in the reviewed offline gates.
The HACS missing-categories and checkout Node.js runtime deprecation
warnings remain nonblocking; do not claim a warning-free run. No HACS
default-catalog or Home Assistant Brands submission. GitHub Release and
HACS custom repository distribution only.

Phase 8 must prepare the actual candidate version, release notes,
changelog, RC-specific probes and their expected-manifest gates. Run full
CI on the new exact candidate SHA with at least the present baseline,
and review packaging paths and documentation status. Do not use this
Beta.2-manifest review as RC.1 release evidence.

Phase 9 still requires the versioned release and real HA/transport
acceptance: existing Beta.2 in-place upgrade with data preservation;
actual frontend forms, device visibility, live Native values and history,
menu/follow-up behavior, diagnostics, and calling-channel checks.
Test fresh install and destructive removal on a separate test instance
or suitable backed-up environment. No live data was modified in this review.
No speed improvement or live correctness claim is made from offline tests.

The 7D documentation commit must pass its own CI before phase 8 starts.
Main, published tags, manifest, probes and production source remain untouched
in phase 7D.

[Distribution and release preflight](rc1-distribution-preflight.md)
