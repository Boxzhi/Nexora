"""Verify historical discovery stays outside the installed runtime."""
import ast
import importlib.util
from pathlib import Path
import unittest

BASE=Path(__file__).resolve().parents[1]/"custom_components"/"nexora"
REFERENCE=Path(__file__).resolve().parent/"legacy_reference"
ARCHIVED=frozenset("discovery."+name for name in (
    "coordinator","watcher","manager","classifier","legacy_import"))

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
