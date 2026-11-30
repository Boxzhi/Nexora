# Native home migration — stage 7.1 source audit

Base: v1.0.0-alpha.4 (b74bc926c26d007344bb059904f0e244091d7185). The reference HA installation completed utility acceptance: 83/83 utility probe queries, 149/149 visible scenes, WeChat natural language/menu/date interaction, final 466 native successes (307 utility, 98 light, 61 appliance), no recorded error route. User explicitly skipped the eight-way live rollback matrix; automated configuration checks are not live matrix evidence.

## Source inventory

Recovered LUXE Home Intents v1.0.1 archive and regression archive. Both original YAML hashes exactly match the earlier slot inventory:
- intent_scripts/home.yaml: 674277a77e7ff1111521ad6276f40d490296fd8e0eb0a92a52d94c3b2451f822 (25126 bytes)
- custom_sentences/zh-CN/home.yaml: 7f16a40da8e69290053144a946dc92b78dcc08544e68b36e7c393c3468ff7f09 (23989 bytes)

The local source AST (excluding first literal D assignment) hashes to 25442cd3957cdebd83ebcf896be79d8831812402c3c2c72a6e636e43abc54cff, exactly the existing verified Home schema. 85 fixed slot groups, 478 sentence definitions, 98 distinct referenced entity IDs (including unused ES5 duration entities), 16 macros. Catalog groups: family 6, environment 17, presence/lux 23, access/curtains 12, devices 2, safety 6, battery 14, overview 5 = 85. No date parameter slots. Preserve 24 scene definitions and 23 visible in reference installation (one empty family binding). Original archived offline report: 19 scenarios, 9082 comparisons, 54 assertions. Not rerun in this audit. Never publish household source mappings, tracker IDs or account IDs.

## Business semantics to preserve

- Family: any configured tracker home => connected; all not_home => disconnected; mixed unknown without home => uncertain; empty => unconfigured. Never infer exact location or actual physical presence from Wi-Fi.
- Environment: three independent climate-monitor regions; valid temp -40..80 C, humidity 0..100%, average half-up to one decimal, ties in min/max retained. Bathroom reported bath-heater temperature separate (-30..80 C), not included in room averages or presented as independent live temperature.
- Presence: ES3 accepts canonical numbered occupied states 2..255, ES5 uses ordinary occupied/unoccupied, radar also SomeOne/NoOne. ES3 and radar durations read actual present/absent sensors in minutes, guard by current occupancy; ES5 duration excluded until unit confirmed. Lux 0..200000 valid; zero is data, not missing.
- Access: current lock state vs historical event distinct; historical event only for unknown current state with valid timestamp/action. Locked does not prove independently closed. Deadbolt/child lock depend on known locked state and explicit fields. No window sensor; windows remains hidden. Lid uses the documented reversed contact mapping. Curtains current_position 0..100 only with valid cover state.
- Batteries: 12 monitored roles, range 0..100, low strictly <20%. Water leak states Yes/No (localized source), unknown is separate.
- Appliances: powered on differs from active work. Washer phase + cycle + mode; AC hvac_action; bath heater switches/sterilization; airer event freshness, position 0..100 and motor speed/fault; purifier state; water heater power does not imply combustion. Do not infer runtime from router connection.
- Safety/faults/alerts: distinguish confirmed faults from unknown; preserve monitored scope; washer off means fault not evaluated. Explicit gas/water arrears; electricity debt inferred from negative balance. Balance <25/<50 and filter life <15, battery <20. No smoke/gas leak/window monitoring claim. Preserve exact order/dedup of alerts and scope distinctions.
- Overview: six sections family, lock, lights, running appliances, climate averages, alerts; one reply. Keep Home local binding role semantics and legacy output during parity migration. Reuse pure core/readers and existing validated computations where genuinely equivalent. Avoid invoking multiple agents or re-rendering Jinja. Do not gate Home native on other three native switches.

## Issues to address in implementation

1. Existing home_binding duration branch for ES3 uses only presence entity and comment says last_changed; actual verified legacy body reads present/absent duration sensors. Correct availability dependency logic with tests; no new unsupported ES5 capabilities.
2. The Home template's 15-light mapping has historical labels distinct from the standalone light catalog for some roles. Avoid silently replacing mapping or renaming replies. Compare raw intent output and composed menu output separately.
3. AST fingerprint excludes D; verify literal mapping schema/roles and safe domains, including optional empty family list, before creating native references. Unknown template/malformed schema must fail closed. Never expose private binding IDs in logs. Use existing snapshot freeze support for HA list/tuple wrappers and Mapping. Include true HA shape regressions, not only plain synthetic list tests.
4. Final alpha.4 diagnostic native_mapping_refresh_needed=true, all four schemas verified and no execution errors. Inspect refresh lifecycle and test invalidation/concurrency before deciding on behavior changes; flag alone is not failure proof.
5. Archived legacy README flags unverified non-admin/shared-agent access. Do not claim native access control is proven by a read-only probe; retain existing permission boundary and treat any expansion of access as separate review.

## Next gate

Stage 7.2: typed immutable contract + role binding + snapshot boundary, reuse existing extractor and core data access. Then individual modules and exact parity with anonymized original source, cross-module scope tests, 24 scene comparisons, regression, independent Home opt-in default OFF, release and live probe. No changes to runtime, manifest, other integrations, or the nine YAML files in stage 7.1.
