"""Conservative household fallback guard and isolated AI conversation state.

The classifier is not a permissions boundary for a third-party agent.
No device IDs, state values or local chat history are forwarded by this layer.
"""
from dataclasses import dataclass
from time import monotonic
import re

from .semantic_lexicon import ROOMS as ROOM_ALIASES, DEVICES, UTILITIES, describe
from .natural_language import CORRECTIONS, aggregate_fragment, AGGREGATE_SCOPE_ALIASES, explicit_period_followup, utility_refinement

# These are recognition hints for unmatched queries, not an authorization layer.
HOUSEHOLD = {
    "家里","家中","我家","全屋","家电","智能家居","家庭成员","在家","回家",
    "入户门","大门","门锁","窗帘","马桶盖","水浸","漏水","燃气","天然气","电费","水费","电表","水表","燃气表",
    "用电","用水","用气","度电","吨水","多少气","多少水","多少电","爸爸","妈妈","爷爷","奶奶",
    "灯具","灯光","吸顶灯","筒灯","射灯","灯带","空调","洗衣机","滤芯","洗衣液","柔顺剂",
    "浴霸","晾衣机","晾衣架","净水器","热水器","摄像头","传感器","路由器","光照度","风扇","吊扇",
    "home assistant","homeassistant","hass","smart home","my house","my home",
}
ROOMS={"客厅","餐厅","主卧","次卧","阳台","厨房","玄关","卫生间","儿童房","过道","客餐厅"}
# Device nouns outside the registered catalog are guard hints only. Match
# their operational questions, not all questions mentioning these products.
UNREGISTERED_DEVICE_NOUNS=(
    "冰箱","冰柜","冷柜","冷藏柜","冷冻柜","电视机","电视","投影仪","投影机",
    "扫拖机器人","扫地机器人","拖地机器人","扫地机","洗地机","吸尘器",
    "烤箱","蒸烤箱","蒸烤一体机","微波炉","电饭煲","电饭锅","电压力锅",
    "空气炸锅","电磁炉","电陶炉","洗碗机","消毒柜","咖啡机","豆浆机",
    "破壁机","电水壶","烧水壶","饮水机","制冰机","集成灶","油烟机",
    "空气净化器","加湿器","除湿机","新风机","新风系统","取暖器","电暖器",
    "暖风机","地暖","电热毯","烘干机","干衣机","智能马桶","智能音箱",
    "音箱","机顶盒","交换机","网关","NAS","智能插座","智能开关",
)
DEVICE_SUBJECT=re.compile(
    r"^(?:(?:请问|请|帮我|麻烦|查一下|查查|查询|查看|看看|告诉我|我想知道|我家(?:的)?|家里(?:的)?|家中(?:的)?|目前|当前|现在|此刻|实时|那台|这台|这个|那个))*"
    r"(?:"+ "|".join(re.escape(x.casefold()) for x in sorted(UNREGISTERED_DEVICE_NOUNS,key=len,reverse=True))+r")(?P<tail>.+)$"
)
# An appliance's actual readings are distinct from general temperature
# recommendations, operating principles, price, and shopping questions.
DEVICE_INFORMATION=re.compile(
    r"原理|科普|推荐|选购|挑选|价格|售价|多少钱|买哪|怎么买|值不值得买|哪个牌子|什么品牌|"
    r"一般|通常|标准|合适|建议|正常范围|应该|应当|适宜|如何|怎么|怎样|区别|对比|教程|说明书|额定"
)
DEVICE_READING=re.compile(
    r"温度|湿度|多少度|几度|电量|剩余|还有多少|还剩|剩多少|多少电|多少水|多少分钟|多少小时|"
    r"几分钟|多久|功耗|耗电|用电量|耗水|用水量|工作状态|运行状态|在线状态|状态|"
    r"在线|离线|掉线|开着|关着|开机|关机|开启|关闭|开了|关了|启动|暂停|运行|工作|"
    r"充电|充满|故障|报警|报错|异常|正常吗|坏了|制冷|加热|洗完|洗好|烘干|完成|结束|"
    r"有没有电|有电吗|没电|缺水|水箱|尘盒|滤芯寿命|进度"
)
DEVICE_ACTUAL=re.compile(r"现在|当前|实时|此刻|目前|刚才|今天|昨天|前天|实际|检测到|还剩|还有多少")

LIVE = re.compile(r"现在|当前|实时|今天|昨天|前天|刚才|本月|上月|这个月|上个月|今年|去年|前年|余额|欠费|剩余|(?:还)?剩(?:下)?(?:多少|几|钱)|还有多少|多少钱|多少度|几度|几档|几组|几盏|多少方|多少吨|用量|费用|耗电|光照(?:度|强度)?|亮度|温度|湿度|电量|状态|多久|在家|有人|没人|开着|关着|亮着|关了|开了|锁了|坏了|故障|报错|可用|在线|离线|掉线|是不是|是否|有没有|有多亮|洗好|洗完|洗到|该换|要换|还在|几分钟|工作吗|运行吗|工作情况|运行情况|快没电|电量不足|有没有|多少|(?:吗|没|没有|不|呢)[？?。！!]*$")
# Absolute periods in terse utility queries may have no question particle.
# This is a fallback boundary only: recognition and date validity belong
# to the registered local planner. Require a utility-shaped remainder so
# dated news, policies and educational questions are not broadly captured.
HISTORY_PERIOD = re.compile(r"(?<!\d)(?:\d{4}年(?:\d{1,2}月(?:\d{1,2}[日号])?)?|\d{4}[-/.]\d{1,2}(?:[-/.]\d{1,2})?|\d{1,2}月(?:\d{1,2}[日号])?)(?!\d)")
HISTORY_METRIC = re.compile(r"(?:电费|水费|燃气费|天然气费|燃气|天然气|用电量?|用水量?|用气量?|耗电量|耗水量|耗气量|水电气)(?:账单|费用|记录|统计|缴费记录)?(?:啊|呀|呢)?")
# Full noun phrases only. A new local reading may be unsupported by the
# catalog; the guard must not turn it into an AI estimate. Do not match
# policy/news/price/how-to suffixes or arbitrary text around these nouns.
TERSE_BILL_PERIOD = re.compile(r"(?:年度|本年度|本年|全年|上年度|上一年度|上年|月度|本月度|季度|本季度|上季度|本周|上周|(?:近|最近|过去|前)(?:[0-9]{1,3}|[一二三四五六七八九十两]+)个?(?:日|天|周|月|季度|年))")
TERSE_BILL_METRIC = re.compile(r"(?:(?:实际|正式|账单|累计|合计|总计|总|历史|最近|当期|本期|已)(?:的)?){0,3}(?:电费|水费|燃气费|天然气费|用电量|用水量|用气量|耗电量|耗水量|耗气量|缴费金额|缴费次数|账单金额|账单费用|充值金额|充值次数)(?:(?:账单|累计|总额|合计|明细|记录|统计|金额|费用|缴费金额|缴费次数|充值金额|充值次数)){0,2}(?:啊|呀|呢)?")
TERSE_DEVICE_METRIC = re.compile(r"(?:(?:累计|历史|今日|昨日|本周|上周|本月|上月|本年|年度|总|实际|当前|最近|实时)(?:的)?){0,3}(?:运行时长|运行时间|开机时长|工作时长|使用时长|运行次数|使用次数|开关次数|开锁次数|开锁记录|开关记录|运行记录|故障记录|报警记录|历史记录|累计耗电|累计耗水|累计耗气|耗电量|耗水量|电量历史|温度历史|湿度历史|功率|电压|电流)(?:啊|呀|呢)?")
QUESTION = re.compile(r"多少|几(?:度|档|组|盏|个|台|人|次|天|方|吨|元|块|钱)|多久|什么时候|为何|为什么|怎么|如何|是不是|是否|有没有|(?:吗|没|没有|不|呢)[？?。！!]*$")
INQUIRY = re.compile(r"^(?:请|麻烦|帮我|请帮我)?(?:查查|查询|查一下|查一查|查看|看看|看一下|告诉我|请问)")
NEGATED_READ = re.compile(r"^(?:请|麻烦|帮我|请帮我)?(?:不要|不用|别|不必|无需|停止)(?:再)?(?:帮我)?(?:查询|查|查看|看一下|看看|读取)")
EDUCATION = re.compile(r"^(?:请问|请|帮我|给我|请帮我)?(?:介绍|解释|科普|讲解|什么是|如何|怎么|怎样|为什么|写|编写|设计|制定|推荐|比较|分析一下.*原理)")
HOWTO = re.compile(r"(?:怎么|如何|怎样)(?:清洁|保养|省电|使用|安装|配置|设置|维修|工作|缴费|交费|交|充值|选购|挑选|换滤芯|换电池|计算|接入|连接|查看|查询)")
# An interrogative state ("灯关了吗") must not be mistaken for a command.
STATUS_QUESTION = re.compile(r"(?:了没|了吗|了没有|开着没|关着没|亮着没|开着吗|关着吗|亮着吗|没开|没关|是否|是不是|有没有|多少|几度|几档|多久)")
CONTROL = re.compile(r"^(?:(?:请|帮我|麻烦|能不能|可以|给我|你能|一下|不要|别|不用|先|再)\s*)*(?:打开|关闭|开启|关掉|开灯|关灯|启动|停止|暂停|恢复|设置|调节|调整|调高|调低|解锁|上锁|反锁|执行|控制|turn on|turn off|unlock|lock |set )")
OBJECT_CONTROL = re.compile(r"^(?:(?:请|麻烦|帮我|先|再)\s*)*(?:把|将).+(?:打开|关闭|开启|关掉|关上|关了|开了|启动|停止|暂停|恢复|设置|调到|调节|调整|调高|调低|解锁|上锁|反锁)(?:.*)?$")
ENTITY = re.compile(r"(?:switch|light|sensor|binary_sensor|climate|cover|lock|camera)\.[a-z0-9_]+",re.I)
MISSING_CONTEXT = {"还剩多少","剩多少","还有多少钱","余额呢","多少钱","多少度","几度","调的几度","设了几度","现在屋里几度","还有多久","还要多久","设定温度","实际温度","检测温度","环境光照度","关闭状态","上锁状态","反锁状态","第一阶梯","第二阶梯","用量呢","费用呢"}
# Bare financial follow-ups require local context, not AI inference.
# Full-match only: do not block general questions about arrears or payments.
BARE_UTILITY=re.compile(r"(?:余额|账户余额|欠费情况|(?:数据)?更新时间|(?:有没有|有无|是否|是不是|有)?欠费(?:了)?(?:的|账户|的账户|吗|没|没有)?|(?:还)?(?:要|需要|该)(?:充值|缴费|交费|交钱)(?:了)?(?:吗|没|没有|的)?|(?:有没有|有无|哪些)(?:账户)?(?:需要|要|该)充值(?:的|账户|的账户)?|(?:所有|全部)(?:水电气)?账户|主住所)(?:呢|啊|呀)?")
def _missing_context(text):
    return (text in MISSING_CONTEXT or text.removesuffix("呢") in MISSING_CONTEXT
            or BARE_UTILITY.fullmatch(text) is not None
            or aggregate_fragment(text.removesuffix("呢")) is not None
            or explicit_period_followup(text) is not None
            or (text.startswith(("那","那么")) and utility_refinement(text) is not None))

# Explicit query+action composition is not an implicit authorization to run either.
SEPARATOR = re.compile(r"然后|接着|随后|接下来|同时|顺便|并且|以及|另外|和|并(?=查询|查|看|问|关|开|调|设|启|停|锁|解|把|将)|再(?:帮我)?(?=查|看|问|关|开|调|设|启|停|锁|解|把|将)|[，,；;]")
GUARD_REPLY = "这条家庭实时查询尚未匹配已注册的查询能力，无法确认实际数据。请明确设备、账户和查询项目，或发送 help。"
AI_PROMPT = ("涉及家庭实时数据时，仅依据可验证的数据来源回答；无法验证时请明确说明，"
             "不要推测设备是否存在或实际状态，不要将未验证结果当成真实数据。其他任务遵循原有代理配置及权限。")

@dataclass(frozen=True)
class BoundaryDecision:
    kind: str
    reply: str = ""

class FallbackGuard:
    def __init__(self, menu):
        terms=set(HOUSEHOLD)|ROOMS|set(CORRECTIONS)|set(AGGREGATE_SCOPE_ALIASES)
        terms.update(alias for aliases in ROOM_ALIASES.values() for alias in aliases)
        terms.update(alias for aliases in DEVICES.values() for alias in aliases)
        terms.update(alias for aliases in UTILITIES.values() for alias in aliases)
        settings=getattr(menu,"settings",{})
        account_terms={"主住所","次住所","主账户","第二账户","家里","家中","我家"}
        for key in ("primary_label","secondary_label","secondary"):
            value=settings.get(key)
            if isinstance(value,str) and len(value.strip())>=2:
                terms.add(value.strip().casefold())
                account_terms.add(value.strip().casefold())
        self.account_terms=tuple(sorted({re.sub(r"\s+","",x) for x in account_terms},key=lambda v:(-len(v),v)))
        # Use only typed registry subjects, not arbitrary descriptions or entity IDs.
        for cap in getattr(menu,"capabilities",{}).values():
            p=describe(cap)
            if not p:
                continue
            if p.family=="home" and p.target!="all" and len(p.target)>=2:
                terms.add(p.target.casefold())
            if p.family=="lights" and p.target.startswith("lights.fixtures."):
                item=getattr(menu,"items",{}).get(cap.get("category"))
                name=getattr(item,"name","")
                if len(name)>=2:
                    terms.add(name.casefold())
        self.terms=tuple(sorted({re.sub(r"\s+","",x.casefold()) for x in terms if x},key=lambda v:(-len(v),v)))

    def _household(self,text):
        return (any(term in text for term in self.terms)
                or ENTITY.search(text) is not None
                or re.search(r"(?:灯|门|窗|电|水|气)(?:开着|关着|亮着|关了|开了|锁了|还剩|剩多少|够用)",text) is not None)

    @staticmethod
    def _command(value):
        # State questions and read requests take precedence over imperative verbs.
        if INQUIRY.search(value):
            return False
        if STATUS_QUESTION.search(value) and not re.search(r"(?:调到|设置为|设为|调至)\d",value):
            return False
        if HOWTO.search(value) or EDUCATION.search(value):
            return False
        return bool(CONTROL.search(value) or OBJECT_CONTROL.search(value))

    def _dated_utility(self,value):
        periods=list(HISTORY_PERIOD.finditer(value))
        if len(periods)!=1:
            return False
        period=periods[0]
        left=value[:period.start()].removesuffix("的")
        right=value[period.end():].removeprefix("的")
        remainder=(left+right).removeprefix("的")
        if HISTORY_METRIC.fullmatch(remainder):
            return True
        # Dynamic account labels are included in self.terms by the independent
        # agent. Never derive an entity ID or execute anything here.
        for scope in ("我家","家里","家中","主住所","次住所"):
            if remainder.startswith(scope):
                remainder=remainder[len(scope):].removeprefix("的")
                break
        return bool(HISTORY_METRIC.fullmatch(remainder) or any(
            remainder.startswith(term)
            and HISTORY_METRIC.fullmatch(remainder[len(term):].removeprefix("的"))
            for term in self.terms))


    def _terse_utility(self,value):
        """Protect compact period/metric readings with exact account scope."""
        candidates=[(value,False)]
        for term in self.account_terms:
            if value.startswith(term) and len(value)>len(term):
                candidates.append((value[len(term):].removeprefix("的"),True))
        for tail,scoped in candidates:
            # Account-scoped bare metrics are actual account requests.
            if scoped and TERSE_BILL_METRIC.fullmatch(tail):
                return True
            # Support period-first or utility-first forms, including
            # unsupported ranges. The boundary never resolves their dates.
            for period in TERSE_BILL_PERIOD.finditer(tail):
                rest=(tail[:period.start()].removesuffix("的")+tail[period.end():].removeprefix("的"))
                if TERSE_BILL_METRIC.fullmatch(rest):
                    return True
        return False

    def _terse_device(self,value):
        for term in (*self.terms,*UNREGISTERED_DEVICE_NOUNS):
            term=term.casefold()
            if value.startswith(term) and TERSE_DEVICE_METRIC.fullmatch(value[len(term):].removeprefix("的")):
                return True
        # Domestic or room scope can precede a device category.
        # Only exact metric tails qualify, not free-form device descriptions.
        for scope in ("我家","家里","家中",*sorted(ROOMS,key=lambda v:(-len(v),v))):
            if value.startswith(scope):
                tail=value[len(scope):].removeprefix("的")
                if any(tail.startswith(term.casefold()) and
                    TERSE_DEVICE_METRIC.fullmatch(tail[len(term):].removeprefix("的"))
                    for term in (*self.terms,*UNREGISTERED_DEVICE_NOUNS,"灯","门","窗")):
                    return True
        return False

    @staticmethod
    def _unregistered_device_query(value):
        match=DEVICE_SUBJECT.fullmatch(value)
        if not match:
            return False
        tail=match["tail"].removeprefix("的")
        if not DEVICE_READING.search(tail):
            return False
        # General information remains delegated even when a product noun
        # and a measurement appear together. Explicit local state language
        # is not excused by a trailing polite question particle.
        if DEVICE_INFORMATION.search(tail):
            return False
        # Require a reading or operational status. Bare nouns, prices, and
        # speculative product comparisons are not household queries.
        return bool(DEVICE_ACTUAL.search(value) or re.search(
            r"多少度|几度|温度|湿度|电量|功耗|耗电|用电量|耗水|用水量|状态|在线|离线|掉线|"
            r"开着|关着|开了|关了|开机|关机|充电|充满|故障|报警|报错|异常|正常吗|坏了|"
            r"有没有电|有电吗|没电|缺水|水箱|尘盒|滤芯寿命|进度|还有|还剩|剩余|剩多少|"
            r"(?:运行|工作|制冷|加热|洗完|洗好|烘干|完成|结束|开启|关闭|启动|暂停)(?:了)?(?:吗|没|没有|呢)$",
            tail))

    def _query(self,value):
        return (_missing_context(value) or self._dated_utility(value) or self._terse_utility(value)
                or self._terse_device(value) or self._unregistered_device_query(value)
                or self._household(value) and (LIVE.search(value) is not None or INQUIRY.search(value) is not None or QUESTION.search(value) is not None or re.search(r"怎么样|哪了|够不够|够用|几天",value) is not None))

    def classify(self,text,known_query=None):
        value=text.strip().casefold() if isinstance(text,str) else ""
        if not value:
            return BoundaryDecision("delegate")
        # Preserve word boundaries for English controls, compact Chinese whitespace.
        compact=re.sub(r"\s+","",value).rstrip("？?。！!")
        if NEGATED_READ.search(compact):
            return BoundaryDecision("cancelled","已取消本次查询，不执行查询。")
        parts=[p for p in SEPARATOR.split(compact) if p]
        if len(parts)>1 and any(self._command(p) for p in parts) and any(
                (self._query(p) or (known_query is not None and known_query(p))) and not self._command(p) for p in parts):
            return BoundaryDecision("compound","检测到查询与设备控制混合在同一条消息中，请分别发送查询和控制指令。")
        if _missing_context(compact):
            return BoundaryDecision("missing_context","请补充查询对象或账期，当前没有足够的本地查询上下文。")
        if self._command(value) or self._command(compact):
            return BoundaryDecision("control")
        # General educational or writing requests retain the configured Agent.
        if (EDUCATION.search(compact) or HOWTO.search(compact)) and not re.search(r"当前|实时|刚才|现在(?:是|有|多少|几|没|不)|今天(?:用了|还有|剩|交了)|为什么.*(?:没开|没关|报错|故障)",compact):
            return BoundaryDecision("delegate")
        if ENTITY.fullmatch(value) or self._query(compact):
            return BoundaryDecision("live",GUARD_REPLY)
        return BoundaryDecision("delegate")

    def blocked(self,text):
        return bool(self.classify(text).reply)

@dataclass
class Session:
    cid: str | None
    expires: float

class AIConversations:
    """Bounded, ephemeral AI session IDs, separate from local conversation IDs."""
    def __init__(self,clock=monotonic,ttl=1800,max_sessions=256,max_active=2):
        self.clock,self.ttl,self.max_sessions=clock,ttl,max_sessions
        self.max_active=max_active
        self.sessions={}
        self.active=set()
        self.rejected_ids={}

    def reserve(self,key):
        now=self.clock()
        for cid,expiry in list(self.rejected_ids.items()):
            if expiry<=now:
                self.rejected_ids.pop(cid,None)
        for k,s in list(self.sessions.items()):
            if s.expires<=now and k not in self.active:
                self.sessions.pop(k,None)
        if key in self.active or len(self.active)>=self.max_active:
            return False,None
        self.active.add(key)
        session=self.sessions.get(key)
        return True,session.cid if session and session.expires>now else None

    def complete(self,key,cid):
        if not isinstance(cid,str) or not cid or len(cid)>512:
            self.sessions.pop(key,None)
            return
        owners=[other for other,s in self.sessions.items() if other!=key and s.cid==cid]
        if owners or cid in self.rejected_ids:
            # Never reuse a conversation returned for different local scopes.
            for other in owners:
                self.sessions.pop(other,None)
            self.sessions.pop(key,None)
            self.rejected_ids[cid]=self.clock()+self.ttl
            while len(self.rejected_ids)>self.max_sessions:
                self.rejected_ids.pop(next(iter(self.rejected_ids)))
            return
        self.sessions.pop(key,None)
        while len(self.sessions)>=self.max_sessions:
            self.sessions.pop(next(iter(self.sessions)))
        self.sessions[key]=Session(cid,self.clock()+self.ttl)

    def fail(self,key):
        # Never reuse a potentially partially written AI chat after timeout.
        self.sessions.pop(key,None)

    def release(self,key):
        self.active.discard(key)
