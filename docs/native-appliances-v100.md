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

This stage is contract inventory only, not a claim of provider implementation.
