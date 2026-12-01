"""Public metric descriptions from verified Utility v1.1.0, without entity names."""
from types import MappingProxyType

def _metric(label,unit,kind,extra=""):
    return (label,"",unit,kind,extra)

ELECTRIC=MappingProxyType({
 "balance":_metric("电费余额","元","money"),
 "daily":_metric("最近一日用电量","度","num","last_reset"),
 "latest_usage":_metric("最新月度用电量","度","num","last_reset"),
 "latest_cost":_metric("最新月度电费","元","money","last_reset"),
 "year_usage":_metric("年度用电量","度","num","last_reset"),
 "year_cost":_metric("年度电费","元","money","last_reset"),
})
_g={
 "balance":_metric("燃气账户余额","元","money"),
 "debt":_metric("燃气欠费金额","元","money"),
 "latest_usage":_metric("本期用气量","立方米","num","bill"),
 "latest_cost":_metric("本期燃气账单","元","money","bill"),
 "prior_usage":_metric("上期用气量","立方米","num","prior"),
 "read":_metric("最近抄表日期","","text"),
 "meter":_metric("本期表读数","立方米","num","bill"),
 "year_usage":_metric("本年累计用气量","立方米","num"),
 "last_pay":_metric("最近缴费金额","元","money","pay"),
 "last_pay_date":_metric("最近缴费时间","","text","pay"),
 "last_pay_channel":_metric("最近缴费渠道","","text","pay"),
 "year_pay":_metric("年度燃气缴费金额","元","money","pay"),
 "year_pay_count":_metric("年度缴费次数","次","num","pay"),
 "settlement":_metric("本期结算状态","","text","bill"),
}
for _n in (1,2,3):
    for _role,_label,_unit,_kind in (("price","气价","元/立方米","money"),("used","周期累计已用","立方米","num"),("remaining","剩余气量","立方米","num"),("limit","总额度","立方米","num")):
        if _n==3 and _role in ("remaining","limit"):
            continue
        _g[f"tier{_n}_{_role}"]=_metric(f"第{_n}阶梯{_label}",_unit,_kind,"tier")
GAS=MappingProxyType(_g)
del _g
