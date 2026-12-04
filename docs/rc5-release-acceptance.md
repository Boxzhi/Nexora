# v1.0.0-rc.5 实机验收

仅在 RC.5 发布后安装、重启，核对版本与现有配置。离线 CI 不能替代实机数据核验。

1. 在 Nexora 手动绑定马桶盖时保留接触传感器，选择实际开合事件实体并确认。使用 HA 实体页面读取事件时间、event_type、工作状态及接触状态，不修改传感器状态。
2. 在浏览器控制台设置 window.__nexoraRC5OverviewOptions = {curtainNames: ['主卧窗帘','次卧窗帘','客餐厅窗帘']}，按实际三个绑定名称修改（例如客厅窗帘）；运行 [概况专项](../scripts/rc5_overview_probe.js)。要求 version_verified、complete、passed、cleanup_passed 为 true。核实入户门状态、名称、独立马桶盖查询、家庭成员。samples_equal 为观察项，若不同先检查期间是否发生真实开合。
3. 对照 HA 两个 SGCC 余额实体的 last_fetched_at、last_reset 和可用性，检查余额、独立更新时间、全部账户数据更新时间；与已知有效采集时间比对，不将旧值误认为新采集。
4. 对照窗帘实际绑定，核实全屋窗帘、单窗帘状态、位置、自定义名称和默认房间查询。对照马桶盖有效事件、接触状态及全屋概况，避免主动制造设备故障。未自然出现的异常场景由 CI 合成测试覆盖。
5. 执行 [全量只读验收](../scripts/rc5_full_probe.js) 与 [连续追问](../scripts/rc5_followup_probe.js)。后者先设置 window.__nexoraRC5ProbeOptions 的 primary、secondary、firstMonth、secondMonth（YYYY-MM），可按实际数据设置 expected；默认不运行 AI。对照微信端回复。脚本结果不自动证明实际数值正确，需人工确认。

保留 [RC.4 家庭成员实机回归要求](rc4-release-acceptance.md)；其中版本锁定脚本使用上述 RC.5 对应版本。
