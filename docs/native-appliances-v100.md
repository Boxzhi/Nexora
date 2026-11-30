# Native appliances migration — stage 5.1

Base: v1.0.0-alpha.1, c81a1ed6cda9bc8638eb0faca677052f6c8e0a7e.

Original local intent_scripts/appliances.yaml speech body verified against
LuxeApplianceQuery fingerprint e9c8b6f0059bdc564395bba350f2d4f0228138040bf347d3642e3c15858b80c8.
The custom sentence file and existing catalog remain unchanged. No private
entity IDs or household configuration are committed.

78 registered queries: washer 19, two ACs 8 each plus 4 aggregate, bathroom
heater 16, airer 5, fan 5, purifier 13. Preserve the 24 appliance scenes.

## Required behavior
- Washer: distinguish abnormal, complete, scheduled, paused, running, standby
  and unsynchronized states; power off must not hide lifetime water/energy/cycles.
  Cycle-only readings require running/paused/completed, remaining time requires
  integer hours/minutes within original bounds, fault message is not full diagnosis.
- AC: recognized HVAC modes only; off gates current operating parameters but
  device-reported room temperature remains available with stale-read warning.
  Temperature bounds, exact enum translations and confirmed-on count retained.
- Bathroom heater: four independently reported functions; gate levels, heating
  target, sterilization duration and delayed-off values on their respective states.
  Temperature fallback and non-independent-room-temperature caveat retained.
- Airer: validate event types/timestamps and position; latest moving event
  only wins if strictly newer than final event; fault outranks movement status.
  Speed alone cannot determine direction; limits have asymmetric bounds.
- Fan: independent light, on/off gates other readings, percentage 0..100,
  mode and natural scene validation.
- Purifier: independent filter data; 15% threshold; fault and bitmask evidence
  assessed independently; TDS cannot establish drinking-water safety.
- All: unknown, unavailable, invalid numeric and state-limited readings must
  not be fabricated as zero. Preserve original Chinese replies and units.
- Native execution remains opt-in with a separate rollback option. All nine
  original YAML files are retained until their dependencies are removed.

## Alpha.2 implementation and test boundaries

- Readings use immutable, aligned state/attribute snapshots and stable entity
  identity; source metadata is retained in native facts. Numeric state strings
  are converted only after validity/bounds checks.
- Separate modules compute all 78 appliance metrics, with derived observations
  and limitations. Cumulative washer metrics use a lifetime period. The native
  provider returns typed facts plus compatibility speech for the existing scene
  composer; the final production-wide structured renderer remains future work.
- Airer position uses ISO-format event timestamps, not entity last_changed.
- The native bridge accepts only exact registered capability IDs and slots.
  It uses the locally fingerprint-verified template mapping, never renders it,
  and does not call a legacy Intent Script or AI after native failure.
- The option is independent of native_lights, OFF by default. Other modules and
  the existing discovery/visibility authority are unchanged.
- The original template fixture is test-only: its household mapping assignment
  was removed before gzip/base64 encoding. Decode with Python stdlib
  gzip.decompress(base64.b64decode(...)); the original AST fingerprint must
  match before any parity tests execute. Synthetic bindings and state/attribute
  profiles cover 624 individual comparisons and 96 scene comparisons.
- Automated HA boundary tests do not replace a real HA installation test.

## Real HA acceptance

1. Upgrade only Nexora to v1.0.0-alpha.2 and restart Core. Leave native lights
   configured as before and keep native appliances OFF for the first pass.
2. In the HA browser console set window.__nexoraAppliancesMode = "legacy";
   then run scripts/native_appliances_probe.js.
3. Enable the independent native appliance option. Set the label to "native"
   and repeat the probe with comparable real device states. The label is not
   a backend switch or proof of routing.
4. Download Nexora diagnostics and confirm native_appliances:completed is
   present/increases, with no native_appliances:error. Keep state-limit and data
   gap outcomes separate from errors. Verify live values against HA entities.
5. Verify several real WeChat queries, including washer cumulative counters,
   an active appliance and filter readings. No test turns equipment on or off.
6. Disable the appliance option if a regression occurs; native lights need
   not be disabled. Keep all nine original YAML files. Actual acceptance
   remains pending at release.

The probe targets the reference 24 appliance scenes; visibility may differ on
other installations. Structural success does not certify numeric data accuracy.
