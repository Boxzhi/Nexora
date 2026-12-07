"""Presentation-only development guard; the stable package audit stays immutable."""
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
BASE="a41d8820f34494a969cc2c1497398783807e77e0"
PREFIX="custom_components/nexora/"
ALLOWED={"manifest.json","reply_format.py","scene_layout.py","scene_language.py"}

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
    assert new.pop("version")=="1.1.1-rc.1" and new==old,"Manifest changed beyond version"
    # Only the approved washer menu label and its former scoped phrases.
    old_layout=git("show",BASE+":"+PREFIX+"scene_layout.py").decode()
    new_layout=git("show","HEAD:"+PREFIX+"scene_layout.py").decode()
    marker="    b.leaf(p+\".fault\",p,\"故障状态\",60,ids(p,\"fault\"),anchor=p+\".fault\")\n    p=\"appliance.ac\""
    assert old_layout.count(marker)==1 and new_layout==old_layout.replace(marker,marker.replace("故障状态","故障及提醒"),1),"Unexpected menu change"
    old_language=git("show",BASE+":"+PREFIX+"scene_language.py").decode()
    new_language=git("show","HEAD:"+PREFIX+"scene_language.py").decode()
    alias="    \"scene.appliance.washer.fault\": (\"家电洗衣机故障状态\", \"家电 · 洗衣机 · 故障状态\", \"洗衣机故障状态\", \"洗衣机的故障状态\"),\n"
    assert new_language==old_language.replace('    "scene.home.family":',alias+'    "scene.home.family":',1),"Unexpected scene language change"
    print("V111_PRESENTATION_PREFLIGHT="+json.dumps({"base":BASE,"runtime_files":len(after),"changed":sorted(changed),"passed":True}))

if __name__=="__main__":
    main()
