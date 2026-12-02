# Nexora

Extensible local intent and conversation engine for Home Assistant.

[中文说明](README.zh-CN.md) · [Catalog protocol](docs/catalog.md)

**v1.0.0-alpha.9** — experimental pre-release, not stable. Target HA Core: 2026.11.3.

## Alpha.9: Native architecture convergence

- Separate common conversation routing and provider contracts from the legacy execution adapter. Native startup does not load the legacy agent.
- Independent options expose basic settings, bindings and history sources separately. Retire the four unused backend switches without changing saved bindings, exclusions or source selectors.
- Verify direct history source health even after old cache entities are gone. Explicitly review and retire the known obsolete cache roles only when the source checks pass; no entity or database deletion.
- Classify paired annual totals with incomplete coverage as partial data in the full probe; retain actual Native execution evidence and unchanged business results.
- Keep a migration-only compatibility path and the optional Intent Script load ordering for installations that have not switched. Independent entries no longer offer a rollback toggle.

[Alpha.9 release and live acceptance checklist](docs/alpha9-release-acceptance.md) · [Architecture notes](docs/alpha9-architecture-convergence.md).

## Alpha.8: follow-ups and live acceptance fixes

- Resolve exact account-only follow-ups using configured aliases and a completed local query, retaining the metric and date. Reject ambiguous, expired or unavailable targets without guessing.
- Guard common unmatched appliance readings (refrigerators, TVs, ovens, robot vacuums and more) while preserving general product advice and educational AI conversations.
- Fix decorated root labels in the full browser probe; require actual dispatch evidence and compare capability IDs. Distinguish partial history from empty records.
- Simplify binding import review: hide empty skip details, and do not write or require import confirmation when there is nothing new to save.
- Distinguish invalid and future dates from ambiguous registered queries.

## Alpha.7: independent query refinements

- Keep dated household billing requests local, including short month/year queries; validate dates and reuse registered history capabilities.
- In independent mode, obtain the latest formal SGCC monthly bill and period from the same direct SQLite history snapshot.
- Restore grouped home overviews and consolidate identical coverage notes without dropping device-specific limitations or changing values.
- Share legacy binding import preflight and commit validation; explain skipped groups and require fresh review after changes.
- Add request-local Native execution evidence to supported plain Conversation replies and distinguish missing evidence, AI, guards and Native errors. The updated full scene probe compares actual capability IDs. Diagnostics report binding-revision staleness separately from per-request inventory assessment.

## Independent Native queries

- Bundles 1,696 original sentence templates plus additional synonyms. All four native backends share a single route. Independent mode requires no external sentence, Intent Script, binding YAML or legacy history cache entities.
- Discover device role candidates, confirm or edit bindings, exclude groups, or import verified legacy mappings. Confirmed bindings use HA's private Store. Visibility reflects configured roles and supported features; temporary offline status is not unsupported functionality.
- Read SGCC SQLite and CRC gas Recorder statistics on demand; water bills use supplier entity attributes. No new history database, scheduled collection or duplicate persistent cache.
- Preserve the single public scene menu, natural-language queries, follow-ups and general AI conversations. Unmatched live household queries are not guessed by AI. Independent mode does not execute device controls. No Nexora-level caller identity distinction; HA authentication is unchanged.
- New installations default to independent mode. Existing entries retain compatibility mode until explicitly switched. Four legacy backend toggles apply only in compatibility mode and are removed after independent setup.

| Module | Registered capabilities | Scenes |
| --- | ---: | ---: |
| Utilities | 136 | 65 |
| Lights | 144 | 37 |
| Appliances | 78 | 24 |
| Home | 85 | 24 |
| Total | 443 | 150 |

Visible choices depend on confirmed bindings, history sources and supported features. Windows are not implemented. Send help, exit, 0/back, 99/next or 98/prev. Up to 20 choices per page; dot-separated paths are relative to the current menu. Scene plans contain at most 12 reads; ordinary structured plans at most four. Preserve data gaps and scope qualifications.

## Installation

Add this repository as a HACS custom Integration, select the pre-release, restart HA and add Nexora. Configure the fallback conversation agent and account labels. Use Options > Device bindings to confirm or manually configure roles, and Options > History sources to configure the direct sources where needed. Basic settings can be edited separately. New installations need none of the original nine YAML files.

## Upgrade from Alpha.8

Retain the confirmed bindings, exclusions and history source selectors. Already migrated installations need no re-import and no recreation of removed YAML. After upgrading and restarting, check the three configuration entries, direct source verification and the full scene probe. Retiring old cache roles is optional and explicitly confirmed. Unmigrated entries keep their existing compatibility mode; verify mappings and sources before switching. Do not remove remaining legacy files based on CI alone. Downgrading to an older release requires the appropriate prior configuration; Alpha.9 no longer offers an independent-to-legacy toggle.

## Upgrade from Alpha.7

Back up HA, keep any remaining legacy YAML and caches, select Alpha.8 and restart. Keep confirmed bindings, exclusions, history sources and execution mode; no re-import is required solely for this upgrade. Repeat the full scene probe and the real-channel follow-up and fallback checks. Do not remove old files until dependencies, source coverage, backups and live acceptance are verified.

[Alpha.8 live acceptance](docs/alpha8-release-acceptance.md) · [Release notes](docs/alpha8-release-notes.md).

## Upgrade from Alpha.6

Back up HA and retain the original nine YAML files if still present. Install Alpha.7 and restart. Existing confirmed bindings, exclusions, history source settings and execution mode are retained; do not re-import solely because of this upgrade. If already in unified Native mode, keep it enabled. Run the new probe and verify historical bill periods, actual values, query evidence and the real message channel before removing any legacy files.

[Alpha.7 release and live acceptance checklist](docs/alpha7-release-acceptance.md) · [Changelog](CHANGELOG.md).

## Upgrade from Alpha.5

**Back up HA and keep all nine original YAML files.** Upgrade in compatibility mode, import and verify bindings, configure history sources, review cache-to-source comparisons and unresolved roles. Explicitly enable unified Native queries. Run scene traversal, download diagnostics and verify actual values and message interactions. Remove the original YAML only after live acceptance and review of cache-only records; restart and repeat acceptance. For a failed migration, retain the original files and use the previous release with its appropriate configuration; the Alpha.9 independent options no longer expose a rollback switch.

[Alpha.6 migration background](docs/alpha6-release-acceptance.md) · [Current full scene probe](scripts/full_probe.js).

## Validation and limits

Alpha.9's second development batch cfc4c2a (CI #46799229729) passed 707 Python tests and 13 JavaScript tests, with 441 capability executions, two expected hidden capabilities, and 149 numeric plus 149 natural-language scenes. Hassfest passed. The final release commit must pass the same validation independently; real HA options, registry mappings, source data and transport still require live acceptance. HACS Topics and Brands remain existing failed checks.

All callers reaching Nexora can read configured household data; manage access in HA and the calling transport. The configured AI agent retains its own permissions; heuristic routing is not a security sandbox. Source failures are reported rather than invented. Water bill history is limited to the supplier's returned coverage.

Technical documents: [Bindings](docs/native-role-binding-v100.md) · [Availability](docs/native-provider-availability-v100.md) · [History sources](docs/native-history-sources-v100.md) · [History audit](docs/native-history-audit-v100.md) · [Unified routing](docs/native-unified-routing-v100.md) · [No-YAML acceptance](docs/native-no-yaml-acceptance-v100.md).

[Original Alpha.5 documentation](https://github.com/Boxzhi/Nexora/blob/v1.0.0-alpha.5/README.md) for compatibility and historical details.
