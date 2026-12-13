# 验证记录：harden-privacy-review-fixes

- **基线提交**：`047c68e`（macOS，DSH 0.2.2-rc.5 headless，Python 3.13）
- **独立审查（Gemini 4 Neon）**：
  - 左移/全仓初审：0 P0 / 0 P1 / 4 P2 / 4 P3，识别 `INLINE` 英文误伤、`@Privacy-query` 缺少 `SSL_CERT_FILE`、`dsh_probe` 原生路由负向控制与 24 位代号一致性、混合文本 `\u00` 转义与回环本地鉴权问题。
  - 右移只读盲审：核对 `git diff 047c68e` 与 `specs/privacy-guard/spec.md`，结论 **LGTM**（AC-09 / AC-10 / AC-11 全部闭环，无回归）。

## 门禁实测摘要

| 命令 | 结果 |
| --- | --- |
| `python3 -m unittest discover -s tests -v` | 24/24 通过（含新增 `test_inline_natural_english_and_case`、`test_prefixed_unicode_escape_rejected`、`test_local_auth_token_enforced_and_stripped`） |
| `npm test` | 3/3 通过（含 `SSL_CERT_FILE` 放行与 `DS_PRIVACY_API_KEY` 隔离断言） |
| `python3 -m tests.dsh_probe --both` | 两条路由均退出 0；原生路由 `sessions 0`，两轮八类 24 位代号集合严格一致 |
| `openspec validate --all --strict` | 2/2 变更通过严格校验 |
