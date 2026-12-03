# v1.0.0-rc.4 实机验收

1. HACS 选择已发布的 RC.4，安装并重启。核实现有配置与绑定仍在，实际家庭成员角色绑定为对应 HA Person（不按成员显示名称猜测实体 ID）；直接追踪器绑定需由用户在现有配置界面确认调整为 Person。
2. 执行 [概况及家庭成员专项脚本](../scripts/rc4_overview_probe.js)。要求 version_verified、complete、passed、cleanup_passed 均为 true，核实三个概况入口、家庭成员概况和已配置成员独立查询。脚本检查结构与真实 Native 派发证据，不自动证明数值正确。
3. 对照 HA 当前 Person 关联 Wi-Fi 追踪器及 Recorder 记录，核对四位成员状态、最后有效变化时间、无可靠时间时的省略。验证 GPS 不参与；自然发生的未知及恢复不改变原有时间。必要时经用户确认调整一项 Person 关联关系，检查新增、移除后查询结果，恢复原配置。不要为了测试而主动制造设备故障或危险状态。
4. 执行 [全量只读脚本](../scripts/rc4_full_probe.js) 和 [连续追问脚本](../scripts/rc4_followup_probe.js)。连续追问配置 window.__nexoraRC4ProbeOptions 中的 primary、secondary、firstMonth、secondMonth（YYYY-MM），按实际数据填 expected；默认不执行 AI 查询。
5. 核对微信端回复与实际状态、家电活动和安全分类。保留 RC.3 的回归要求；路由及文案通过不等于实机数据正确。未发生的状态用合成测试及安全观察佐证。正式版等待完整验收。

历史恢复文案不标记来源，不能把 Wi-Fi 状态作为人员物理位置或安全保证。
