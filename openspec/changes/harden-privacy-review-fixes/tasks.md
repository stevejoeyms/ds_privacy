## 影响类别
- `privacy-rules` / `gateway-security` / `e2e-probe`

## 对抗与边界测试矩阵
1. 英文自然语言含标签词（`"Please provide your phone number and email address."`、`"Check mobile device and permit status"`）→ 零误伤，原文完整保留。
2. 自由文本圆点掩码与句末标点（`"phone: 138••••1234."`）→ 遮罩为 `"phone: [redacted]."`，不吞掉句点。
3. 邮箱大小写等价（`a@EXAMPLE.COM` vs `a@example.com`）→ 同会话输出完全相同代号。
4. 非 `{`/`[` 开头的混合文本内嵌 ASCII `\u0031` 转义 → `Gateway.clean` 抛出 `ValueError` 返回 422，零上游发送。
5. `Gateway(..., auth_token=...)` 缺失或错误 `x-ds-privacy-local-token` → 返回 403，不写入 `_sessions`；正确令牌通过且 `x-ds-privacy-local-token` 不转发至上游。
6. `index.js` `launch()` 与 `startRoute()` 环境变量白名单均包含 `SSL_CERT_FILE`，且均不包含 `DS_PRIVACY_API_KEY`。
7. `tests/dsh_probe.py --both` 原生路由下 `llm-deepseek` 指向不可达地址、`len(gateway._sessions) == 0`，且首轮 `messages[0]` 与第二轮 MCP `tool_result` 八类 24 位代号集合完全相等。

## 实施步骤
- [x] 1. 测试先行：在 `tests/test_rules.py`、`tests/test_gateway.py`、`tests/plugin.test.mjs` 补充上述对抗与边界用例（确认修改前失败）。
- [x] 2. 修复 [rules.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/privacy_guard/rules.py)：收紧 `INLINE` 字符集与 `_labels` 敏感特征校验，补充 `•●` 掩码符，归一化 `canonical("email", ...)` 小写。
- [x] 3. 修复 [gateway.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/privacy_guard/gateway.py)、[route.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/route.py) 与 [index.js](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/index.js)：混合文本 `\u00` 转义 Fail-Closed 阻断、回环本地令牌鉴权、`launch()` 白名单补 `SSL_CERT_FILE`。
- [x] 4. 加固 [dsh_probe.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/tests/dsh_probe.py) 并同步 [README.md](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/README.md) 与 [E2E.md](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/E2E.md)。
- [x] 5. 运行全量单测、`npm test`、`python3 -m tests.dsh_probe --both`、`ruff check .` 与 `openspec validate harden-privacy-review-fixes --strict`。
- [x] 6. 请 Gemini 4 Neon 进行右移只读盲审收敛并记录 `verification.md`。
