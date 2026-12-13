## ADDED Requirements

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
