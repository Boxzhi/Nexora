"""Bounded, HA-independent recognition of reviewed legacy sentence syntax.

This is a parser, not an execution authority. The caller must resolve every
signature against the trusted registered capability catalog, check dates,
binding availability, ambiguity, permission and query/control boundaries.
No YAML reading, HA intent recognition, entity lookup or dispatch here.
"""
from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
import re
import unicodedata

MAX_TEXT=256
MAX_RULES=4096
MAX_VARIANTS=256
MAX_PATTERNS=16384
MAX_ALIASES=2048
MAX_WORK=200000
MAX_CANDIDATES=64
NAME=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,79}\Z")
META=frozenset("[](){}|<>;")
ENDING="?!。！？"

def normalize(value):
    return unicodedata.normalize("NFKC",value).casefold()

def literal(value):
    if type(value) is not str or not value or len(value)>MAX_TEXT:
        raise ValueError("Invalid recognition literal")
    v=normalize(value)
    if any(c in META or ord(c)<32 for c in v):
        raise ValueError("Unsupported recognition syntax")
    return v

def scalar(value):
    if type(value) is str and 0<len(value)<=MAX_TEXT:
        return value
    if type(value) is int and -1000000<=value<=1000000:
        return value
    raise ValueError("Invalid recognition slot value")

def name(value):
    if type(value) is not str or not NAME.fullmatch(value):
        raise ValueError("Invalid recognition name")
    return value

@dataclass(frozen=True,slots=True)
class Rule:
    intent:str
    slots:tuple
    template:str

@dataclass(frozen=True,slots=True)
class Candidate:
    intent:str
    slots:tuple

@dataclass(frozen=True,slots=True)
class Recognition:
    status:str
    candidates:tuple=()

@dataclass(frozen=True,slots=True)
class Slot:
    key:str

def compile_template(template):
    """Expand only nonnested optional/alternative groups; keep slots typed."""
    if type(template) is not str or not template or len(template)>MAX_TEXT:
        raise ValueError("Invalid sentence template")
    source=normalize(template)
    variants=[()]
    used=set()
    i=0
    while i<len(source):
        c=source[i]
        if c in "[({":
            closing={"[":"]","(":")","{":"}"}[c]
            end=source.find(closing,i+1)
            if end<0:
                raise ValueError("Unclosed sentence group")
            value=source[i+1:end]
            if c=="{":
                key=name(value)
                if key in used:
                    raise ValueError("Repeated sentence slot")
                used.add(key)
                options=(Slot(key),)
            elif c=="[":
                options=("",literal(value))
            else:
                parts=value.split("|")
                if len(parts)<2:
                    raise ValueError("Expected sentence alternatives")
                options=tuple(dict.fromkeys(literal(p) for p in parts))
            i=end+1
        else:
            end=i
            while end<len(source) and source[end] not in META:
                end+=1
            if end==i:
                raise ValueError("Unexpected sentence syntax")
            options=(literal(source[i:end]),)
            i=end
        if len(variants)*len(options)>MAX_VARIANTS:
            raise ValueError("Too many sentence variants")
        variants=[old+((opt,) if opt!="" else ()) for old in variants for opt in options]
    if any(not v for v in variants):
        raise ValueError("Empty sentence variant")
    return tuple(dict.fromkeys(variants)),frozenset(used)

class _Limit(Exception):
    pass

class SentenceIndex:
    """Return all distinct full-input signatures, independent of visibility."""
    def __init__(self,rules,lists):
        if not isinstance(lists,Mapping) or len(lists)>32:
            raise ValueError("Invalid sentence lists")
        aliases={}
        for key,rows in lists.items():
            key=name(key)
            table={}
            for i,row in enumerate(rows):
                if i>=MAX_ALIASES:
                    raise ValueError("Too many list aliases")
                if type(row) not in (tuple,list) or len(row)!=2:
                    raise ValueError("Invalid list alias")
                phrase,value=row
                table.setdefault(literal(phrase),set()).add(scalar(value))
            # An empty configured list (e.g. no secondary account) has no matches.
            aliases[key]=MappingProxyType({k:tuple(sorted(v,key=lambda x:(type(x).__name__,str(x)))) for k,v in table.items()})
        compiled=[]
        for i,rule in enumerate(rules):
            if i>=MAX_RULES or not isinstance(rule,Rule):
                raise ValueError("Invalid sentence rules")
            intent=name(rule.intent)
            if type(rule.slots) is not tuple:
                raise ValueError("Invalid fixed slots")
            fixed={}
            for key,value in rule.slots:
                key=name(key)
                if key in fixed:
                    raise ValueError("Duplicate fixed slot")
                fixed[key]=scalar(value)
            variants,used=compile_template(rule.template)
            if used & fixed.keys() or not used<=aliases.keys():
                raise ValueError("Unresolved or conflicting sentence slots")
            if len(compiled)+len(variants)>MAX_PATTERNS:
                raise ValueError("Too many compiled sentences")
            compiled.extend((intent,tuple(sorted(fixed.items())),tokens) for tokens in variants)
        self._patterns=tuple(compiled)
        self._aliases=MappingProxyType(aliases)

    def recognize(self,text):
        if type(text) is not str or len(text)>MAX_TEXT:
            return Recognition("invalid")
        value=normalize(text).strip().rstrip(ENDING).strip()
        if not value or len(value)>MAX_TEXT or any(ord(c)<32 for c in value):
            return Recognition("invalid")
        work=0
        found=set()
        def tick():
            nonlocal work
            work+=1
            if work>MAX_WORK:
                raise _Limit()
        def visit(tokens,index,pos,slots,intent):
            tick()
            if index==len(tokens):
                if pos==len(value):
                    found.add(Candidate(intent,tuple(sorted(slots))))
                    if len(found)>MAX_CANDIDATES:
                        raise _Limit()
                return
            token=tokens[index]
            if isinstance(token,Slot):
                # Enumerate every matching prefix, never prefer longer aliases
                # or the first configured entity to resolve an ambiguity.
                for phrase,values in self._aliases[token.key].items():
                    tick()
                    if value.startswith(phrase,pos):
                        for v in values:
                            visit(tokens,index+1,pos+len(phrase),slots+((token.key,v),),intent)
            elif value.startswith(token,pos):
                visit(tokens,index+1,pos+len(token),slots,intent)
        try:
            for intent,fixed,tokens in self._patterns:
                visit(tokens,0,0,fixed,intent)
        except _Limit:
            # Never expose a partial candidate set as a unique match.
            return Recognition("limited")
        ordered=tuple(sorted(found,key=lambda c:(c.intent,repr(c.slots))))
        return Recognition("unmatched" if not ordered else "matched" if len(ordered)==1 else "ambiguous",ordered)
