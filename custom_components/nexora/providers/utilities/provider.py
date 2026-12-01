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

async def evaluate(req,bindings,reader,now,*,history_session=None):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("HA local time required")
    if req.kind in ("g","w") and req.property!="j":
        raise ValueError("Unconfigured utility account")
    module,roles=select(req,bindings)
    if history_session is not None and module is history and req.kind in ("e","g"):
        readings=await history_session.async_read(roles[0])
    else:
        readings=await read_roles(reader,bindings,roles)
    text=module.evaluate(req,bindings,readings,now)
    if not isinstance(text,str) or not text.strip():
        raise ValueError("Empty utility reply")
    return Evaluation(text,readings)
