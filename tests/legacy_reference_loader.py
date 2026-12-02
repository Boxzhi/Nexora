"""Load archived execution and discovery modules only in synthetic test packages."""
from importlib.abc import MetaPathFinder
from importlib.util import spec_from_file_location
from pathlib import Path
import sys

REFERENCE=Path(__file__).resolve().parent/"legacy_reference"
MODULES={
    "legacy_agent":"legacy_agent.py",
    "binding_extractor":"binding_extractor.py",
    "intent_executor":"intent_executor.py",
    "legacy_resolver":"legacy_resolver.py",
    "providers.utilities.utility_templates":"providers/utilities/utility_templates.py",
    "discovery.coordinator":"discovery/coordinator.py",
    "discovery.watcher":"discovery/watcher.py",
    "discovery.manager":"discovery/manager.py",
    "discovery.classifier":"discovery/classifier.py",
    "discovery.legacy_import":"discovery/legacy_import.py",
    "discovery.provider_role_templates":"discovery/provider_role_templates.py",
    "providers.utilities.history_comparison":"providers/utilities/history_comparison.py",
    "providers.lights.bridge":"providers/lights/bridge.py",
    "providers.appliances.bridge":"providers/appliances/bridge.py",
    "providers.utilities.bridge":"providers/utilities/bridge.py",
    "providers.home.bridge":"providers/home/bridge.py",
    "providers.legacy":"providers/legacy/__init__.py",
}

class ReferenceFinder(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        root,_,name=fullname.partition(".")
        if root not in ("nexora_menu_test","nexora_adapter_test","nexora_bindings_test") or name not in MODULES:
            return None
        p=REFERENCE/MODULES[name]
        return spec_from_file_location(fullname,p,
            submodule_search_locations=[str(p.parent)] if p.name=="__init__.py" else None)

def install():
    if not any(isinstance(f,ReferenceFinder) for f in sys.meta_path):
        sys.meta_path.insert(0,ReferenceFinder())
