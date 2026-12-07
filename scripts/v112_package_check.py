"""Protect the accepted v1.1.1 runtime; only the gas tier projection may change."""
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE="0e694bb9f269a36e176dc3c8e35dc78007dd275a"
PREFIX="custom_components/nexora/"

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)

def main():
    git("merge-base","--is-ancestor",BASE,"HEAD")
    before=set(git("ls-tree","-r","--name-only",BASE,"--",PREFIX).decode().splitlines())
    after=set(git("ls-tree","-r","--name-only","HEAD","--",PREFIX).decode().splitlines())
    assert before==after and len(after)==114
    changed={p.removeprefix(PREFIX) for p in after if git("show",BASE+":"+p)!=git("show","HEAD:"+p)}
    assert changed=={"manifest.json","reply_format.py"},changed
    old=git("show",BASE+":"+PREFIX+"manifest.json")
    new=git("show","HEAD:"+PREFIX+"manifest.json")
    assert old.count(b'"version": "1.1.1"')==1
    assert new==old.replace(b'"version": "1.1.1"',b'"version": "1.1.2"',1)
    old=git("show",BASE+":"+PREFIX+"reply_format.py").decode()
    new=git("show","HEAD:"+PREFIX+"reply_format.py").decode()
    start=new.index("def _gas_entered_tiers(value,ids):")
    end=new.index("def _lights_style(value,ids):",start)
    stripped=new[:start]+new[end:]
    assert stripped==old.replace("        return _gas_unavailable_style(_utility_style(value,ids,presentation or {},now),ids)","        return _gas_entered_tiers(_gas_unavailable_style(_utility_style(value,ids,presentation or {},now),ids),ids)",1)
    rc="c864feaa8af5907c57469bc0c278fc1b1a0c073a"
    git("merge-base","--is-ancestor",rc,"HEAD")
    frozen=set(git("ls-tree","-r","--name-only",rc,"--",PREFIX).decode().splitlines())
    assert frozen==after,"RC.1 runtime inventory changed"
    frozen_changes={p.removeprefix(PREFIX) for p in after if git("show",rc+":"+p)!=git("show","HEAD:"+p)}
    assert frozen_changes=={"manifest.json"},frozen_changes
    manifest=git("show",rc+":"+PREFIX+"manifest.json")
    assert manifest.count(b'"version": "1.1.2-rc.1"')==1
    assert git("show","HEAD:"+PREFIX+"manifest.json")==manifest.replace(b'"version": "1.1.2-rc.1"',b'"version": "1.1.2"',1)
    print("V112_STABLE_FREEZE="+json.dumps({"base":rc,"runtime_files":len(after),"changed":sorted(frozen_changes),"passed":True}))
    print("V112_PRESENTATION_PREFLIGHT="+json.dumps({"base":BASE,"runtime_files":len(after),"changed":sorted(changed),"passed":True}))

if __name__=="__main__":
    main()
