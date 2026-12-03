# RC.1 development and release gates

Baseline: `v1.0.0-beta.2` at `4907d457dafc47c026cac1f0d1e5d4d1dad232e5`.
See [Beta.2 final acceptance](beta2-final-acceptance.md).
Branch: `dev/v1.0.0-rc.1`. Phase 1 changes documentation only.
The manifest remained 1.0.0-beta.2 through phase 7 and is bumped to
1.0.0-rc.1 in phase 8A. No release or main update is authorized by this phase alone.

## Frozen scope

Retain four Native providers, their calculations and data contracts; the
443 registered capabilities and 150 designed scenes; independent Native mode;
existing binding and history selection; finite query grammar and guarded
fallback. Do not introduce device control, new persistent history caches,
new runtime dependencies, or changes to external message-channel repositories.
Fix demonstrated defects with regression evidence; explicitly review any
unavoidable changes to contracts or counts. Audit caller admission and
external agent trust boundaries as they actually exist, without assuming
that local fallback protection provides authorization.

## Stages

| Phase | Scope | Exit gate |
| --- | --- | --- |
| 1 | Acceptance archive and branch baseline | Documentation-only diff, immutable release verified, full CI |
| 2 | Branch and repository layout | Synchronize main to the verified Beta.2 release by fast-forward; audit branch/workflow isolation and installation guidance |
| 3 | Architecture and code | Audit lifecycle, async cancellation, storage, errors, redundant code, dependency and permission boundaries; focused regressions for fixes |
| 4 | Natural language and menu | Inventory contracts, collision and date/follow-up tests; preserve information and equivalent execution |
| 5 | Configuration and UI | Preserve fields, binding persistence and selectors; improve wording, order, diagnostics; validate actual HA form contracts |
| 6 | Installation and lifecycle | Fresh install, Beta.2 upgrade, reload/unload/remove and reinstall; distinguish mocked tests from live evidence |
| 7 | Docs and release readiness | Public-safe docs, custom repository installation, license, manifest, HACS metadata and release structure; no default-catalog or Brands submission |
| 8 | Versioned candidate and CI | Set RC.1 versions and probes, review exact release SHA, complete unchanged or stronger CI; no relaxed acceptance |
| 9 | RC.1 pre-release and live acceptance | Verify tag/manifest/CI and pre-release metadata; real HA and WeChat tests, no unverified live claims |
| 10 | Stable release assessment | Review blockers, fresh installation and Beta.2/RC upgrade compatibility, security and documentation; separate decision to publish stable via GitHub Release only |

Each code phase requires an explicit diff review, relevant focused tests and
full CI on the exact branch head before proceeding. Failed CI blocks the
next phase. The minimum regression baseline is 748 Python tests, 16 JS,
441 simulated Native executions, and 149+149 visible simulated scenes;
counts alone cannot prove coverage. Live visibility is configuration-specific.
Cold/warm timings are comparative observations, not hard thresholds.

## Phase 1 — archive

Confirmed the final Beta.2 tag and development branch both point to the exact
successful CI SHA; main is still 0.3.1, 222 commits behind with no exclusive
commits, as observed before this phase. Archive only anonymized aggregate
acceptance results, not household data or raw reports. Create the RC branch
from the validated tag, preserving production files, tests, workflow and
prior tags. Phase 1 CI must succeed before phase 2.

## Phase 2 — repository synchronization and supported installation paths

Phase 1 validation [#46855882759](https://github.com/Boxzhi/Nexora/actions/runs/46855882759)
succeeded (tests, HACS, Hassfest) at `eb987cec59bcb6e8cff6d5fdb6d4ec816699b852`.

The maintainer confirmed on 2026-12-02 that there are no users of earlier
versions and the only current installation runs Beta.2. Accordingly, RC.1
acceptance covers fresh installation and upgrades from Beta.2, not Alpha,
Beta.1 or 0.x migration. No new compatibility adapters or migration schemes
for those earlier versions are required. Existing legacy gate and optional
import are not removed in this documentation phase; their purpose and
possible removal will be reviewed in architecture/lifecycle audit. Rejecting
malformed state is distinct from supporting old releases. Retain published
tags and historical migration documents as records, not required RC steps.

Main moved from `33839eecc007f6a804fe900d4fd51e81e543e645` (0.3.1)
to `4907d457dafc47c026cac1f0d1e5d4d1dad232e5` (Beta.2) by verified
fast-forward, 222 commits ahead and none behind, without force. Main now
matches the accepted published release exactly. The RC development branch
remains separate, and no RC release or version bump occurs in this phase.
There is no stable release yet. Normal installations should select the
published compatible version explicitly.

Repository review: the current main and RC branch contain only the validation
workflow under .github/workflows. The inspected Beta.1, Beta.2 and Alpha.9
publisher branches have distinct branch-scoped release workflows; the
Beta.1/Beta.2 workflows verify pinned target, manifest and successful CI.
Do not merge these publishing branches into main or RC. Historical branch
cleanup is nonessential and no branch or tag is deleted. Keep main at the
validated release until a new candidate has passed its gates and the
maintainer approves synchronization. RC documentation and install guidance
will be revised in phases 6–7 around the confirmed two installation paths.

Phase 2 modifies only this document in the RC branch. Run full CI on the
exact new SHA before phase 3. Main validation is also checked separately
when triggered by the fast-forward.

## Phase 3A — single-runtime setup

Phase 2 RC CI #46856869572 and main CI #46856761724 passed. Remove
the Alpha cutover marker as an active setup/options gate, including the
twelve config-flow checks and obsolete translations. New installations
do not create the marker. Existing Beta.2 data/options remain unmodified
on startup; basic options continue overriding entry data. Require valid
current fallback/account settings (including no self fallback) rather than
a historical mode flag. Keep binding schema, discovery, history sources and
all four Native providers unchanged. Existing explicit option-save filtering
of obsolete switches is retained for now; no automatic cleanup write.
Replace historical cutover assertions with single-runtime, configuration
validation and preservation regressions. Fresh and Beta.2 entry setup/unload
are tested through HA-free doubles. No live claim until RC acceptance.
Remaining legacy import, retired history role handling and lifecycle audit
are separate phase 3 work; CI pending.

## Phase 3B — remove live legacy Intent Script import

Phase 3A CI #46857890735 succeeded. Remove the legacy import entry,
six localized forms, option handlers, editor migration callback and batch
import API. The production discovery entry accepts only current inventory,
metadata and verified adapter rules; it no longer accepts historical
template sources. Drop intent_script from manifest after_dependencies;
retain recorder ordering. Existing legacy-origin serialization values are
not changed. No automatic write, deletion or reinterpretation of existing
bindings. The temporary maintenance menu is now only exposed when a
known retired cache role exists (phase 3C reviews that remaining feature).
Keep shared strict identity/preview/collision/atomic-write checks for
explicit batch discovery. Replace legacy-import flow/editor assertions
with current discovery regressions for preservation, invalid candidates,
changed preview and conflict checks. The pure historical template parser
and old parity fixtures still exist as test references in production
modules; audit their relocation/removal in phase 3E, rather than changing
provider contracts in this phase. Full CI pending.

### Phase 3B corrective review

CI #46858634722 ran 748 Python tests: 746 passed, one failure and one error;
HACS and Hassfest passed. JS was not reached. The dependency assertion still
expected intent_script after its deliberate removal. The new skipped-candidate
test used binary_sensor for the home.lid contact role, whose existing domain
contract is sensor; proposal construction failed before identity validation.
Correct both test fixtures/assertions without changing production code,
role constraints or failure reporting. Re-run complete CI before phase 3C.

## Phase 3C — remove retired-cache maintenance and direct source verification

Phase 3B corrective CI #46859118868 passed. Remove the remaining maintenance
menu, retirement forms and editor mutation API, including fixed obsolete
cache entity names. Existing snapshots (including any historical role values)
are read unchanged; no storage schema change or automatic data deletion.
Independent runtime already excludes historical cache refs from its actual
history projection. Keep that behavior, all source selectors and provider
calculations. The history verification UI now reads configured direct sources
only, with record counts, duplicate periods, invalid values and incomplete
coverage warning. It no longer reads or compares legacy cache entities.
Suggest SGCC selectors only from confirmed/manual active bindings, preserving
explicit blank and user choices. Keep historical pure parity helpers and tests
for phase 3E review. Tests replace retirement-specific assertions with
no-mutation/no-maintenance regressions, current source-only preview and
localized health reports. Full CI pending.

## Phase 3D — agent lifetime and owned request cancellation

Phase 3C CI #46859693917 succeeded. Previously unload only marked the runtime
closed and unregistered the agent; in-flight requests (including AI delegate)
were not actively cancelled and session maps were retained until GC. Each
IndependentAgent now owns a tracked task for each request, awaited by the
caller; close invalidates the runtime, clears local and AI conversation state,
cancels those tasks and waits at most one second for cooperative termination.
No cancellation of HA caller tasks; caller-initiated cancellation still
propagates. Old agents reject new requests and discard late responses, including
a delegate that catches cancellation. No guarantee of cancelling remote AI
processing or executor threads already running. No persisted data changes;
the binding editor remains shared across reload to serialize writes and
preserve the authoritative snapshot. Permanent removal/storage cleanup will be
reviewed separately in phase 6. Add mock tests for pending profile, late AI,
caller cancellation, and closed-agent rejection. Existing request and binding
revision checks remain. No change to caller admission, native computations,
fallback policy or providers. Full CI pending.

## Phase 3E.1 — isolate historical discovery implementation

Phase 3D CI #46860292545 passed. The old opt-in discovery coordinator,
registry watcher, generic binding manager, classifier and template importer
are not the current ProviderEditor/per-request projection path. Move these
five files byte-for-byte into tests/legacy_reference/discovery and register
them in the existing synthetic-package reference loader. Keep their tests,
including lifecycle, reconciliation, and parser regression coverage. Keep
shared scanner, storage, resolver, adapter rules, capability definitions,
and current provider roles/profiles. New AST and package-boundary tests
reject direct production imports of the archived modules. The audit is
not a proof against arbitrary dynamic imports; mixed historical/live modules
(binding extractor, provider-role parser, history comparison, execution
helpers) require separate dependency review in 3E.2. No runtime behavior,
provider calculations or stored data intentionally changed. CI pending.

## Phase 3E.2a — separate historical role parsing and cache comparisons

Phase 3E.1 CI #46861064114 passed. Remove the historical template argument
and parser from current provider_roles; archive the parser and historical
candidate merge in the synthetic-test-only provider_role_templates module.
Current metadata/adapter discovery and all group contracts remain intact.
Archive the cache parity report and comparison functions in history_comparison,
sharing the unchanged period/value indexing validator. Current history health
reports now carry only source counts, duplicates and invalid records; no
cache fields. Preserve direct-source status semantics and report wording.
Retain historical comparison and template regression tests with explicit
reference imports; extend production boundary checks. The general binding
extractor, utility template parsing and shared capability constants still
need a separate dependency split (3E.2b). No business calculation or storage
changes. Full CI pending.

### Phase 3E.2a corrective review

CI #46861641362 completed with four Python test errors (751/755 passed),
HACS and Hassfest passed, JS not reached. Three provider profile parity
checks still referenced the removed production template API. The history
comparison test had a module alias shadowed by a local variable. Redirect
only historical fixture construction to provider_role_templates, leaving
current projection and discovery assertions on production modules. Rename
the comparison module alias to reference_history. No production changes,
no removed or weakened assertions. Require complete CI before 3E.2b.

## Phase 3E.2b — isolate template parser dependencies

Phase 3E.2a corrective CI #46862235336 passed. Move the general historical
binding extractor into tests/legacy_reference, using the existing synthetic
module loader (also enabled in the dedicated extractor tests). Move APP_FIELDS
unchanged to the appliance contract and keep the shared UNKNOWN identity in
capability.py for the old Resolver parity path. Keep current Utility Bindings
dataclass at its original import path, with template extraction and old
bind_profile moved to utility_templates in test references. Update historical
tests and bridges to use explicit reference imports, preserving identical
binding class identity. No production Jinja imports allowed by the new AST
test. This does not alter HA's own Jinja dependency or runtime providers,
capability catalog or persisted storage. Remaining legacy Resolver/executor
and unused helpers are reviewed in 3E.3. Full CI pending.

### Phase 3E.2b corrective review

CI #46862874767 passed HACS and Hassfest; Python ran 743 entries with
742 passing and one failed module import. The history_sources test module
contains 14 tests and still imported extract from the production Bindings
model. Redirect only this historical fixture import to utility_templates.
Expected full Python count is 756; no production changes, no altered test
assertions, and no removed coverage. JS was not reached. Full CI is required
before phase 3E.3.

## Phase 3E.3 — isolate historical executor and capability resolver

Phase 3E.2b corrective CI #46863288245 passed. Production executor retains
only ExecutionResult; archive strict historical HA intent dispatch and slot
matching in intent_executor. Production capability retains declarative
requirement validation and light dimension constants; archive the template
resolver, old binding validation and UNKNOWN identity in legacy_resolver.
Historical test adapters and bridge imports are redirected explicitly; the
result model remains shared. Extend AST boundary assertions to prevent these
historical APIs returning to the production modules. No production Native
dispatch, recognition behavior, configuration save semantics or provider
calculations intentionally changed. Shared routing hooks still serve both
the current implementation and historical parity tests, so do not remove
them merely due to old names. Keep historical option values inert and
preserve existing explicit-save filtering, as agreed in phase 3A.
Full CI pending; stage 3F will review complete diff and runtime dependency
boundary, rather than claim all possible dead code was removed.

## Phase 3F — cumulative architecture acceptance

Baseline: published Beta.2 `4907d457dafc47c026cac1f0d1e5d4d1dad232e5`.
Reviewed implementation head: `ce29ace9d758dd857024254440b085c308a563dd`.
CI [#46863920166](https://github.com/Boxzhi/Nexora/actions/runs/46863920166)
completed successfully: tests, HACS, Hassfest. Actual log counts: 757 Python,
16 JavaScript (all passed); 441 simulated Native executions, 2 hidden;
149 numeric and 149 natural-language visible scenes, 1 hidden. Visibility
in a real HA installation depends on current bindings and device support.

Cumulative compare: 13 commits ahead, 0 behind, exact Beta.2 merge base;
53 changed paths reported by GitHub, complete recursive trees verified.
Production files 116 -> 110; Python files 105 -> 99; total Python source
bytes 707865 -> 630959 (76906 fewer bytes, about 10.86%). All four catalog
blobs unchanged. Binding storage/schema, scanner and identity resolver,
core and data access modules, Native runtime, menu, scene layout and
language, query context, registered recognition and shared router match the
baseline by blob SHA. Of 68 audited files across these groups and providers,
only three differ: appliance contract (shared APP_FIELDS relocated),
utility bindings (historical parser removed), history audit (direct-source
health only). Provider calculation files and actual history-source readers
are unchanged. The validation workflow and hacs.json are unchanged.
Manifest dependencies: conversation; after_dependencies: recorder;
requirements: empty. Manifest version stays Beta.2 until phase 8.
Main remains at the exact published Beta.2 SHA.

Scope of intentional production changes: single Native setup, removal of
legacy import and cache retirement options, current-only history source
verification, cancellation/clearing of agent-owned requests and sessions,
and archival of unused historical discovery and execution code. No
migration or automatic deletion of stored bindings. Existing explicit
option-save filtering stays unchanged. Historical parity tests remain.
Retain shared routing hooks and serialized origin values rather than
pursue cosmetic deletion. Extend AST boundary coverage to reject direct
legacy HA intent registration imports and old recognition/dispatch calls,
and assert the runtime manifest dependency boundary.

Limitations: automated tests use HA doubles and fixtures; this does not
establish real RC.1 installation/reload or WeChat acceptance. Cancellation
cannot guarantee external AI/executor thread termination. Permanent
entry deletion/storage cleanup remains phase 6. No performance improvement
claim follows solely from file-size reduction. Static import checks are
not a proof against arbitrary dynamic imports. Final CI on this acceptance
commit must pass before phase 4. No release, main update or external
repository changes in this phase.

## Phase 4 — natural language and menu review

Phase 3F CI #47010552814 passed at e5dca1e. Architecture phase closed.
Phase 4A: freeze the existing 443 capabilities/150 scenes and inventory
scene membership by family, including registered individual metrics not
directly listed in scene members (not a claim of lost information).
Strengthen the existing no-YAML actual-agent scene matrix: every unique
registered scene phrase, not only the first phrase per visible scene, must
produce the same ordered executed IDs, exact slots and response as numeric
navigation, including parameter prompts. Hidden scene phrases must not
execute. Log exact visible/hidden phrase counts and per-family membership.
Existing individual Native dispatch and registered-template coverage remain.
No production modifications in 4A. CI pending; failures are evidence for
scoped correction, not grounds to weaken equivalence checks.
Next: 4B scoped ambiguity and alias collision audit (including configured
account/fixture labels); 4C date/period and follow-up review; 4D integrated
reply completeness and final scene parity review. Keep the menu size and
providers frozen unless a demonstrated issue requires explicit review.

### Phase 4A acceptance and phase 4B collision review

CI #47011362416 passed at df842bd: 759 Python, 16 JS, HACS/Hassfest.
All 770 visible exact scene phrases matched numeric execution IDs, order,
slots and final replies; six hidden scene phrases did not execute.
Catalog membership inventory: utility 136/136, lights 100/144,
appliances 75/78, home 44/85 (355 unique direct members, 88 others).
The 88 non-members are registered individual queries, not automatically
lost information; phase 4D must review integrated reply completeness.
Phase 4B adds actual IndependentAgent regression cases for configured
fixture names colliding with built-in aliases, including hidden brightness,
and NFKC/casefold-equivalent account names. Verify local ambiguity,
zero entity reads, no AI fallback, cleared prior focus, and unaffected
unambiguous queries. Existing recognizer/parser and planner collision
coverage remains. No production change in this commit; the expanded
tests must succeed before declaring collision acceptance. More complex
cross-route conflicts remain subject to evidence-based review.

### Phase 4B corrective review

CI #47012062346 ran 761 Python tests: 760 passed, one fixture precondition
failed. Account alias collision test passed; HACS/Hassfest passed; JS not
reached. all_inventory sets color_temp support for every synthetic entity;
the new test changed only the later Reader state, not inventory metadata.
Update the immutable inventory's light.b color_modes to onoff, matching
Reader state. Keep both visibility assertions, ambiguity/no-read/no-AI
assertions and the unambiguous positive control. No production change.
Require complete CI before 4C.

### Phase 4B acceptance and phase 4C calendar review

CI #47012548118 passed at 95f979e, including both configured alias
collision tests. Phase 4C found the non-parameterized registered repeat
path bypassed the existing relative-period anchor checks. Repeating
yesterday/last month/last year could silently move the requested date
across a calendar boundary. Share the period-change predicate with
account switching; reject stale relative repeats and clear their focus.
A balance-to-month clarification now records the date when the prompt
was issued and refuses a usage/cost choice after its month has changed.
An explicit leap-day repeat remains valid; explicit new period requests
still use the current turn. Add pure follow-up tests for day/month/year
rollover, absolute leap day, prompt anchor and an IndependentAgent
midnight replay with zero supplier/entity reads after rejection. Do not
change supplier period calculations or invent missing bills. Full CI
pending; remaining date/combined follow-up coverage reviewed after this
focused correction.

### Phase 4C final calendar regression

CI #47013470056 passed at da9cd14: 764 Python, 16 JS, 441 simulated
Native capabilities, 770 visible/6 hidden scene phrases, HACS/Hassfest.
Add 40 concrete supplier request date assertions for the two electric
accounts, water and gas (calendar day, month, relative and explicit
year). Add actual-agent leap-day repeat across New Year, explicit new
date and invalid/future day rejection without supplier reads. No further
production change. Existing integrated menu repeat policy deliberately
continues to request reselection after a day boundary, even when a
single-metric absolute-date repeat remains valid; this conservative
difference predates RC.1 and is not changed in this audit. These are
synthetic clock/source tests, not live HA acceptance. Require full CI
before 4D.

### Phase 4C acceptance and phase 4D.1 integrated coverage

CI #47014777126 passed: 766 Python, 16 JS, 40 civil-period request cases.
4A found 88 registered capabilities not directly included in scene members.
Source audit confirms one substantive gap: the Home overview evaluates
apps_running only, whereas apps_on distinguishes idle/paused but powered
devices and includes the gas heater (not proof of combustion). Include
the existing apps_on_all capability in the existing overview scene. Keep
both source replies and qualifiers, insert at the known home appliance
section boundary or preserve both on unfamiliar/partial output. Explicitly
retain the plain overview label and its registered overview sentence as
scene aliases so numeric and natural overview queries agree. No provider
calculation or new capability/menu entry. Inventory all remaining 87
non-member coverage links (44 light counts/all-state, 3 appliances,
40 Home). A coverage link is a semantic audit hypothesis, not evidence
of output equivalence under all partial bindings: lights/home binding
scopes differ, occupancy duration is current-state-only, utility alerts
are a subset of safety overview; preserve precise direct capabilities.
Add actual-agent idle AC/paused washer/heater scenario, source-preservation
composer test, and exact missing-ID coverage inventory test. Full CI
pending; remaining coverage validation is 4D.2. Do not claim all 88
were rendered in every state, or assume physical presence from Wi-Fi.

### Phase 4D.1 corrective review

CI #47017624548 ran 769 Python tests; 768 passed, one failed on the
historical total scene-member invocation count (expected 374, actual
375). HACS/Hassfest passed; JS not reached. The compare from eab1b73
to cdd3858 shows exactly one scene membership edit: add apps_on_all
to home.overview. The new coverage inventory, powered-on/operating
actual-agent test and partial composer test passed. Correct the old
invocation count to 375 and assert the exact ordered overview members.
Keep all per-scene Counter equality and existing 443-capability strict
dispatch coverage. No production changes in this corrective commit.
Full CI required before 4D.2.

### Phase 4D.1 acceptance and 4D.2 partial-data matrix

CI #47021231544 passed at 1f7d209: 769 Python, 16 JS, HACS/Hassfest,
375 cumulative scene-member invocations, 441 simulated Native
capabilities, 149 visible scenes, 771 visible/6 hidden exact phrases.
4D.2 adds a deliberately partial binding snapshot (15 groups, one
temperature-only room) with numeric/natural parity for nine integrated
scenes covering mixed on/off/unavailable/unknown lights, zero versus
missing temperature/lux/duration/battery/filter readings, family Wi-Fi
coverage, water leak, curtain position and washer shutdown. Inject one
registered member failure in the environment scene and verify valid
siblings remain attributed and no fallback occurs. Assert selected reads
are limited to the bound entities and the snapshot is not mutated.
Add focused composer regressions for either overview member failing and
partial light lists. No production change. These representative synthetic
cases complement the existing 443-capability, 150-scene and historical
provider parity matrices, not exhaustive proof across all possible
device states. Full CI pending before closing phase 4.

### Phase 4D.2 corrective review

CI #47022067736 ran 772 Python tests, 770 passed, two failed; HACS and
Hassfest passed, JS not reached. Nine representative partial-binding
scene comparisons completed before the injected-failure assertion.
The lighting composer fixture erroneously supplied five outcomes to
the four-member lights.all scene. Keep its four exact outcomes and
test the abnormal-count outcome in the existing two-member
lights.abnormal scene instead. The injected member failure correctly
returned native_error rather than native; the CI reply retained 0°C,
55% humidity, extrema and scoped coverage notes. Assert native_error
for this case only, and check both numeric and natural route parity,
the precise failed member and all four successful siblings. Preserve
the no-fallback, read scope, snapshot immutability and all prior
assertions. No production change. Full CI required before phase 5.

## Phase 4 final acceptance and phase 5 configuration UX

CI #47022669456 passed at 93d416d: 772 Python, 16 JS, HACS/Hassfest;
441 simulated Native executions, 149 visible scenes, 771 visible and six
hidden registered phrases, nine partial-binding scene comparisons plus one
injected failure with numeric/natural parity and 15 bound groups. Phase 4
closed. Registered 443 capabilities and 150 designed scenes preserved.
The remaining 87 coverage links do not prove equivalence in every
possible binding/state combination; keep all direct capabilities.

Phase 5 plan: 5A runtime diagnostics presentation; 5B basic settings and
history source configuration consistency; 5C device binding presentation
and edit/review flow; 5D complete form/translation/read-only regression.
Do not add configuration options or change persisted schemas. Preserve
Beta.2 data/options/bindings and read-only diagnostic completion.

5A: format performance rows in declared STAGES/OUTCOMES order rather
than completion/insertion order, with the complete request first.
Render only nonzero sample/failure rows; keep zero slow-call counts on
actual observed rows, all nonzero failure counts, existing units and
labels. Unknown keys remain excluded. No counter collection, diagnostic
JSON, option-flow semantics or provider changes. Add bilingual formatter
and read-only form tests with deliberately out-of-order rows, mixed
outcomes, zero counters and input immutability. The HA stock form's
submit-button caption is frontend-controlled; do not add a fake custom
button or claim it was changed to Done. Read-only abort completion remains
the existing behavior. Full CI pending before 5B.

### Phase 5A acceptance and 5B basic/history settings

CI #47023381621 passed at e63c4b0 (774 Python expected, all CI jobs
successful). Basic form previously created options even if effective
values were unchanged. End unchanged valid submissions with a read-only
abort reason; preserve options exactly, including inert legacy markers.
Compare effective settings as well as options at submit, so entry data
changes cannot be silently overwritten by an already-open form. History
captures effective labels/settings at open, uses them in the review,
and rejects a changed options/settings snapshot before saving. Add a
specific bilingual stale-settings message and unchanged-basic completion
message; no new fields or options. Keep explicit source confirmation,
advisory candidate discovery, saved selector defaults, and the existing
ability to explicitly save sources after an unsuccessful verification.
No provider or storage changes. Three new tests cover unchanged basics,
stale entry data, frozen history labels/reopen/save; adjust existing
stale-options assertions to the specific message. HA-free form doubles
do not verify stock frontend rendering. Full CI pending before 5C.

### Phase 5B acceptance and 5C binding UX

CI #47023984352 passed at 3fa2414, all jobs successful. Keep 83 group
definitions, original category/group order and saved/excluded suffixes.
For saved active bindings, distinguish unresolved or disabled references
from resolved temporarily unavailable references using IdentityResolver;
never mark an entity healthy solely from a saved decision. Use the same
discovery_candidates eligibility for displayed candidate counts and
individual confirmation. Do not add fields or change binding persistence.
Empty batch review now exits read-only instead of creating an options
entry, avoiding a redundant configuration update. Manual retry retains
submitted names, valid reviewed entity selections (including explicitly
blank roles) and valid sensor kind/account label field values; reject
invalid selections as before, do not offer missing/disabled submitted
IDs, reset confirmation. The existing explicit full-role replacement
contract remains; this is not automatic migration or rebinding.
Add bilingual health/rename/order tests, edit retry/default tests and
strengthen empty review test. No Provider computation or storage schema
change. Native HA selector rendering and actual reload listener remain
for live acceptance. Full CI pending before 5D.

### Phase 5C acceptance and 5D final configuration regression

CI #47024955947 passed at 5405b26: 779 Python, 16 JS, HACS/Hassfest.
5D final audit checks English strings/translation equality, Chinese
key/placeholder parity, active literal error/abort translation keys,
all 83 group edit forms in both languages (166 checks), exact selector
domain/multiplicity, confirmation defaults, every translated form/menu
step and read-only completion without options or binding writes.
Add concurrent candidate/manual editor test to ensure a previously
reviewed candidate cannot overwrite a newer committed manual mapping.
Correct stale English legacy-mapping wording and align initial label
validation text with current primary-required contract in both languages.
No production logic, configuration fields, schema, or Provider changes.
The tests use actual flow methods with HA-free boundary doubles; HA
frontend button captions, native selector visual behavior and actual
reload callbacks remain for live acceptance. Full CI required before
phase 6 lifecycle work.

### Phase 5D corrective review

CI #47025714273 executed 781 Python tests; one comprehensive form
test failed in both language subtests, with the other 780 tests passing.
HACS/Hassfest passed; JS not reached. Both language passes reached the
empty batch-review form after checking all 83 groups and earlier
forms. The shared description placeholders included an unused mapping
key on binding_review_empty, although both translations require only
count/preserved/unresolved/details. Pass mapping only to the nonempty
review form. Keep the exact placeholder equality test unchanged.
Concurrent binding protection passed. Later history/diagnostic checks
in the new combined matrix were not reached, so require full CI before
closing phase 5. No binding, storage, calculation or schema change.

## Phase 5 final acceptance and phase 6 entry lifecycle

CI #47026250112 passed at 062fc8e: 781 Python, 16 JS, HACS/Hassfest;
83 groups x two languages, all translated steps and zero writes in
the configuration form matrix. Phase 5 closed.

Phase 6 scope: fresh install, Beta.2 -> RC.1, later RC.1 -> stable.
6A setup/upgrade data preservation, 6B reload/disable/enable and
in-flight request/editor boundaries, 6C permanent removal of only
entry-owned storage plus re-add, 6D lifecycle regression. No old
Alpha/Beta.1 migrations. The storage codec and core binding models
are byte-identical to Beta.2 (4907d45). 6A tests real setup and
IndependentRuntime.from_hass, real editor acquisition and storage
decode, with synthetic HA boundaries/backends: fresh empty store,
Beta.2-shaped schema-1 snapshot (83 decisions, 82 active and one
excluded), two configured electricity source selectors and gas
option, inert flags, custom name, invalid overlapping selectors.
Verify cold setup does not load or write storage, first session
restores exact snapshot and fresh entry hides all unconfigured
capabilities, two explicit historical queries use respective selectors,
unload closes agent, no fallback or configuration writes. Invalid
source options do not register agent/listener or load/write storage.
No production change. This is not an actual private Beta.2 store
export or HA upgrade; gas source execution is covered by existing
provider tests, not by this setup matrix. Editor eviction and
permanent deletion are separate subsequent steps. Full CI pending.

### Phase 6A acceptance and 6B temporary unload/reload lifecycle

CI #47027209718 passed at 774d21d, all jobs successful. 6B addresses
the retained editor in hass.data on temporary unload. Retire the
editor generation, clear its cached projection, then evict the exact
entry editor; no binding disk deletion or rewrite. An editor instance
owns an opaque in-memory review token; every mutation checks it as
well as the saved revision. Old forms cannot submit to either a
closed editor or a replacement editor even at the same revision.
Closing marks the editor closed immediately and waits for its existing
lock: an already-admitted storage write is allowed to settle, queued
mutations and an in-flight discovery preview that has not committed
are rejected. This deliberately favors storage consistency over a
strict unload deadline for editor I/O. Existing agent request
cancellation/late-reply protection remains unchanged. On setup
configuration failure after editor acquisition, retire that editor.
Test cross-generation form rejection, admitted-write serialization,
in-flight discovery rejection, and extend actual entry setup test
with disable/re-enable and update-listener reload, preserved exact
snapshot, fresh diagnostics and editor identity, no writes.
Private file removal and options-flow access after permanent removal
are phase 6C. External executor/AI cancellation is not guaranteed.
Full CI pending before 6C; no live HA disable or reload performed.

### Phase 6B acceptance and 6C permanent removal

CI #47027855776 passed at 0fbd299: 785 Python, 16 JS, HACS/Hassfest.
HA Core 2026.11.3 config_entries.py removes the registry entry before
calling entry.async_remove; helpers/storage.py Store.async_remove clears
pending listeners, invalidates its cache and removes the exact file.
Implement async_remove_entry with editor retirement followed by the same
validated private Store key used at creation. No globbing or config
directory cleanup, no decode required for corrupt data. Temporary unload
continues to preserve storage. get_editor now requires an existing
Nexora entry in HA's registry, preventing stale options flows from
recreating deleted stores. HA owns config-entry and registry cleanup;
Nexora does not delete external entities, YAML, SGCC, Recorder, or
another entry's files. The temporary-directory test uses actual codec,
editor and integration removal hook with a Store boundary double:
existing/missing/corrupt store, invalid path selectors, stale editor,
fresh re-add, byte-identical protected files. HA native Store behavior
was source-reviewed, not exercised in a running HA. If removal I/O
fails, propagate the exception; no claim that HA itself retries.
No storage schema or provider computation changes. Full CI pending.


### Phase 6C acceptance and 6D continuous lifecycle regression

CI #47028806916 completed successfully at 9e6cd17: 786 Python
tests, JS syntax and regression, HACS and Hassfest all passed.
Phase 6D adds a single continuous integration-hook test with a temporary
directory and HA boundary doubles. It loads the schema-1 83-group snapshot,
cycles setup/unload (reload and disable/re-enable boundaries), checks
agent/editor generation isolation, preserves exact persisted bytes and
settings, injects a removal I/O failure, explicitly retries removal in the
harness, re-adds under a new entry ID with empty options and bindings,
then explicitly saves a reviewed binding and reloads it. External files
and another entry remain byte-identical. No production code or storage
schema change. This is not a running HA lifecycle test and does not
assert automatic retry by HA. Full CI pending before phase 7.


## Phase 6 final acceptance and phase 7A README

CI #47029331398 passed at ee6de9d: 787 Python, 16 JS, HACS/Hassfest.
The continuous lifecycle matrix passed, including protected bytes and
explicit rebind after removal. Phase 6 offline gates are complete.
Phase 7A aligns both public README files with the current RC.1 runtime:
single read-only Native runtime, Chinese household grammar, bilingual
configuration, 443 capabilities / 150 scenes / 83 role groups, four
configuration entries, optional fallback and history sources, no YAML
prerequisite, fresh install and Beta.2 upgrade, temporary unload vs
permanent removal, access boundaries and offline/live acceptance split.
Historical migration and release documents remain unchanged, explicitly
historical. RC.1 is not published; manifest stays Beta.2 until packaging.
No release, main synchronization, HACS submission or production change.
Phase 7B will provide detailed user installation and configuration guides.
Full CI pending before 7B.

### Phase 7A acceptance and 7B user guides

CI #47029875146 passed at 3ebd602: 787 Python, 16 JS, HACS/Hassfest.
Add parallel English and Simplified Chinese RC.1 user guides and link
them from both README files. Cover requirements, HACS custom repository
installation, exact current configuration labels, explicit review and
full-group manual replacement, binding status/repair, optional source
selectors and verification, menu/follow-up usage, Beta.2 preservation,
temporary unload vs permanent removal, troubleshooting, diagnostics and
access boundaries. Source row limits are not coverage promises.
Use synthetic examples, no actual account selectors or device IDs.
Keep candidate-unpublished warning and historical docs unchanged.
Review relative link targets and bilingual section/table parity.
No production code, version bump, HACS submission or main update.
Full CI pending before phase 7C.

### Phase 7B acceptance and 7C distribution preflight

CI #47030542783 passed at b40907c: 787 Python, 16 JS, HACS/Hassfest.
Maintainer decision: do not submit Nexora to HACS default catalog or
Marketplace; retain custom repository installation and validation only.
Revise phases 7 and 10 to remove official submission gates. Preserve
existing local brand icons without external submission or redesign.
Review actual repository tree, metadata, published Beta.2 tag/release,
previous isolated publisher and current HACS installation layout.
Record the phase 7D, 8 and 9 release checks in
[distribution and release preflight](rc1-distribution-preflight.md).
Current manifest and Beta.2 probes intentionally stay Beta.2 pending
phase 8; no candidate version bump or release workflow execution now.
HACS emitted a nonblocking categories warning and checkout emitted a
Node.js runtime warning; all 10 HACS checks passed. No assertion of
live download/upgrade or official catalog compliance.
Docs only; no runtime, metadata, workflow, brand or main changes.
Full CI pending before 7D.

### Phase 7C acceptance and 7D pre-packaging review

CI #47031173464 passed at dfeca90: 787 Python, 16 JS, HACS (10 checks)
and Hassfest. Compare complete Git trees to the published Beta.2 SHA:
35 commits ahead, 75 changed paths at the reviewed target. Verify
catalogs, core models, data access, binding codec, group constructor,
provider implementation boundaries and regression matrices. Record
the three provider exceptions and remaining live/candidate gates in
[phase 7D pre-packaging acceptance](rc1-prepackaging-acceptance.md).
No newly demonstrated blocker for versioned candidate preparation;
nonblocking warnings and live acceptance requirements remain.
No production, manifest, workflow, main, release or tag changes.
HACS custom repository only, no official catalog/Brands submission.
Full CI at this documentation commit required before phase 8.

## Phase 7 final acceptance and phase 8A version metadata

CI #47031717733 passed at c507cb9: 787 Python, 16 JS, HACS/Hassfest.
Phase 7 is complete. Set only the integration manifest version to
1.0.0-rc.1, update current README/guide candidate status, add bilingual
release notes and prepend an unpublished candidate changelog entry.
Keep all published Beta.2 records unchanged. The notes cite verified
pre-packaging evidence, not final versioned CI or live acceptance.
No new runtime dependencies, business logic, schema, HACS metadata,
main change, tag or release. Existing Beta.2 probes intentionally
remain version-locked until 8B; do not use them as RC.1 live evidence.
Full CI at the 8A commit required before 8B.

### Phase 8A corrective review — historical probe version fixtures

CI #47033079204 at 485f47a failed only the JS regression step (14/16);
Python, JS syntax, HACS and Hassfest passed. Two existing historical
Beta.2 probe tests incorrectly coupled their expected version or positive
mock manifest to the current branch manifest. The phase 8A bump exposed
this test-fixture dependency. Keep both shipped historical browser
scripts byte-identical, and pin their positive mocks to 1.0.0-beta.2.
Retain exact expected/actual version checks, 29 follow-up cases, decorated
menu traversal, wrong-route failure and old-version rejection. Add two
explicit tests that assert the current manifest is 1.0.0-rc.1 and verify
both historical probes reject it before any conversation. Do not weaken
version enforcement or change the runtime. The JS suite grows from
16 to 18 tests. Require successful full CI before phase 8B, where the
dedicated RC.1 live probes and their own exact manifest gates are added.

### Phase 8A acceptance and phase 8B RC.1 live probes

CI #47043339592 passed at 6b0d01c: 787 Python, 18 JS, HACS/Hassfest.
Add independent rc1_full_probe.js and rc1_followup_probe.js; retain all
historical scripts/tests byte-identical. Both require exact installed
RC.1 before conversation. Full traversal covers all four visible modules,
ordered capability IDs and parameter parity, strict local navigation/
prompt/exit evidence, fail-fast route errors, and the existing four
historical aliases and data-quality classification. The follow-up
probe retains 29 default cases and optional AI, validates cleanup and
exact result count; manual source values remain independent. Add seven
browser-VM regression tests (25 JS total) and explicit workflow syntax/
test steps. Add the Chinese live acceptance guide with upgrade, manual
value/visibility review, RC-specific changes and actual transport checks.
No production code or manifest changes, no main, tag or release changes.
Full CI pending; no running HA was used. Do not treat visible-scene
traversal as exhaustive live atomic capability or alias coverage.

### Phase 8B acceptance and phase 8C distribution archive gate

CI #47043967506 passed at fa15a83: 787 Python, 25 JS, HACS/Hassfest.
Review the complete tracked component inventory (110 files, 1,255,492
bytes), metadata, 4 catalogs, bundled grammar, translations, brand
icons, historical probe isolation and current document/version links.
Add an explicit Git archive HEAD check to existing CI; no published
ZIP, runtime file or external dependency change. Update both README
files and release notes with the versioned 8B evidence and link the
live acceptance guide. See [package review](rc1-package-review.md).
The new archive gate and full CI must pass at this commit before 8D.
Main, existing tags and Release remain unchanged; no actual HA install.

### Phase 8C acceptance and phase 8D candidate freeze

CI #47044563611 passed at 787178d: archive gate (110 files, 1,255,492
bytes, 443 capabilities, 1696 grammar rows), 787 Python, 25 JS,
HACS/Hassfest. Phase 8D freezes the candidate after a docs-only status
review. Public versioned docs reference actual release availability
rather than permanently saying "unpublished"; live results remain pending.
Preserve the verified runtime tree, package gate, validation workflow
and all tests. See [final candidate freeze](rc1-candidate-freeze.md).
The exact resulting SHA and successful full CI must be checked before
phase 9; no self-referential SHA or CI claim in this commit.
Main and Beta.2 tag remain untouched. No RC.1 tag or release yet.
