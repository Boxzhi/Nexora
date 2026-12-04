# v1.0.0-rc.6 实机验收

安装已发布候选版本并重启，核实版本、绑定与历史源。

1. 设置 window.__nexoraRC6OverviewOptions = {curtainNames: ['主卧窗帘','次卧窗帘','客厅窗帘']}（按实际名称调整）；执行 [概况专项](../scripts/rc6_overview_probe.js)。检查门锁与开合分区、窗帘及马桶盖、家庭成员顺序；无确认家电活动时隐藏家电，有活动时位于灯光与室内环境之间。未知项不可被隐藏：无活动时移至安全及异常。暂停和预约仍需展示；仅在自然出现的实际场景核实，不主动制造故障。
2. 执行 [全量只读验收](../scripts/rc6_full_probe.js) 与 [连续追问](../scripts/rc6_followup_probe.js)；后者设置 window.__nexoraRC6ProbeOptions 的 primary、secondary、firstMonth、secondMonth（YYYY-MM），可选 expected；默认不运行 AI。对照实际数据并核实隐藏场景。
3. 对照微信回复及独立家电查询，确认隐藏区块不影响独立查询。
4. 保留 [RC.5 验收要求](rc5-release-acceptance.md)（用 RC.6 版本化脚本替换旧版本脚本），尤其 SGCC 新采集时间及马桶盖动态开合未补验项。离线 CI 不代表实机通过。
