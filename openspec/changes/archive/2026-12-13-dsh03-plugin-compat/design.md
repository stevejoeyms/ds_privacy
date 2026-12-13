# Design: DSH 0.3.0-rc.1 插件契约兼容设计

## 威胁模型与边界
- **档位**：`T1 单人本机受信任环境`。
- **不变量**：
  1. `dsh.client` 存在时，npm pack 产物根目录必须包含 `package/client.js` 且 `exports["./client"] === "./client.js"`（对齐 `dsh_package/scripts/assemble.py` 门禁）。
  2. `LocalPrivacy.open` 仅在调用方主体为 `owner`、调用信号与动作参数合法、且无并发窗口在跑时执行 `launch`；任何非 `owner`（`guest`、`member`、缺失主体）必须返回 `{ ok: false }` 且零子进程副作用。
  3. 客户端 `onPick` 收到 `{ ok: true, value: { ok: false } }` 或 `{ ok: false }` 时必须触发 `window.alert`，禁止将外层信封 `ok: true` 误判为成功。

## 模块归属与兼容策略（SSOT）
- **唯一权威客户端文件**：以 `client.js` 作为权威实现，包根 `client.cjs` 与其保持逐字节同步（或由单测校验两文件一致性，防止双份漂移）；`package.json` 的 `exports["./client"]`、`exports["./client.js"]` 均指向 `./client.js`，`files` 同时包含 `client.js` 与 `client.cjs`。
- **调用方主体解析（`ownerOf`）**：在 `index.js` 抽取单点纯函数 `ownerOf(invocation)`：
  - 若 `invocation?.peer && typeof invocation.peer === 'object' && 'principal' in invocation.peer`，取 `invocation.peer.principal`（DSH 0.3）；
  - 否则若 `invocation && 'principal' in invocation`，取 `invocation.principal`（旧宿主兼容）；
  - 若两者皆缺，记一次 `console.warn` 并返回 `undefined`（避免协议再变更时静默全拒却无日志）。
  - 信号兼容：`const peerSignal = invocation?.signal ?? invocation?.peer?.signal`，缺失时同样拒绝。
- **RPC 响应解包**：在 `client.js` 内抽取 `isRpcSuccess(reply)`（严格 `=== true`，防 truthy 畸形值绕过）：
  - 当 `!reply || typeof reply !== 'object' || reply.ok !== true` 时返回 `false`；
  - 否则返回 `!('value' in reply) || reply.value?.ok === true`。
- **版本与引擎**：`package.json` `version` 设为 `0.1.2`（严格高于 `0.1.0` 与 Windows 未推提交的 `0.1.1`），`engines.dsh` 设为 `">=0.2.2-rc.5"`。
