# Stage 8.10 unified Native routing

New config entries default to the independent runtime. Existing entries
retain their compatibility mode until an explicit switch after confirmed
role import and history source configuration. This avoids replacing an
operational legacy setup with an empty profile. Independent mode exposes
one mode switch and binding management, not four per-module backend
toggles. Legacy options survive for rollback. No change to Alpha.5 release
or the user's nine YAML files.

Independent queries share one revision-bound request profile and direct
history session, with caller-independent admission. User identity is
never looked up; conversation keys remain separate to prevent accidental
context mixing. Menu, scenes, semantic planning and registered recognition
remain the existing shared route. Independent processing begins the
conversation generation before awaiting the profile; all current checks
also verify the binding revision and closed runtime. Use a single
request timestamp for recognition, parameter validation and dispatch.
Expensive sentence index builds run off the HA event loop, with stale
revision/closed checks after building. Source reads are request scoped.

Restore original AI fallback for ordinary conversations only, including
its isolated AI session and timeout/error handling. Known local queries,
unmatched household live requests, control or mixed queries and ambiguous
or invalid registered matches are not delegated. Include confirmed
dynamic names/account aliases in the household guard; no local result,
binding IDs or source configuration sent to the AI. The guard is not
a permissions sandbox for the external agent. Existing HA/transport
access controls remain unchanged.

Real installation, full no-YAML capability and scene matrix, migration
and live transport verification remain 8.11/8.12 tasks. No release yet.
