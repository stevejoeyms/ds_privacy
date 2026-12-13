# 设计说明：审查发现的隐私边界与鉴权加固

## 1. 威胁模型与不变量
- **T2 运行前提**：DSH 宿主与管理员配置可信；同机可能存在非特权本地进程尝试探测 `127.0.0.1` 回环端口；上游与内部 CRM 可能使用企业私有 CA（`SSL_CERT_FILE`）。
- **核心不变量**：
  1. **英文自然语言不误伤，敏感/掩码特征不漏检**：`INLINE` 标签仅当捕获值包含数字、掩码符号（`*＊•●`）或 `@`/`＠` 时触发遮罩，且不吞掉句末句点 `.`。
  2. **Fail-Closed Unicode 边界**：无论 JSON 字符串是否以 `{`/`[` 开头，凡经外层 JSON 解析后仍残留 ASCII 可打印字符的 `\u00[2-7][0-9a-fA-F]` 双重转义序列，一律拒绝发送（422）。
  3. **本地回环鉴权隔离**：插件 `startRoute()` 通过 `stdin` 首行向 `route.py` 传入一次性随机令牌（不进入环境变量或命令行参数），并在 `resolveAuth` 注入 `x-ds-privacy-local-token`；`Gateway` 在 `clean()` 与会话分配前以常量时间比对校验该令牌，且 `HEADERS` 白名单确保不转发至上游。
  4. **环境变量白名单统一**：`index.js` 中 `launch()` 与 `startRoute()` 均只放行必要系统变量与对应单一业务变量 + `SSL_CERT_FILE`，严禁透传 `DS_PRIVACY_API_KEY`。

## 2. 权威归属（SSOT）与修改点
- 文本规则与邮箱归一化：[rules.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/privacy_guard/rules.py)（`canonical`、`INLINE`、`_labels`）。
- 网关递归脱敏与本地鉴权：[gateway.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/privacy_guard/gateway.py)（`protect`、`Gateway`、`Handler.do_POST`）及入口 [route.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/route.py)。
- 插件进程启动与鉴权头：[index.js](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/index.js)（`launch`、`startRoute`）。
- 真实 E2E 负向控制与代号一致性断言：[dsh_probe.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/tests/dsh_probe.py)。
- 文档版本与命令同步：[README.md](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/README.md)、[E2E.md](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/E2E.md)。

## 3. 兼容策略
- `Gateway(..., auth_token=None)` 默认保持可选，显式网关测试与现有单测无需强制改动调用签名；当 `auth_token` 非空时强制校验 `x-ds-privacy-local-token`，缺失或错误返回 `403`。
