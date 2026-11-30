# Native lights migration — stage 4.1 contract

Baseline: v0.5.7-preview, local user-provided lights Intent Script v1.1.0
and its corresponding Custom Sentences. Private entity IDs and names are
not included in this document or in fixtures.

144 legacy capability IDs: 11 scopes (all + ten local areas) x nine
metrics, plus 15 fixtures x three metrics. Preserve the existing 37 scenes.

Scope metrics: total, list_on, list_off, count_on, count_off, all_on,
all_off, offline, abnormal. Distinguish on/off/unavailable/unknown; only
explicit on/off is known. Missing entity is unknown. Total counts configured
members without reading live states. A positive counterexample proves
not-all even if other states are unknown. Never infer all-on or all-off
from zero known lights in an empty scope. For list/count/all/abnormal append
unavailable and unknown evidence; offline includes unknown separately.

Fixture metrics: single_state, brightness, temperature.
- unavailable and unknown state take precedence over capability checks.
- supported_color_modes absent: support unknown; onoff alone is unsupported.
- brightness supports brightness/color_temp/hs/xy/rgb/rgbw/rgbww/white.
- brightness requires on, a non-boolean finite number 0..255; round(value*100/255).
- temperature requires color_temp support, on and current color_mode=color_temp.
  Prefer valid color_temp_kelvin in (0,100000], else color_temp in [10,1000000]
  mired converted to Kelvin via round(1000000/value). Reject bool, NaN, infinity.
- no stale live value on off or non-temperature mode. Preserve original
  Chinese speech contracts, including punctuation and order of fixtures.
- Structured native facts must carry independent quality and source/time
  metadata. Legacy scene rendering may consume compatible speech temporarily.

Migration boundary: opt-in native execution only for validated light queries.
Other legacy providers and all nine YAML remain until their own migrations.
No global HA device control or native sentence-trigger execution is introduced.

## Alpha opt-in bridge and acceptance

Enable the experimental native lights option in the Nexora integration options.
The default remains legacy; disabling the option reloads the entry and restores
legacy execution. The alpha intentionally preserves the installed light template
as a verified mapping source, and existing sentences for strict fixture mapping.
It never calls the light Intent Script in the opt-in path. Other modules retain
their existing legacy behavior. Do not remove any of the original nine YAML files.
The standalone discovery coordinator is not yet the production binding authority.

Run scripts/native_lights_probe.js in the HA frontend developer console, once in
legacy mode and once in native mode. Set window.__nexoraLightsMode to "legacy"
or "native" before running it, to label the result (this does not change config).
Compare the 37 scene paths and replies when real device states have not changed.
Download Nexora diagnostics after the native test: the native_lights:completed
route counter must be present and native_lights:error absent. Probe success alone
does not establish which backend executed. Actual HA/WeChat validation is required.
F10 external route issue remains independent. No device control is tested.

The legacy Jinja test fixture contains the original fingerprint-verified logic,
with all household entity IDs replaced by synthetic fixtures. It is test-only.
