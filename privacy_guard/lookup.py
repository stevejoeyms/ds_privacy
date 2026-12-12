"""单次授权的窄接口。只访问本机配置的订单查询端点，不共享浏览器。"""

import http.client
import json
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

from .rules import MOBILE, normalized


class Query:
    def __init__(self, url):
        dest = urlsplit(url)
        if (
            (
                dest.scheme != "https"
                and not (dest.scheme == "http" and dest.hostname == "127.0.0.1")
            )
            or not dest.hostname
            or dest.username
            or dest.password
            or dest.query
            or dest.fragment
            or not dest.path
            or "\\" in url
            or not url.isascii()
            or any(ord(ch) <= 32 for ch in url)
        ):
            raise ValueError("需要固定的 CRM HTTPS 查询地址")
        self._url = url
        self._lock = threading.Lock()
        self._grant = None
        self._closed = False

    def authorize(self, session, raw, confirm):
        value, _ = normalized(raw.strip())
        if not session or not re.fullmatch(MOBILE, value, re.ASCII):
            raise ValueError("请输入完整大陆手机号")
        number = re.sub(r"\D", "", value)[-11:]
        if (
            confirm(
                f"仅本次向 {self._url} 提交手机号 {number[:3]}****{number[-4:]} 至 phone 字段查询订单状态？"
            )
            is not True
        ):
            return None
        with self._lock:
            if self._closed:
                raise PermissionError()
            ref = secrets.token_urlsafe(32)
            self._grant = (session, ref, time.monotonic() + 60, number)
            return ref

    def close(self):
        with self._lock:
            self._closed = True
            self._grant = None

    def use(self, session, url, ref):
        with self._lock:
            if not self._grant or self._url != url or self._grant[:2] != (session, ref):
                raise PermissionError()
            _, _, expires, number = self._grant
            self._grant = None
            if time.monotonic() >= expires:
                raise PermissionError()
        dest = urlsplit(self._url)
        client = (
            http.client.HTTPSConnection
            if dest.scheme == "https"
            else http.client.HTTPConnection
        )(dest.hostname, dest.port, timeout=15)
        try:
            client.request(
                "POST",
                dest.path,
                json.dumps({"phone": number}),
                {"Content-Type": "application/json"},
            )
            response = client.getresponse()
            if response.status != 200:
                raise ValueError("未获得查询结果，未重试")
            data = response.read(65537)
            if len(data) > 65536:
                raise ValueError("响应过大")
            status = json.loads(data)["status"]
            if status not in (
                "ACTIVE",
                "PENDING",
                "CANCELLED",
                "COMPLETE",
                "NOT_FOUND",
            ):
                raise ValueError("状态不在允许范围内")
            return {"status": status}
        finally:
            client.close()
