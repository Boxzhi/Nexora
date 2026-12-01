# Stage 8.4 provider role discovery

The existing scanner, classifier, adapter matcher, resolver, watcher,
binding manager and storage remain authoritative. The optional
DiscoveryCoordinator provider preview uses existing immutable binding types.
No persistent writes, execution, new configuration flow or production Agent
wiring in this stage.

Fixed semantic groups cover the original standalone and Home cross-module
role sets. Appliance domains are transcribed from the verified v1.0.0
mapping; existing Home and utility validators are reused. Legacy source
import verifies fingerprints (including utilities), rejects malformed
templates per source, and preserves account labels, Wi-Fi policy, sensor
kind, reversed lid mapping and history source roles. Home cross-module
references are retained separately, not silently replaced by other modules.
Missing original refs remain reviewable, not executable. Unmatched additional
lights are reported; aggregate membership/profile projection is still pending.

Fresh installs receive conservative candidates: exact light alias + area +
domain, paired Celsius temperature and percentage humidity on one device,
narrowly named climate/fan, curtain class, battery label. Exact manufacturer,
model, platform and translation-key adapters use the existing adapter
matcher and explicit adapter-to-business-group routes. The baseline has no
verified production vendor signature rules. No such rule is fabricated from
a private entity ID or brand name. Wi-Fi family, vendor-specific status
sensors, washer/bath heater/purifier and utility accounts require verified
legacy evidence, actual adapter metadata or user confirmation. Online state
does not resolve ambiguity. Every proposal requires confirmation; it is not
an active provider binding.

Next: 8.5 validated confirmation, persistence and exclusion against current
inventory revision; 8.6 accepted profile projection and availability for
partial/new installs without fake entity IDs. Preserve all 443 registered
capabilities and 150 scene definitions; these previews do not change menus.
No YAML removal before history migration and live acceptance.
