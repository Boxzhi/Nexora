# Beta.1 发布门槛与实机验收

## 发布前

- 固定最终 SHA，核对 manifest、README、CHANGELOG、发布说明及 full_probe.js 的版本和报告标识一致。
- 完整 Python 编译及单元测试、JS 语法与回归、Hassfest、HACS 均通过。不得通过 ignore、continue-on-error 或删减断言绕过检查。
- 复核 443 注册能力、150 设计场景；基线离线执行 441 能力（2 隐藏）、149 数字及149自然语言场景（1 隐藏）。
- 验证安装包只有一个集成，品牌 PNG 位于 custom_components/nexora/brand/，旧运行模块不在安装包；保留必要的迁移维护工具。
- 核实仓库 Topics，建议 home-assistant、home-assistant-integration、hacs、nexora。仓库元数据独立于 Git 提交。
- 版本标签 v1.0.0-beta.1 指向最终通过门槛的固定 SHA；按预发行发布，不标记最新稳定版，不提前改动 main 或 Alpha.9 标签。

## 实机检查（发布候选或已发布版）

1. 全新安装：基础配置成功，空绑定不被自动写入；批量候选确认、歧义手动处理、重复确认零新增写入。
2. 已迁移 Alpha.9：保留绑定、排除及历史源；四个配置入口正确显示。未迁移或标记无效的测试应在隔离测试实例确认拒绝加载，勿破坏现有 HA。
3. 历史源：核实实际账户映射和账期；未修改历史配置不触发重载。核实 source_ready 与完整覆盖不是同义；部分、空记录及异常有准确提示。
4. 运行 [full_probe.js](../scripts/full_probe.js)（最终 Beta.1 版本脚本，报告 `window.__nexoraBeta1Report`，停止标志 `window.__nexoraBeta1Stop`）。核对实际安装版本、execution_passed、Native 与自然语言路由、实际能力 ID、别名覆盖、errors、alias_skipped。可见场景数量按实际设备复核，不强制等于模拟环境。
5. 实际消息渠道：help、数字菜单、自然语言、连续追问、exit、普通 AI、无效日期、未匹配设备保护及全屋整合查询；每场景一条整合回复，人工核对真实数值。
6. 运行诊断：记录冷启动与热查询、菜单、历史及 AI 样本；核对阶段次数、平均/最大耗时、超过1秒次数、失败分类。阶段包含关系不能直接相加；区分业务数据缺口、正常返回、异常与超时。检查打开诊断不保存配置、不重载；下载 JSON 中存在 performance。
7. 重启后确认持久绑定、排除、历史源不变，计时统计随 Agent 重建重置。实际 HA 验收报告保留本地。

CI 与实机验收分别记录；最终发布前不得把未完成的实机检查标注为通过。
