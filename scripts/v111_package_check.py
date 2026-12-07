"""Stable v1.1.1 audit: preserve RC.2 runtime byte-for-byte except the version."""
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
BASE="a41d8820f34494a969cc2c1497398783807e77e0"
PREFIX="custom_components/nexora/"
ALLOWED={"manifest.json","reply_format.py","scene_layout.py","scene_language.py","menu.py"}
RC1="f4878acb668226eada2a5c3c3937cb25136e8c02"
RC2_ALLOWED={"manifest.json","reply_format.py","scene_language.py","menu.py"}
RC2="3ec7e7140bbbf72c909810011faabce2aec9c780"

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)

def main():
    git("merge-base","--is-ancestor",BASE,"HEAD")
    git("merge-base","--is-ancestor",RC1,"HEAD")
    before=set(git("ls-tree","-r","--name-only",BASE,"--",PREFIX).decode().splitlines())
    after=set(git("ls-tree","-r","--name-only","HEAD","--",PREFIX).decode().splitlines())
    assert before==after and len(after)==114,"Runtime inventory changed"
    changed={p.removeprefix(PREFIX) for p in after if git("show",BASE+":"+p)!=git("show","HEAD:"+p)}
    assert changed<=ALLOWED,"Non-presentation runtime changes: "+str(changed-ALLOWED)
    old=json.loads(git("show",BASE+":"+PREFIX+"manifest.json"))
    new=json.loads(git("show","HEAD:"+PREFIX+"manifest.json"))
    rc2_changes={p.removeprefix(PREFIX) for p in after if git("show",RC1+":"+p)!=git("show","HEAD:"+p)}
    assert rc2_changes==RC2_ALLOWED,"Unexpected RC.2 runtime changes: "+str(rc2_changes)
    assert old.pop("version")=="1.1.0"
    assert new.pop("version")=="1.1.1" and new==old,"Manifest changed beyond version"
    git("merge-base","--is-ancestor",RC2,"HEAD")
    frozen=set(git("ls-tree","-r","--name-only",RC2,"--",PREFIX).decode().splitlines())
    assert frozen==after,"RC.2 runtime inventory changed"
    frozen_changes={p.removeprefix(PREFIX) for p in after if git("show",RC2+":"+p)!=git("show","HEAD:"+p)}
    assert frozen_changes=={"manifest.json"},"RC.2 runtime not frozen: "+str(frozen_changes)
    frozen_manifest=git("show",RC2+":"+PREFIX+"manifest.json")
    assert frozen_manifest.count(b'"version": "1.1.1-rc.2"')==1
    assert git("show","HEAD:"+PREFIX+"manifest.json")==frozen_manifest.replace(b'"version": "1.1.1-rc.2"',b'"version": "1.1.1"',1),"Manifest byte-level change beyond version"
    # Only the approved washer menu label and its former scoped phrases.
    old_layout=git("show",BASE+":"+PREFIX+"scene_layout.py").decode()
    new_layout=git("show","HEAD:"+PREFIX+"scene_layout.py").decode()
    marker="    b.leaf(p+\".fault\",p,\"故障状态\",60,ids(p,\"fault\"),anchor=p+\".fault\")\n    p=\"appliance.ac\""
    assert old_layout.count(marker)==1 and new_layout==old_layout.replace(marker,marker.replace("故障状态","故障及提醒"),1),"Unexpected menu change"
    old_language=git("show",BASE+":"+PREFIX+"scene_language.py").decode()
    new_language=git("show","HEAD:"+PREFIX+"scene_language.py").decode()
    alias="    \"scene.appliance.washer.fault\": (\"家电洗衣机故障状态\", \"家电 · 洗衣机 · 故障状态\", \"洗衣机故障状态\", \"洗衣机的故障状态\"),\n"
    door='    "scene.home.access.door": ("全屋状态 · 门锁及开合设备 · 入户门状态",),\n'
    assert new_language==old_language.replace('    "scene.home.family":',alias+door+'    "scene.home.family":',1),"Unexpected scene language change"
    rc1_menu=git("show",RC1+":"+PREFIX+"menu.py").decode()
    new_menu=git("show","HEAD:"+PREFIX+"menu.py").decode()
    assert rc1_menu.split("class FutureDateError(ValueError):",1)[1]==new_menu.split("class FutureDateError(ValueError):",1)[1],"Unrelated menu logic changed"
    assert rc1_menu.split("def opening_menu(profile):",1)[0]==new_menu.split("def opening_device_labels(rows):",1)[0],"Unrelated menu logic changed"
    print("V111_PRESENTATION_PREFLIGHT="+json.dumps({"base":BASE,"runtime_files":len(after),"changed":sorted(changed),"rc2_changed":sorted(rc2_changes),"frozen_base":RC2,"stable_changed":sorted(frozen_changes),"passed":True}))

if __name__=="__main__":
    main()
