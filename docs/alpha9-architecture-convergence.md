# Alpha.9 architecture convergence — initial batch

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
