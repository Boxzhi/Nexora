# Beta.2 — follow-up and fallback repair

Base: published v1.0.0-beta.1 (8526c61084ba8f63cfa51bbf37f0b97e36a77091).
Live stage 6: 16/22. Explicit period ellipsis leaked to AI and timed out;
the subsequent account follow-up lacked context. Four annual noun queries
were unmatched (two guard, two AI). SGCC annual and monthly source values
matched the previous scene results. No native calculation change required.

## Phase 1 — explicit period ellipsis

Reuse the existing typed calendar parser and registered planner. An explicit
date-only question ending in 呢 may replace the period of a completed single
utility usage/cost query. Keep the account and metric; invalid/future dates
and unsupported metrics remain local. Without context, date-only ellipsis
is a missing-context boundary, never an AI request. Full questions/news
remain independent. Tests include actual independent agent account switching,
invalid periods and isolated conversations. CI pending. Do not release until
remaining phases and fixed-SHA validation are complete.
