# RC.1 — phase 8C distribution snapshot review

Review baseline: `fa15a83987e80798ccc70f8ace096972d33ec400`, exact CI
[#47043967506](https://github.com/Boxzhi/Nexora/actions/runs/47043967506):
787 Python, 25 JavaScript, HACS and Hassfest passed. Native simulated
dispatch 441, 149 numeric/149 natural visible scenes, 777 scene aliases.
The new version-specific browser probes pass synthetic regression only.

## Candidate installation inventory

The complete non-truncated Git tree at this baseline contains 110 regular
tracked files below custom_components/nexora, totaling 1,255,492 bytes
(uncompressed file content, not download size). All are Python, JSON or
PNG. The component has four capability catalogs, 1,696 grammar rows,
strings and two translations, two local brand icons, and the entrypoints
and direct history readers. No separate add-on, uploaded ZIP, YAML
prerequisite, stored credentials/database file, historical reference
tests or probe script is part of the integration directory by path.
This is a path/resource audit, not a secret-scanner guarantee.

## Automated archive gate

Run `python scripts/rc1_package_check.py` from the committed checkout.
The gate reads `git archive HEAD` into memory (does not create or publish
a ZIP), checks regular archive entries, the single integration directory,
frozen file inventory and types, retired module exclusion, manifest and
HACS metadata, storage schema, capability IDs/counts, grammar rows,
translation structure, PNG headers/dimensions, documentation links and
version-specific vs historical probe identifiers. Reports exact SHA and
aggregate package inventory. No HA access or new dependency. Existing
CI tests remain unchanged; a new explicit archive check is added.
The archive gate passed at `787178d` in [CI #47044563611](https://github.com/Boxzhi/Nexora/actions/runs/47044563611), with the expected inventory, 256/512 PNG sizes, and exact SHA. Recheck the final frozen candidate's CI before publishing. No claim of actual HACS installation.

The fixed file count and version are RC.1-specific pre-release gates;
review and update them explicitly when packaging a later candidate.
GitHub source archives include repository documentation and tests, but
HACS installs the integration subtree. Keep its standard download layout.

## Release boundary

The candidate manifest is 1.0.0-rc.1, minimum HA Core 2026.11.3.
The published Beta.2 tag and main remain unchanged. No HACS default
catalog/Brands submission. Final candidate CI and immutable publication
target are phase 8D; real upgrade, HA values, and transport verification
are phase 9. Do not infer live acceptance from archive or CI success.

[Release preflight](rc1-distribution-preflight.md) · [Live acceptance](rc1-release-acceptance.md)
