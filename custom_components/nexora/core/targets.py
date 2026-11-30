"""Stable business targets, independent of HA entity names."""
from dataclasses import dataclass
from enum import StrEnum


def identifier(value: str) -> str:
    """Opaque, bounded identifier; never infer identity from a display name."""
    if (type(value) is not str or not value or len(value) > 256
            or value.strip() != value or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Invalid identifier")
    return value


class TargetKind(StrEnum):
    HOME = "home"
    AREA = "area"
    DEVICE = "device"
    FIXTURE = "fixture"
    DEVICE_GROUP = "device_group"
    PERSON = "person"
    PROPERTY = "property"
    ACCOUNT = "account"


@dataclass(frozen=True, slots=True, order=True)
class TargetRef:
    kind: TargetKind
    id: str

    def __post_init__(self):
        if not isinstance(self.kind, TargetKind):
            raise ValueError("Invalid target kind")
        identifier(self.id)
