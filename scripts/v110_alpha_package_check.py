"""Validate the exact tracked v1.1.0 candidate distribution tree, not local build output.

Run from any directory in the checked-out Git repository. No HA, network,
or external Python packages are required. Does not publish or install.
"""
import collections
import io
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "custom_components/nexora/"
VERSION = "1.1.0"
MIN_HA = "2026.11.3"
CATALOGS = {"utility": 136, "lights": 144, "appliance": 78, "home": 85}
EXTENSIONS = {"py":103,"png":2,"json":9}
EXPECTED_FILES = 114
DOCS = (
    "README.md", "README.zh-CN.md", "CHANGELOG.md",
    "docs/v1.1.0-development.zh-CN.md", "docs/v1.1.0-rc.1-acceptance.md",
    "docs/v1.1.0-rc.1-release-notes.zh-CN.md", "docs/v1.1.0-rc.1-release-notes.md",
    "docs/v1.1.0-rc.2-release-notes.zh-CN.md", "docs/v1.1.0-rc.2-release-notes.md", "docs/v1.1.0-rc.2-acceptance.md",
    "docs/v1.1.0-rc.3-release-notes.zh-CN.md", "docs/v1.1.0-rc.3-release-notes.md", "docs/v1.1.0-rc.3-acceptance.md",
    "docs/v1.1.0-release-notes.zh-CN.md", "docs/v1.1.0-release-notes.md", "docs/v1.1.0-release-acceptance.md",
    "docs/rc1-user-guide.md", "docs/rc1-user-guide.zh-CN.md",
    "docs/user-guide.md", "docs/user-guide.zh-CN.md",
    "docs/v1.0.0-release-audit.zh-CN.md",
    "docs/rc1-release-notes.md", "docs/rc1-release-notes.zh-CN.md",
    "docs/rc1-release-acceptance.md", "docs/rc1-development.md",
    "docs/rc1-distribution-preflight.md", "docs/rc1-prepackaging-acceptance.md",
    "docs/rc2-release-notes.zh-CN.md", "docs/rc2-reply-spec.zh-CN.md", "docs/rc2-release-acceptance.md",
    "docs/rc3-release-notes.zh-CN.md", "docs/rc3-overview-spec.zh-CN.md", "docs/rc3-release-acceptance.md",
    "docs/rc4-release-notes.zh-CN.md", "docs/rc4-release-acceptance.md",
    "docs/rc5-release-notes.zh-CN.md", "docs/rc5-release-acceptance.md",
    "docs/rc6-release-notes.zh-CN.md", "docs/rc6-release-acceptance.md",
    "docs/v1.0.0-release-notes.md", "docs/v1.0.0-release-notes.zh-CN.md", "docs/v1.0.0-release-acceptance.md",
)
PROBES = ("scripts/v100_full_probe.js", "scripts/v100_followup_probe.js", "scripts/v100_overview_probe.js")
HISTORICAL = ("scripts/full_probe.js", "scripts/beta2_followup_probe.js")
RETIRED = {
    "binding_extractor.py", "discovery/classifier.py",
    "discovery/coordinator.py", "discovery/legacy_import.py",
    "discovery/manager.py", "discovery/watcher.py",
    "discovery/provider_role_templates.py", "providers/utilities/history_comparison.py",
    "providers/utilities/utility_templates.py", "intent_executor.py", "legacy_resolver.py",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def archive_files():
    raw = git("archive", "--format=tar", "HEAD")
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for item in archive.getmembers():
            if item.isdir():
                continue
            require(item.isfile(), f"Non-regular archive entry: {item.name}")
            path = PurePosixPath(item.name)
            require(not path.is_absolute() and ".." not in path.parts,
                    f"Invalid archive path: {item.name}")
            require(item.name not in result, f"Duplicate archive path: {item.name}")
            result[item.name] = archive.extractfile(item).read()
    return result


def png_size(data):
    require(data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
            and len(data) >= 33, "Invalid PNG header")
    return struct.unpack(">II", data[16:24])


def translation_shape(value):
    if isinstance(value, dict):
        return {k: translation_shape(v) for k, v in value.items()}
    return type(value).__name__


def main():
    files = archive_files()
    runtime = {p[len(PREFIX):]: data for p, data in files.items()
               if p.startswith(PREFIX)}
    require({p.split("/")[1] for p in files if p.startswith("custom_components/")}
            == {"nexora"}, "Unexpected integration directory")
    require(len(runtime) == EXPECTED_FILES, "Runtime inventory count changed")
    actual_extensions = dict(collections.Counter(PurePosixPath(p).suffix[1:]
                                                 for p in runtime))
    require(actual_extensions == EXTENSIONS, "Runtime file types changed")
    require(not (RETIRED & runtime.keys()), "Retired runtime code in archive")
    for p in runtime:
        parts = PurePosixPath(p).parts
        require(not any(part.startswith(".") or part in {"tests", "examples",
                    "scripts", "__pycache__", "legacy_reference"} for part in parts),
                f"Non-runtime path: {p}")

    def read_json(path):
        return json.loads(files[path].decode("utf-8"))

    def component_json(path):
        return read_json(PREFIX + path)

    manifest = component_json("manifest.json")
    require(manifest["version"] == VERSION and manifest["domain"] == "nexora"
            and manifest["name"] == "Nexora" and manifest["config_flow"] is True,
            "Manifest version/domain/config mismatch")
    require(manifest["dependencies"] == ["conversation"]
            and manifest["after_dependencies"] == ["recorder"]
            and manifest["requirements"] == [], "Runtime dependencies changed")
    require(read_json("hacs.json") == {"name": "Nexora", "homeassistant": MIN_HA},
            "HACS metadata or standard tree-delivery settings changed")
    require(files["LICENSE"].startswith(b"MIT License"), "MIT license missing")
    for p in ("__init__.py", "config_flow.py", "independent_agent.py",
              "discovery/storage.py", "providers/utilities/history_sources.py",
              "providers/home/presence_history.py", "providers/home/presence_sources.py",
              "providers/home/presence_backend.py"):
        require(p in runtime, f"Required entrypoint missing: {p}")
    require(re.search(rb"(?m)^SCHEMA\s*=\s*1\s*$", runtime["discovery/storage.py"]),
            "Binding storage schema changed")

    catalog_ids = []
    counts = {}
    for module, count in CATALOGS.items():
        catalog = component_json(f"catalogs/{module}.json")
        caps = catalog["capabilities"]
        require(catalog["module"]["id"] == module and len(caps) == count,
                f"Capability catalog mismatch: {module}")
        counts[module] = len(caps)
        catalog_ids.extend(c["id"] for c in caps)
    require(len(catalog_ids) == len(set(catalog_ids)) == 443,
            "Duplicate or missing capability IDs")
    grammar = component_json("grammar/sentences.json")
    require(len(grammar) == 1696 and all(isinstance(row, list) and len(row) == 3
            for row in grammar), "Bundled grammar inventory changed")

    strings = component_json("strings.json")
    require(strings == component_json("translations/en.json"), "English translation mismatch")
    require(translation_shape(strings) == translation_shape(
        component_json("translations/zh-Hans.json")), "Chinese translation shape mismatch")
    icon = png_size(runtime["brand/icon.png"])
    icon2x = png_size(runtime["brand/icon@2x.png"])
    require(icon[0] > 0 and icon[0] == icon[1] and icon2x == tuple(x * 2 for x in icon),
            "Brand icon dimensions mismatch")

    for p in PROBES:
        source = files[p].decode("utf-8")
        require("'1.0.0'" in source and "'1.0.0-beta.2'" not in source,
                f"v1.0.0 probe version mismatch: {p}")
        require("manifest/get" in source and "version_verified" in source
                and "conversation/process" in source, f"Missing probe gates: {p}")
    for p in HISTORICAL:
        require("'1.0.0-beta.2'" in files[p].decode("utf-8"),
                f"Historical probe no longer version-locked: {p}")
    for p in ("scripts/rc1_full_probe.js", "scripts/rc1_followup_probe.js"):
        require("'1.0.0-rc.1'" in files[p].decode("utf-8"),
                f"RC.1 historical probe version changed: {p}")
    for p in ("scripts/rc2_full_probe.js", "scripts/rc2_followup_probe.js"):
        require("'1.0.0-rc.2'" in files[p].decode("utf-8"),
                f"RC.2 historical probe version changed: {p}")
    for p in ("scripts/rc3_full_probe.js", "scripts/rc3_followup_probe.js", "scripts/rc3_overview_probe.js"):
        require("'1.0.0-rc.3'" in files[p].decode("utf-8"),
                f"RC.3 historical probe version changed: {p}")
    for p in ("scripts/rc4_full_probe.js", "scripts/rc4_followup_probe.js", "scripts/rc4_overview_probe.js"):
        require("'1.0.0-rc.4'" in files[p].decode("utf-8"),
                f"RC.4 historical probe version changed: {p}")
    for p in ("scripts/rc5_full_probe.js", "scripts/rc5_followup_probe.js", "scripts/rc5_overview_probe.js"):
        require("'1.0.0-rc.5'" in files[p].decode("utf-8"),
                f"RC.5 historical probe version changed: {p}")
    for p in ("scripts/rc6_full_probe.js", "scripts/rc6_followup_probe.js", "scripts/rc6_overview_probe.js"):
        require("'1.0.0-rc.6'" in files[p].decode("utf-8"),
                f"RC.6 historical probe version changed: {p}")
    probe=files["scripts/v110_openings_probe.js"].decode("utf-8")
    require(all(s in probe for s in ("\x271.1.0-rc.1\x27","manifest/get","version_verified","conversation/process","manual_value_review_required")),"Missing v1.1.0 live probe gates")
    probe2=files["scripts/v110_rc2_openings_probe.js"].decode("utf-8")
    require(all(s in probe2 for s in ("\x271.1.0-rc.2\x27","manifest/get","version_verified","conversation/process","manual_value_review_required")),"Missing RC.2 live probe gates")
    probe3=files["scripts/v110_rc3_openings_probe.js"].decode("utf-8")
    require(all(s in probe3 for s in ("\x271.1.0-rc.3\x27","manifest/get","version_verified","conversation/process","manual_value_review_required")),"Missing RC.3 live probe gates")
    stable_probe=files["scripts/v110_stable_openings_probe.js"].decode("utf-8")
    require(all(s in stable_probe for s in ("\x271.1.0\x27","manifest/get","version_verified","conversation/process","manual_value_review_required")),"Missing stable live probe gates")
    rc3="f098debb533285e3cc5ad372075cd7d932f26c88"
    git("merge-base","--is-ancestor",rc3,"HEAD")
    rc3_paths=set(git("ls-tree","-r","--name-only",rc3,"--",PREFIX).decode().splitlines())
    require(rc3_paths=={PREFIX+p for p in runtime},"RC.3 runtime inventory changed")
    for p,data in runtime.items():
        old=git("show",rc3+":"+PREFIX+p)
        if p=="manifest.json":
            old_manifest=json.loads(old)
            require(old_manifest.pop("version")=="1.1.0-rc.3","Wrong RC.3 baseline")
            require(old_manifest=={k:v for k,v in manifest.items() if k!="version"},"RC.3 non-version manifest change")
        else:
            require(data==old,f"RC.3 runtime changed: {p}")
    baseline = "4a19a8fec6215e18f141fc49f77df45bfc4b4184"
    git("merge-base", "--is-ancestor", baseline, "HEAD")
    previous = json.loads(git("show", baseline+":"+PREFIX+"manifest.json"))
    require(previous.pop("version") == "1.0.0", "Wrong development baseline")
    require({k:v for k,v in manifest.items() if k!="version"} == previous,
            "Non-version manifest change")
    require(component_json("catalogs/appliance.json")["module"]["id"] == "appliance", "Appliance catalog changed")
    for p in DOCS:
        source = files[p].decode("utf-8")
        for target in re.findall(r"\]\(([^)\s]+)\)", source):
            if target.startswith(("https://", "http://", "#", "mailto:")):
                continue
            import posixpath
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(p), target.split("#", 1)[0]))
            require(dest in files, f"Broken relative link in {p}: {target}")
    for p in ("README.md", "README.zh-CN.md", "CHANGELOG.md",
              "docs/v1.0.0-release-notes.md", "docs/v1.0.0-release-notes.zh-CN.md", "docs/v1.0.0-release-acceptance.md"):
        require("v1.0.0" in files[p].decode("utf-8"),
                f"Candidate version missing in {p}")

    report = {
        "commit": git("rev-parse", "HEAD").decode().strip(),
        "version": VERSION, "minimum_ha": MIN_HA,
        "stable_ancestor_verified": True, "runtime_base": baseline,
        "rc3_runtime_frozen": True, "rc3_baseline": rc3,
        "runtime_files": len(runtime), "runtime_bytes": sum(map(len, runtime.values())),
        "file_types": actual_extensions, "catalogs": counts, "capabilities": len(catalog_ids),
        "grammar_rows": len(grammar), "icon": icon, "icon_2x": icon2x,
        "docs_checked": len(DOCS), "rc_probes": len(PROBES),
        "historical_probes": len(HISTORICAL), "passed": True,
    }
    print("V110_STABLE_PACKAGE_PREFLIGHT=" + json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
