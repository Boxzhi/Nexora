# Changelog

## v1.1.2 — stable release target

- 燃气阶梯详情按当前阶梯展示，隐藏未进入阶梯与不可用气价；保留必要数据异常提示及独立当前阶梯查询。
- RC.1 自动化 1025/1025，实机 21/21，微信 2/2，11 项阶梯能力一致；第二、第三阶梯为模拟测试覆盖。
- 冻结 RC.1 的 114 个运行文件，正式版仅变更 Manifest 版本。实际发布状态以 GitHub Releases 为准。

[发布说明](docs/v1.1.2-release-notes.zh-CN.md) · [Release notes](docs/v1.1.2-release-notes.md) · [验收记录](docs/v1.1.2-release-acceptance.md)

## v1.1.2-rc.1 — development candidate

- 燃气阶梯详情按已进入阶梯展示，当前阶梯标题标记（当前），各阶梯之间空行。
- 气价不可用时隐藏，已用及剩余额度精简为 m³；保留有效读数、全不可用提示及冲突/非最新数据的必要说明。
- 仅调整回复展示层；菜单、能力 ID、数据读取、计算、绑定及微信传输不变。

[候选验收](docs/v1.1.2-rc.1-acceptance.md)

## v1.1.1 — stable release target

- 汇总 RC.1 与 RC.2：精简照明、家电、全屋状态及水电气回复；保留异常、未知状态、历史口径及必要安全限定。
- 修复动态开合设备完整菜单路径语法；洗衣机「故障及提醒」保留旧语法。
- 燃气全部字段同因不可确认时合并重复提示，保留部分有效读数及更新时间；上游数据采集异常独立处理。
- RC.2 实机 629 次请求、153/153 数字菜单、153/153 自然语言、7/7 开合专项、4/4 洗衣机别名、5/5 燃气异常文案及 5/5 微信展示复核通过。未出现的运行态及燃气恢复态未作实机通过声明。
- 正式版冻结 RC.2 的 114 个运行文件清单，只有 Manifest 版本号发生变化。

[发布说明](docs/v1.1.1-release-notes.zh-CN.md) · [Release notes](docs/v1.1.1-release-notes.md) · [实机验收](docs/v1.1.1-release-acceptance.md)

## v1.1.1-rc.2 — development candidate

- 修复动态开合设备完整菜单路径语法，保留只读边界与既有能力 ID。
- 对完整、同因的燃气数据不可用或非最新场景合并重复提示，保留部分有效读数、更新时间及不一致回复。
- 华润燃气上游采集异常单独处理；不修改其集成、数据读取、有效性判断或微信传输。
- CI 及实机结果以实际验收记录为准。

[候选验收](docs/v1.1.1-rc.2-acceptance.md)

## v1.1.1-rc.1 — development candidate

- 全局精简 Native 回复；常规照明概况去除重复统计和正常异常说明，不支持的灯光参数隐藏。
- 优化洗衣机运行进度、参数、耗材及统计；空调聚合标题合并计数，设备间保留空行；晾衣机日常位置及照明简化；其他家电已知运行态文案局部优化。
- 洗衣机菜单「故障及提醒」保留原编号、能力 ID 与旧有作用域查询语法；无独立门磁的冗余开合说明按确认规则移除。
- 保留实际异常、数据缺失、历史口径及必要安全限定；不改数据读取、绑定、计算、控制边界或微信传输。

[审查记录](docs/v1.1.1-reply-review.zh-CN.md) · [候选验收](docs/v1.1.1-rc.1-acceptance.md)

## v1.1.0 — stable release target

- 汇总 RC.1–RC.3：动态窗帘及开合设备发现、绑定、用途映射、菜单、追问、概况及安全参与。
- 精准候选筛选、迁移兼容、真实配置异常修复，原 Schema 1 与依赖保持不变。
- RC.3 最终实机 597 请求、153/153 数字及自然语言、13/13 专项通过。冻结 RC.3 运行代码，正式版仅修改版本、文档和验收工具。

[发布说明](docs/v1.1.0-release-notes.zh-CN.md) · [验收记录](docs/v1.1.0-release-acceptance.md)

## v1.1.0-rc.3 — development candidate

- 精准筛选窗帘及开合传感器候选，排除晾衣机、成对旧窗帘实体和无关传感器。
- 保留已确认绑定、排除决定、独立窗帘通道及非标准开合语义。
- 增加真实设备元数据形状回归及版本化实机复验。

[发布说明](docs/v1.1.0-rc.3-release-notes.zh-CN.md) · [实机验收](docs/v1.1.0-rc.3-acceptance.md)

## v1.1.0-rc.2 — development candidate

- 修复实机两类开合管理入口原始名称校验异常、缺失绑定默认选择及迁移马桶盖重复菜单。
- 改用 HA 设备注册表公开集合迭代 API，避免 2027.9 弃用。
- 保留原绑定及历史数据源，新增版本化实机复验。

[发布说明](docs/v1.1.0-rc.2-release-notes.zh-CN.md) · [实机验收](docs/v1.1.0-rc.2-acceptance.md)

## v1.1.0-rc.1 — development candidate

- 动态窗帘与开合传感器管理、用途及状态映射、动态菜单和 Native 查询。
- 统一逐设备换行与位置展示，按配置纳入全屋概况及安全异常。
- 首次加载原子迁移，保留原 Schema 1、历史配置及固定能力目录。
- 新增版本化实机验收及候选包审计；真实 HA 验收尚待完成。

[发布说明](docs/v1.1.0-rc.1-release-notes.zh-CN.md) · [实机验收](docs/v1.1.0-rc.1-acceptance.md)

## v1.0.0 — stable release target

- 冻结 RC.6 运行行为，正式版仅修改 Manifest 版本与分发文档、验收工具；增加逐文件运行时冻结检查。
- 保留 443 项能力、150 个设计场景、83 个角色组、Schema 1 和现有依赖；不新增数据库、轮询或设备控制。
- 新增当前中英文指南、正式版验收及审计记录。发布与验收状态以实际 Release 和 CI 为准。

[发布说明](docs/v1.0.0-release-notes.zh-CN.md) · [Release notes](docs/v1.0.0-release-notes.md) · [实机验收](docs/v1.0.0-release-acceptance.md)

## v1.0.0-rc.6 — release candidate (pre-release)

- 全屋概况独立展示「🔒 入户门锁」，窗帘与马桶盖归入「🪟 开合状态」。
- 无确认家电活动时隐藏家电区块；未知运行状态归入安全及异常。有活动时保留运行、暂停、预约及未知状态信息。
- 独立家电查询、设备绑定、Native 业务计算及能力 ID 不变；保留 RC.5 的四项修正。
- 新增 RC.6 版本化只读验收及格式回归。保留 443 项注册能力、150 个设计场景、83 个角色组、Schema 1 和现有运行依赖。

[发布说明](docs/rc6-release-notes.zh-CN.md) · [实机验收](docs/rc6-release-acceptance.md)

## v1.0.0-rc.5 — release candidate (pre-release)

- 全屋概况统一为“入户门状态”，保留门锁状态与历史事件边界。
- 适配 SGCC v1.0.3 的账户采集时间，优先有效的 last_fetched_at；无效时沿用原兜底，不将离线数据视为实时余额。
- 窗帘采用已确认的自定义名称，查询别名与固定房间角色分离，冲突时澄清。
- 马桶盖支持可选开合事件角色，优先有效事件（1 打开、2 合上），接触状态兜底；全屋概况与独立查询统一文案。
- 保留 443 项注册能力、150 个设计场景、83 个角色组、Schema 1、只读边界及既有运行依赖。新增版本化实机验收脚本，实际数据需在 HA 核对。

[发布说明](docs/rc5-release-notes.zh-CN.md) · [实机验收](docs/rc5-release-acceptance.md)

## v1.0.0-rc.4 — release candidate (pre-release)

- 家庭成员优先绑定 HA Person，动态解析当前 Wi-Fi 追踪器，排除 GPS；直接追踪器绑定仍可用。
- 基于 Recorder 与内存恢复有效连接状态，最长 10 天；聚合多追踪器、处理未知间隙及 2 秒切换，保留可靠的连接或断开时间。
- 家庭成员按固定顺序逐人展示，省略人数、时钟及历史恢复说明；独立人数查询保留统计功能。内部继续区分实时与历史状态。
- Native 并行执行证据以派发顺序记录；保留只读约束、443 项能力、150 个场景、83 个角色组、Schema 1 及既有品牌图标。
- 不增加轮询、数据库或运行依赖。新增 RC.4 专项及版本化实机验收脚本。

[发布说明](docs/rc4-release-notes.zh-CN.md) · [实机验收](docs/rc4-release-acceptance.md)

## v1.0.0-rc.3 — release candidate (pre-release)

- 全屋概况采用五个常驻分类及一个动态异常分类，分类增加图标，家庭成员移除人数。
- 门锁及开合状态加入三组窗帘与马桶盖，保留当前状态、历史事件和未知状态的区别。
- 仅展示家电活动状态及可靠关键参数，不罗列常开燃气热水器或待机设备。
- 仅在存在实际异常或必要待确认项时展示安全及异常，不重复未监测说明。独立专项查询保持原语义。
- 保留 443 项注册能力、150 个设计场景、83 个角色组、Schema 1、只读边界及历史源。新增全屋概况专项测试及 RC.3 实机验收脚本。

[发布说明](docs/rc3-release-notes.zh-CN.md) · [概况规范](docs/rc3-overview-spec.zh-CN.md) · [实机验收](docs/rc3-release-acceptance.md)

## v1.0.0-rc.2 — release candidate (pre-release)

- 按最终文案规范优化四大模块、连续追问及本地交互提示，家电菜单图标改为 🤖。
- 保留业务数据、限制、零值、未知状态、历史范围及查询证据；单账户余额展示数据源更新时间。
- 新增 182 项合成文案契约回归及 RC.2 版本化实机验收脚本；实机核验仍需实际安装。
- 保持 443 项注册能力、150 个设计场景、83 个角色组、只读权限及历史数据源。

[发布说明](docs/rc2-release-notes.zh-CN.md) · [文案规范](docs/rc2-reply-spec.zh-CN.md) · [实机验收](docs/rc2-release-acceptance.md)

## v1.0.0-rc.1 — release candidate (pre-release)

- 收敛为单一 Native 运行架构，移除旧切换门槛、Intent Script 映射导入及缓存对照维护；保留历史参考测试。
- 修复跨日、跨月、跨年相对账期重复查询及过期澄清选项；全屋概况同时保留已开启与正在运行家电信息。
- 优化中英文配置、候选审核、绑定健康状态、编辑重试、历史核验和运行诊断，拦截过期配置及表单。
- 完善 Agent 与编辑器生命周期、重载及禁用保留、永久删除专属存储和重新添加空绑定。
- 保持 443 项注册能力、150 个设计场景、83 个角色组、Schema 1、Native 业务计算、历史源及只读调用边界；无新增运行依赖。
- 仅支持全新安装与 Beta.2 原位升级的本轮验收路径；GitHub Release + HACS 自定义仓库分发，不提交官方收录。

[发布说明](docs/rc1-release-notes.zh-CN.md) · [Release notes](docs/rc1-release-notes.md) · [用户指南](docs/rc1-user-guide.zh-CN.md) · [打包前验收](docs/rc1-prepackaging-acceptance.md) · [实机验收](docs/rc1-release-acceptance.md)

## v1.0.0-beta.2 — pre-release candidate

- 修复显式年月、日期及年份追问，支持保留账户和指标的账期切换，以及历史费用/用量组合继承。
- 扩展50组水电气基础同义表达（150种完整句式），区分供应商年度统计、历史账单及实际缴费，校验重复词汇和能力签名。
- 补齐未注册家庭账期及设备统计查询的本地 AI 回退保护，保留一般知识与技术咨询。
- 统一语义及追问上下文消费时机，防止异步映射加载过程中重复继承过期或被消费的上下文。
- 不修改注册能力、场景、Native 计算、数据源、绑定存储、身份规则或 AI 权限。

[Release notes](docs/beta2-release-notes.md) · [Live acceptance](docs/beta2-release-acceptance.md) · [Development record](docs/beta2-development.md)

## v1.0.0-beta.1 — pre-release

- 单一 Native 运行架构；未迁移 Alpha 安装须先在 Alpha.9 完成独立迁移。
- 全新安装、候选批量确认、通用发现、原生配置菜单、分类绑定及历史源核验优化。
- 运行诊断增加分阶段计时与异常分类；不增加持久化缓存、不改变超时或业务计算。
- 保留443项注册能力、150个设计场景及只读查询边界。

[Release notes](docs/beta1-release-notes.md) · [Install/migration](docs/beta1-install-migration.md) · [Live acceptance](docs/beta1-release-acceptance.md)

## v1.0.0-alpha.9 — pre-release

- 独立 Agent 与旧兼容 Agent 分离，正常独立启动不加载旧执行适配器；公共路由及灯光、家电请求契约独立。
- 独立模式配置分为基础配置、设备绑定、历史数据源；保留既有配置和绑定，清理四个废弃开关。
- 直接历史数据源核验与旧缓存对照明确区分；废弃缓存角色经预检、确认、源数据复查及绑定版本校验后清理。
- 修复整合年度账单的验收质量分类，移除独立诊断中过时的模板校验字段。
- 保留443项注册能力、150个设计场景、现有只读查询、AI 边界与无身份请求处理；不新增历史存储或控制权限。
- 未迁移安装仍有隔离的兼容路径及旧映射导入工具；独立模式不再提供旧后端回退开关。

[Release notes](docs/alpha9-release-notes.md) · [Live acceptance](docs/alpha9-release-acceptance.md)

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
