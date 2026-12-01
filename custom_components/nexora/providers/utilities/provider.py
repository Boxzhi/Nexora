"""Native utility dispatch over a verified snapshot. No service or vendor I/O."""
from dataclasses import dataclass
from . import electricity,gas,water,summary,history
from .readings import read_roles

@dataclass(frozen=True,slots=True)
class Evaluation:
    speech:str
    readings:object

def select(req,bindings):
    if req.metric.startswith("h_"):
        return history,history.roles(req)
    if req.kind=="e":
        return electricity,electricity.roles(req)
    if req.kind=="g":
        return gas,gas.roles(req,bindings)
    if req.kind=="w":
        return water,water.roles(req)
    if req.kind=="all":
        return summary,summary.roles(req)
    raise ValueError("Unknown utility kind")

def direct_history_role(req):
    if req.kind=="e" and (req.metric.startswith("h_") or req.metric in ("latest_usage","latest_cost")):
        return "h."+req.property
    if req.kind=="g" and req.metric.startswith("h_"):
        return "h.g"
    return None

async def evaluate(req,bindings,reader,now,*,history_session=None):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("HA local time required")
    if req.kind in ("g","w") and req.property!="j":
        raise ValueError("Unconfigured utility account")
    module,roles=select(req,bindings)
    direct=direct_history_role(req) if history_session is not None else None
    if direct is not None:
        readings=await history_session.async_read(direct)
    else:
        readings=await read_roles(reader,bindings,roles)
    if direct is not None and req.kind=="e" and req.metric in ("latest_usage","latest_cost"):
        text=history.latest_electricity(req,bindings,readings,now)
    else:
        text=module.evaluate(req,bindings,readings,now)
    if not isinstance(text,str) or not text.strip():
        raise ValueError("Empty utility reply")
    return Evaluation(text,readings)
