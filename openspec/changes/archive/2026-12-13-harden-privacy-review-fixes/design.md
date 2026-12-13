# 设计说明：审查发现的隐私边界与鉴权加固

## 1. 威胁模型与不变量
- **T2 运行前提**：DSH 宿主与管理员配置可信；同机可能存在非特权本地进程尝试探测 `127.0.0.1` 回环端口；上游与内部 CRM 可能使用企业私有 CA（`SSL_CERT_FILE`）。
- **核心不变量**：
  1. `INLINE` 在捕获值包含数字、掩码符号（`*＊•●`）或 `@`/`＠` 时触发，支持带空格的手机号掩码并保留句末标点。邮箱域名转小写，保留本地部分大小写，以免关联不同邮箱。
  2. 网关先解析完整的嵌套 JSON，再检查键和值是否残留形如 `\uXXXX` 的转义。命中后返回 422。代码片段中确实需要保留这种字面量时也会被拦截。拒绝请求不登记新会话。
  3. 插件 `startRoute()` 通过 `stdin` 首行向 `route.py` 传入本次启动的随机令牌，并由 `resolveAuth` 注入 `x-ds-privacy-local-token`。子进程要求令牌有效后才监听。网关在脱敏前校验唯一的 ASCII 令牌，转发头白名单排除本地令牌。
  4. **环境变量白名单统一**：`index.js` 中 `launch()` 与 `startRoute()` 均只放行必要系统变量与对应单一业务变量 + `SSL_CERT_FILE`，严禁透传 `DS_PRIVACY_API_KEY`。

## 2. 权威归属（SSOT）与修改点
- 文本规则与邮箱归一化：[rules.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/privacy_guard/rules.py)（`canonical`、`INLINE`、`_labels`）。
- 网关递归脱敏与本地鉴权：[gateway.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/privacy_guard/gateway.py)（`protect`、`Gateway`、`Handler.do_POST`）及入口 [route.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/route.py)。
- 插件进程启动与鉴权头：[index.js](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/index.js)（`launch`、`startRoute`）。
- 真实 E2E 负向控制与代号一致性断言：[dsh_probe.py](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/tests/dsh_probe.py)。
- 文档版本与命令同步：[README.md](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/README.md)、[E2E.md](file:///Users/joey/Documents/MyFile/project/company/ds_privacy/E2E.md)。

## 3. 兼容策略
- `Gateway(..., auth_token=None)` 默认保持可选，显式网关测试与现有单测无需强制改动调用签名；当 `auth_token` 非空时强制校验 `x-ds-privacy-local-token`，缺失或错误返回 `403`。
