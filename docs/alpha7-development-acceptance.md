# Alpha.7 开发验收（阶段七）

本文件仅为开发候选验收说明，不表示 Alpha.7 已发布。正式版本及实机验收属于阶段八。

- 独立模式的 plain Conversation 回复附带 `extra_data.nexora_execution`，schema=1。仅包含模式、实际路由及本次内置 capability ID/执行状态。不写入历史，不保存用户标识、问句、日期参数、实体 ID、账户余额或账单值。普通 AI 不能提供有效 Native 执行证据；若传输不保留该字段，标为未验证，不能根据文本、耗时或 action_done 判定通过。
- 使用 `scripts/full_probe.js` 进行 Alpha.7 实机验收：数字菜单、同场景自然语言重放、可见的四条历史费用短问句。执行证据、查询质量和数据真实性分开验证。报告中的 `execution_passed` 要求数字和自然语言 Native 证据匹配；`full_alias_coverage` 单独标识四条短问句全部覆盖。未配置项目列入 alias_skipped，需人工复核。
- `native_mapping_refresh_needed` 只反映是否尚未初始化、已关闭或绑定版本变化；`native_mapping_refresh_policy=per_request` 表示每次请求重新评估实体清单。快照是最后一次完成的评估，不是实时设备状态。下载诊断不触发数据读取。
- 安装版本、数据真实值、覆盖范围、隐藏项目、微信通道及原 YAML 依赖仍需实机复核。旧 Alpha.1–6 专项脚本仅为历史参考，不作为本候选的独立路由验收依据。
