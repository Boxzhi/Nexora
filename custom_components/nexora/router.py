"""Classify local replies and queries without executing intents."""
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Route(str, Enum):
    LOCAL_REPLY = "local_reply"
    LOCAL_QUERY = "local_query"
    LOCAL_SCENE = "local_scene"
    LOCAL_OPENING = "local_opening"
    FALLBACK = "fallback"

@dataclass(frozen=True)
class RouteDecision:
    route: Route
    reply: Any = None
    source: str = "local_menu"

def from_reply(reply,source="local_menu"):
    if reply is None:
        return RouteDecision(Route.FALLBACK)
    if getattr(reply,"opening",None) is not None:
        return RouteDecision(Route.LOCAL_OPENING,reply,source)
    return RouteDecision(Route.LOCAL_SCENE if getattr(reply,"scene",None) else Route.LOCAL_REPLY if reply.capability is None else Route.LOCAL_QUERY,reply,source)

def decide(menu,key,text,visible,*,today):
    """Menu, parameter and follow-up handling always precedes native recognition."""
    return from_reply(menu.route(key,text,visible,today=today))
