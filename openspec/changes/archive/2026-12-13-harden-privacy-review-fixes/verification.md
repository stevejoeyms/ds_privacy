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

## 合并前主模型复审

复审以 `73dd62d` 为起点，确认残留转义的 JSON 键会透传、422 请求会登记新会话、全邮箱小写可能关联不同邮箱、带空格的掩码手机号会漏检。修复后在 macOS 和 Python 3.13.12 上用合成样本回归。由 Luna 执行测试，主模型审查与修改。

| 验收项 | 命令与结果 |
| --- | --- |
| AC-09、AC-10 | `python -B -m unittest discover -s tests -v` 26/26 通过。覆盖掩码号码、邮箱本地部分大小写、残留转义拒绝后零新会话、可解码 JSON 正常脱敏和令牌校验。 |
| AC-11 环境 | `npm test` 3/3 通过，覆盖两个子进程的 CA 文件白名单和密钥隔离。`node --check index.js` 通过。实际企业 CA 与 CRM 待实测。 |
| AC-11 模型请求 | `python -m tests.dsh_probe --both` 在 macOS DSH 0.3.0-rc.1 headless 下两条路由各收两份请求，退出 0。原生路由使用专用凭据，外层网关零会话，本地令牌未到达模拟模型。第二轮实际 MCP 工具结果中的八类完整代号与首轮一致。 |
| 静态检查 | `ruff check .` 与 `openspec validate --all --strict --no-interactive` 通过。 |

本次 E2E 使用模拟模型。Windows 桌面、实际企业私有 CA、真实 CRM 和稳定版 DSH 0.3.0 未实测。字面包含 `\uXXXX` 的代码片段也可能被拦截。
