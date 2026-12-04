"""Candidate discovery regression based on the RC.2 real inventory shape."""
import unittest
from dataclasses import replace
from test_v100_discovery_scanner import ent,dev,state
from test_v100_provider_roles import inventory
from nexora_menu_test.discovery.openings import (
    OpeningKind,OpeningPurpose,ContactSemantics,discover_openings,selectable_openings,
    opening_choices,opening_binding,retained_opening_refs,
)
from nexora_menu_test.core.bindings import BindingSnapshot,BindingDisposition

class PreciseOpeningCandidates(unittest.TestCase):
    def fixture(self):
        devices=[dev(id=f"c{i}",model="bean.curtain.ct01") for i in range(3)]
        devices.append(dev(id="airer",model="xiaomi.airer.pro3"))
        entries=[]
        states=[]
        for i in range(3):
            base=f"cover.bean_{i}_s_2"
            entries.extend((ent(base,device_id=f"c{i}",name=" 窗帘控制",device_class="curtain"),
                            ent(base+"_curtain",device_id=f"c{i}",name=" 窗帘控制",device_class="curtain")))
            states.extend((state(base,"unavailable"),state(base+"_curtain","open",current_position=100)))
        entries.extend((
            ent("cover.xiaomi_airer",device_id="airer",device_class="blind",name=" 晾衣架"),
            ent("sensor.linp_contact_state",name=" 门窗传感器 工作状态",device_class="enum"),
            ent("binary_sensor.washer_doorstatus",name="筒门状态"),
            ent("sensor.loock_door_state",name=" 门 门状态",device_class="enum"),
            ent("sensor.firmware",name="固件版本"),
            ent("sensor.temp",name="温度",device_class="temperature",unit_of_measurement="°C"),
        ))
        states.extend((state("sensor.linp_contact_state","关着",options=["开着","关着"]),
                       state("sensor.loock_door_state","已上锁",options=["已上锁","已开锁","门未关","门虚掩"])))
        return inventory(*entries,devices=devices,states=states)

    def test_live_shape_three_curtains_one_contact(self):
        i=self.fixture()
        for manual in (False,True):
            self.assertEqual({c.ref.entity_id for c in selectable_openings(i,OpeningKind.CURTAIN,manual=manual)},
                {f"cover.bean_{n}_s_2_curtain" for n in range(3)})
            self.assertEqual([c.ref.entity_id for c in selectable_openings(i,OpeningKind.CONTACT,manual=manual)],
                ["sensor.linp_contact_state"])
        self.assertTrue(next(e for e in i.entities if e.ref.entity_id=="sensor.linp_contact_state").opening_pair)
        self.assertNotIn("关着",repr(i))

    def test_distinct_channels_and_offline_canonical_survive(self):
        i=inventory(ent("cover.a",device_id="d",name="窗帘",device_class="curtain"),
                    ent("cover.b",device_id="d",name="窗帘",device_class="curtain"),
                    devices=(dev(),))
        self.assertEqual(len(discover_openings(i)),2)
        i=self.fixture()
        i=replace(i,entities=tuple(replace(e,available=False) for e in i.entities))
        self.assertEqual(len(selectable_openings(i,OpeningKind.CURTAIN)),3)

    def test_old_confirmed_alias_kept_and_duplicate_not_reoffered(self):
        i=self.fixture()
        e=next(e for e in i.entities if e.ref.entity_id=="cover.bean_0_s_2")
        from nexora_menu_test.discovery.openings import OpeningCandidate
        b=opening_binding(OpeningCandidate(OpeningKind.CURTAIN,e.ref,"旧窗帘",e.area_id,e.device_id,False))
        for old in (b,replace(b,roles=(),disposition=BindingDisposition.EXCLUDED,excluded_refs=(e.ref,))):
            saved,new=opening_choices(BindingSnapshot(1,(old,)),i,OpeningKind.CURTAIN,manual=True)
            self.assertIn(old.target.id,saved)
            self.assertEqual(len(new),2)
        self.assertIn(e.ref.entity_id,{c.ref.entity_id for c in selectable_openings(i,OpeningKind.CURTAIN,manual=True,retained=retained_opening_refs(b,OpeningKind.CURTAIN))})

    def test_custom_metadata_and_saved_nonstandard_contact(self):
        i=inventory(ent("binary_sensor.window",device_class="window"),
                    ent("sensor.vendor",name="抽屉状态"),
                    ent("sensor.unknown_vendor",name="厂商状态"),
                    ent("sensor.energy",name="开合状态",unit_of_measurement="kWh"))
        self.assertEqual({c.ref.entity_id for c in selectable_openings(i,OpeningKind.CONTACT,manual=True)},
                         {"binary_sensor.window","sensor.vendor"})
        e=next(e for e in i.entities if e.ref.entity_id=="sensor.unknown_vendor")
        from nexora_menu_test.discovery.openings import OpeningCandidate
        b=opening_binding(OpeningCandidate(OpeningKind.CONTACT,e.ref,"柜门",None,None,True),
                          semantics=ContactSemantics(OpeningPurpose.CABINET))
        self.assertIn(e.ref.entity_id,{c.ref.entity_id for c in selectable_openings(i,OpeningKind.CONTACT,manual=True,retained=retained_opening_refs(b,OpeningKind.CONTACT))})
