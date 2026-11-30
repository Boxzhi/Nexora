"""Native calculated reply and typed evidence, separate from raw legacy text."""
from dataclasses import dataclass,replace
from ...core.quality import Observation,Limitation,DataQuality
from .readings import number,quality

@dataclass(frozen=True,slots=True)
class Evaluation:
    speech:str
    observations:tuple[Observation,...]
    limitations:tuple[Limitation,...]

class Report:
    """Collect only readings used by a business calculation.

    Input evidence is distinct from derived measurements. Do not interpret a
    successful input read as a valid derived measurement or fault diagnosis.
    """
    def __init__(self,readings,target,metric,now):
        self.readings=readings
        self.target=target
        self.metric=metric
        self.now=now
        self._facts={}
        self._limits=[]

    def _input(self,role,attr=None):
        fact=self.readings.observation(self.target,role,self.now,attr)
        self._facts["input."+fact.metric]=replace(fact,metric="input."+fact.metric)

    def state(self,role):
        self._input(role)
        return self.readings.state(role)

    def attr(self,role,key):
        self._input(role,key)
        return self.readings.attr(role,key)

    def measure(self,role,unit="",lo=0,hi=1000000000,*,attribute=None,metric=None):
        raw=self.state(role) if attribute is None else self.attr(role,attribute)
        n=number(raw,lo,hi)
        fact=self.readings.observation(self.target,role,self.now,attribute)
        q=DataQuality.VALID if n is not None else quality(raw)
        if n is None and q==DataQuality.VALID:
            q=DataQuality.INVALID
        key="result."+(metric or role)
        self._facts[key]=replace(fact,metric=key,value=n,unit=unit or None,quality=q)
        return "数据不可用" if n is None else str(round(n,2))+unit

    def derived(self,metric,value,q=DataQuality.VALID,unit=None):
        key="result."+metric
        self._facts[key]=Observation(key,self.target,value,unit,q,read_at=self.now)

    def note(self,code):
        self._limits.append(Limitation(code,self.target,self.metric))

    def limit(self,code,q=DataQuality.STATE_LIMITED):
        self.note(code)
        self.derived(self.metric,None,q)

    def finish(self,speech):
        if not isinstance(speech,str) or not speech.strip():
            raise ValueError("Empty appliance response")
        return Evaluation(speech,tuple(self._facts.values()),tuple(self._limits))
