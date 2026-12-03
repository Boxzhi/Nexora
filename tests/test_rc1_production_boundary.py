"""Verify historical discovery stays outside the installed runtime."""
import ast
import importlib.util
import json
from pathlib import Path
import unittest

BASE=Path(__file__).resolve().parents[1]/"custom_components"/"nexora"
REFERENCE=Path(__file__).resolve().parent/"legacy_reference"
ARCHIVED=frozenset("discovery."+name for name in (
    "coordinator","watcher","manager","classifier","legacy_import","provider_role_templates")) | {"providers.utilities.history_comparison","binding_extractor","providers.utilities.utility_templates","intent_executor","legacy_resolver"}

class ProductionBoundaryTests(unittest.TestCase):
    def test_archived_discovery_is_not_packaged(self):
        for name in ARCHIVED:
            path=Path(*name.split(".")).with_suffix(".py")
            self.assertFalse((BASE/path).exists(),name)
            self.assertTrue((REFERENCE/path).is_file(),name)

    def test_production_imports_do_not_reference_archived_discovery(self):
        forbidden={"nexora."+name for name in ARCHIVED}
        for path in BASE.rglob("*.py"):
            parts=path.relative_to(BASE).with_suffix("").parts
            package=".".join(("nexora",*parts[:-1]))
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node,ast.Import):
                    candidates=[a.name.removeprefix("custom_components.") for a in node.names]
                elif isinstance(node,ast.ImportFrom):
                    source=node.module or ""
                    if node.level:
                        source=importlib.util.resolve_name("."*node.level+source,package)
                    source=source.removeprefix("custom_components.")
                    candidates=[source,*[source+"."+a.name for a in node.names]]
                else:
                    continue
                for name in candidates:
                    self.assertFalse(any(name==x or name.startswith(x+".") for x in forbidden),
                                     (str(path.relative_to(BASE)),node.lineno,name))

    def test_current_modules_exclude_legacy_source_entrypoints(self):
        roles=ast.parse((BASE/"discovery/provider_roles.py").read_text(encoding="utf-8"))
        audit=ast.parse((BASE/"providers/utilities/history_audit.py").read_text(encoding="utf-8"))
        self.assertFalse({"_legacy","_Refs"} & {n.name for n in roles.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))})
        self.assertFalse({"compare","audit_sources","_cache_key","_part"} & {n.name for n in audit.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))})
        entry=next(n for n in roles.body if isinstance(n,ast.FunctionDef) and n.name=="discover_provider_roles")
        self.assertNotIn("legacy_sources",[x.arg for x in entry.args.kwonlyargs])

    def test_no_production_jinja_parser_imports(self):
        for path in BASE.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names=([a.name for a in node.names] if isinstance(node,ast.Import) else
                       [node.module or ""] if isinstance(node,ast.ImportFrom) else [])
                self.assertFalse(any(n=="jinja2" or n.startswith("jinja2.") for n in names),
                                 str(path.relative_to(BASE)))
        model=ast.parse((BASE/"providers/utilities/bindings.py").read_text(encoding="utf-8"))
        self.assertEqual({n.name for n in model.body if isinstance(n,ast.ClassDef)},{"Bindings"})
        self.assertFalse(any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in model.body))

    def test_current_execution_and_capability_modules_have_no_legacy_handlers(self):
        executor=ast.parse((BASE/"executor.py").read_text(encoding="utf-8"))
        capability=ast.parse((BASE/"capability.py").read_text(encoding="utf-8"))
        self.assertEqual({n.name for n in executor.body if isinstance(n,ast.ClassDef)},{"ExecutionResult"})
        self.assertFalse(any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in executor.body))
        self.assertFalse(any(isinstance(n,ast.ClassDef) for n in capability.body))
        self.assertEqual({n.name for n in capability.body if isinstance(n,ast.FunctionDef)},{"validate_requirements"})

    def test_runtime_has_no_retired_ha_intent_entrypoints(self):
        manifest=json.loads((BASE/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["dependencies"],["conversation"])
        self.assertEqual(manifest["after_dependencies"],["recorder"])
        self.assertEqual(manifest["requirements"],[])
        for path in BASE.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node,ast.Import):
                    names=[a.name for a in node.names]
                elif isinstance(node,ast.ImportFrom):
                    source=node.module or ""
                    names=[source,*[source+"."+a.name for a in node.names]]
                else:
                    names=[]
                self.assertFalse(any(n=="homeassistant.components.intent_script" or
                                     n.startswith("homeassistant.components.intent_script.")
                                     for n in names),str(path.relative_to(BASE)))
                if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute):
                    self.assertNotIn(node.func.attr,{"async_recognize_intent","async_handle"},
                                     (str(path.relative_to(BASE)),node.lineno))
