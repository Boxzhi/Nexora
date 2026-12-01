# Stage 8.5 provider binding editor

The existing versioned private HA Store (nexora.bindings.<entry ID>) is
reused by a single editor per config entry. All writes are serialized,
compare the displayed snapshot revision, validate role domains/cardinality,
resolve stable registry identities again, and check duplicates in each
aggregate. No automatic rescan writes or modifications of legacy YAML.

Options -> Manage device bindings opens a separate flow without changing
the four backend switches. Edit replaces all roles of one semantic group;
the entity selectors constrain domains. Explicit user confirmation is
required for device semantics (domain is not proof of state vocabulary).
Confirm candidate shows actual role references and options before commit.
Exclude stores a group-specific decision, even if no device is configured;
clear decision permits future review/import. Cross-module reuse is allowed.
Missing or disabled entities cannot be newly confirmed; offline entities
remain valid. Unregistered state-only refs cannot guarantee identity
across replacement; promotion to a new registry identity requires review.

Legacy batch import is explicitly confirmed, fingerprint-verified and
fills only unconfigured groups. Previously saved/excluded groups are
preserved. Missing, disabled or conflicting groups are skipped and counted;
conflicting new groups cannot win by ordering. A changed preview fails
closed. An explicitly empty legacy family group is persisted as excluded
until edited or cleared. Storage failure requires reopen/reload.
Import result is displayed after the atomic save; closing that screen
does not undo the saved batch. No source or household mapping is uploaded.

The current UI and migration core are a development preview. Stage 8.6
must consume the same persisted editor storage, implement partial-profile
projection and visibility, and ensure exclusions/rename resolution in all
providers. Production Alpha.5 routes, old options, nine YAML and current
history remain unchanged. Real HA selector/UI testing is still needed.
