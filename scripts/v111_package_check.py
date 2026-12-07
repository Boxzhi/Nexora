"""Presentation-only development guard; the stable package audit stays immutable."""
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
BASE="a41d8820f34494a969cc2c1497398783807e77e0"
PREFIX="custom_components/nexora/"
ALLOWED={"manifest.json","reply_format.py"}

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)

def main():
    git("merge-base","--is-ancestor",BASE,"HEAD")
    before=set(git("ls-tree","-r","--name-only",BASE,"--",PREFIX).decode().splitlines())
    after=set(git("ls-tree","-r","--name-only","HEAD","--",PREFIX).decode().splitlines())
    assert before==after and len(after)==114,"Runtime inventory changed"
    changed={p.removeprefix(PREFIX) for p in after if git("show",BASE+":"+p)!=git("show","HEAD:"+p)}
    assert changed<=ALLOWED,"Non-presentation runtime changes: "+str(changed-ALLOWED)
    old=json.loads(git("show",BASE+":"+PREFIX+"manifest.json"))
    new=json.loads(git("show","HEAD:"+PREFIX+"manifest.json"))
    assert old.pop("version")=="1.1.0"
    assert new.pop("version")=="1.1.1-alpha.1" and new==old,"Manifest changed beyond version"
    print("V111_PRESENTATION_PREFLIGHT="+json.dumps({"base":BASE,"runtime_files":len(after),"changed":sorted(changed),"passed":True}))

if __name__=="__main__":
    main()
