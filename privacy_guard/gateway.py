"""面向 DSH 文本消息的回环网关。上游固定，只转发必要的协议头。"""

import hmac
import http.client
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .rules import Scope, field_type

LIMIT = 16 * 1024 * 1024
UNICODE_ESCAPE = re.compile(r"\\u[0-9a-fA-F]{4}")
HEADERS = (
    "authorization",
    "x-api-key",
    "anthropic-version",
    "anthropic-beta",
    "accept",
)
BLOCKS = {
    "text",
    "tool_use",
    "tool_result",
    "thinking",
    "tool_addition",
    "tool_removal",
    "tool_reference",
}


def protect(scope, value, field="", depth=0):
    if depth > 64:
        raise ValueError()
    if isinstance(value, dict):
        if any(
            key in value
            for key in ("file_id", "image_url", "attachment_id", "audio_url")
        ):
            raise ValueError()
        result = {}
        for k, v in value.items():
            if UNICODE_ESCAPE.search(k):
                raise ValueError()
            key = scope.mask(k)
            if key in result:
                raise ValueError()
            result[key] = protect(scope, v, k, depth + 1)
        return result
    if isinstance(value, list):
        return [protect(scope, v, field, depth + 1) for v in value]
    if isinstance(value, str):
        # 工具输出可能是转义后的 JSON 字符串。
        if value.lstrip().startswith(("{", "[")):
            try:
                parsed = json.loads(value)
            except ValueError:
                if "\\u" in value:
                    raise
            else:
                return json.dumps(
                    protect(scope, parsed, field, depth + 1), ensure_ascii=False
                )
        if UNICODE_ESCAPE.search(value):
            raise ValueError()
        return scope.mask(value, field=field)
    if type(value) in (int, float):
        raw = str(value)
        masked = scope.mask(raw, field=field)
        if masked != raw or field_type(field):
            return masked
    return value


def check_content(content):
    if isinstance(content, str):
        return
    if not isinstance(content, list):
        raise TypeError()
    for block in content:
        if not isinstance(block, dict) or block.get("type") not in BLOCKS:
            raise ValueError()
        if "content" in block:
            check_content(block["content"])


class Gateway(ThreadingHTTPServer):
    def __init__(self, upstream, port=0, auth_token=None):
        parsed = urlsplit(upstream)
        if (
            (
                parsed.scheme != "https"
                and not (parsed.scheme == "http" and parsed.hostname == "127.0.0.1")
            )
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("上游必须为固定 HTTPS 地址或回环测试地址")
        self.upstream = parsed
        self.auth_token = auth_token
        self._lock = threading.Lock()
        self._sessions = {}
        super().__init__(("127.0.0.1", port), Handler)

    def service_actions(self):
        with self._lock:
            now = time.monotonic()
            for sid, (last, scope) in list(self._sessions.items()):
                if now - last > 1800:
                    scope.close()
                    del self._sessions[sid]

    def end(self, sid):
        with self._lock:
            if entry := self._sessions.pop(sid, None):
                entry[1].close()

    def server_close(self):
        super().server_close()
        with self._lock:
            for _, scope in self._sessions.values():
                scope.close()
            self._sessions.clear()

    def clean(self, body, sid):
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("messages"), list)
            or not body["messages"]
        ):
            raise ValueError()
        for msg in body["messages"]:
            check_content(msg["content"])
        check_content(body.get("system", ""))
        with self._lock:
            entry = self._sessions.get(sid) if sid else None
            if sid and entry is None and len(self._sessions) >= 256:
                raise ValueError()
            scope = entry[1] if entry else Scope()
            try:
                data = json.dumps(
                    protect(scope, body), allow_nan=False, ensure_ascii=False
                ).encode()
            except Exception:
                if entry is None:
                    scope.close()
                raise
            if sid:
                self._sessions[sid] = (time.monotonic(), scope)
            else:
                scope.close()
            return data

    def handle_error(self, *args):
        # 不打印含请求、异常或路径的标准回溯。
        self.failures = getattr(self, "failures", 0) + 1


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b'{"error":"privacy guard: request stopped"}')

    def do_POST(self):
        if (
            self.path != "/v1/messages"
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("Transfer-Encoding")
            or self.headers.get("Content-Encoding")
            or self.headers.get("Origin")
            or len(self.headers.get_all("Content-Length", [])) != 1
        ):
            self.send_error(400)
            return
        if self.server.auth_token is not None:
            tokens = self.headers.get_all("x-ds-privacy-local-token", [])
            if (
                len(tokens) != 1
                or not tokens[0].isascii()
                or not hmac.compare_digest(tokens[0], self.server.auth_token)
            ):
                self.send_error(403)
                return
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= LIMIT:
                raise ValueError()
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError()
            data = self.server.clean(
                json.loads(raw.decode("utf-8")),
                self.headers.get("x-deepseek-harness-session-id"),
            )
        except Exception:  # noqa: BLE001 — 脱敏异常一律阻断，禁止把原始异常回传
            self.send_error(422)
            return
        upstream = self.server.upstream
        connection = (
            http.client.HTTPSConnection
            if upstream.scheme == "https"
            else http.client.HTTPConnection
        )
        client = connection(upstream.hostname, upstream.port, timeout=120)
        started = False
        try:
            headers = {k: self.headers[k] for k in HEADERS if k in self.headers}
            headers["content-type"] = "application/json"
            client.request(
                "POST",
                upstream.path.rstrip("/").removesuffix("/v1") + "/v1/messages",
                data,
                headers,
            )
            response = client.getresponse()
            if response.status != 200:
                self.send_error(
                    response.status if 400 <= response.status < 600 else 502
                )
                return
            started = True
            self.send_response(200)
            self.send_header(
                "Content-Type", response.getheader("Content-Type", "text/event-stream")
            )
            self.end_headers()
            while chunk := response.read1(65536):
                self.wfile.write(chunk)
        except (OSError, http.client.HTTPException):
            if not started:
                self.send_error(502)
            self.close_connection = True
        finally:
            client.close()
