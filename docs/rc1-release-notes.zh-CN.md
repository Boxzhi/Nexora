# Nexora v1.0.0-rc.1

> 候选版本（Pre-release）。本文说明相对 v1.0.0-beta.2 的变更，实际发布状态以 [GitHub Releases](https://github.com/Boxzhi/Nexora/releases) 为准。最终版本化 CI 与实机验收为独立关卡，RC.1 不是稳定版。

[English](rc1-release-notes.md) · [用户指南](rc1-user-guide.zh-CN.md) · [开发记录](rc1-development.md)

## 相比 Beta.2 的变更

### 单一 Native 运行架构

- 移除已废弃的 Alpha 切换门槛、旧 Intent Script 映射导入及模板、缓存对照维护入口。历史参考实现及测试保留在运行组件之外。
- 移除 manifest 中的 Intent Script 依赖，保留 Conversation 与可选 Recorder 加载顺序。不新增运行依赖包。
- 历史数据源直接核验记录数、重复账期及无效记录，不再要求旧缓存实体。

### 查询及菜单

- 日、月、年跨期时拒绝已失效的相对日期重复查询，跨月时拒绝旧账期澄清选项；保留有效的绝对日期重复查询及新指定账期。
- 在已有全屋概况中同时展示已开启家电和正在运行家电，保留覆盖范围及异常说明，不新增场景或注册能力。
- 加强数字菜单与自然语言等价性、别名歧义及部分数据场景回归，不改变 Provider 业务计算。

### 配置及生命周期

- 优化中英文配置表单、绑定健康状态、候选审核、手动编辑重试及运行诊断。
- 未变更配置和空审核不写入 Options；拒绝失效表单、过期配置及变化后的候选预检。
- 卸载时关闭 Agent、取消自身请求并使编辑器失效，拒绝旧实例迟到的结果。允许已获准的存储写入安全结束，拦截排队修改及旧表单。
- 重载与临时禁用保留绑定存储。永久删除条目只清理其专属私有绑定存储，不删除外部历史数据或用户 YAML。重新添加从空绑定开始。

## 保持不变的契约

443 项注册能力、150 个设计场景、83 个角色组、绑定存储 Schema 1。
保留 Provider 业务计算、国网及华润燃气直接历史读取和现有数据源选择值。
Nexora 继续采用只读查询及相同的调用者规则，备用代理保留自身权限。
不新增历史数据库、定时采集或设备控制。实际查询可用性取决于绑定及数据源覆盖范围。

## 兼容性及安装

目标及最低 Home Assistant Core：**2026.11.3**。支持全新安装及从
v1.0.0-beta.2 原位升级。不需要 Alpha 或 Beta.1 迁移流程。

候选版本发布后，在 HACS 的 Boxzhi/Nexora 自定义仓库中选择对应版本，
下载并重启 HA。升级前备份，不要删除后重新添加现有条目。
核实账户名称、备用代理、绑定、排除决定、自定义名称、历史数据源及代表性查询。
不提交 HACS 官方收录或 Brands 申请。详见 [用户指南](rc1-user-guide.zh-CN.md)。

## 验收状态

打包前基线 [CI #47031717733](https://github.com/Boxzhi/Nexora/actions/runs/47031717733)
（`c507cb9`）：787 项 Python、16 项 JavaScript、HACS 和 Hassfest 全部通过。
此前累计复核 [CI #47031173464](https://github.com/Boxzhi/Nexora/actions/runs/47031173464)
记录了 441 项模拟 Native 执行（2 项预期隐藏）、149 个数字菜单及 149 个自然语言场景
（1 个预期隐藏）、777 条场景句式、40 项日历账期请求、166 项双语角色配置表单及生命周期隔离。
以上为离线基线，不是 RC.1 最终版本验收结果。

版本化 8B 基线 [CI #47043967506](https://github.com/Boxzhi/Nexora/actions/runs/47043967506)（`fa15a83`）：787 项 Python、25 项 JavaScript、HACS 和 Hassfest 全部通过，包含 RC.1 专属脚本回归。8C [归档及完整 CI #47044563611](https://github.com/Boxzhi/Nexora/actions/runs/47044563611)（`787178d`）全部通过：110 个安装文件、787 项 Python、25 项 JavaScript、HACS 和 Hassfest。发布须核实最终锁定提交自身的完整 CI，准确的最终运行编号记录在发布正文中。详见 [实机验收指南](rc1-release-acceptance.md)。
实际 HA 升级、前端表单、设备及数据源读数、调用渠道行为留待实机验收。
没有实机测量前不宣称性能提升。

[打包前验收](rc1-prepackaging-acceptance.md) · [分发及发布预检](rc1-distribution-preflight.md)
