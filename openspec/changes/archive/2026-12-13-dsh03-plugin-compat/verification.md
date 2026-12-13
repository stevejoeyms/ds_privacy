# Verification: dsh03-plugin-compat

## 1. 门禁实跑记录（全部于最终代码修改后执行）
- `python3 -m unittest discover -s tests -v`: **26 tests ran, OK**（覆盖脱敏规则、文件脱敏、网关转义拦截与本地令牌、单次查询）。
- `npm test`: **9/9 PASS**（含原有 3 条插件安全/环境白名单测试 + `AT-01..AT-06` 对抗矩阵与双信号并存回归）。
- `npm pack --dry-run`: **PASS**，产物 `@local/ds-privacy@0.1.2`（14 个文件，同时包含 `client.js` 与 `client.cjs`）。
- `python3 -m tests.dsh_probe --both`: **PASS**（外层网关路由 `requests 2 sessions 1`，原生路由 `requests 2 sessions 0`，两条路由均 `exit 0`）。
- `openspec validate --all --strict`: **3/3 PASS**。

## 2. 1+1 独立审查收敛记录
- **左移方案审视（模板 A，`gpt-6.3-astra` medium）**：0 阻断架构缺陷；采纳 F-01（`isRpcSuccess` 严格 `=== true`）、F-02（`peer.principal` 存在时不回退 `principal`）、F-03（真实宿主装载说明），并将 `AT-01..AT-06` 固化进 `tasks.md`。
- **右移盲审第 1 轮（模板 B，`gpt-6.3-astra` medium）**：发现 1 项有效 P2（`index.js` 中 `invocation.signal` 与 `invocation.peer.signal` 并存时 `??` 会遗漏 `peer.signal`）；已由 `gemini-4-hydrogen-high` 修复为合并全部存在信号并补充 AT-03 回归测试。
- **右移盲审第 2 轮（模板 B 锁靶复审，`gpt-6.3-astra` medium）**：结论 **`未发现问题（LGTM）`**，1+1 收敛完成。

## 3. 遗留与跨仓提示
- 本次 `ds_privacy` 已升级至 `0.1.2`（严格高于 `0.1.0` 与 Windows 侧未推送的 `0.1.1`），`engines.dsh` 为 `">=0.2.2-rc.5"`。
- `dsh_package` 侧需在下次出包时将 `sources.json` 中 `ds_privacy` pin 更新为本次合并后的 `main` commit，并在 Windows `0.3.0-rc.1` 实机验证 `@Privacy` / `@Privacy-query` 点击弹窗与插件页加载。
