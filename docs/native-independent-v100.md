# Stage 8.9 — independent entry (development preview)

Intent Script is an optional after_dependency only, used by the retained
legacy route and fingerprint-verified import. The independent option loads
only bundled catalogs, not administrator YAML catalogs or bindings.yaml.
It uses the existing menu, semantic/planner/context paths, immutable
confirmed binding projection, registered sentence matcher and direct
history source session. Four backend switches are ignored in this mode;
all local dispatch is independent. A failed local query never falls back
to a legacy handler or a different agent.

Caller policy (explicit owner decision): no Nexora-level administrator,
ordinary-user, or missing-user-ID distinction. Accept all requests delivered
to this agent, independent of transport or caller identity; do not inspect
authentication records or special-case any messaging integration. HA and
transport access controls remain unchanged. Any admitted caller can read
the configured household data, including billing, presence and lock
information. The registered read-only capability boundary, parameter checks,
binding identity and query cancellation still apply. Unmatched input and
controls are not delegated in this development preview; fallback policy
and runtime lifecycle remain stage 8.10 work. No default mode change yet. Existing Alpha.5 and its nine YAML remain untouched. No live
HA acceptance or release in this stage.
