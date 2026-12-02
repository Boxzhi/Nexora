# Alpha.9 发布及实机验收

目标版本：v1.0.0-alpha.9（预发行）；最低 HA Core 2026.11.3。

## 发布门槛

- 最终提交 manifest、README、CHANGELOG、full_probe.js 版本一致。
- 对固定 SHA 核实 Python、JavaScript、Hassfest；HACS 只允许已核实的既有 Topics / Brands 失败，不掩盖其他错误。
- 核实443项注册能力、150个设计场景，离线测试中441项执行、2项预期隐藏及149个数字和149个自然语言场景。
- 发布标签指向通过门槛的固定提交；设为 Pre-release，不合并 main，不标记最新稳定版。

## 已迁移 Alpha.8 安装

1. 保留 HA 既有配置和绑定。选择 Alpha.9 重启；已移除的 YAML 无需恢复，不重新导入绑定。待供应商实体恢复后开始测试。
2. 核实实际安装版本、独立模式、已保存绑定及排除决定。配置入口应有基础配置、设备绑定、历史数据源，且无旧执行开关。基础配置进入后核对原值，可关闭而不提交。
3. 核验历史数据源。旧缓存不存在时应显示 source_ready 或明确的源数据限制；source_ready 不是旧缓存一致性证明。保留旧历史源选择值，不为了验收改变账户。
4. 可选进入设备绑定的废弃历史缓存角色清理。核对预览是否只包含已停用的已知缓存角色，确认后再检查其他绑定、排除决定、历史查询及重启持久化；无符合条件项不得写入。可不执行清理，直接回归。
5. 运行 [full_probe.js](../scripts/full_probe.js)，检查 execution_passed、native_route_verified、natural_route_verified、full_alias_coverage、errors 及 alias_skipped。报告在 window.__nexoraAlpha9Report；停止标志 window.__nexoraAlpha9Stop。version_verified 仍需人工核对实际安装版本。对实际可见数量与设备绑定状态进行复核，不强制等于离线环境。
6. 核实年度整合账单部分覆盖为 partial_data，空记录为 data_gap；核对真实金额、账期及缺失说明。核实连续追问、exit、无效及未来日期、未配置实时设备保护、普通 AI 与只读边界。
7. 通过实际消息渠道复测菜单、余额及历史账期追问、exit、全屋概况和保护提示。每个场景一条整合回复。下载诊断，核对 Native 执行与错误增量，独立模式不再出现 template_schema_verified。

## 未迁移旧安装与全新安装

未迁移旧安装应保持原模式直到导入、绑定、数据源及源数据对照通过，再明确切换。
不得仅凭 CI 移除旧 YAML。独立模式不再提供回退开关；降级需配合旧版及其原有配置。
全新安装默认独立，不需要原9个 YAML，需配置实际设备绑定与数据源。
真实家庭数据、诊断和实机报告留在本地，不公开上传。
