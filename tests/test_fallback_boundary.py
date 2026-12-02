import importlib
import json
import unittest
from test_semantic_lexicon import BASE,PKG,mod

class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.m=mod.Menu([json.loads(p.read_text()) for p in sorted((BASE/"catalogs").glob("*.json"))],
                        settings={"primary_label":"甲账户","secondary_label":"乙账户","secondary":"次住所"})
        self.guard=importlib.import_module(PKG+".fallback").FallbackGuard(self.m)

    def test_unmatched_queries_are_local(self):
        for q in ("燃气剩多少","天然气还剩几方","水费够不够用","灯亮着没","主卧空调开着没","次卧窗帘关了没",
                  "洗衣机洗好没","洗衣液还剩多少","滤芯还剩多少天","浴霸暖风开了没","摄像头掉线了没",
                  "晾衣架升到哪了","餐厅吊扇现在几档","家里有哪些设备坏了","玄关现在有没有人",
                  "甲账户电费怎么样","乙账户还剩多少钱","sensor.example","查看客厅空调","关闭客厅灯了吗"):
            with self.subTest(q=q):
                self.assertEqual(self.guard.classify(q).kind,"live")

    def test_normal_questions_preserve_delegate(self):
        for q in ("你好","讲个故事","洗衣机怎么清洁","空调如何省电","我家空调怎么省电",
                  "介绍一下 Home Assistant","给爸爸写一段生日祝福","帮我设置一个学习计划",
                  "什么是光照度","水费怎么交","如何配置传感器","推荐一款空调","为什么海水是咸的",
                  "如何把灯具接入 Home Assistant","今天天气怎么样","新加坡现在多少度"):
            with self.subTest(q=q):
                self.assertFalse(self.guard.blocked(q))

    def test_controls_and_query_control_boundary(self):
        for q in ("关闭客厅灯","把主卧空调调到26度","打开阳台灯","turn on kitchen light","不要开灯"):
            with self.subTest(q=q):
                self.assertEqual(self.guard.classify(q).kind,"control")
        for q in ("燃气余额多少然后关灯","关掉客厅灯再查燃气余额","查一下主卧温度，打开空调"):
            with self.subTest(q=q):
                self.assertEqual(self.guard.classify(q).kind,"compound")
        for q in ("不要查燃气剩多少","请别再查询水费"):
            self.assertEqual(self.guard.classify(q).kind,"cancelled")
        for q in ("调的几度","还有多久","上锁状态","余额呢"):
            self.assertEqual(self.guard.classify(q).kind,"missing_context")

    def test_unknown_real_time_not_education(self):
        for q in ("我家空调为什么现在没开","为什么空调现在报错","家里今天用了多少电","查一下乙账户的电费"):
            self.assertEqual(self.guard.classify(q).kind,"live")

    def test_mixed_request_with_short_conjunction(self):
        self.assertEqual(self.guard.classify("燃气余额多少并关灯").kind,"compound")

    def test_release_audit_mixed_and_cancelled(self):
        for q in ("关灯和燃气余额","燃气余额以及关灯","燃气余额，顺便把客厅灯关了","关灯另外查询水费"):
            self.assertEqual(self.guard.classify(q).kind,"compound",q)
        self.assertEqual(self.guard.classify("不要帮我查燃气余额").kind,"cancelled")
        self.assertEqual(self.guard.classify("燃气余额和水费余额").kind,"live")

    def test_v051_additional_mixed_clause_boundaries(self):
        for q in ("关灯再看看燃气余额","先关灯随后查一下燃气余额","先查燃气余额，再把客厅灯关闭","打开空调接下来查看水费余额","关灯再帮我看看燃气余额"):
            self.assertEqual(self.guard.classify(q).kind,"compound",q)
        for q in ("洗衣机怎么清洁","如何把灯具接入 Home Assistant","打开阳台灯"):
            self.assertFalse(self.guard.blocked(q),q)

    def test_v052_bare_utility_queries_never_delegate_without_context(self):
        for q in ("有没有欠费的","有欠费吗","欠费情况呢","需要充值吗","有没有需要充值的账户","余额","账户余额呢","数据更新时间","所有账户呢","主住所呢"):
            self.assertEqual(self.guard.classify(q).kind,"missing_context",q)
        for q in ("如何查询欠费","什么是欠费","有没有欠费的企业案例","如何充值","写一段缴费通知","欠费会产生什么法律后果"):
            self.assertFalse(self.guard.blocked(q),q)
        for q in ("关灯然后有没有欠费的","需要充值吗，顺便打开空调","欠费情况和关闭客厅灯"):
            self.assertEqual(self.guard.classify(q).kind,"compound",q)

    def test_alpha7_absolute_utility_periods_never_delegate(self):
        # Reproduce the Alpha.6 leak with arbitrary configured account labels.
        for q in ("甲账户2026年11月电费","乙账户2026年11月电费",
                  "2026年1月燃气费","2026年1月水费",
                  "甲账户2026年11月29日用电量","2026-11电费",
                  "水费2026年1月","2026年1月的乙账户电费",
                  "甲账户的2026年11月的电费","我家甲账户2026年11月电费",
                  "2026年电费","1月燃气费","2026/01水费",
                  "2026年13月水费","2026年2月30日用电量"):
            with self.subTest(q=q):
                decision=self.guard.classify(q)
                self.assertEqual(decision.kind,"live")
                self.assertTrue(decision.reply)
        for q in ("2026年1月水费然后关灯","关灯然后甲账户2026年11月电费"):
            self.assertEqual(self.guard.classify(q).kind,"compound",q)
        self.assertEqual(self.guard.classify("不要查询2026年1月水费").kind,"cancelled")

    def test_alpha7_dated_general_conversation_still_delegates(self):
        for q in ("2026年电费政策","2026年1月水费新闻","2026年11月天气",
                  "2026年1月全国电费","解释2026年电费政策",
                  "如何计算2026年1月水费","写一篇2026年节能科普"):
            with self.subTest(q=q):
                self.assertEqual(self.guard.classify(q).kind,"delegate")

    def test_alpha8_unregistered_device_operational_queries(self):
        cases=("冰箱现在多少度","冰箱冷冻室实时温度","冰柜温度多少",
               "电视现在开着吗","电视机是否开机","投影仪是否在线",
               "烤箱当前温度","蒸烤一体机现在工作吗","微波炉还有多久",
               "扫地机器人还有多少电","扫拖机器人电量","洗地机水箱剩余",
               "空气净化器当前状态","加湿器还剩多少水","除湿机现在湿度",
               "洗碗机洗完了吗","烘干机剩余时间","智能马桶当前故障",
               "咖啡机有没有电","路由器在线吗","网关掉线了没",
               "查一下冰箱现在多少度","现在电视开着吗","请问冰箱当前温度")
        for q in cases:
            with self.subTest(q=q):
                self.assertEqual(self.guard.classify(q).kind,"live")
                self.assertTrue(self.guard.classify(q).reply)
        for q in ("冰箱现在多少度然后关灯","关灯，顺便查一下烤箱当前温度"):
            self.assertEqual(self.guard.classify(q).kind,"compound",q)
        self.assertEqual(self.guard.classify("不要查询冰箱现在多少度").kind,"cancelled")

    def test_alpha8_device_information_remains_delegate(self):
        cases=("冰箱的制冷原理是什么","冰箱一般多少度","冰箱温度应该设置多少",
               "冰箱冷藏室推荐温度","如何选购电视","电视现在多少钱",
               "电视开机原理是什么","烤箱额定功耗是多少","扫地机器人怎么清洁",
               "空气净化器的工作原理是什么","洗碗机怎么使用","冰箱和冰柜有什么区别",
               "推荐一款冰箱","新加坡现在多少度","什么是光合作用","今天天气怎么样")
        for q in cases:
            with self.subTest(q=q):
                self.assertEqual(self.guard.classify(q).kind,"delegate")

    def test_beta2_period_ellipsis_without_context_never_delegates(self):
        for q in ("那2026年11月呢","那么，2026-11呢","2026年13月呢","那2025年呢","那2026年2月30日呢"):
            self.assertEqual(self.guard.classify(q).kind,"missing_context",q)
        for q in ("2026年11月天气","那2026年11月的新闻呢","2026年电费政策"):
            self.assertEqual(self.guard.classify(q).kind,"delegate",q)

    def test_beta2_prefixed_refinement_requires_context(self):
        for q in ("那用电量呢","那2026年11月电费呢","那么，2026-11用电量呢","那上月呢"):
            self.assertEqual(self.guard.classify(q).kind,"missing_context",q)
        for q in ("2026年11月电费政策","那2026年11月的新闻呢","那电费怎么交呢"):
            self.assertEqual(self.guard.classify(q).kind,"delegate",q)

    def test_beta2_terse_household_readings_are_guarded(self):
        for q in ("甲账户年度电费","乙账户的年度累计电费","甲账户电费","年度电费",
                  "上年度水费","近三个月燃气费","过去90天用电量","燃气费本季度",
                  "甲账户近三个月电费","乙账户季度账单金额","甲账户充值金额",
                  "主卧空调累计运行时长","门锁开锁记录","电视使用次数",
                  "我家冰箱运行时长","路由器电流","厨房灯具累计开关次数"):
            with self.subTest(query=q):
                self.assertEqual(self.guard.classify(q).kind,"live")
                self.assertTrue(self.guard.classify(q).reply)
        for q in ("甲账户近三个月电费然后关灯","关灯然后门锁开锁记录"):
            self.assertEqual(self.guard.classify(q).kind,"compound",q)
        self.assertEqual(self.guard.classify("不要查询甲账户年度电费").kind,"cancelled")

    def test_beta2_terse_guard_preserves_general_topics(self):
        for q in ("年度电费政策","年度水费计算方法","近三个月全国电费",
                  "甲账户年度电费政策","燃气年度缴费教程","电视使用次数与寿命的关系",
                  "门锁开锁记录如何查看","解释年度电费","如何查询近三个月燃气费",
                  "电视价格","讲个故事"):
            self.assertEqual(self.guard.classify(q).kind,"delegate",q)
