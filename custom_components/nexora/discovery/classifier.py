"""Conservative metadata classification, never guess business use from names."""
from ..core.bindings import (BindingOrigin, BindingDisposition, DeviceBinding, RoleBinding)
from ..core.targets import TargetKind, TargetRef
from .scanner import EntityInfo, Inventory


def target_for(entity: EntityInfo, kind: TargetKind) -> TargetRef:
    prefix, value = entity.ref.identity
    return TargetRef(kind, prefix + ":" + value)


def _binding(entity,kind,role,adapter,target_kind=TargetKind.DEVICE,confirmed=False):
    # Non-registered entities and aggregate light groups require confirmation.
    active=(confirmed and entity.ref.registry_id is not None and entity.platform!="group")
    return DeviceBinding(target_for(entity,target_kind),kind,entity.name,adapter,
        (RoleBinding(role,(entity.ref,)),),BindingOrigin.METADATA,
        BindingDisposition.ACTIVE if active else BindingDisposition.CANDIDATE,
        entity.device_id,entity.area_id)


def classify(entity: EntityInfo) -> DeviceBinding | None:
    if entity.disabled or entity.hidden or entity.category=="config":
        return None
    domain,cls=entity.domain,entity.device_class
    # Diagnostics may expose battery level, but must not accidentally expose
    # diagnostic switches or duplicate service entities.
    if entity.category=="diagnostic" and not (domain=="sensor" and cls=="battery"):
        return None
    if domain=="light":
        return _binding(entity,"light","light","ha.light",TargetKind.FIXTURE,True)
    if domain in {"climate","fan","lock"}:
        return _binding(entity,domain,domain,"ha."+domain,confirmed=True)
    if domain=="person":
        # A person entity is not necessarily the user's Wi-Fi presence policy.
        return _binding(entity,"person","presence","ha.person",TargetKind.PERSON)
    if domain=="device_tracker":
        return _binding(entity,"presence_source","tracker","ha.device_tracker")
    if domain=="cover":
        if cls in {"curtain","blind","shade"}:
            return _binding(entity,"curtain","cover","ha.cover",confirmed=True)
        return _binding(entity,"cover","cover","ha.cover")
    if domain=="sensor":
        role={"temperature":"temperature","humidity":"humidity",
              "illuminance":"illuminance","battery":"battery"}.get(cls)
        if role:
            # A temperature sensor can report water or device temperature,
            # not necessarily room temperature. Ask before using it in aggregates.
            return _binding(entity,"sensor_"+role,role,"ha.sensor")
    if domain=="binary_sensor":
        role={"occupancy":"occupancy","presence":"presence","motion":"motion",
              "moisture":"moisture","door":"contact","window":"contact",
              "opening":"contact","garage_door":"contact",
              "smoke":"smoke","gas":"gas"}.get(cls)
        if role:
            return _binding(entity,"sensor_"+role,role,"ha.binary_sensor")
    # A generic switch, power sensor or energy counter is not a light,
    # washing machine or utility account just because of its display name.
    return None


def classify_inventory(inventory: Inventory) -> tuple[DeviceBinding,...]:
    return tuple(b for e in inventory.entities if (b:=classify(e)) is not None)
