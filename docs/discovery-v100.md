# v1.0.0 migration — stage 3 discovery

Stage 3 is additive opt-in infrastructure. It does not change the production
Agent, manifest, existing YAML or catalog registration. No alpha release yet.

## Components
- scanner: minimal immutable Entity/Device/Area registry inventory; read-only.
  Registered offline devices remain in inventory. No raw state values or
  credentials retained. Entity area overrides device area.
- classifier: standard domains and explicit device classes only. Ambiguous
  sensor uses, person/tracker policies, unregistered entities and recognized
  light groups require confirmation. Other integration-specific group identities
  may require user review; no guarantee of universal automatic group detection.
- adapters: exact model/brand/platform and translation-key role rules. No
  unverified manufacturer rules are built in; vendor signatures need real
  registry metadata. Unconfirmed adapters are candidates.
- legacy_import: local static extraction; verified fingerprints for lights,
  appliances and home. Utility header extraction is a limited structural
  candidate import, not a full template audit or history migration. Preserve
  original scope and role options; no template rendering or private YAML committed.
- storage: per-entry private atomic HA Store; schema and revision verification,
  readback and failure handling. HA's own corrupt-file recovery applies; an
  ambiguous write requires reload. No automatic scan persistence.
- manager: explicit confirm/manual/exclude/clear operations. Stable exclusion
  refs suppress automatic rediscovery even under another target. Explicit saved
  bindings take precedence; verified active metadata is not replaced by an
  unconfirmed import. A legacy purpose is preferred over generic candidates,
  while alternatives remain available for review. Shared lamp and appliance
  roles are separate business uses.
- resolver/watcher: registry identity before name; no fallback to reused names,
  retain previous known color modes only for identical registered identity.
  Debounce structural events; ordinary state transitions do not refresh the
  full inventory. Availability is sampled metadata, not a live query result.
- capabilities: dynamic light scope/fixture previews; known unsupported features
  hidden, unknown/offline/unresolved retained. Only active bindings generate
  previews. Other providers declare explicit role rules; no executable native
  provider is registered by discovery.
- coordinator: explicit lifecycle with storage, scan, merge, import, watcher
  and catalog validation. Stored revision and runtime preview revision are
  separate. Confirmations explicitly refresh inventory after acquiring the update
  lock. Failed persistence invalidates the view. Unload closes listeners,
  not persisted user decisions.

## Verification and boundaries
Synthetic HA registry/storage boundary tests exercise discovery, exclusions,
rename, restart, arbitrary light/area counts and the reference 15 fixture /
10 area profile. The latter generates 144 light capabilities, 123 visible and
21 unsupported, matching reference counts but not claiming real installation.
The original 443 capabilities and 150 scenes continue to execute through the
unchanged legacy Agent regression suite.

Actual HA startup integration, real vendor registry signatures, live native
EntityReader and lights Provider, UI binding configuration, and all historical
data adapters remain later work. Do not delete any of the nine YAML files.
