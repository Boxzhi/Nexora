# RC.1 distribution and release preflight

Status: phase 7C review, not a release authorization. RC.1 is unpublished.
The maintainer has explicitly ruled out HACS default-catalog/Marketplace
submission. Distribute via GitHub Releases and HACS custom repository
installation only. Keep HACS and Hassfest validation; neither is a
catalog approval. Do not submit brand assets to another repository.

## Repository review (phase 7B baseline b40907c)

| Item | Verified result |
| --- | --- |
| Repository | Public Boxzhi/Nexora; default branch main |
| License | MIT; root LICENSE |
| HACS | Root hacs.json, name Nexora, minimum HA 2026.11.3 |
| Integration layout | One domain at custom_components/nexora; 110 tracked runtime files (Python, JSON, PNG) |
| Manifest | Domain nexora; service; config_flow true; conversation dependency; recorder after_dependency; requirements empty; documentation, issue tracker, codeowner present |
| Version | RC branch manifest intentionally 1.0.0-beta.2 until phase 8 |
| Brand | Existing brand/icon.png and brand/icon@2x.png inside the component; retain unchanged |
| Catalogs/translations | Four built-in JSON catalogs; strings.json, en.json and zh-Hans.json present |
| Delivery | Standard tagged repository tree; no zip_release, filename, content_in_root or persistent_directory override |
| Validation | CI #47030542783: 787 Python, 16 JS, HACS (all 10 checks), Hassfest |
| Published baseline | v1.0.0-beta.2 tag and main both 4907d457dafc47c026cac1f0d1e5d4d1dad232e5; published pre-release with no uploaded assets |
| RC tag | v1.0.0-rc.1 absent during review |

The installed integration path is `<HA config>/custom_components/nexora`.
HACS manages the integration tree; the binding store under .storage and
source databases live outside that tree. Do not add a persistent_directory
override or bundle runtime state. No tracked database, bytecode or YAML
files found in the component at the reviewed SHA. Historical examples and
docs outside the component remain in GitHub and are not runtime prerequisites.

The HACS integration docs describe the standard directory layout, local
brand assets, required manifest keys and release selection. The general
docs describe root hacs.json and optional release ZIP configuration.
References checked on 2026-12-03:
[Integration](https://www.hacs.xyz/docs/publish/integration/),
[General](https://www.hacs.xyz/docs/publish/start/),
[Installation path](https://www.hacs.xyz/docs/use/repositories/type/integration/).
No default-catalog submission review is in scope.

Observed nonblocking warnings: HACS manifest has no categories; checkout
action uses a deprecated Node.js 20 runtime. All jobs passed. Do not
change manifest semantics or validation workflow solely for catalog
submission. Recheck warnings at candidate validation; no claim of a
warning-free run.

## Phase 7D — final pre-packaging review

See [phase 7D acceptance evidence](rc1-prepackaging-acceptance.md).

- Verify exact RC branch head and complete CI at that head.
- Check code changes against Beta.2, frozen provider calculations,
  binding schema, runtime and caller rules.
- Review README/guide consistency and remaining live acceptance gaps.
- Keep main and published tags unchanged. No version bump or release yet.

## Phase 8 — versioned candidate checklist

See [phase 8C archive gate](rc1-package-review.md) and [phase 8D candidate freeze](rc1-candidate-freeze.md).

- Set manifest version to 1.0.0-rc.1, keep HA minimum 2026.11.3.
- Prepare RC-specific release notes, changelog, README status and probes.
  The existing full_probe.js and beta2_followup_probe.js must not be
  treated as RC version evidence. Preserve historical Beta.2 behavior or
  retain version-specific probes, and verify expected/actual manifest
  before accepting results.
- Review package paths and resource files at the exact candidate SHA;
  verify no local state or credentials are shipped.
- Execute complete CI at candidate SHA: at least 787 Python and 25 JS
  baseline, HACS and Hassfest, and all required regression matrices.
  Do not weaken assertions or accept an unrelated successful run.

## Phase 9 — publish and live acceptance

Use an explicit approved target SHA with successful full CI. The
existing Beta.2 publisher branch is isolated and pins a Beta.2 target,
run ID, tag and version; do not rerun it for RC.1 or merge it into main.
If a publisher workflow is needed, isolate it, pin the new target/run,
and verify head SHA, manifest and CI conclusion before release creation.
Check that the tag is absent or already points at that exact commit;
never force-move a tag. Publish v1.0.0-rc.1 as a GitHub pre-release,
not as latest stable. No uploaded ZIP is required for the existing
HACS repository-tree delivery model. Verify release/tag/commit,
manifest, prerelease/draft status and accessible installation files
after creation.

Do not claim HACS download, upgrade or HA setup has been live-tested
until the actual candidate is installed and checked. Test existing
Beta.2 in-place upgrade before any destructive removal test; use a
separate test instance/backup for fresh install or permanent removal.
No automatic sync to main until explicitly approved under the release
gates. Stable release assessment is separate and does not include a
HACS application.

[Development record](rc1-development.md) · [User guide](rc1-user-guide.md)
