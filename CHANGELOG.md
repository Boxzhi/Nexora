# Changelog

## v1.0.0-alpha.8 — pre-release

- 修复同一会话的账户连续追问，继承注册能力、指标及账期；保留上下文清理、有效期和会话隔离。
- 扩展常见未注册家庭设备实时查询的本地保护，保留普通 AI 咨询。
- 修复全量验收脚本根菜单装饰 Emoji，增加真实装饰菜单的模拟浏览器遍历测试。
- 区分年度部分账单、部分每日记录、空记录及缓存非最新。
- 精简绑定导入预检，无新增项时不确认、不写入；无跳过项时隐藏详情。
- 区分无效日期、未来日期及查询歧义。
- 保留 443 项注册能力、150 个设计场景、独立只读规则、现有绑定与兼容回滚路径；不新增历史数据库或身份限制。

[Release notes](docs/alpha8-release-notes.md) · [Live acceptance](docs/alpha8-release-acceptance.md)

## v1.0.0-alpha.7 — pre-release

- 家庭历史账单查询错误 AI 回退保护。
- 自然语言年、月、日费用查询及日期校验。
- 独立模式 SGCC 最新正式月度账单使用 SQLite 实际账期。
- 全屋概况恢复分类标题；重复覆盖限制合并，保留各项数据和异常。
- 绑定导入预检、保存校验统一，按组列出跳过原因；保留已有绑定和排除决定。
- 请求级 Native 执行证据、全量验收脚本和映射诊断字段完善。
- 保留443项注册能力、150个设计场景、统一只读规则、普通 AI 对话及兼容回滚路径。不新增历史数据库或定时采集。


[Release notes](docs/alpha7-release-notes.md) · [Live acceptance](docs/alpha7-release-acceptance.md)

## Previous releases

[Alpha.6 release notes](docs/alpha6-release-notes.md) · [GitHub releases](https://github.com/Boxzhi/Nexora/releases)
