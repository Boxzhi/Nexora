# Nexora v1.0.0-rc.1

> Release candidate (pre-release). This document describes changes relative to v1.0.0-beta.2. See [GitHub Releases](https://github.com/Boxzhi/Nexora/releases) for availability. Final versioned CI and live acceptance are separate gates; RC.1 is not a stable release.

[简体中文](rc1-release-notes.zh-CN.md) · [User guide](rc1-user-guide.md) · [Development record](rc1-development.md)

## Changes since Beta.2

### Single Native runtime

- Remove the retired Alpha cutover gate, legacy Intent Script import and
  template/cache comparison maintenance from the installed runtime.
  Historical reference implementations and tests remain outside the component.
- Drop the Intent Script manifest dependency; keep Conversation and optional
  Recorder ordering. No new runtime package dependencies.
- Verify current history sources directly, with counts, duplicate periods
  and invalid records rather than requiring old cache entities.

### Query and menu behavior

- Reject stale relative-date repeats when their day, month or year changes,
  and stale monthly clarification choices across a month boundary.
  Preserve valid absolute-date repeats and explicit new period requests.
- Include powered-on appliances as well as actively running appliances in
  the existing whole-home overview; retain coverage and failure qualifiers.
  No new scene or capability is added.
- Strengthen numeric/natural-language equivalence, alias ambiguity and
  partial-data regression coverage without changing provider calculations.

### Configuration and lifecycle

- Refine bilingual configuration forms, binding health/status labels,
  candidate review, manual edit retries and runtime diagnostics.
- Unchanged configuration and empty review do not write options.
  Reject stale forms/settings and changed discovery previews.
- On unload, close the Agent, cancel owned requests and retire the editor;
  do not accept late results from the old runtime. An already admitted
  storage write may finish; queued edits and stale forms are rejected.
- Reload and temporary disable retain the binding store. Permanent entry
  removal deletes only its own private binding store, not external history
  or user YAML. A new entry starts with empty bindings.

## Preserved contracts

443 registered capabilities, 150 designed scenes, 83 role groups and
binding storage schema 1. Provider calculations, direct SGCC/CRC gas
history reads and existing source selectors are retained. Nexora remains
read-only with the same caller rules; a fallback agent retains its own
permissions. No new history database, scheduled collection or device
control is introduced. Actual query availability depends on bindings and
source coverage.

## Compatibility and installation

Minimum and target Home Assistant Core: **2026.11.3**. Supported paths:
fresh installation and in-place upgrade from v1.0.0-beta.2. No Alpha or
Beta.1 migration procedure is required for this candidate.

Once the candidate is published, select it in HACS using the
Boxzhi/Nexora custom repository and restart HA. Back up first; do not
delete and re-add an existing entry to upgrade. Verify existing labels,
fallback, bindings, exclusions, custom names, history selectors and
representative queries. No HACS default-catalog or Brands submission is
planned. See the [user guide](rc1-user-guide.md).

## Validation status

The pre-packaging CI [#47031717733](https://github.com/Boxzhi/Nexora/actions/runs/47031717733)
at `c507cb9` passed 787 Python and 16 JavaScript tests, HACS and Hassfest.
The preceding cumulative review [#47031173464](https://github.com/Boxzhi/Nexora/actions/runs/47031173464)
also recorded 441 simulated Native executions (2 expected hidden), 149
numeric and 149 natural scenes (1 expected hidden), 777 scene phrases,
40 civil-period requests, 166 bilingual group forms and lifecycle
isolation. These are offline baseline results, not final RC.1 evidence.

Versioned phase 8B [CI #47043967506](https://github.com/Boxzhi/Nexora/actions/runs/47043967506) passed 787 Python, 25 JavaScript, HACS and Hassfest at `fa15a83`, including RC.1 probe regression. The 8C [archive and full CI #47044563611](https://github.com/Boxzhi/Nexora/actions/runs/47044563611) passed at `787178d` (110 files, 787 Python, 25 JavaScript, HACS and Hassfest). Publication requires the same checks at the final frozen SHA; the release body records that exact run. See [live acceptance](rc1-release-acceptance.md). Real HA upgrade, frontend forms,
device/source values and calling-channel behavior remain for live
acceptance. No measured performance improvement is claimed.

[Pre-packaging acceptance](rc1-prepackaging-acceptance.md) · [Distribution preflight](rc1-distribution-preflight.md)
