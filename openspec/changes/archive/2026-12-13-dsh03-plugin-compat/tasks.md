# Tasks: DSH 0.3.0-rc.1 插件契约兼容

Impact-Category: cross-repo

## 1. 规格与左移审视
- [x] 1.1 由 `gpt-6.3-astra`（medium）执行左移方案审视（模板 A），并将对抗与边界测试矩阵固化到本节

### 对抗与边界测试矩阵（Astra 6.3 M 审视固化）
- **AT-01 (P0)**: `peer.principal` 为 `guest` / `member` / `null` / `undefined` 且旧 `principal` 为 `owner` → 全部返回 `{ ok: false }`，`run` 调用次数为 `0`（严禁降级回退）。
- **AT-02 (P0)**: 新主体 `owner` + 旧主体 `guest`；仅旧主体 `owner`；两者皆缺失；`peer` 存在但无 `principal` 字段 → 合法放行；完全缺失拒绝且重复调用仅告警一次。
- **AT-03 (P0)**: `owner` + 仅 `peer.signal`；缺失调用信号；任一信号已取消；并发调用；dispose 后调用；非法动作对象 → 仅合法调用成功，其余拒绝且无额外 `run`。
- **AT-04 (P0)**: `{ ok: true, value: { ok: false } }`、`{ ok: false }`、`{ ok: true, value: null }`、畸形 truthy 值（如 `{ ok: 'false' }` / `{ ok: 1, value: { ok: true } }`）、Promise rejection → 每次失败恰好 `alert` 一次，回填 `""`，无未处理 rejection。
- **AT-05 (P1)**: `{ ok: true }` 与 `{ ok: true, value: { ok: true } }` → 零告警，回填 `""`，RPC 参数结构不变。
- **AT-06 (P0)**: `npm pack --dry-run` / `npm pack` 检查 `package/client.js` 与 `package/client.cjs` 逐字节一致、`exports["./client"] === "./client.js"`、`exports["./client.js"] === "./client.js"`、`version === "0.1.2"`、`engines.dsh` 无 `<0.3.0` 上界。

## 2. 测试先行（TDD）与实现（Hydrogen）
- [x] 2.1 在 `tests/plugin.test.mjs` 补充失败用例：覆盖 `client.js` 打包与 `exports`/`engines.dsh`/`version` 契约、`invocation.peer.principal` 与缺失主体/非 owner 拒绝、`{ ok: true, value: { ok: false } }` 信封告警、`client.js` 与 `client.cjs` 一致性
- [x] 2.2 更新 `package.json`、`client.js`、`client.cjs`、`index.js` 使全部测试通过

## 3. 门禁验证与右移盲审
- [x] 3.1 运行 Stage 1/2 门禁：`python3 -m unittest discover -s tests -v`、`npm test`、`npm pack --dry-run`、以及 `python3 -m tests.dsh_probe --both`
- [x] 3.2 由 `gpt-6.3-astra`（medium）执行右移独立只读盲审（模板 B，最多 1+1 轮）
- [x] 3.3 记录 `verification.md`，执行 `openspec archive` 与 `openspec validate --all --strict`，合并回 `main` 并推送
