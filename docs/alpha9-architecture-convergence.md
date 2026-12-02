# Alpha.9 architecture convergence

Baseline: Alpha.8 release, 7ac0a0daa6a716d2f27b086d44840e7af13646b8.

The independent runtime now shares a conversation router with the legacy
adapter rather than inheriting a compatibility backend that constructs
the old resolver and bridge slots. Its startup still uses built-in
catalogs; the query planner, menu, follow-up generation and AI boundary
are unchanged. Diagnostic access accepts the shared router type.
The light profile and request contract and the appliance request contract
are shared independently of the legacy execution bridges.

The full probe distinguishes complete paired annual totals with explicit
partial coverage from empty or mixed unavailable data. Unit/metric pairs
must match; extra gaps and stale data remain gaps. This is a probe
classification correction, not a change to bill calculation or output.

Compatibility is deliberately retained for entries that have not
completed binding/history migration. Do not force them into an empty
independent profile. The migration-only boundary, option/storage cleanup,
configuration UX and removal of the remaining legacy adapter are not
implemented by this batch. No storage schema changes, history writes,
new identity restrictions or CN IM Hub changes.

The new regression assertions exercise independent setup without the
legacy resolver and bridge instances, and positive/negative grouped
annual classification. Existing regression coverage remains required.

## Second batch: independent options and history-role retirement

The independent options entry now exposes basic settings, device bindings
and history sources directly. Account names and fallback changes are
whitelisted option overrides. Existing config-entry data, saved bindings,
exclusions and unrelated options remain intact. After successful independent
setup the four obsolete per-module switches are removed; the cutover
marker is retained. Legacy installations retain their current mode until
the user explicitly chooses the migration cutover. There is no automatic
migration of an unreviewed legacy installation.

After cache removal, history verification can inspect direct sources
without asserting old-cache parity. Nonempty valid parts without duplicate
periods produce source_ready; invalid, duplicate or empty parts remain
explicit limitations. The retirement action only considers the exact three
bundled old cache role/entity pairs when their configured direct sources
pass and the cache is unavailable. It requires a reviewed, explicit
confirmation and rechecks source health, source configuration and binding
revision before committing. It preserves other roles, group identity and
exclusions; history-only groups and custom mappings are retained. No files,
entity registry entries or historical records are deleted.

The legacy import entry and optional intent-script ordering remain for
unmigrated installations. Removing all compatibility execution and migration
artifacts is still a separate decision; this batch does not pretend they
are gone. No release has been prepared by this batch.

## Third batch: isolate the compatibility adapter and prepare release

The legacy execution adapter is now in legacy_agent.py. Native setup and
the shared conversation router no longer import that adapter or its
Intent Script handler class. The old execution path remains reachable only
for unmigrated entries. Optional Intent Script ordering is deliberately
retained for that path and for reviewing old mappings. Removing it before
a migration-only release boundary would regress existing installations.
The obsolete template-schema diagnostic field is removed from independent
diagnostics; compatibility diagnostics retain it. Registered capability
IDs, the execution-evidence schema and the binding storage schema stay
unchanged.

The second batch cfc4c2a passed 707 Python and 13 JS tests, 441 executed
capabilities, 149 numeric and 149 natural-language scenes, and Hassfest.
HACS failed only its existing Topics and Brands checks. The final candidate
must run its own validation; this is not a live acceptance claim.
