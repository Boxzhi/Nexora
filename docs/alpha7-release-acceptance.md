# Alpha.7 发布及实机验收

目标版本：v1.0.0-alpha.7（预发行）；最低 HA Core 2026.11.3。

## 发布门槛

- 七阶段开发候选 67cc496 已通过 693 Python 测试、441 项执行及2项预期隐藏、149 数字菜单和149自然语言场景的模拟验收。
- 最终版本提交须重新执行 Python、JavaScript、Hassfest；核实 HACS 失败仅为既有 Topics / Brands。不声称 HACS 全绿。
- Tag 与 manifest 版本一致，指向最终 CI 核实的固定提交，Pre-release、不标记最新稳定版；不要求合并 main。

## Alpha.6 用户升级验收

1. 备份 HA；保留尚未移除的原9个 YAML、历史缓存及回滚路径。HACS 选择 Alpha.7 预发行版并重启。现有绑定、排除决定、历史数据源和运行模式应保持，不因升级重复导入。
2. 发送 help 与 exit；核对安装 manifest、独立模式、绑定状态及可见能力。独立模式下诊断映射刷新策略为 per_request，初始化后且绑定版本未变时 refresh_needed 应为 false；快照不是实时设备状态。
3. 在 HA 浏览器控制台执行 scripts/full_probe.js。核对 execution_passed、native_route_verified、natural_route_verified、full_alias_coverage、alias_skipped、unique_paths、errors、status_counts；如果响应未传递 extra_data.nexora_execution，标记未验证而非通过。对隐藏或跳过场景人工复核，不强制可见数量等于模拟环境。核对实际安装版本及原始值，路由证据不替代数据真实性检查。
4. 验收两电费账户指定年月电费、指定日期用电量、燃气与水务指定月份账单、无效日期、普通 AI 和只读保护。核对 Native 能力及实际年月日、金额或缺失说明；历史数据查询不得错误转发 AI。核实最新正式 SGCC 账单的实际账期，不按实体 last_reset 或固定减一月推断。
5. 核实全屋概况分类排版、相同覆盖提示去重、不同缺失和异常完整保留。微信测试菜单导航、整合查询、连续追问、exit 清理、AI 及保护；一条场景一次整合回复，不改 CN IM Hub。
6. 检查设备绑定导入预检和跳过原因（无需确认写入已保存绑定）。如确需导入，仅补充未配置角色；预检与保存结果发生变化则重新打开审核。
7. 所有实机验收通过，并确认其他自动化/集成不依赖旧文件、旧缓存独有数据已核实保留之后，才备份移出原9个 YAML。重启 HA，重新验收绑定持久化、直接历史读取、菜单、微信及诊断。失败则保留/恢复旧文件和配置，按需回退版本。

从 Alpha.5 或更早版本迁移，先参照 [Alpha.6 迁移清单](alpha6-release-acceptance.md) 完成旧映射和历史数据源对照；新安装无需旧 YAML。

[请求级执行证据说明](alpha7-development-acceptance.md)。验收报告及家庭数据应留在用户本地，不上传公开仓库。此清单不是实机测试已通过的声明。
