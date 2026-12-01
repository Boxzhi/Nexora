# Nexora

Extensible local intent and conversation engine for Home Assistant.

[中文说明](README.zh-CN.md) · [Catalog protocol](docs/catalog.md)

**v1.0.0-alpha.8** — experimental pre-release, not stable. Target HA Core: 2026.11.3.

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
- New installations default to independent mode. Existing entries retain compatibility mode until explicitly switched. Four legacy backend toggles apply only in compatibility mode.

| Module | Registered capabilities | Scenes |
| --- | ---: | ---: |
| Utilities | 136 | 65 |
| Lights | 144 | 37 |
| Appliances | 78 | 24 |
| Home | 85 | 24 |
| Total | 443 | 150 |

Visible choices depend on confirmed bindings, history sources and supported features. Windows are not implemented. Send help, exit, 0/back, 99/next or 98/prev. Up to 20 choices per page; dot-separated paths are relative to the current menu. Scene plans contain at most 12 reads; ordinary structured plans at most four. Preserve data gaps and scope qualifications.

## Installation

Add this repository as a HACS custom Integration, select the pre-release, restart HA and add Nexora. Configure the fallback conversation agent and account labels. Use Options > Manage device bindings to confirm or manually configure roles and configure history sources where needed. New installations need none of the original nine YAML files.

## Upgrade from Alpha.7

Back up HA, keep any remaining legacy YAML and caches, select Alpha.8 and restart. Keep confirmed bindings, exclusions, history sources and execution mode; no re-import is required solely for this upgrade. Repeat the full scene probe and the real-channel follow-up and fallback checks. Do not remove old files until dependencies, source coverage, backups and live acceptance are verified.

[Alpha.8 live acceptance](docs/alpha8-release-acceptance.md) · [Release notes](docs/alpha8-release-notes.md).

## Upgrade from Alpha.6

Back up HA and retain the original nine YAML files if still present. Install Alpha.7 and restart. Existing confirmed bindings, exclusions, history source settings and execution mode are retained; do not re-import solely because of this upgrade. If already in unified Native mode, keep it enabled. Run the new probe and verify historical bill periods, actual values, query evidence and the real message channel before removing any legacy files.

[Alpha.7 release and live acceptance checklist](docs/alpha7-release-acceptance.md) · [Changelog](CHANGELOG.md).

## Upgrade from Alpha.5

**Back up HA and keep all nine original YAML files.** Upgrade in compatibility mode, import and verify bindings, configure history sources, review cache-to-source comparisons and unresolved roles. Explicitly enable unified Native queries. Run scene traversal, download diagnostics and verify actual values and message interactions. Remove the original YAML only after live acceptance and review of cache-only records; restart and repeat acceptance. On failure retain or restore the original files and disable unified mode for rollback.

[Alpha.6 migration background](docs/alpha6-release-acceptance.md) · [Current full scene probe](scripts/full_probe.js).

## Validation and limits

Alpha.8 development candidate 6564f7d passed 699 Python tests, checked all 443 registered capabilities (441 executions and two expected hidden capabilities), and executed 149 visible scenes through both numeric menus and natural-language aliases. JavaScript and Hassfest checks passed. Real HA selectors, registry mappings, Recorder compatibility, source data integrity and actual transport behavior still require live acceptance. HACS Topics and Brands remain existing failed checks.

All callers reaching Nexora can read configured household data; manage access in HA and the calling transport. The configured AI agent retains its own permissions; heuristic routing is not a security sandbox. Source failures are reported rather than invented. Water bill history is limited to the supplier's returned coverage.

Technical documents: [Bindings](docs/native-role-binding-v100.md) · [Availability](docs/native-provider-availability-v100.md) · [History sources](docs/native-history-sources-v100.md) · [History audit](docs/native-history-audit-v100.md) · [Unified routing](docs/native-unified-routing-v100.md) · [No-YAML acceptance](docs/native-no-yaml-acceptance-v100.md).

[Original Alpha.5 documentation](https://github.com/Boxzhi/Nexora/blob/v1.0.0-alpha.5/README.md) for compatibility and historical details.
