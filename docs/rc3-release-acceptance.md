# v1.0.0-rc.3 实机验收

升级并重启 HA 后执行 [概况专项脚本](../scripts/rc3_overview_probe.js)，确认 version_verified、complete、passed、cleanup_passed 均为 true，三个查询路径的实际 Native 能力及文案结构一致。脚本不比较实时数值；人工核对三组窗帘、马桶盖、实际家电活动、剩余时间与设定温度、动态异常分类，并检查微信分段。

按需运行 [全量只读脚本](../scripts/rc3_full_probe.js)，核实实际可见场景、Native 和自然语言证据及四项别名。[连续追问脚本](../scripts/rc3_followup_probe.js) 使用 window.__nexoraRC3ProbeOptions 配置 primary、secondary、firstMonth、secondMonth（YYYY-MM），默认不执行 AI 查询。

不得为验收强制制造设备故障、浸水或危险状态；未发生状态以合成测试及安全的实际观察为准。路由与文案结构通过不等于实际数据全部核实。正式版须等待人工验收。
