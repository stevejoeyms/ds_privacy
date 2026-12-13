## ADDED Requirements

### Requirement: 自由文本标签兜底与邮箱归一化精度
系统 MUST 在保留自由文本标签遮罩能力的同时，避免误伤不含敏感特征的常规英文短语，并保证同邮箱大小写变体在单会话内代号一致。

#### Scenario: AC-09 英文自然语言不误伤与掩码符号覆盖
- **WHEN** 请求体或文本包含 `"Please provide your phone number and email address."`、`"Check mobile device and permit status"`，以及 `"phone: 138••••1234."` 与 `"a@EXAMPLE.COM"` / `"a@example.com"`
- **THEN** 系统 SHALL 原样保留常规英文短语，将 `"138••••1234"` 遮罩为 `[redacted]` 并保留句末 `.`，且同一会话内大小写不同的同一邮箱 MUST 生成相同代号。

### Requirement: 网关内嵌转义阻断与回环本地鉴权
网关 MUST 对带前缀的混合文本中的双重 `\u` 转义执行 Fail-Closed 阻断，并在插件原生路由模式下校验本地一次性令牌以防止会话表耗尽。

#### Scenario: AC-10 混合文本转义拒绝与本地令牌校验
- **WHEN** 工具结果或消息包含 `result: {"phone": "\\u0031\\u0033\\u003800001234"}`，或同机进程未携带有效 `x-ds-privacy-local-token` 访问插件托管的 `Gateway`
- **THEN** 网关 SHALL 返回 422（转义拒绝）或 403（本地未授权），不分配新会话，不向上游转发请求，且不泄漏 `x-ds-privacy-local-token` 至上游。

### Requirement: 查询环境信任链与 E2E 原生路由闭环
`@Privacy-query` 子进程 MUST 放行 `SSL_CERT_FILE` 以支持企业私有 CA；原生路由 E2E 探针 MUST 阻断默认 `llm-deepseek` 配置并校验两轮八类完整代号一致。

#### Scenario: AC-11 原生路由负向控制与代号严格一致
- **WHEN** 执行 `NATIVE_ROUTE=1 python -m tests.dsh_probe --both`
- **THEN** 测试 SHALL 确认默认外层网关会话数为 0，且第二轮 MCP `tool_result` 中的八类完整 24 位代号集合 MUST 与首轮 `messages[0]` 完全一致。
