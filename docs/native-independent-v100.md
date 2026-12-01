# Stage 8.9 — independent entry (development preview)

Intent Script is an optional after_dependency only, used by the retained
legacy route and fingerprint-verified import. The independent option loads
only bundled catalogs, not administrator YAML catalogs or bindings.yaml.
It uses the existing menu, semantic/planner/context paths, immutable
confirmed binding projection, registered sentence matcher and direct
history source session. Four backend switches are ignored in this mode;
all local dispatch is independent. A failed local query never falls back
to a legacy handler or a different agent.

Development preview is deliberately admin-only (active, authenticated HA
user), denies missing user context and does not delegate any unmatched
input or control to the fallback agent. This is a temporary conservative
authorization decision, not a claim that CN IM Hub supplies a user
context. Stage 8.10 must finalize authorization and transport compatibility,
runtime revision/lifecycle, recognition conflict ordering, query-time
coverage/permission checks and production migration. No default mode
change yet. Existing Alpha.5 and its nine YAML remain untouched. No live
HA acceptance or release in this stage.
