"""Uniformly unavailable gas scenes, partial data and exact matching."""
import unittest
import test_scene_response
from nexora_menu_test.reply_format import polish_native_reply,COVERAGE_NOTE

class GasUnavailableStyle(unittest.TestCase):
    def test_unavailable_and_mixed(self):
        stale="数据非最新，暂无法确认"
        note="\n\n"+COVERAGE_NOTE
        basic="utility.gas.basic."
        pay="utility.gas.pay."
        tier="utility.gas.tier."
        balance="燃气费 · 账户余额\n\n华润燃气账户余额：数据不可用。\n华润燃气：欠费情况暂无法确认。"+note
        bill=("燃气费 · 本期账单\n\n华润燃气本期用气量：数据不可用（账单月份：数据不可用）。\n"
              "华润燃气本期燃气账单：数据不可用（账单月份：数据不可用）。\n"
              "华润燃气上期用气量：数据不可用（抄表日期：数据不可用）。\n"
              "华润燃气最近抄表日期：数据不可用。\n华润燃气本期表读数：数据不可用（账单月份：数据不可用）。\n"
              "华润燃气本期结算状态：数据不可用（账单月份：数据不可用）。\n华润燃气本年累计用气量：数据不可用。"
              "\n\n覆盖限制适用于：本期用气量；本期燃气账单；上期用气量；燃气本期表读数；今年累计用气量。\n"+COVERAGE_NOTE)
        levels="华润燃气 · 阶梯详情\n\n华润燃气当前阶梯暂无法确认。"
        for heading,fields in (("第一阶梯",("气价","周期累计已用","剩余气量","总额度")),("第二阶梯",("气价","周期累计已用","剩余气量","总额度")),("第三阶梯",("气价","周期累计已用"))):
            levels+="\n\n"+heading+"\n"+"\n".join(label+"："+stale for label in fields)
        levels+=note
        recent="华润燃气 · 最近缴费记录\n\n缴费金额："+stale+"\n缴费时间："+stale+"\n缴费渠道："+stale+"\n数据更新时间：2031-12-04 17:29:13（非最新状态）"
        annual="华润燃气 · 年度缴费统计\n\n累计缴费："+stale+"\n缴费次数："+stale+"\n数据更新时间：2031-12-04 17:29:13（非最新状态）"
        cases=(
            ({basic+"balance",basic+"debt"},balance,"华润燃气 · 账户余额\n\n余额及欠费情况暂无法确认","数据不可用","9.50元"),
            ({basic+x for x in ("latest_usage","latest_cost","prior_usage","read","meter","settlement","year_usage")},bill,"华润燃气 · 本期账单\n\n账单及本年用气数据暂不可用","数据不可用","12立方米"),
            ({tier+x for x in ("tier","tier1_price","tier1_used","tier1_remaining","tier1_limit","tier2_price","tier2_used","tier2_remaining","tier2_limit","tier3_price","tier3_used")},levels,"燃气阶梯详情\n\n阶梯数据非最新，暂无法确认",stale,"3.20元"),
            ({pay+x for x in ("last_pay","last_pay_date","last_pay_channel","payment_update")},recent,"最近燃气缴费\n\n"+stale+"\n\n更新时间：2031-12-04 17:29:13",stale,"100.00元"),
            ({pay+x for x in ("year_pay","year_pay_count","payment_update")},annual,"2031年度燃气缴费\n\n"+stale+"\n\n更新时间：2031-12-04 17:29:13",stale,"700.00元"),
        )
        for ids,raw,expected,old,valid in cases:
            with self.subTest(expected=expected):
                presentation={pay+"year_pay":{"stat_year":2031}}
                self.assertEqual(polish_native_reply(raw,ids,presentation=presentation),expected)
                self.assertEqual(polish_native_reply(expected,ids,presentation=presentation),expected)
                self.assertIn(valid,polish_native_reply(raw.replace(old,valid,1),ids,presentation=presentation))
                self.assertIn("附加异常",polish_native_reply(raw+"\n附加异常",ids,presentation=presentation))
                self.assertNotEqual(polish_native_reply(raw,set(sorted(ids)[:-1]),presentation=presentation),expected)
