# Stage 8.7 — direct history, no persistent cache

Revised plan approved: do not build a persistent Nexora history store.
Read source data on demand, no scheduled refresh, no HA startup preload,
no service calls to suppliers, no synthetic cache entities. Share one
immutable reading for the same account within a query/scene only. No
cross-request TTL cache in this initial implementation; consider only if
measured performance requires it.

Original package SHA256 a264e1ce52f1c3066c0206f77420a0296ea7469b12eeb955618b9211eec0ed9e
verified again from original archive. SGCC reads config/sgcc/sgcc_usage.db
using SQLite mode=ro, query_only, bounded lock/statement duration, one
read transaction. Select exactly one matching daily and monthly table,
and require the same complete numeric account identity; fail closed on
ambiguity. Keep original 730 daily / 120 monthly limits, SQL string
parsing, duplicate/invalid/zero data. Source selection is explicit local
configuration, never a household ID bundled in the repo or a query-supplied
identifier. No file creation or source writes.

Gas: original SQL used two CRC external statistic IDs, raw state (not sum),
UTC month mapping and a combined descending LIMIT 240. Do not replace
with monthly aggregation: it could silently hide duplicates or alter
amounts. Use the configured Recorder session and SQLAlchemy long-term
statistics models with one SELECT and no commit, on the Recorder executor.
Verified model/session imports against HA 2026.11.3; internal API compatibility
requires actual integration testing and may change with HA versions.
The session read_only flag is not an authorization sandbox. Only fixed
statistics IDs are queried. SQLAlchemy pinned for CI to HA 2026.11.3's
Recorder requirement; no additional runtime package in Nexora.

Water history remains direct entity attribute reads; no new archive.
If supplier returns a shorter window, Nexora must not promise older data.

The existing utility history evaluator accepts either old cache snapshots
or direct request-scoped readings; direct errors explicitly say source
unavailable, never pretend successful zero data. Stage 8.7 keeps existing
production bridge unchanged; Stage 8.8 must compare actual cache snapshots
and direct source rows by date, value, duplicates and coverage, including
cache-only records before authorizing deletion. Source selection UI, source
availability in independent capability assessment and actual dispatch
wiring are still required in 8.8–8.10. No original YAML changes.

Recorder is declared in after_dependencies, not mandatory dependencies. A
cancelled request cannot stop an executor query already running; a shared
source gate remains held until that specific in-flight read completes. No
new query begins while it is running. No periodic task or result reuse across
requests is introduced.
