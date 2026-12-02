# RC.1 development and release gates

Baseline: `v1.0.0-beta.2` at `4907d457dafc47c026cac1f0d1e5d4d1dad232e5`.
See [Beta.2 final acceptance](beta2-final-acceptance.md).
Branch: `dev/v1.0.0-rc.1`. Phase 1 changes documentation only.
The manifest intentionally remains 1.0.0-beta.2 until the versioned candidate
is prepared. No release or main update is authorized by this phase alone.

## Frozen scope

Retain four Native providers, their calculations and data contracts; the
443 registered capabilities and 150 designed scenes; independent Native mode;
existing binding and history selection; finite query grammar and guarded
fallback. Do not introduce device control, new persistent history caches,
new runtime dependencies, or changes to external message-channel repositories.
Fix demonstrated defects with regression evidence; explicitly review any
unavoidable changes to contracts or counts. Audit caller admission and
external agent trust boundaries as they actually exist, without assuming
that local fallback protection provides authorization.

## Stages

| Phase | Scope | Exit gate |
| --- | --- | --- |
| 1 | Acceptance archive and branch baseline | Documentation-only diff, immutable release verified, full CI |
| 2 | Branch and repository layout | Compare default branch and release installation, legacy migration prerequisites and workflow triggers; document safe synchronization decision before changing main |
| 3 | Architecture and code | Audit lifecycle, async cancellation, storage, errors, redundant code, dependency and permission boundaries; focused regressions for fixes |
| 4 | Natural language and menu | Inventory contracts, collision and date/follow-up tests; preserve information and equivalent execution |
| 5 | Configuration and UI | Preserve fields, binding persistence and selectors; improve wording, order, diagnostics; validate actual HA form contracts |
| 6 | Installation and lifecycle | Fresh install, legacy migration, Beta.2 upgrade, reload/unload/remove and reinstall; distinguish mocked tests from live evidence |
| 7 | Docs and HACS readiness | Review current upstream submission requirements; public-safe docs and brand assets, license, manifest and HACS metadata; prepare application separately |
| 8 | Versioned candidate and CI | Set RC.1 versions and probes, review exact release SHA, complete unchanged or stronger CI; no relaxed acceptance |
| 9 | RC.1 pre-release and live acceptance | Verify tag/manifest/CI and pre-release metadata; real HA and WeChat tests, no unverified live claims |
| 10 | Stable release assessment | Review blockers, upgrade compatibility, security and documentation; separate decision to publish stable and submit HACS application |

Each code phase requires an explicit diff review, relevant focused tests and
full CI on the exact branch head before proceeding. Failed CI blocks the
next phase. The minimum regression baseline is 748 Python tests, 16 JS,
441 simulated Native executions, and 149+149 visible simulated scenes;
counts alone cannot prove coverage. Live visibility is configuration-specific.
Cold/warm timings are comparative observations, not hard thresholds.

## Phase 1 — archive

Confirmed the final Beta.2 tag and development branch both point to the exact
successful CI SHA; main is still 0.3.1, 222 commits behind with no exclusive
commits, as observed before this phase. Archive only anonymized aggregate
acceptance results, not household data or raw reports. Create the RC branch
from the validated tag, preserving production files, tests, workflow and
prior tags. Phase 1 CI must succeed before phase 2.
