# Native utilities migration — stage 6.1 audit and stage 6.2 design boundary

Base: v1.0.0-alpha.2, fba2393250df72f82a15ea21b575a3a346ad3794. Four rollback combinations passed 48/48 representative read-only queries in the reference HA installation. This is not a full new utility runtime test.

## Source audit

Original archived LUXE Utility Intents v1.1.0 files match the inventory SHA256:
- Intent Script: b9cbd88982f22c7556d22e36231e4408b72571140a335d420db2ce9ad4146fa4
- Custom sentences: a7bbc2e227985d2c5ee9b1f675774cc83ea5654b1394ff2063fe39ce13293c21
- History package: a264e1ce52f1c3066c0206f77420a0296ea7469b12eeb955618b9211eec0ed9e

224 sentence groups / 386 sentence definitions; 828 archived regression inputs. Catalog: electricity 62 (31 per property), gas 44, water 22, aggregate 8; 34 parameterized capabilities. Do not publish private source files, IDs, property labels or household mappings. These are archived source hashes, not proof of the currently installed template.

## Source semantics

- Electricity: current balance, negative-balance-derived debt (label as inference), latest daily/monthly/yearly entity readings with source period, update time. Historical daily and monthly data from two cache entities. Unique daily/monthly table match by account; 730 daily and 120 monthly rows per account. Formal monthly bill takes precedence over current-month daily estimate; no unbilled charge estimate. Daily average divides by valid days; report gaps.
- Gas: explicit arrears, current and previous bills/readings, yearly usage, settlement, recent payment and annual payments, tier amounts/prices/limits. Tier freshness requires both tier freshness and normal integration status, payment freshness is independent. Monthly history reads Recorder statistics state (not sum), combined cap 240 records. Preserve billing period vs calendar month vs tier cycle distinction. No fixed tier prices or quotas.
- Water: explicit arrears from balance attribute, independent balance/bill fetch timestamps, latest bill and meter readings; historical month rows from recent_bills using CBNY/FBYSL/ZJJE. Preserve distinction between amount due and arrears.
- Aggregate: primary account scope or all configured accounts, independent balance/debt/low/update fields. Thresholds strictly <25 and <50; actual monetary zero is valid, unknown is not zero. Secondary residence has no gas/water in reference source.
- History caches: ready/stale/error, last_success, over 7200s marked non-current, startup and minute 17 refresh, update triggers and manual local refresh event. No vendor calls in query execution. Duplicates are ambiguous, missing/invalid/future records cannot contribute to totals; report known period counts and gaps. Preserve current-month annual bill exclusion when not billed. Use HA local date for relative periods.
- Output contracts: currency two decimals, quantities up to three decimals, averages two decimals, timestamps local YYYY-MM-DD HH:mm:ss. Preserve Chinese compatible speech until shared structured composer is ready.

## Architectural implications and open audit items

Current BindingExtractor recognizes three literal dictionary schemas only; utility template uses multiple top-level literals, prefixes and in-body direct entity references. Do not assume the appliance dictionary extractor can validate it. Stage 6.2 must design explicit typed utility bindings, validated local mapping extraction and exact slot/parameter contracts without committing household data. Unknown layouts fail closed. Current catalog and all existing nine YAML files remain unchanged.

Stage 6 initially reads verified current entity/cache snapshots, not database files directly. History cache replacement belongs to a separate verified migration before YAML removal. Distinguish current cache read time from provider freshness. Preserve existing cache refresh triggers and read-only data sources. Stage 8 cannot remove the package until native history data access is ready and parity-tested.

Audit risks to cover explicitly: duplicate and invalid values can still count as a date in legacy coverage output; gas SQL buckets by UTC month; combined 240-row cap is not a guaranteed equal 120 rows per metric; stale caches retain data and may have startup delays. Document these as legacy semantics/risks; do not silently change user-visible calculations. Validate date boundaries (leap day, January previous month, future, incomplete months), malformed rows, account isolation, and numeric finite checks. Confirm deployed schema fingerprint before activating Native mode. Historical source regression script found but not rerun in this stage.

Stage 6.2 next: define immutable request/period, account binding, monetary/quantity observation, historical row and coverage models using existing core contracts. No runtime dispatch or version bump in stage 6.1.
