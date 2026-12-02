# Nexora

Extensible local intent and conversation engine for Home Assistant.

[中文说明](README.zh-CN.md) · [Catalog protocol](docs/catalog.md) · [Releases](https://github.com/Boxzhi/Nexora/releases)

**v1.0.0-beta.2 — experimental pre-release, not stable.** Target/minimum HA Core: 2026.11.3. Install a published pre-release, not this development branch, for normal use.

## What Nexora does

- Single Native, read-only household query runtime for utilities, lights, appliances and home status. No external sentence, Intent Script, binding YAML or legacy history cache entities required for normal operation.
- Bundled sentence templates and synonyms, one numeric menu, natural-language queries and context-aware follow-ups; general conversation delegates to the configured fallback agent. Unmatched live household readings are not invented by AI.
- Reviewed discovery, manual bindings and exclusions, with confirmed mappings in HA private Store. Recognized roles and supported features determine availability; offline does not mean unsupported. Unrecognized or ambiguous devices require manual review.
- On-demand read-only SGCC SQLite and CRC gas Recorder history, and supplier water-bill attributes. No new database, scheduled collection or persistent duplicate cache.
- Runtime diagnostics measure request and stage timings and classified errors in memory without storing speech, account selectors, device IDs or raw exceptions. No speedup is claimed before live measurements.

| Module | Registered capabilities | Designed scenes |
| --- | ---: | ---: |
| Utilities | 136 | 65 |
| Lights | 144 | 37 |
| Appliances | 78 | 24 |
| Home | 85 | 24 |
| Total | 443 | 150 |

Actual visible scenes depend on bindings and data sources. Windows are not implemented. Use `help`, `exit`, `0`/back, `99`/next, `98`/prev. At most 20 choices per page; dot-separated paths are relative to the current menu. A scene contains at most 12 reads; an ordinary structured plan at most four.

## Installation

1. In HACS, add [Boxzhi/Nexora](https://github.com/Boxzhi/Nexora) as a custom repository of type Integration. Select a published compatible pre-release, download and restart HA.
2. Add Nexora in Settings > Devices & services. Choose a fallback conversation agent and account labels.
3. Open Nexora > Configure > Device bindings > Review discovered candidates. Review and explicitly confirm the proposed mappings; configure unresolved groups manually or exclude irrelevant groups.
4. Configure optional history sources for the supported utility integrations. Verify data availability before relying on history results.
5. Select Nexora in the Assist conversation configuration or calling transport. Try `help`, a configured household query and `exit`.

[Installation and migration guide (中文)](docs/beta1-install-migration.md) · [Beta.2 upgrade and live acceptance](docs/beta2-release-acceptance.md).

## Upgrade boundary

**Beta.1 → Beta.2:** preserve the existing configuration and bindings; select the published Beta.2 pre-release, restart HA, and verify the installed manifest and regression probes. No re-import, cache creation or configuration migration is required for an already migrated Beta.1 entry.

**Beta.2 cannot run unmigrated Alpha entries.** Back up HA including its configuration and binding store. On Alpha.9, complete the explicit independent Native cutover and verify actual queries before upgrading. A missing, false or malformed cutover marker will block Beta.2 setup, rather than silently switch modes. Return to Alpha.9 with appropriate configuration if migration is required.

Already migrated Alpha.9 installations retain confirmed bindings, exclusions and source selectors; do not re-import solely for the upgrade or restore removed YAML. After restarting, check all four configuration entries: Basic settings, Device bindings, History sources, Runtime diagnostics. Never delete legacy YAML, entities or databases solely on the basis of offline CI. Downgrade using a compatible prior version and configuration backup; there is no Beta legacy execution toggle.

The published Beta.2 includes an optional legacy import maintenance action. On the RC.1 development branch this action and its Intent Script integration have been removed; existing confirmed bindings and reviewed discovery are preserved. See [RC.1 development](docs/rc1-development.md). The published release instructions above are historical for Beta.2, not the RC upgrade contract.

## Validation and limitations

Phase 5 baseline `87c1ef0` ([CI #46847045182](https://github.com/Boxzhi/Nexora/actions/runs/46847045182)) passed 748 Python and 13 JavaScript tests, 441 Native executions (two hidden), 149 numeric and 149 natural-language scenes (one hidden), Hassfest and HACS. The final Beta.2 release SHA requires its own CI evidence. Beta.1 live testing exposed failures in date follow-ups and annual noun queries; Beta.2 repairs them, but live confirmation remains outstanding. Use `scripts/beta2_followup_probe.js` and `scripts/full_probe.js` for Beta.2; older specialized probes are historical.

All callers reaching Nexora can read configured household data; access control belongs to HA and the calling transport. Nexora itself does not distinguish caller identities. The fallback agent retains its own configured permissions; routing guards are not a security sandbox. Source failures and partial coverage are reported rather than invented. Water bill history is limited to supplier coverage.

[Release notes](docs/beta2-release-notes.md) · [Changelog](CHANGELOG.md) · [Development record](docs/beta2-development.md).

Technical documents: [Bindings](docs/native-role-binding-v100.md) · [Discovery](docs/discovery-v100.md) · [History sources](docs/native-history-sources-v100.md) · [Unified routing](docs/native-unified-routing-v100.md) · [No-YAML acceptance](docs/native-no-yaml-acceptance-v100.md).

[Alpha.9 documentation](https://github.com/Boxzhi/Nexora/blob/v1.0.0-alpha.9/README.md) (historical migration instructions).
