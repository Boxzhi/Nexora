"""Declarative capability requirements; no rendering of business templates."""
import re

DIM = frozenset({"brightness","color_temp","hs","xy","rgb","rgbw","rgbww","white"})
KNOWN = DIM | {"onoff"}
FEATURES = {"presence","brightness","color_temp"}
BINDING_ID = re.compile(r"[a-z][a-z0-9_.]*\Z")

def validate_requirements(cap):
    rules = cap.get("requires", [])
    if not isinstance(rules, list) or len(rules)>8:
        raise ValueError("Invalid requires")
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Invalid requirement")
        kind=rule.get("kind")
        if kind=="binding":
            if set(rule)!={"kind","key"} or not isinstance(rule["key"],str) or not BINDING_ID.fullmatch(rule["key"]):
                raise ValueError("Invalid binding requirement")
        elif kind=="native_light":
            expected={"single_state":"presence","brightness":"brightness","temperature":"color_temp"}.get(cap.get("slots",{}).get("light_query"))
            if set(rule)!={"kind","feature"} or cap.get("intent")!="LuxeLightQuery" or cap.get("native_slots")!={"luxe_light_id":"light"} or rule.get("feature")!=expected or expected not in FEATURES:
                raise ValueError("Invalid light requirement")
        else:
            raise ValueError("Unknown capability requirement")
