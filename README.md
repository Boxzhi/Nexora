# Nexora

Extensible local intent and conversation engine for Home Assistant.

[中文说明](README.zh-CN.md) · [Catalog protocol](docs/catalog.md)

**v1.0.0-alpha.5** — experimental pre-release, not stable. Keep all nine original YAML files.

## Alpha.5: native Home status queries

- Adds all 85 Home status calculations; 443 registered read-only capabilities now have native computation implementations. All four native backends are independently opt-in; new Home option defaults OFF and existing options retain their values.
- Enable **Enable native home status queries (Alpha)** in Nexora configuration. Native Home uses verified local template roles and selected immutable HA snapshots, not Intent Script execution; no private mapping or supplier I/O is bundled.
- The 24 Home scenes and all original catalogs/sentences remain; unsupported windows are still hidden. Family Wi-Fi is only a presence reference, and powered-on is not running. Unknown states remain unknown.
- Alpha.4 utility acceptance passed in reference HA; the live rollback matrix was explicitly skipped. Alpha.5 automated parity uses 19 source-derived profiles (1615 exact replies), 23 visible scene comparisons and hidden window verification. Live Home acceptance remains pending.
- Keep the original nine YAML files, including history cache package, sentence lists and verified mapping templates. Stage 8 will address those dependencies separately.
- [Home migration and acceptance](docs/native-home-v100.md) · [Home console probe](scripts/native_home_probe.js) · [Utility migration](docs/native-utilities-v100.md) · [Appliance migration](docs/native-appliances-v100.md) · [Light migration](docs/native-lights-v100.md).

## Built-in catalogs

| Module | Source | Query choices |
| --- | --- | ---: |
| ⚡ Utility | 1.1.0 | 136 |
| 💡 Lights | 1.1.0 | 144 |
| 🔌 Appliance | 1.0.0 | 78 |
| 🏠 Home | 1.0.1 | 85 |
| Total | | 443 |

Only modules with registered speech-only handlers appear. Secondary electricity account is opt-in. Lights resolve local entity IDs using the installed strict sentence lists; no household-specific entity IDs are bundled. Appliance and Home representatives match the original fixed slots and sentences. Catalogs describe query combinations, not every synonym.

Send help (帮助), exit (退出), 0 / back (返回), 99 / next (下一页), or 98 / prev (上一页). Menus display up to 20 visible choices per page; 1–20 select a choice, including each segment of a dot-separated path. English commands are case insensitive. Paging controls appear only when applicable. Root icons are catalog metadata.

## Scene menus (v0.5.7-preview)

The single public help menu retains all 150 built-in scene choices (utility 65, lights 37, appliances 24, home 24), before dynamic visibility filtering. All 443 original registered read-only capabilities remain unchanged, including their precise individual natural-language queries; original numeric paths are tested internally and are not publicly exposed. After upgrading, send help before selecting a path. Registered, explicitly scoped natural-language scene requests execute the same bounded menu plan as their numeric counterparts, rather than depending on the AI fallback. Unsupported or ambiguous wording is not inferred. Each menu scene is limited to 12 registered reads (two concurrent, 12-second execution budget); ordinary structured plans remain limited to four. Date input is shared, partial results retain qualifications, and existing supported scene repeats and explicit billing-period or account-scope follow-ups remain available.

## v0.5.7-preview changes

- Audit all 150 actual scene-menu labels independently of the phrase index. In the complete built-in test registry, 41 scene labels resolve directly and 109 require explicit scope; 776 unambiguous registered phrases execute the intended plans in tests. Counts can vary with configured labels and custom catalogs. Existing precise metrics and navigation are preserved; missing or ambiguous scope is not guessed.
- Add the 全屋概况 heading without discarding source details; unify registered illuminance outputs to lx, retaining tied areas, valid-region qualifications and missing readings.
- The independent acceptance scripts now distinguish a shutdown with complete lifetime washer counters (partial_state_limit) from independent missing data. They also check direct scene names and scope clarification.

### Retained v0.5.6-preview behavior

- Expand the scoped scene vocabulary, including gas payment history and yearly payment statistics. Single-metric queries remain independent. Registered unambiguous phrases are tested with HA doubles, not an unrestricted language coverage claim.
- For local read-only query speech only, a conversation ID beginning with `wechat:` selects Unicode U+2028 for single line breaks. Paragraph breaks, menu prompts, non-WeChat replies and delegated AI responses remain unchanged. No CN IM Hub modification is required.
- Consolidate verified current bill months, long fixture lists, closed AC limitations and home presence/light/environment summaries. Preserve conflicting or incomplete source data and valid-region qualifiers. The two bathroom fixture display labels are updated without changing capability IDs.
- The exact phrase 全屋照明概况 was observed to bypass Nexora in the real WeChat path despite successful direct agent queries. Its external interception point is not confirmed or fixed by this release. A query that bypasses Nexora also bypasses its output formatting.

## Installation

Add this repository in HACS as an Integration custom repository when available, or copy custom_components/nexora from a fixed commit. Restart Core once. Existing Nexora config entries remain valid. Keep the corresponding original intent libraries installed. Test the agent before switching your IM provider. Additional JSON/YAML catalogs under /config/nexora/catalogs/ are loaded at entry setup/reload.

## Local query planning

Canonical sentences and registered dynamic queries retain the original fast path. The structured grammar resolves additional supported wording, reviewed lexical corrections, default metrics and bounded multi-read scenes. A plan contains at most four registered queries, with at most two simultaneous dispatches per plan and a 12-second execution budget (native recognition and mapping preparation are separate). The response composer preserves actual returned speech, partial failures and account attribution. No model, database, polling or new dependency. This is a bounded grammar, not unrestricted natural-language understanding. Custom catalogs remain on the legacy route when the structured registry cannot validate them.

## Limits and safety

The HA strict-recognition internals are targeted at Core 2026.11.3. Execute only speech-only Intent Scripts after native sentence/slot validation; no LLM fallback on failed menu query. Nexora runs as an independent HA Conversation Agent; no CN IM Hub or AI Hub upgrade or private protocol is required. Menu/parameter/follow-up handling precedes deterministic ambiguity checks and strict native recognition. Registered native and semantic matches must agree; otherwise Nexora responds locally. Unmatched likely real-time queries, contextless follow-ups, cancelled reads and recognized mixed query/control requests are handled locally; ordinary questions and explicit device commands retain the configured fallback Agent and its permissions. Nexora itself executes only validated speech-only queries. The household guard is heuristic, not a security boundary. AI sessions and local menu sessions are separate; fallback timeout is 60 seconds. Live validation of v0.5.7-preview is pending.

Acceptance scripts are run independently of the integration (`scripts/probe.js` and `scripts/full_probe.js`); the latter traverses only the help scene menu. See [query planner design](docs/query-planner-v050.md) and [acceptance](docs/preview-acceptance.md).

## Aggregate queries and follow-ups (v0.5.2)

Primary-residence and all-account water/electricity/gas queries resolve the existing aggregate balance, arrears, top-up and update-time capabilities. An explicit scope switch keeps the last metric; scope is not a historical date or a secondary electricity account. Distributed phrasing asks for per-account results, not a fabricated total. Contextless financial follow-ups and unsupported household account queries return local guidance instead of AI guesses. Yearly electricity snapshot statistics and formal-bill totals remain separate; a same-session metric switch preserves that distinction. The structured planner also distinguishes aggregate environment readings, light-list/status contracts, washer power and operation, and device-water versus room temperature. The original 443 catalog entries are unchanged. The fixed reverse audit measures canonical structural reachability, not arbitrary-language coverage.

## Response quality and diagnostics

All Nexora registered read-only query routes share a speech formatter; menu prompts and delegated AI/control responses are unchanged. Verified aggregate responses group related account metrics, device fields, room temperature/humidity, and other known Home fields; a duplicate is removed only when its source and meaning agree. Unrecognized, conflicting or incomplete results retain their limitations. Verified scene contracts combine washer progress, purifier status, closed-AC reported temperatures and balcony light readings; unfamiliar or incomplete speech is preserved. Integer physical quantities omit redundant decimal zeros; monetary precision and source qualifications remain intact. Query quality is recorded separately from route success (including partial_data, data_gap, state_limit and capability_limit). Send help to refresh normal capability mapping, then download Nexora diagnostics in HA to inspect visibility reasons and light mode evidence. No household entity IDs or dialogue text are exported. The diagnostics reflect the cached native mapping and currently observed state metadata, not a new intent execution.

See [v0.5.1 response quality](docs/response-quality-v051.md).

## Dynamic capabilities

443 remains the registered catalog baseline, not a fixed menu count. Light features use strict native alias resolution (cached for five minutes, refreshed lazily) and live supported_color_modes. Unknown and offline targets remain visible; previously confirmed unsupported features remain hidden until valid new metadata appears. Known Home 1.0.1 and Appliance 1.0.0 templates are statically inspected for declared bindings; Lights 1.1.0 retains strict native mapping. No binding file is required. Optional /config/nexora/bindings.yaml is a visibility override only. Unknown template structures and temporarily missing entities retain their menu entries. No supplier refresh, polling or Jinja execution for detection.

Dot-separated paths (e.g. 1.2.1) start at the current menu and cannot cross a query/parameter prompt; invalid paths restore the snapshot. Concise labels omit representative examples. Registered Utility, Lights, Appliance and Home query context lasts five minutes, separate from ten-minute menu sessions and 30-minute AI mappings. Only successful Nexora queries establish query context; supported date parameters and curated clarification choices can be inherited within that conversation. An external native fast path can bypass Nexora, so it cannot synchronize or invalidate that context. Ask explicitly for the account/metric when switching paths; no cross-integration context or independent IM menu queue is promised. Full probe reports visible-query execution separately from omission review.

Static adapters accept only the verified AST structure, excluding the literal binding dictionary. When an intent script is reloaded, the next conversation request observes the new source without polling or a Nexora reload. The known Home windows stub is hidden independently of the toilet-lid contact sensor; changed or unknown business logic is retained conservatively. Utility accounts and historical data are unchanged. No source, entity IDs or private bindings are logged or bundled.

## v0.5.7-preview acceptance

See [integration acceptance and rollback](docs/preview-acceptance.md). The 443 registered / 420 visible / 23 hidden reference is from the previously validated household, not a universal device count. Do not enable a tool-capable AI fallback merely to run the probes.
