# privacy-guard Specification

## Purpose
在已接入的模型请求路径上替换客户个人信息，将需要原值的授权查询和文件脱敏留在本地，并用可复现的测试核对模型实际收到的请求。

## Requirements

### Requirement: 自由文本标签兜底与邮箱归一化精度
系统 MUST 保留验收样例中的常规英文短语，并支持带圆点掩码的手机号。邮箱代号在单会话内按域名大小写归一化，保留邮箱本地部分的大小写。

#### Scenario: AC-09 英文自然语言不误伤与掩码符号覆盖
- **WHEN** 请求体或文本包含 `"Please provide your phone number and email address."`、`"Check mobile device and permit status"`，以及 `"phone: 138••••1234."` 与 `"a@EXAMPLE.COM"` / `"a@example.com"`
- **THEN** 系统 SHALL 原样保留常规英文短语，将连续或带空格的掩码号码整体遮罩为 `[redacted]` 并保留句末标点。示例中的两个邮箱生成相同代号，`A@example.com` 则生成不同代号。

### Requirement: 网关内嵌转义阻断与回环本地鉴权
网关 MUST 拦截解析 JSON 后仍带 Unicode 转义的键和值，并在插件原生路由模式下校验本次启动的本地令牌。

#### Scenario: AC-10 混合文本转义拒绝与本地令牌校验
- **WHEN** 工具结果或消息中的键或值在解析后仍包含形如 `\uXXXX` 的转义，或调用方未提供唯一的有效 `x-ds-privacy-local-token`
- **THEN** 网关 SHALL 返回 422（转义拒绝）或 403（本地未授权），不分配新会话，不向上游转发请求，且不泄漏 `x-ds-privacy-local-token` 至上游。

### Requirement: 查询环境信任链与 E2E 原生路由闭环
`@Privacy-query` 子进程 MUST 放行 `SSL_CERT_FILE` 以支持企业私有 CA；原生路由 E2E 探针 MUST 阻断默认 `llm-deepseek` 配置并校验两轮八类完整代号一致。

#### Scenario: AC-11 原生路由负向控制与代号严格一致
- **WHEN** 执行 `python -m tests.dsh_probe --both`
- **THEN** 原生路由 SHALL 使用专用凭据到达模拟上游，默认外层网关会话数为 0。本地令牌不得到达上游。两条路由均须在第二轮实际 MCP `tool_result` 中收到与首轮用户消息完全一致的八类 24 位代号。

### Requirement: DSH 0.3 插件包入口与引擎兼容清单
当 `@local/ds-privacy` 声明 `dsh.client` 时，打包产物根目录 MUST 包含 `client.js` 且 `exports["./client"]` MUST 指向 `./client.js`，同时 `engines.dsh` 不得设置 `<0.3.0` 上界。

#### Scenario: AC-12 打包产物与引擎声明满足 DSH 0.3 装载契约
- **WHEN** 执行 `npm pack --dry-run`（或 `npm pack` 检查 tgz 成员）并读取 `package.json`
- **THEN** 产物 SHALL 包含 `package/client.js` 与 `package/client.cjs`（两者内容一致），`exports["./client"]` 与 `exports["./client.js"]` 均为 `"./client.js"`，`engines.dsh` 允许 `0.3.0-rc.1`，且 `version` 严格高于 `0.1.1`。

### Requirement: 宿主 RPC 调用方主体兼容 DSH 0.3 peer.principal
`LocalPrivacy.open` MUST 同时识别 DSH 0.3 的 `invocation.peer.principal` 与旧版 `invocation.principal`，并在主体非 `owner` 或缺失时拒绝启动本地窗口。

#### Scenario: AC-13 peer.principal 与旧版 principal 的放行与拒绝
- **WHEN** `invocation.peer.principal.kind` 为 `'owner'`（或旧版 `invocation.principal.kind` 为 `'owner'` 且无 `peer.principal`）并传入有效信号与白名单动作时
- **THEN** `open` SHALL 执行本地动作并返回 `{ ok: true }`；当主体为 `'guest'`/`'member'`、缺失主体或参数非法时，`open` SHALL 返回 `{ ok: false }` 且零子进程调用。

### Requirement: 客户端 RPC 信封解包不吞内层失败
客户端 `@Privacy` / `@Privacy-query` 触发器 MUST 正确解包 DSH 0.3 的 `{ ok, value: { ok } }` 信封与旧式 `{ ok }` 响应。

#### Scenario: AC-14 外层 ok 为 true 但内层 value.ok 为 false 时必须告警
- **WHEN** `ctx.connection.rpc.call('/api', 'privacy/open', ...)` 返回 `{ ok: true, value: { ok: false } }` 或 `{ ok: false }`
- **THEN** 客户端 SHALL 调用 `window.alert` 提示用户检查配置；仅当 `{ ok: true, value: { ok: true } }` 或旧式 `{ ok: true }` 时才静默放行，且输入框回填文本始终为 `""`。
