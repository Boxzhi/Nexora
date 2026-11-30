# v1.0.0 migration — stage 2 contracts

Base release: v0.5.7-preview, b9b3c170823627746a9ce40d725dc951a8faec6e.

## Boundary
This is additive development code, not a release or a new default runtime.
The existing Agent, catalogs, YAML dependency, configuration and channel formatting
are unchanged. The native provider registry is intentionally separate from the
legacy catalog registry. The legacy adapter is callable in migration tests, not
automatically selected by the production Agent.

## Contracts
- TargetRef: typed opaque target identity, independent of display name.
- PeriodSpec: local civil-date ranges [start,end), explicitly distinguish calendar,
  billing, current-state, latest-bill and lifetime scopes. Resolve relative dates
  from an aware timestamp in the configured HA timezone. Requested scope is not a
  claim that returned provider data is fresh or complete.
- QueryRequest: exactly one metric or goal. Only resolved metrics are executable.
- QueryPlan: 4 normal or 12 scene steps, explicit primary/supplement separation,
  at most 12 seconds of declared budget; execution enforcement is future work.
  Registry validation rejects stale revisions and cross-target stop rules.
- QueryResult: typed observations, execution status, independent per-metric coverage,
  source and time metadata. CNY uses Decimal. Missing values are not zero.
  Quality tags are non-exclusive; a mixed state limitation must not mask an
  independent missing observation. Legacy text stays unstructured.
- DeviceBinding: immutable role-to-entity references, stable registry identity
  when available, candidate/active/excluded disposition and snapshot revision.
  Discovery, persistence, rename recovery and origin precedence are stage 3 work.
- CapabilityRegistry: exact provider ownership and semantic scope, no resolution
  based on availability. Native providers cannot register overlapping meanings.
- EntityReader and HistoryReader: read-only interfaces; no service API exposed.
  Entity snapshots copy nested attributes. History results validate requested scope.
  Legacy calls may have no native readers; native providers must require the reader
  they need. This is an architectural boundary, not a sandbox.
- ExecutionContext: aware HA-local timestamp, binding snapshot, registry revision,
  cooperative deadline and current-session guard. Global scheduling, task
  cancellation and lifecycle integration remain future work.
- LegacyProvider: explicit original Step identity, exact slot and parameter
  validation, reuse of existing execute_readonly through make_dispatch. Does not
  register competing native semantics or convert raw replies into numeric facts.

## Verification
Unit tests and HA-boundary doubles verify new contracts, all 443 legacy capabilities
and all 150 original scene plans. The original test suite continues to run.
These are not proof of native provider implementation or real HA installation.
No private local binding, YAML content, credentials or account IDs are committed.

## Next
Stage 3 implements discovery, binding persistence and change handling, followed by
stage 4 native lights. No alpha release until the agreed useful runtime milestone
is reached. Do not delete any of the original nine YAML files at this stage.
