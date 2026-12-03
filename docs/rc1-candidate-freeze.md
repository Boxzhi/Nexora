# RC.1 — phase 8D candidate freeze

This is the final pre-release documentation snapshot. The intended
publication target is the exact commit containing this record at the
end of phase 8D, only after its own validation succeeds. Record its
full SHA and successful run ID outside the commit (release operation
and release body); do not attempt a self-referential commit hash.

## Verified phase 8C evidence

Reviewed SHA: `787178d4c7cf25622b0fee2ae131dc38e62a79e6`.
[CI #47044563611](https://github.com/Boxzhi/Nexora/actions/runs/47044563611) completed successfully at that SHA.

| Gate | Verified baseline |
| --- | --- |
| Package archive | passed, 110 runtime files, 1,255,492 bytes |
| File types | 99 Python, 9 JSON, 2 PNG |
| Manifest | 1.0.0-rc.1 |
| HA minimum | 2026.11.3 |
| Capabilities | 443 registered, 441 simulated executed, 2 expected hidden |
| Scenes | 150 designed, 149 numeric / 149 natural, 1 expected hidden |
| Scene phrases | 777 total, 771 visible / 6 hidden |
| Bundled grammar | 1696 rows |
| Binding groups | 83 x 2 languages in form matrix |
| Binding store | Schema 1 |
| Brand icons | 256 x 256 and 512 x 512 |
| Python | 787 passed |
| JavaScript | 25 passed |
| HACS / Hassfest | passed |

Lifecycle isolation and protected bytes passed. The package check printed
its exact reviewed SHA and passed=true. These are offline checks, not
real installation, supplier value, frontend or channel evidence.

## Final commit and publication gate

Phase 8D only updates documentation: remove publication-time-dependent
wording from the public guides/notes so the tagged snapshot remains
accurate; leave the actual release page as the authority for availability.
Do not claim RC.1 is already downloadable before release creation.
Keep the runtime tree, package gate, tests and validation workflow
identical to the verified 8C snapshot.

Before phase 9, confirm the final development head is the intended SHA,
the full CI run at exactly that SHA succeeded (including archive gate
with matching SHA, Python >=787, JS >=25, HACS/Hassfest), and that the
release target has not changed. If any gate fails, do not publish.
Do not amend this frozen commit to record its own CI result; record
the result in publication evidence. Revalidate any subsequent change.

The published Beta.2 tag and main were independently verified at
`4907d457dafc47c026cac1f0d1e5d4d1dad232e5`. RC.1 tag and release
did not exist at 8C acceptance. Phase 8D creates neither.
Phase 9 must recheck those refs, publish only a pre-release at the
verified SHA, preserve all old tags, and verify actual release metadata.
Do not auto-merge main. No official HACS/Brands submission or uploaded ZIP.

Real HA upgrade and transport acceptance follow publication; stable
release remains a separate decision. Known nonblocking categories and
GitHub Actions runtime warnings are not treated as errors. No live
operation or data modification is performed in phase 8D.

[Distribution preflight](rc1-distribution-preflight.md) · [Live acceptance](rc1-release-acceptance.md)
