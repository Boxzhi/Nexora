# Nexora

面向 Home Assistant 的可扩展本地意图与会话交互引擎。

[English](README.md) · [目录协议](docs/catalog.md) · [版本发布](https://github.com/Boxzhi/Nexora/releases)

**v1.0.0-beta.2 — 实验性预发行版本，非稳定版。** 目标及最低 HA Core：2026.11.3。日常安装请选择已发布的兼容预发行版本，不直接安装开发分支。

## 核心功能

- 水电气、灯光、家电、全屋状态四大 Native 查询模块统一只读执行。正常运行无需外部句式、Intent Script、绑定 YAML 或旧历史缓存实体。
- 内置句式模板与同义句，提供唯一数字菜单、自然语言及连续追问；普通对话可转发备用代理，未匹配的家庭实时数据不由 AI 猜测。
- 支持自动发现候选、批量确认、手动绑定及排除，确认后的映射保存在 HA 私有 Store。设备能力按实际角色与功能展示；离线不等于不支持。未识别或有歧义的设备须人工核实。
- 国家电网 SQLite、华润燃气 Recorder 统计按需只读，水务账单读取供应商实体属性。不新增历史数据库、定时采集或重复持久化。
- 运行诊断在内存统计请求、各阶段耗时和异常类别，不保存查询原文、账户选择值、设备 ID 或异常原文；尚未证明实机速度提升。

## 查询目录

| 模块 | 注册能力 | 设计场景 |
| --- | ---: | ---: |
| 水电气 | 136 | 65 |
| 灯光 | 144 | 37 |
| 家电 | 78 | 24 |
| 全屋状态 | 85 | 24 |
| 合计 | 443 | 150 |

实际显示数量取决于绑定及数据源，窗户查询尚未实现。发送 help（帮助）、exit（退出）、0 返回、99 / next 下一页、98 / prev 上一页；每页最多20项，组合路径相对于当前菜单。菜单场景最多12项查询，普通结构化查询最多4项。

## 全新安装

1. HACS → 自定义仓库 → 添加 [Boxzhi/Nexora](https://github.com/Boxzhi/Nexora)，类型为 Integration，选择已发布的兼容预发行版本，下载并重启 HA。
2. 设置 → 设备与服务 → 添加 Nexora，配置备用对话代理和账户名称。
3. Nexora 配置 → 设备绑定 → 批量确认发现的候选；核实后明确确认，未配置角色可手动绑定，不相关角色可排除。
4. 按需配置历史数据源并核实数据可用性。
5. 在 Assist 或实际消息渠道选用 Nexora，测试 help、实际家庭查询与 exit。

[完整安装与迁移指南](docs/beta1-install-migration.md) · [Beta.2 升级及实机验收](docs/beta2-release-acceptance.md)。

## 从 Beta.1 升级

已完成独立 Native 迁移的 Beta.1 安装保留现有配置及绑定，在 HACS 选择已发布的 Beta.2 预发行版本，下载并重启 HA，核实安装版本并执行专项回归。不需要重新导入、创建缓存或变更配置。

## 从 Alpha 版本升级

**Beta.2 不再运行尚未迁移的 Alpha 安装。** 先完整备份 HA 配置及绑定数据，在 Alpha.9 明确完成独立 Native 迁移并核实实际查询，再升级 Beta.2。缺失、false 或无效迁移标记会阻止加载，而不是自动切换。遇到该情况应恢复相应配置、返回 Alpha.9 完成迁移。

已经完成独立迁移的 Alpha.9 用户保留现有绑定、排除决定和历史数据源，无需重复导入或恢复已移除的 YAML。重启后核实基础配置、设备绑定、历史数据源、运行诊断四个入口。不得仅凭离线 CI 删除旧文件、实体或数据库。降级需配合旧版本及配置备份，Beta.2 无旧后端回退开关。

已发布的 Beta.2 包含可选旧映射导入维护操作。RC.1 开发分支已移除该操作及 Intent Script 接入，保留已确认绑定及候选发现审核。参见 [RC.1 开发记录](docs/rc1-development.md)。上述 Beta.2 安装及迁移说明为已发布版本历史记录，不是 RC 升级要求。

## 验收范围及限制

第五阶段基线 `87c1ef0`（[CI #46847045182](https://github.com/Boxzhi/Nexora/actions/runs/46847045182)）：748项 Python、13项 JavaScript、441项 Native 执行（2项隐藏）、149项数字及149项自然语言场景（1项隐藏），Hassfest 与 HACS 全部通过。最终 Beta.2 发布 SHA 须独立验收。Beta.1 实机发现日期追问及年度查询识别缺陷，Beta.2 已实施修复，仍须实机确认。Beta.2 使用 `scripts/beta2_followup_probe.js` 与 `scripts/full_probe.js`，其他旧专项脚本保留历史版本。

所有进入 Nexora 的请求使用相同只读查询规则，不区分调用者身份；请在 HA 和消息渠道管理访问权限。备用代理保留自身权限，路由保护不是权限沙箱。源数据不可用或仅部分覆盖时如实反馈；水费历史受供应商返回范围限制。

[发布说明](docs/beta2-release-notes.md) · [更新日志](CHANGELOG.md) · [开发记录](docs/beta2-development.md)。

技术文档：[绑定管理](docs/native-role-binding-v100.md) · [自动发现](docs/discovery-v100.md) · [历史数据源](docs/native-history-sources-v100.md) · [统一路由](docs/native-unified-routing-v100.md) · [无 YAML 验收](docs/native-no-yaml-acceptance-v100.md)。

[Alpha.9 原版说明](https://github.com/Boxzhi/Nexora/blob/v1.0.0-alpha.9/README.zh-CN.md)（历史迁移流程）。
