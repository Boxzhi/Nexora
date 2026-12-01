# Stage 8.1 — remove mandatory external YAML dependencies

Base: v1.0.0-alpha.5 (781a6a04c29936b57e83e44f452203e42552e021). Reference live acceptance 2026-12-01: 38/38 legacy and native home probes, 35 identical replies and 3 changing live values; 149/149 visible scenes; WeChat menu and registered low-battery query passed. Final diagnostics: 422 successful native executions (143 utilities, 94 lights, 60 appliances, 125 home), no recorded native error, 443 registered (415 visible, 5 temporary, 23 hidden), four verified schemas. One unrecognized low-battery paraphrase was blocked, not fixed. One Home latency peak 941 ms remains an observation. Stage 6 live rollback matrix intentionally skipped; automated combinations are not live evidence.

## Exact source inventory

All nine original YAML files recovered from archived Light v1.1.0, Appliance v1.0.0, Utility v1.1.0 and Home v1.0.1 bundles and SHA256 matched the earlier native slot inventory. No private mappings or original household-specific sentence lists committed.

| Source | SHA256 | Role |
|---|---|---|
| custom_sentences/zh-CN/lights.yaml | 13df2f4dd8903fc5f51aa548e859b33a93631883289e0758d05b577eb98dbb80 | 33 templates, 15 groups, 44 fixture aliases, 14 scope aliases |
| custom_sentences/zh-CN/appliances.yaml | caa432fe17a8f7e537564d6f3a49fad90fb8f5d0b971c8feed4f66e2b693ceda | 799 templates, 81 groups |
| custom_sentences/zh-CN/utilities.yaml | a7bbc2e227985d2c5ee9b1f675774cc83ea5654b1394ff2063fe39ce13293c21 | 386 templates, 224 groups, 5 property aliases, 24 month aliases, year/day ranges |
| custom_sentences/zh-CN/home.yaml | 7f16a40da8e69290053144a946dc92b78dcc08544e68b36e7c393c3468ff7f09 | 478 templates, 85 groups |
| intent_scripts/lights.yaml | 64d7f0e7986ed54e4f7a80096803c9b365b8582051f22eff1508c5daf496e58d | verified light map and legacy speech |
| intent_scripts/appliances.yaml | cb3194274ba994b758ce7993f355d54a1b4504913aa97123337049bbf2eb963f | verified appliance roles |
| intent_scripts/utilities.yaml | b9cbd88982f22c7556d22e36231e4408b72571140a335d420db2ce9ad4146fa4 | verified utility roles/labels/history entity bindings |
| intent_scripts/home.yaml | 674277a77e7ff1111521ad6276f40d490296fd8e0eb0a92a52d94c3b2451f822 | verified home roles |
| packages/luxe_utility_history.yaml | a264e1ce52f1c3066c0206f77420a0296ea7469b12eeb955618b9211eec0ed9e | SQL-backed cache, scheduling, recorder exclusions |

1696 original sentence templates, not expanded phrase count. Source grammar uses literal text, nonnested [] optional, () alternatives and six named list references, no expansion rules or list inside optional/alternative, no repeated list within a template. Preserve original date validation and slot identity, not all possible original signatures: earlier inventory has 443 registered signatures and 70 excluded utility signatures. Excluded signatures must not silently become executable. Audit source groups against inventory and catalog during stage 8.3; do not assume each group corresponds to exactly one capability.

## Runtime dependencies (verified Alpha.5 source)

- Manifest requires conversation and intent_script. __init__.py builds Menu, optional administrator catalogs/bindings, four individually opt-in bridges; discovery is not started.
- Agent._handler / async_process enumerate speech-only ScriptIntentHandler instances, derive available intents, refresh BindingExtractor, and require available intent for visibility. _prepare_capabilities recognizes canonical fixture phrases using HA conversation.home_assistant strict recognition to derive light target entity IDs. _native_registered_query independently recognizes input and compares intent/slots against the registered catalog. Existing semantic parser and planner remain useful; do not delete ambiguity, date, control and context checks.
- Native bridges still read resolver.extractor.data; light also resolver.targets. Utility binding builder derives private roles from template AST; home/appliance from literal mappings. Provider contracts and calculations already implemented. Replace only binding source and execution gate, with immutable validated profiles and provenance. Existing executor is legacy speech-only path.
- Stage 3 discovery scanner/classifier/adapters/legacy_import/storage/manager/resolver/watcher/coordinator already exists. Reuse rather than duplicate. It currently produces previews and supports explicit confirmations, not production provider mappings. Generic metadata is insufficient for ambiguous family Wi-Fi, dual-role sensors, appliance sensors, utility accounts; confirmed semantic roles and registry identities required. No private IDs in public artifacts, no fabricated automatic bindings.
- Optional user YAML catalog/binding extensions are distinct from nine mandatory source files. A no-YAML installation should not need them; retain compatibility where safe, do not silently execute custom intents without verified contracts.

## History package exact behavior and migration gates

Two electricity cache sensors, one gas history sensor. Electricity reads local SGCC SQLite table names, matches one daily and one monthly table per account suffix; daily up to 730 rows, monthly up to 120 rows per account. Gas reads two external statistic IDs (monthly usage and charge) from recorder statistics with UTC month grouping, combined limit 240 rows. Water reads current/history attributes of bound supplier entities; no separate water cache in original package. Cache attributes: last_success, daily/monthly or usage/charge. State ready/stale/error; source failure preserves old rows. Trigger at HA startup, minute 17 of each hour (not every 17 minutes), explicit refresh event and debounced source entity changes. Recorder exclusions prevent large history attributes from being recorded. No supplier API calls by Nexora.

Stage 8.7–8.8: prefer supported recorder statistics access for gas, local read-only SQLite for SGCC with validated path and table identifiers, bounded executor reads, transaction consistency, preserve timestamps, units, duplicates, coverage, stale/failure semantics. Use per-entry atomic storage or equivalent, no history truncation on transient fetch/empty result. Compare source rows and existing cache snapshots before switch; verify prior data import, restart, partial failure, idempotence, account separation, and no writes to source databases. Water history coverage reduced from 12 to 11 returned months on 2026-12-01; source API not independently checked. Do not promise recovery of records unavailable from all sources. Do not remove package before a verified backup and successful migration. Recorder exclusion and other config packages must not be removed indiscriminately.

## Implementation order and acceptance

8.2 bounded standalone recognition over reviewed registered grammar; 8.3 sanitize/bundle public templates, local aliases and typed dates; preserve existing scene/semantic/planner behavior and add low-battery paraphrase, reject ambiguous/control/mixed requests and unregistered slots. 8.4–8.6 connect existing discovery, binding UI/store and visibility, support fresh installation and explicit review. 8.7–8.8 native history and transactional migration. 8.9–8.10 remove mandatory intent_script registration and legacy execution from independent route; no fallback to legacy on native failure; keep original configuration untouched until acceptance. 8.11 verify fresh HA with no nine YAML files, upgrade with and without original files, all 443 registered capabilities/150 scene definitions (149 visible on reference installation), original supported sentences, protected negative cases, permission checks, context/date/menu/WeChat parity, no source mutation and no false availability. 8.12 publish only verified candidate; live acceptance required before declaring independence.

Historical user explicitly declined live rollback matrix; no additional live matrix is imposed. Unrecognized phrase "家里有哪些低电量设备" must be covered by stage 8.3; preserve 20% threshold, do not equate every low battery with a definite replacement requirement. Preserve the read-only boundary and separately validate HA user access; existing rule-based guard is not an authorization sandbox. No changes to CN IM Hub, other integrations or installed YAML in stage 8.1.

## Revised 8.7–8.8 decision (2026-12-01)

Replace the planned persistent native history cache and migration with direct read-only data-source adapters and cache-to-source parity/coverage verification. No duplicate storage or periodic refresh. Existing cache-only records must be checked before any YAML removal; missing history is not automatically recovered. See native-history-sources-v100.md.
