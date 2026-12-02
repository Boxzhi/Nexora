# Beta.2 发布门槛及实机验收

## 发布前

1. 固定最终 SHA；manifest、README、CHANGELOG、full_probe.js、专项脚本与发布说明统一为 Beta.2。
2. 完整 CI 的 Python 编译/测试、JS 语法/测试、HACS、Hassfest 全部通过；核对443项能力、150个设计场景、441项模拟 Native 与149+149场景基线。
3. 复核 Beta.1 → Beta.2 变更仅涉及识别、上下文、回退边界及文档/测试；保留历史数据、绑定、配置存储及单一只读架构。
4. 标签 v1.0.0-beta.2 指向最终验收 SHA，预发行且不设置为最新稳定版；不修改既有标签或 main。

## 已迁移 Beta.1 实机升级

完整备份，HACS 手动选择已发布 v1.0.0-beta.2（不能选择默认分支），下载、重启。无需重新绑定、导入、修改历史源或恢复旧 YAML。核实实际 manifest 版本、唯一已加载 Nexora 及配置/绑定/历史源；与 Beta.1 记录比较。保留原有数据并根据实际情况核对。

## 首先执行连续追问专项

在 HA 浏览器控制台指定实际账户及两个不同的有效历史年月。例如（示例账户和账期需替换）：

```js
window.__nexoraBeta2ProbeOptions = {
  primary: "主账户",
  secondary: "第二账户",
  firstMonth: "2026-10",
  secondMonth: "2026-11",
  includeAI: false
};
```

复制执行 [beta2_followup_probe.js](../scripts/beta2_followup_probe.js)。
报告 `window.__nexoraBeta2FollowupReport`；默认29项，核对版本、route、
精确单能力 ID、会话及指定账期文字。实际账户标签须与已配置标签一致。
无数据或部分数据不是自动数值成功：人工检查真实值及缺口；可通过
`expected` 提供 case key 对应的准确预期文本片段（例如
`{year_cost_j:"982.14元"}`），不在仓库保存用户数据。测试用日期应为有效非未来历史年月。
默认不主动发送通用 AI 请求；若确认需要发送通用知识请求，可配置 includeAI:true。若回归存在错误路由，专项测试可能暴露意外 AI 调用。控制保护测试仅使用虚构设备名称。
任何异常路由、错误能力、缺失证据或期望片段不一致均失败。

## 后续回归

- 重跑 [full_probe.js](../scripts/full_probe.js)：报告
  `window.__nexoraBeta2Report`，停止 `window.__nexoraBeta2Stop`。
  核对脚本独立验证的安装 manifest、执行证据、
  可见场景、别名及数据质量；149为已有模拟基线，不要求所有安装相同。
- 完成原 Beta.1 第六阶段失败项实机复核，再执行第七阶段 Native、AI、保护机制及实际消息渠道；第八阶段性能诊断、重启后的配置保留及统计重置。
- 确认普通 AI 请求不泄漏 Native 证据，未匹配家庭查询不调用 AI。
- 运行诊断比较冷/热请求、历史读取、AI 与错误分类，不将样本外推为性能保证。
- 实机报告本地保存；分享前审查账户名称、数据及可能的其他敏感内容。

CI 验收与真实 HA 验收分别记录，不将尚未运行的实机项目标注为通过。
