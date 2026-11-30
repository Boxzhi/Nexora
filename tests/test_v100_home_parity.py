"""Golden digests produced by the original anonymized Home v1.0.1 Jinja.

Each digest covers sorted [query, target, exact speech] for all 85 slots.
Generated from original source, not from the native implementation.
"""
import hashlib
import json
import unittest
from pathlib import Path
from test_v100_home_foundation import Reader,fixture
from home_profiles import MODES,profile
from nexora_menu_test.providers.home import bindings,contract,provider

class HomeParity(unittest.IsolatedAsyncioTestCase):
    async def test_85_capabilities_19_legacy_profiles(self):
        expected=json.loads((Path(__file__).parent/"fixtures/v100_home_legacy_digests.json").read_text())
        self.assertEqual(set(MODES),set(expected))
        data=fixture()
        for i,(n,ids) in enumerate(data["family"].items()):
            if ids:
                ids.append("device_tracker.extra_"+str(i))
        reader=Reader()
        b=bindings.build(data,reader)
        caps=contract.registry()
        count=0
        for mode in MODES:
            reader.values=profile(data,mode)
            results=[]
            for cap in caps.values():
                s=cap["slots"]
                q=contract.Request(s["luxe_home_query"],s["luxe_home_target"])
                result=await provider.evaluate(q,b,reader)
                results.append([q.query,q.target,result.speech])
            digest=hashlib.sha256(json.dumps(sorted(results),ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
            with self.subTest(mode=mode):
                self.assertEqual(len(results),85)
                self.assertEqual(digest,expected[mode])
            count+=len(results)
        self.assertEqual(count,1615)
        print("V100_NATIVE_HOME_GOLDEN_COMPARISONS=1615")
    async def test_one_selected_batch_for_overview_and_single_query(self):
        data=fixture()
        reader=Reader()
        b=bindings.build(data,reader)
        reader.values=profile(data,"all_on")
        result=await provider.evaluate(contract.Request("overview","all"),b,reader)
        self.assertIn("洗衣机（洗涤）",result.speech)
        self.assertIn("15组开启",result.speech)
        self.assertEqual(len(reader.calls),1)
        self.assertNotIn(b.refs[data["rooms"]["玄关"]["lux"]],reader.calls[0][0])
        result=await provider.evaluate(contract.Request("temp","主卧"),b,reader)
        self.assertEqual(result.speech,"主卧温度：20.1℃。")
        self.assertEqual(reader.calls[-1][0],(b.refs[data["climate"]["主卧"]["temp"]],))
    async def test_safety_scope_and_unpaid(self):
        data=fixture()
        reader=Reader()
        b=bindings.build(data,reader)
        reader.values=profile(data,"unpaid")
        result=await provider.evaluate(contract.Request("alerts","all"),b,reader)
        self.assertIn("燃气费欠费8.00元",result.speech)
        self.assertIn("水费欠费12.00元",result.speech)
        result=await provider.evaluate(contract.Request("faults","all"),b,reader)
        self.assertNotIn("欠费",result.speech)
        self.assertIn("洗衣机关机",result.speech.replace("关机时","关机"))
