"""Entered gas tier display, exact scope and conservative fallbacks."""
import unittest
import test_scene_response
from nexora_menu_test.reply_format import polish_native_reply,COVERAGE_NOTE

IDS={"utility.gas.tier."+x for x in ("tier","tier1_price","tier1_used","tier1_remaining","tier1_limit","tier2_price","tier2_used","tier2_remaining","tier2_limit","tier3_price","tier3_used")}
NAMES=("第一阶梯","第二阶梯","第三阶梯")

def raw(level=1,used=("43","0","0"),remaining=("377","240"),prices=("3.19元/立方米","数据不可用","数据不可用"),limits=("420","240"),footer=True):
    status="按最近阶梯数据处于第"+str(level)+"阶梯。" if level else "华润燃气当前阶梯暂无法确认。"
    groups=[]
    for i,name in enumerate(NAMES):
        rows=[name,"气价："+prices[i],"周期累计已用："+used[i]+"立方米"]
        if i<2:
            rows.extend(("剩余气量："+remaining[i]+"立方米","总额度："+limits[i]+"立方米"))
        groups.append("\n".join(rows))
    value="华润燃气 · 阶梯详情\n\n"+status+"\n\n"+"\n\n".join(groups)
    missing=["燃气"+name+"气价" for name,price in zip(NAMES,prices) if price=="数据不可用"]
    if footer and missing:
        value+="\n\n覆盖限制适用于："+"；".join(missing)+"。\n"+COVERAGE_NOTE
    return value

class GasTierPresentation(unittest.TestCase):
    def check(self,value,expected,ids=IDS):
        self.assertEqual(polish_native_reply(value,ids),expected)
        self.assertEqual(polish_native_reply(expected,ids),expected)

    def test_first_tier(self):
        self.check(raw(),"燃气阶梯详情\n\n第一阶梯（当前）\n气价：3.19元/m³\n已用：43 / 420 m³\n剩余：377 m³")

    def test_second_tier(self):
        self.check(raw(2,("420","36","0"),("0","204")),"燃气阶梯详情\n\n第一阶梯\n气价：3.19元/m³\n已用：420 / 420 m³\n\n第二阶梯（当前）\n已用：36 / 240 m³\n剩余：204 m³")

    def test_third_tier(self):
        self.check(raw(3,("420","240","15"),("0","0")),"燃气阶梯详情\n\n第一阶梯\n气价：3.19元/m³\n已用：420 / 420 m³\n\n第二阶梯\n已用：240 / 240 m³\n\n第三阶梯（当前）\n已用：15 m³")

    def test_prices(self):
        self.check(raw(prices=("数据不可用","3.88元/立方米","4.88元/立方米")),"燃气阶梯详情\n\n第一阶梯（当前）\n已用：43 / 420 m³\n剩余：377 m³")
        self.check(raw(3,("420","240","15"),("0","0"),("3.19元/立方米","3.88元/立方米","4.88元/立方米")),"燃气阶梯详情\n\n第一阶梯\n气价：3.19元/m³\n已用：420 / 420 m³\n\n第二阶梯\n气价：3.88元/m³\n已用：240 / 240 m³\n\n第三阶梯（当前）\n气价：4.88元/m³\n已用：15 m³")
        self.check(raw(prices=("数据不可用",)*3),"燃气阶梯详情\n\n第一阶梯（当前）\n已用：43 / 420 m³\n剩余：377 m³")

    def test_boundary_and_decimal(self):
        self.check(raw(2,("420","0","0"),("0","240")),"燃气阶梯详情\n\n第一阶梯\n气价：3.19元/m³\n已用：420 / 420 m³\n\n第二阶梯（当前）\n已用：0 / 240 m³\n剩余：240 m³")
        self.check(raw(1,("43.125","0","0"),("376.875","240")),"燃气阶梯详情\n\n第一阶梯（当前）\n气价：3.19元/m³\n已用：43.125 / 420 m³\n剩余：376.875 m³")
        self.check(raw(3,("420","240","0"),("0","0")),"燃气阶梯详情\n\n第一阶梯\n气价：3.19元/m³\n已用：420 / 420 m³\n\n第二阶梯\n已用：240 / 240 m³\n\n第三阶梯（当前）\n已用：0 m³")

    def test_unknown_and_conflicts_keep_all_evidence(self):
        for value,needle in (
            (raw(0),"当前阶梯暂无法确认"),
            (raw(1,("43","1","0"),("377","239")),"1 / 240立方米"),
            (raw(1,("43","0","15"),("377","240")),"15立方米"),
            (raw(2,("419","36","0"),("1","204")),"419 / 420立方米"),
            (raw(1,("43","0","0"),("376","240")),"剩余：376立方米"),
            (raw().replace("周期累计已用：0立方米","周期累计已用：数据不可用",1),"数据不可用"),
            (raw().replace("气价：3.19元/立方米","气价：数据非最新，暂无法确认"),"数据非最新"),
            (raw()+"\n附加异常","附加异常"),
            (raw().replace("覆盖限制适用于：","覆盖限制适用于：其他字段；"),"其他字段"),
        ):
            with self.subTest(needle=needle):
                result=polish_native_reply(value,IDS)
                self.assertIn(needle,result)
                self.assertIn("第三阶梯",result)

    def test_all_stale(self):
        stale="数据非最新，暂无法确认"
        value="华润燃气 · 阶梯详情\n\n华润燃气当前阶梯暂无法确认。"
        for i,name in enumerate(NAMES):
            labels=("气价","周期累计已用","剩余气量","总额度") if i<2 else ("气价","周期累计已用")
            value+="\n\n"+name+"\n"+"\n".join(label+"："+stale for label in labels)
        self.check(value+"\n\n"+COVERAGE_NOTE,"燃气阶梯详情\n\n阶梯数据非最新，暂无法确认")

    def test_exact_scope(self):
        for ids in (IDS-{"utility.gas.tier.tier3_used"},IDS|{"utility.gas.basic.balance"}):
            result=polish_native_reply(raw(),ids)
            self.assertIn("第三阶梯",result)
            self.assertNotIn("第一阶梯（当前）",result)
        direct="华润燃气按最近阶梯数据处于第1阶梯；第一阶梯剩余377立方米，第二阶梯剩余240立方米。"
        self.assertEqual(polish_native_reply(direct,{"utility.gas.tier.tier"}),"当前用气阶梯\n\n当前阶梯：第一阶梯\n第一阶梯剩余：377立方米\n第二阶梯剩余：240立方米")
