# Stage 8.8: source parity and configuration

The new audit reads each configured direct source once, takes the old cache
snapshot before/after the read and compares period multiplicity plus exact
numeric values (not rounded display output). Numeric string formatting and
row order do not affect equality. Missing periods, missing duplicate rows,
new records, changed values, invalid values, unavailable/changed snapshots,
and equal empty datasets are explicitly distinguished. Only nonempty clean
exact comparisons are marked equal. Reports contain counts and semantic
roles, never actual amounts, dates, account suffixes, paths or entity IDs.
This is a point-in-time check, not a guarantee against future source purges.

Options > Manage device bindings > History sources configures SGCC account
suffixes (blank disables), and CRCgas history enablement. Verified legacy
electric mappings suggest suffixes; users confirm the actual accounts.
Compare against saved or verified legacy cache references where present.
The optional preview is read-only, does not trigger refresh services.
Source configuration confirmation stores selectors only, no history rows.
A failed/missing comparison may still save configuration but never authorizes
cutover or deletion. Concurrent changes to options require reopening.
Independent capability assessment uses explicit SourceConfig, not cache
entity existence. No DB reads at menu rendering time; configured sources
may still return unavailable. Legacy production behavior remains intact.

Offline tests exercise exact reply parity across all registered history
capabilities and multiple date/data profiles. Real HA source snapshots have
not been accessed in development. At release acceptance, configure sources,
compare both electricity accounts and gas, inspect all non-equal results,
and verify water supplier coverage. If old-only records exist, keep/export
them locally before removing the old package; no automatic archive is added.
Keep all nine original YAML until complete independent live acceptance.
