# Nexora

A local, read-only household query and conversation engine for Home Assistant.

[简体中文](README.zh-CN.md) · [Releases](https://github.com/Boxzhi/Nexora/releases) · [Changelog](CHANGELOG.md) · [User guide](docs/user-guide.md) · [Release notes](docs/v1.0.0-release-notes.md) · [Live acceptance](docs/v1.0.0-release-acceptance.md)

> **v1.1.0-rc.2 — development candidate.** [Release notes](docs/v1.1.0-rc.2-release-notes.md) · [Live acceptance](docs/v1.1.0-rc.2-acceptance.md). The v1.0.0 stable release remains unchanged. Minimum HA Core 2026.11.3. Install only when the corresponding release is published on GitHub Releases; development branches are not published builds.


[RC.6 release notes (Chinese)](docs/rc6-release-notes.zh-CN.md) · [RC.6 live acceptance](docs/rc6-release-acceptance.md)

[RC.5 release notes (Chinese)](docs/rc5-release-notes.zh-CN.md) · [RC.5 live acceptance](docs/rc5-release-acceptance.md)

[RC.4 release notes (Chinese)](docs/rc4-release-notes.zh-CN.md) · [RC.4 live acceptance](docs/rc4-release-acceptance.md)

[RC.3 release notes (Chinese)](docs/rc3-release-notes.zh-CN.md) · [RC.3 overview specification](docs/rc3-overview-spec.zh-CN.md) · [RC.3 live acceptance](docs/rc3-release-acceptance.md)

## What Nexora does

Nexora answers configured household queries directly from Home Assistant entities and supported local history sources. Its four Native providers share a single runtime: no external sentence YAML, Intent Script, binding YAML, legacy mapping import, or duplicate history-cache entities are required.

- **Utilities:** electricity, gas and water balances, bills, usage, payment and supported historical queries.
- **Lights:** individual and grouped lighting state, supported brightness and color-temperature readings.
- **Appliances:** supported appliance status, programs, progress, settings and faults.
- **Home:** family presence, door status, lighting, appliances, indoor environment and supported safety/status summaries.

| Module | Registered capabilities | Designed scenes |
| --- | ---: | ---: |
| Utilities | 136 | 65 |
| Lights | 144 | 37 |
| Appliances | 78 | 24 |
| Home | 85 | 24 |
| Total | 443 | 150 |

These are catalog totals, not a promise that every installation exposes all queries. Availability depends on confirmed bindings, supported roles and configured data sources. Unconfigured queries are hidden; unavailable readings are reported rather than invented. The v1.1.0 candidate supports dynamic window queries for confirmed window contacts and independently configured opening purposes.

## Conversation and routing

The household query grammar and replies primarily target Chinese. The configuration interface and documentation support English and Simplified Chinese.

Use natural-language queries, numeric menu navigation and supported follow-ups in the same conversation. For example, after configuring the corresponding roles:

| Example | Meaning |
| --- | --- |
| `全屋照明概况` | Whole-home lighting overview |
| `洗衣机当前洗衣进度` | Current washer progress |
| `全屋环境温湿度` | Indoor temperature and humidity |
| `主账户2026年10月电费` | Primary account electricity bill for October 2026 (use your configured account name) |

The single menu supports `help`, `exit`, `0` / `back`, `99` / `next`, and `98` / `prev`, with at most 20 choices per page. Dot-separated paths are relative to the current menu. A scene may contain up to 12 reads; an ordinary structured plan up to four. Follow-ups depend on the current conversation and supported context.

Nexora itself is read-only. Unmatched general conversation may be delegated to the selected fallback conversation agent; an AI model is optional. Household query failures and unsupported household readings are not filled in by AI. A fallback agent retains its own permissions and capabilities; Nexora is not a security sandbox for that agent.

## Installation

1. In HACS, add [Boxzhi/Nexora](https://github.com/Boxzhi/Nexora) as a custom repository of type Integration. Download a published compatible version and restart Home Assistant. Nexora is distributed through GitHub Releases and HACS custom repository installation only; no HACS default-catalog submission is planned.
2. In Settings > Devices & services, add Nexora. Select an available fallback conversation agent (Home Assistant is supported), enter the primary electricity account label, and optionally configure the secondary account label and alias. Only one Nexora config entry is supported.
3. Open Nexora > Configure > Device bindings > Review discovered candidates. Review and explicitly confirm eligible mappings. Use individual candidate confirmation or manual binding for unresolved roles, and exclude irrelevant groups.
4. Configure optional History sources if historical electricity or gas queries are needed. Verify source availability and account correspondence before confirming.
5. Select Nexora in Assist or the calling transport. Test `help`, a configured household query and `exit`.

See the [detailed user guide](docs/user-guide.md) for binding operations, history verification, upgrade and troubleshooting.

Install v1.0.0 only after its stable release is available on GitHub Releases.

## Configuration and data

The configuration interface has four entry points:

| Entry | Purpose |
| --- | --- |
| Basic settings | Fallback agent and account labels |
| Device bindings | 83 defined role groups, reviewed discovery, manual mappings, exclusions |
| History sources | Optional SGCC account selectors, CRC gas source verification |
| Runtime diagnostics | In-memory timings and classified request/stage outcomes |

Discovery never silently confirms mappings or overwrites existing decisions. Manual edits replace the selected group's roles; check device semantics, units and state vocabulary before confirming. An excluded group stays excluded until explicitly changed. A saved binding does not guarantee the device is online.

Confirmed mappings, exclusions and custom names use an entry-owned HA private Store (schema 1). History is read on demand: supported SGCC SQLite data and CRC gas Recorder statistics are read-only; water bill history comes from supplier entity attributes. Nexora does not add a history database, scheduled supplier polling or persistent duplicate history cache. The available history window is limited by the source.

## Upgrade and removal

v1.0.0 retains schema-1 bindings and settings. Upgrade in place from RC.6. For toilet-lid queries, optionally bind the open/close event; keep the existing contact role when editing. Use confirmed curtain names for display and supported query aliases. SGCC balances prefer a valid account collection timestamp (`last_fetched_at`) and retain the existing fallback. Bind each family member to the corresponding HA Person for dynamic Wi-Fi tracker membership; direct tracker bindings remain supported but do not follow Person membership automatically. Recovery can use up to ten days of history and is not proof of current physical presence.

Back up HA before upgrading. When v1.0.0 is published, select that release, restart HA and verify the version, configuration, confirmed bindings, exclusions, custom names, history sources and representative queries. Do not delete and re-add Nexora just to upgrade.

Reloading or temporarily disabling Nexora releases the runtime and retains its saved bindings. Permanently deleting the integration removes its own entry-specific binding store; re-adding starts with empty bindings and new configuration. Nexora does not delete SGCC, Recorder, other integrations' data or user YAML files. Do not permanently delete the integration if you want to keep its binding decisions.

## Access, validation and limitations

All requests reaching Nexora use the same query rules, regardless of caller identity. Configure access control in Home Assistant and the calling transport, especially before exposing household or financial information. Runtime diagnostics do not persist speech, account selectors, device IDs or raw exceptions.

The [RC.6 baseline CI](https://github.com/Boxzhi/Nexora/actions/runs/47266350748) passed 860 Python and 79 JavaScript tests, HACS, Hassfest and archive checks. RC.6 live menu, natural-language, follow-up and WeChat checks passed on the tested installation. The stable target freezes runtime behavior against that baseline; its own CI and live acceptance remain distinct. See [release audit](docs/v1.0.0-release-audit.zh-CN.md) for known outstanding device checks. No HA resource improvement is claimed without measurements. HACS validation is not default-catalog approval.

[RC.1 development and acceptance record](docs/rc1-development.md) · [Catalog protocol](docs/catalog.md) · [Role binding design](docs/native-role-binding-v100.md) · [History source design](docs/native-history-sources-v100.md)

Historical published-version documents: [Beta.2 release notes](docs/beta2-release-notes.md) · [Beta.2 final acceptance](docs/beta2-final-acceptance.md). Technical design records may describe earlier implementation stages; the current README takes precedence for v1.0.0 behavior.
