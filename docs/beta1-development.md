# Beta.1 development — migration boundary (batch 1)

Baseline: v1.0.0-alpha.9, 2608a37d610284d8b18ae5e1471e0e0c60f9fa4f.

Production entry setup now has a single Native execution path. The
Alpha.9 cutover marker is checked before catalog loading, editor access,
storage writes or conversation-agent registration. An unmigrated or
malformed marker is an explicit setup error, not an implicit cutover.
Return to Alpha.9 and complete migration before upgrading. The options
flow likewise aborts instead of permitting an unreviewed cutover.
Already-migrated entries and new independent entries retain their
settings, source selectors, binding schema, and existing cleanup policy.
Only packaged catalogs are loaded at runtime; external YAML/catalog
runtime loading has been removed. No files or history data are deleted.

Legacy execution modules and bridge tests remain in the tree at this
checkpoint for historical parity coverage. The optional intent_script
ordering is retained while the migration-only import still reads
registered legacy handlers. Physical deletion and final migration import
boundary require a separate reference and parity audit. No claim that
the legacy source tree is completely gone.

The initial regression additions cover rejected missing, explicit-false
and malformed markers, no access to the binding editor on rejected
setup, and accepted Alpha.9 cutover markers. The existing options and
history tests use the independent flow. All prior Native coverage must
pass on this exact commit before proceeding. No HACS release, version
bump or main-branch change at this checkpoint.

Next: isolate remaining legacy source/test references, define migration
tool boundary, then empty-install and discovery verification. Real HA
setup-error and migration behavior still require live acceptance.

## Batch 2 — separate historical reference implementations

The old Agent, four opt-in execution Bridges and legacy Provider are
moved byte-for-byte from the HA integration package into tests/legacy_reference.
The test-only loader resolves those six modules only under the two synthetic
test namespaces, keeping parity and safety regression coverage. Shared
contracts, parsers, result types and migration helpers stay in the integration.
Normal editor opens now scan only metadata. Explicit legacy import opens a
separate reviewed preview of already registered speech-only handlers; the
confirmation path repeats the scan. No automatic import or write.
Intent Script load ordering is removed; import is an optional user action
after HA has loaded the relevant handlers. Existing stored source selectors
are preserved; suggested SGCC suffixes can also use confirmed bindings.
This suggestion does not save or choose a new account automatically.
Real HA migration UI and unloaded-handler behavior still need verification.
The previous batch passed 706 Python and 13 JS tests, 441 Native executions
and 149+149 scenes; Hassfest passed. HACS Topics and Brands remain outstanding.
This batch requires its own CI before beginning empty-install work.

### Batch 2 correction

CI #46823522042 ran 709 Python tests with one new fixture error.
The history-source suggestion requires an ACTIVE, reviewed binding,
but the new test used a CANDIDATE produced by proposal(). The fixture
now explicitly tests rejection of the candidate and acceptance of the
active binding; the production guard is unchanged.

Hassfest correctly requires intent_script in after_dependencies while
the opt-in migration tool imports ScriptIntentHandler. Restore this
optional ordering declaration and its test. Do not circumvent HA's
dependency validation via dynamic import or suppress the check.
This supersedes the removal of the ordering declaration described
above. The integration still runs without Intent Script installed or
configured; normal setup and editor opens do not inspect its handlers.
Removing this remaining optional dependency requires retiring or
redesigning the migration tool, not merely deleting a manifest field.
Native execution modules remain outside the installation package.
No new business logic changes. Await a complete independent CI run
before continuing to the empty-install stage.

## Batch 3 — first-install reviewed discovery

A fresh entry remains Native with an empty binding store until an explicit
confirmation. Add the integration first, then Options > Device bindings >
Review discovered candidates. The batch preview only includes nonempty
metadata/adapter proposals; existing decisions, duplicate targets,
invalid identities and collisions are not overwritten or silently selected.
The confirmed batch is re-evaluated against a fresh inventory and source
preview and committed once with the existing revision and atomic storage
guard. Empty or repeated reviews perform no binding writes. Individual
manual configuration remains available; history configuration is optional.
This is an HA-native options-flow onboarding route, not a pre-entry wizard.
A real HA new installation has not yet been exercised.

The corrected batch 2 CI #46825982055 passed 709 Python and 13 JS tests,
441 Native executions, 149+149 scenes and Hassfest. HACS only Topics and
Brands remain. Batch 3 must independently pass CI.

## Batch 4 — conservative generic discovery and production adapter hook

Exact bilingual aliases map recognized HA area names to the existing
semantic room roles. Exact short fixture names, e.g. Ceiling Light,
require the correct area and a registered non-group light. Named ACs
and fans require the correct domain and room; thermostats are not
classified as air conditioners. Same-device Celsius temperature and
humidity and curtain class constraints remain. Unknown areas, generic
bedroom names and different semantic roles are not silently merged.
Multiple matching candidates remain ambiguous.

The production editor now calls discover_configured_roles for normal
and explicit legacy previews. This invokes the existing exact adapter
matcher with a verified-rule registry and explicit target routes,
rejects automatic activation and invalid entity categories, and
surfaces adapter issues. The production vendor registry is intentionally
empty pending actual verified manufacturer/model/platform/translation-key
samples. Synthetic rules are used only for regression tests. This
improves discovery across supported semantic slots, not arbitrary
room/fixture counts or vendor coverage. Confirmed bindings, exclusions,
query capability IDs, business calculations and storage format are
unchanged. Real installations and concrete vendor samples still need
validation.

Batch 3 CI #46826970405 passed 715 Python and 13 JS tests, 441 Native
executions, 149+149 scenes and Hassfest; HACS Topics and Brands remain.
Batch 4 adds five regression tests and requires independent CI.

## Batch 5 — native settings navigation and fallback picker

Replace the radio-plus-submit settings form with HA's native async_show_menu.
Use localized menu_options in strings/en/zh-Hans; three existing entry points
are retained. The diagnostics page belongs to batch 8. Both the initial
configuration and basic options expose a dropdown of loaded conversation
entities and legacy agents, using the same two families as HA Core 2026.11.3
conversation/agent/list. Keep stored IDs, disambiguate duplicate display names,
exclude Nexora's own entry ID, preserve an unavailable unchanged selection
without silently switching and reject a newly supplied invalid agent.
Migration guards remain on each menu entry. No provider or storage changes.
Stage 6 handles binding-specific group/status labels and stage 7 handles
history report localization; full configuration localization is not yet done.
Real HA UI testing remains outstanding. Batch 4 CI #46827703200 passed 720
Python and 13 JS tests, 441 Native executions, 149+149 scenes and Hassfest.
HACS Topics and Brands remain. Batch 5 adds two targeted tests.

## Batch 6 — grouped device binding UI

Native binding menu partitions all existing semantic groups into utilities,
lights, appliances and home status. Each category uses a restricted group
selector and localized action labels. Distinguish saved, excluded, candidate,
ambiguous and unconfigured decisions; a saved decision is not an online-state
claim. Keep original IDs as option values, not display names. English labels
cover every existing group, including Home subgroups. User-defined names
remain visible. Reviewed mapping displays include friendly names plus actual
entity IDs for disambiguation. Raw import failure reason codes remain in
technical detail. Batch review is independent of category. Legacy import is
in maintenance, and cache retirement is shown only if the known old role
is present in an eligible stored group; actual source checks still run
before retirement. No handler scan just to render maintenance.
No change to binding storage or providers. Three new targeted tests.
Batch 5 CI #46828694977 passed 722 Python, 13 JS, 441 Native and 149+149
scenes, Hassfest; HACS Topics/Brands remain. Batch 6 needs independent CI.

### Batch 6 correction

CI #46830051036 passed 724 of 725 Python tests, 441 Native
executions and 149+149 scenes; Hassfest passed. JS tests were not
reached because the Python job failed. The maintenance visibility
fixture wrote an out-of-band backend snapshot after the shared editor
had loaded revision 0. The editor intentionally holds its authoritative
in-memory snapshot. Correct the fixture to simulate a fresh editor
and storage after seeding persisted revision 1, asserting both the
old revision and the newly loaded snapshot. Retain the original menu
visibility and zero-write assertions. No production logic or safety
guard is changed. Independent CI required before batch 7.

## Batch 7 — historical source configuration and verification display

Discover SGCC suffix candidates from a read-only bounded schema query.
Require exactly one daily and one monthly table with the same underlying
numeric identifier. Offer shortest unambiguous suffixes of 4–8 digits,
never entire identifiers, and retain manual suffix entry. No account
assignment or automatic selection from schema discovery. Existing
confirmed-binding defaults and stored options are preserved. Candidate
list shows at most 32 entries. No query calculation or data-source changes
beyond sharing the strict table name matcher. Friendly Chinese/English
count-only reports distinguish source readiness from parity and complete
coverage; actual audit statuses and retirement checks unchanged.
Unchanged semantic source configuration ends with a read-only result
and abort, not an options save, so no reload listener runs. Changed
configuration retains explicit confirmation and stale-option protection.
Stage 6 corrected CI #46831000314 passed 725 Python, 13 JS, 441 Native,
149+149 scenes and Hassfest; HACS Topics/Brands remain. Batch 7 adds
five tests; real HA UI and local DB discovery still need acceptance.

## Batch 8 — measurement before optimization

Keep legacy route elapsed counters unchanged. Add bounded, request-context
in-memory timing of overall calls, profile preparation, registry scan,
binding projection, recognizer index construction, availability assessment,
recognition invocations, Native execution, history read and upstream AI
delegation. Stages overlap (e.g. history is inside Native) and invocation
counts differ from query counts. Completed means returned, not necessarily
successful business data. Fixed separate Native/session/history failure
categories and exception/timeout/cancelled timings. No raw exception text,
account selectors, speech, IDs, samples or disk writes. AI timing is
end-to-end delegate call, not model inference or network decomposition.
Native execution may return an error normally; consult failure counters.
Add read-only localized runtime diagnostics and a separate performance key
in downloadable HA diagnostics. No cache, timeout or routing change.
Counters reset on agent recreation; real HA measurements are pending.
Batch 7 CI #46832604870 passed 730 Python, 13 JS, 441 Native, 149+149
scenes, Hassfest; HACS Topics/Brands remain. Four new tests for batch 8.

### Batch 8 correction

CI #46834233087 executed 734 Python tests with one error in the new
Native failure-classification test. Menu._query requires an explicit
params argument even for a fixed capability; the test omitted it.
Supply an empty parameter dictionary for the fixed water-balance
capability. Keep the intentionally changed read_only contract, the
expected rejected execution, and all timing and failure assertions.
No production code changed. Native coverage remained 441 executions
and 149+149 scenes, Hassfest passed; JavaScript tests were not reached.
Repeat full CI before proceeding to batch 9.

## Batch 9 — release documentation and packaging preparation

Corrected batch 8 CI #46835055331 (f6d5a1b) passed 734 Python,
13 JS, 441 Native executions and 149+149 scenes, Hassfest. HACS
reported only Topics and Brands failures. Update both READMEs,
changelog and candidate release/installation/acceptance guides to
reflect the single Native runtime and explicit Alpha.9 migration boundary.
Add local square PNG brand assets with a provisional original N monogram.
Repository Topics are empty and must be configured via repository settings;
they cannot be set by a source commit. Keep all CI checks enabled.
The manifest and probe remain at the Alpha.9 version pending batch 10's
coordinated version bump and final fixed-SHA validation. No release or
main update in this batch. Real HA acceptance remains outstanding.

## Batch 10 — final version and release verification

Batch 9 commit 4aad574 passed CI #46835852103 (attempt 2):
734 Python tests, 13 JS tests, 441 Native executions, 149+149 scenes,
Hassfest, and all 10 HACS checks. Topics were configured on the repository;
local PNGs passed Brands. Set manifest and full probe to 1.0.0-beta.1,
rename browser report/stop/running identifiers to Beta1, and assert that
the simulated traversal report agrees with manifest while version_verified
remains false until manual verification. Retain older specialized probes
as historical scripts. Update release documentation without claiming final
CI or live acceptance. No provider or routing code changes. Final release
requires successful CI on this exact new SHA and a matching pre-release tag.
