# v1.0.0-rc.2 实机验收

安装候选版本并重启后，在 HA 前端开发者控制台运行 [全量只读脚本](../scripts/rc2_full_probe.js)。检查 version_verified、execution_passed、native_route_verified、natural_route_verified，并核实可见场景数量及实际数据。

另运行 [连续追问脚本](../scripts/rc2_followup_probe.js)。执行前设置 window.__nexoraRC2ProbeOptions，其中 primary、secondary 为实际电费账户名称，firstMonth、secondMonth 为两个不同的 YYYY-MM 实际账期。默认不执行 AI 咨询。

核对余额更新时间、账单范围、当前/历史门锁、空调开启/运行区别、人体感应标记、缺失及不可用状态、故障诊断覆盖范围。核对微信与 HA 回复排版。脚本不执行设备控制，不将路线通过视为数值或文案实机通过。

人工确认前不发布稳定版。
