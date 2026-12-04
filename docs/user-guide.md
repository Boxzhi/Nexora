# Nexora — User guide

[简体中文](user-guide.zh-CN.md) · [Project overview](../README.md)

> Current behavior is based on the published v1.0.0-rc.6. The v1.0.0 stable release is in preparation; install only versions actually published on [GitHub Releases](https://github.com/Boxzhi/Nexora/releases). Minimum HA Core: 2026.11.3. Do not install development branches for everyday use.

## 1. Before installation

- Have Home Assistant and HACS available. Nexora is an integration, not an add-on. Distribution is via GitHub Releases and HACS custom repositories only, without default-catalog submission.
- Set up the source integrations and devices you want to query. Nexora reads their entities; it does not install integrations, pair devices or collect supplier bills itself.
- Select a loaded conversation agent as fallback. Home Assistant's own conversation agent is sufficient; an external AI service is not required.
- Back up Home Assistant before upgrading. Keep account selectors, entity IDs and backups private.
- No external sentence YAML, Intent Script, bindings.yaml, or duplicate history sensors are required.

## 2. Fresh installation

1. Open HACS, use its custom repositories menu, enter `https://github.com/Boxzhi/Nexora`, and choose Integration as category.
2. Download the published compatible release. Select a compatible published version explicitly if necessary. Restart Home Assistant after downloading.
3. Open Settings > Devices & services > Add integration and search for Nexora.
4. Select the fallback conversation agent and fill in the account labels below. Submit to create the single supported configuration entry.
5. Open Nexora's Configure action. Complete device binding before expecting household readings; a new entry has no confirmed mappings.

| Initial setting | How to choose |
| --- | --- |
| Fallback conversation agent | A loaded agent, not Nexora itself |
| Primary electricity account label | A nonblank name used for the primary account in queries |
| Secondary electricity account label | Optional name for a second account |
| Secondary account sentence alias (optional) | Alternative name for matching; blank uses the secondary display name |

Account labels and aliases must be at most 40 characters. Labels do not themselves bind electricity entities or select a historical database account.

## 3. Four configuration entry points

From Settings > Devices & services > Nexora > Configure:

| Entry | Purpose |
| --- | --- |
| Basic settings | Change fallback agent and account names |
| Device bindings | Discover, review, bind, exclude and clear role groups |
| History sources | Configure and verify optional historical sources |
| Runtime diagnostics | Inspect in-memory request/stage statistics |

Close and reopen the form if settings or reviewed mappings change while it is open. Unchanged basic settings, an empty batch review, unchanged history verification and diagnostics completion do not save configuration.

## 4. Discover and bind devices

Nexora defines 83 role groups across Utilities, Lights, Appliances and Home status. A role group represents a device or semantic purpose, not necessarily a physical device. Only confirmed, supported roles enable queries; discovery alone is read-only.

### Review discovered candidates

1. Open Device bindings > Review discovered candidates.
2. Check each proposed mapping, role, entity and purpose against your installation. The review reports eligible candidates, preserved decisions and groups requiring individual review.
3. Explicitly confirm the listed eligible mappings only if all are correct. Existing bindings and exclusions are preserved.
4. If a candidate is ambiguous, absent or incorrect, use individual confirmation or Manual binding instead. Close the review without saving if it is not correct.

### Individual operations

Open Device bindings, choose one of the four categories, then select the group and action.

| Action | Effect |
| --- | --- |
| Manual binding | Choose a display name and entity roles; replace all roles of this group when saved |
| Confirm candidate | Review an eligible candidate and explicitly confirm its mapping |
| Exclude | Save a group-specific exclusion, preventing automatic batch confirmation for that group |
| Clear binding decision | Remove that group's decision so discovery can be reviewed again |

Manual binding is a full-group replacement. Blank roles are unconfigured, not instructions to retain previous values. Verify the domain, actual units, state vocabulary and device purpose; a matching domain alone is not enough. For groups with special sensor semantics or account labels, complete the relevant fields as well. Exclusion is not global deletion or disabling of an HA entity.

### Family members, curtains and toilet lid

Prefer binding each family member to an HA Person whose associated trackers include Wi-Fi trackers. Direct tracker bindings remain supported; GPS is excluded from Wi-Fi presence. Up to ten days of history can be used to recover a last known Wi-Fi state; this is not proof of current physical presence. Curtain display names are preserved and may be used in supported queries. An optional toilet-lid open/close event takes precedence when valid; retain the contact role as fallback and verify the actual device semantics.

### Understand status and repair a mapping

| Display status | Meaning |
| --- | --- |
| Bound | A binding decision is saved; not a guarantee of online state |
| Excluded | The group is deliberately excluded |
| Candidate / Ambiguous | Reviewable mapping / conflicting or ambiguous candidates |
| Not configured | No confirmed decision |
| References need review | A saved reference is missing or disabled |
| Temporarily unavailable | Resolved entity is currently unavailable |

For a missing, disabled or replaced device, check it first in HA, then open the binding editor again and review the intended role. Offline entities may remain bound. A renamed entity with stable registry identity can still resolve; a replacement identity requires review. If a preview changes, a save fails or an old form is rejected, reopen the editor and inspect the current mapping before submitting again.

## 5. Optional history sources

Live balance and latest-bill roles come from device bindings. Historical electricity and gas queries additionally require compatible source data and the corresponding optional source selectors. A label is not an account selector.

| Source | Configuration and limits |
| --- | --- |
| SGCC electricity | Existing `sgcc/sgcc_usage.db` under the HA configuration directory; read-only; up to 730 daily and 120 monthly source rows per account |
| CRC gas | Existing Recorder long-term statistics `crcgas:monthly_gas_usage` and `crcgas:monthly_bill_amount`; up to 240 combined source rows |
| Water | Supplier bill entity attributes; no separate historical source selector or archive |

These are maximum read limits, not guaranteed historical coverage.

1. Open History sources. For SGCC, inspect the suggested account suffixes and confirm their correspondence with your actual primary and secondary accounts. Suggestions from existing bindings or database schema are advisory only.
2. Enter numeric suffixes of 4–16 digits, preserving leading zeros. Do not use overlapping suffixes for both accounts. Leave a suffix blank to disable that account's historical queries. Enable CRC gas only if the appropriate Recorder statistics exist.
3. Submit to verify sources. Read the report before saving; it counts records, duplicate periods and invalid rows, rather than proving every historical date is covered.
4. If settings have changed, explicitly confirm to save source selectors. Prefer correcting unavailable, invalid, duplicate or incomplete data first; explicit saving is permitted even when verification is unsuccessful. If settings are unchanged, verification finishes without a save.

Nexora does not write to the SGCC database or Recorder history, query supplier services, schedule collection or create a persistent historical cache. A disabled source or absent historical period is not zero usage or zero cost.

## 6. Daily queries

Select Nexora as the conversation agent in an Assist pipeline or in your calling transport. The household query grammar and replies mainly target Chinese, even with the English configuration UI.

| Input | Behavior |
| --- | --- |
| `help` | Open or return to the main menu |
| Current menu number | Choose the displayed item |
| `0` / `back` | Return one menu level |
| `99` / `next` | Next page, when available |
| `98` / `prev` | Previous page, when available |
| `exit` | Exit menu context |

The menu uses up to 20 choices per page. Dot-separated numeric paths are relative to the current menu. When prompted for a month, year or date, use the displayed format or send 0 to go back.

After binding the appropriate roles, try `全屋照明概况`, `洗衣机当前洗衣进度`, `全屋环境温湿度`, and `主账户2026年10月电费` (replace the primary account label with your configured name). For a supported second electricity account, a follow-up such as `那第二账户呢` uses the current conversation context and the configured alias. Start a fresh query if context has been reset or the follow-up is ambiguous.

Nexora registers 443 capabilities and 150 designed scenes; actual visibility is installation-specific. Unconfigured capabilities are hidden, partial results are identified and unavailable data is not invented. Window queries are not implemented. Nexora does not control devices. Unmatched general conversation may be passed to the fallback agent, whose own permissions remain in effect.

The whole-home overview separates entry lock and openings (curtains and toilet lid). The appliance section appears only when activity is confirmed, including paused or reserved washer states; otherwise unknown activity is reported in safety and alerts. Independent appliance queries remain available. SGCC balance freshness prefers a valid account collection timestamp (`last_fetched_at`) and falls back to the previous timestamp when necessary.

## 7. Upgrade, reload and removal

### Upgrade from RC.6 to v1.0.0

Back up the HA configuration and Nexora binding data. Once v1.0.0 is published, download the stable release through HACS and restart HA without deleting the existing entry. Verify the installed version, account labels, fallback, confirmed roles, exclusions, custom names and history selectors. Test menu, one query from each configured module, historical data, a supported follow-up and diagnostics. Existing schema-1 decisions are designed to remain intact; live acceptance is still required. This release preparation covers fresh installation and in-place RC.6 upgrade; historical Alpha/Beta migrations are not part of the supported validation matrix.

### Temporary disable versus permanent removal

| Operation | Saved binding store |
| --- | --- |
| Reload, disable, then re-enable | Retained; runtime and editor generations are recreated |
| Permanently delete the Nexora config entry | Entry-owned store removed; a new installation begins with empty bindings and new settings |

Do not permanently delete the entry merely to upgrade or fix a temporary query failure. Permanent removal targets only the entry's own private `.storage/nexora.bindings.<entry ID>` store. It does not delete SGCC, Recorder, other integration files or user YAML. Do not manually delete or edit the storage file while HA is running. If removal reports an I/O failure, check HA logs and storage health rather than assuming cleanup succeeded.

## 8. Troubleshooting and diagnostics

| Symptom | Check |
| --- | --- |
| Nexora not listed | HACS download, compatible published version, HA restart, integration logs |
| Empty menu or missing query | Confirm the appropriate role group, supported feature and optional history selector |
| Bound but no reading | Source entity state and units in HA; missing/disabled references or temporary unavailability |
| Wrong account history | Account label versus numeric suffix; correct unique daily/monthly source mapping |
| No historical results | Source verification and actual period coverage; do not assume zero |
| Save rejected | Reopen current settings/binding editor; check identity, role conflicts and confirmation |
| Fallback unavailable | Check selected agent is loaded; reconfigure Basic settings if needed |

Open Runtime diagnostics to inspect sample counts, average/maximum timings, slow samples and classified failures. Counters are in memory since agent setup; they reset when the agent is recreated. Stage times can overlap and must not be added together. A completed request does not necessarily mean all requested data was available. HA's integration diagnostics download contains aggregate route, capability and performance information; review any logs or reports before sharing.

All callers reaching Nexora follow the same query rules, regardless of identity. Protect household and financial information through HA and transport access control. Fallback routing is not a permission sandbox.

For issues, provide the HA Core and installed Nexora versions, reproducible steps, expected/actual behavior and redacted diagnostics at [GitHub Issues](https://github.com/Boxzhi/Nexora/issues). Never share tokens, passwords, full account identifiers, private entity mappings or databases publicly.

[RC.6 live acceptance](rc6-release-acceptance.md) · [Releases](https://github.com/Boxzhi/Nexora/releases)
