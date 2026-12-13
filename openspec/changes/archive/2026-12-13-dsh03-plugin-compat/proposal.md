# Change: 适配 DSH 0.3.0-rc.1 插件装载与 RPC 调用契约

威胁模型档位：`T1 单人本机受信任环境`（本机 DSH 桌面宿主与同机插件子进程通信，仅放行宿主 `owner` 发起的本地动作；Windows 真实试跑 `1.1.0-rc.9` 中，P3-6 姓名/订单号列已由用户确认搁置，本次 Out of Scope）。

## Why
1. DSH `0.3.0-rc.1` 真实 Windows 试跑（`dsh_package` `review/1.1.0-rc.9`）暴露两项阻断：`P1-3` 请求 `@local/ds-privacy/client.js` 返回 404（包内仅提供 `client.cjs`），`P1-4` `engines.dsh` 上限 `<0.3.0` 与 `0.3.0-rc.1` 冲突；Windows 侧临时修补并 pin 为未推送提交 `b0c654b`（`0.1.1`），尚未进入主仓。
2. 同源契约迁移（已在 `playwrightme` `D-1`/`D-2` 实证）：DSH `0.3.0-rc.1` 将调用方主体移至 `ctx.invocation.peer.principal`，并将 `rpc.call` 返回包装为 `{ ok, value }` 信封；`index.js` 与客户端入口若不兼容新旧格式，点击 `@Privacy` / `@Privacy-query` 将在 `owner` 校验处恒拒绝，或吞掉子进程启动失败提示。

## What Changes
- **客户端入口与包清单对齐（P1-3 / P1-4 / 版本升级）**：在包根提供 `client.js`（保留 `client.cjs` 兼容既有引用），`package.json` 将 `exports["./client"]` 与 `exports["./client.js"]` 统一指向 `./client.js`、`files` 纳入 `client.js`、移除 `engines.dsh` 的 `<0.3.0` 上限并保留 `>=0.2.2-rc.5`，版本号升至 `0.1.2`（严格高于 `0.1.0` 与 Windows 未推送的 `0.1.1`，确保覆盖升级触发重装）。
- **宿主调用方鉴权与信号兼容（D-1 同源）**：`index.js` 的 `LocalPrivacy.open` 优先读取 `invocation.peer.principal`（若不存在 `peer.principal` 再回退 `invocation.principal`，缺失时仅告警一次）并兼容 `invocation.signal ?? invocation.peer?.signal`。
- **客户端 RPC 信封兼容（D-2 同源）**：`client.js` / `client.cjs` 显式解包 `{ ok, value }` 与旧式 `{ ok }`，仅当外层与内层均 `ok === true` 时静默，否则弹窗告警。

## Impact
- Affected specs: `privacy-guard`（新增 `AC-12`、`AC-13`、`AC-14`）
- Affected code: `package.json`, `client.js`, `client.cjs`, `index.js`, `tests/plugin.test.mjs`
