"""Static extraction of the verified legacy utility schema, never render Jinja."""
from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
import hashlib
import json
import re
from jinja2 import Environment,nodes
from ...binding_extractor import _literal
from ...core.bindings import EntityRef

SCHEMA="c48eb1ea377a750d7f4a6129595dc63aeb570d8196591ca618581f044e8e1288"
ENTITY=re.compile(r"sensor\.[a-z0-9_]+\Z")

def canonical(node,pairs):
    if isinstance(node,nodes.Node):
        return [type(node).__name__,*(canonical(getattr(node,k),pairs) for k in node.fields)]
    if isinstance(node,(tuple,list)):
        return [canonical(x,pairs) for x in node]
    if isinstance(node,str):
        for value,key in pairs:
            node=node.replace(value,key)
    return node

@dataclass(frozen=True,slots=True)
class Bindings:
    labels: Mapping
    refs: Mapping
    electric: Mapping
    gas: Mapping
    partial: bool=False

def extract(source,reader=None):
    if not isinstance(source,str) or len(source)>128000:
        raise ValueError("Invalid utility source")
    tree=Environment().parse(source.strip())
    a={n.target.name:n.node for n in tree.body if isinstance(n,nodes.Assign) and isinstance(n.target,nodes.Name)}
    names=_literal(a["name"].node.node)
    suffix=_literal(a["suffix"].node.node)
    gp,wp=_literal(a["g"]),_literal(a["w"])
    if set(names)!= {"j","l"} or set(suffix)!= {"j","l"}:
        raise ValueError("Invalid utility account keys")
    if any(type(v) is not str or not v or len(v)>40 or any(c in v for c in "\r\n；：") for v in names.values()):
        raise ValueError("Invalid utility label")
    if any(type(v) is not str or not re.fullmatch(r"[0-9]{4,16}",v) for v in suffix.values()):
        raise ValueError("Invalid utility account suffix")
    ci=next(n.node for n in tree.find_all(nodes.Assign) if isinstance(n.target,nodes.Name) and n.target.name=="cid")
    ep=ci.expr1.nodes[0].value
    cj=ci.expr1.nodes[1].expr1.value
    cl=ci.expr1.nodes[1].expr2.value
    cg=ci.expr2.value
    values=(names["j"],names["l"],suffix["j"],suffix["l"],gp,wp,cj,cl,cg)
    if len(set(values))!=len(values) or any(type(v) is not str or not v or "@" in v for v in values):
        raise ValueError("Ambiguous utility mapping")
    keys=("@NAME_J@","@NAME_L@","@SUFFIX_J@","@SUFFIX_L@","@GAS@","@WATER@","@CACHE_J@","@CACHE_L@","@CACHE_G@")
    pairs=sorted(zip(values,keys),key=lambda x:-len(x[0]))
    digest=hashlib.sha256(json.dumps(canonical(tree,pairs),ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    if digest!=SCHEMA:
        raise ValueError("Unknown utility schema")
    em,gm=_literal(a["em"]),_literal(a["gm"])
    roles={}
    for prop in ("j","l"):
        for metric,desc in em.items():
            roles[f"e.{prop}.{metric}"]="sensor."+desc[1]+"_"+suffix[prop]
    for metric,desc in gm.items():
        roles["g."+metric]=gp+desc[1]
    for role,tail in {"fresh":"jie_ti_shu_ju_zhuang_tai","status":"ji_cheng_zhuang_tai","payfresh":"jiao_fei_li_shi_zhuang_tai","bill_month":"zhang_dan_yue_fen","prior_read":"shang_qi_chao_biao_shi_jian","update":"shu_ju_che_qu_shi_jian","payment_update":"jiao_fei_li_shi_geng_xin_shi_jian"}.items():
        roles["g."+role]=gp+tail
    roles.update({"w.balance":wp+"balance","w.bill":wp+"bill","h.j":ep+cj,"h.l":ep+cl,"h.g":cg})
    if any(not ENTITY.fullmatch(x) for x in roles.values()):
        raise ValueError("Invalid utility entity")
    if len(set(roles.values()))!=len(roles):
        raise ValueError("Overlapping utility entity roles")
    refs={k:reader.reference(v) if reader is not None else EntityRef(v) for k,v in roles.items()}
    if any(not isinstance(v,EntityRef) or v.attribute is not None for v in refs.values()):
        raise ValueError("Invalid utility entity reference")
    return Bindings(MappingProxyType(names),MappingProxyType(refs),
                    MappingProxyType({k:tuple(v) for k,v in em.items()}),
                    MappingProxyType({k:tuple(v) for k,v in gm.items()}))

def bind_profile(profile,reader):
    if not isinstance(profile,Bindings):
        raise ValueError("Unverified utility profile")
    if profile.partial:
        # Persisted projections already contain verified stable references.
        return profile
    refs={k:reader.reference(v.entity_id) for k,v in profile.refs.items()}
    if any(not isinstance(v,EntityRef) or v.attribute is not None or v.entity_id!=profile.refs[k].entity_id for k,v in refs.items()):
        raise ValueError("Utility entity reference mismatch")
    return Bindings(profile.labels,MappingProxyType(refs),profile.electric,profile.gas)
