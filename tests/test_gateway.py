import contextlib
import http.client
import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from privacy_guard.gateway import Gateway

VALUES = [
    "13800001234",
    "11010519491231002X",
    "a@x.cn",
    "4111111111111111",
    "01012345678",
    "EA1234567",
    "H01234567",
    "京A12345",
]


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.received.append((json.loads(raw), dict(self.headers)))
        self.send_response(self.server.reply)
        self.send_header("Location", "/v1/messages")
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b"data: ok\n\n")


@contextlib.contextmanager
def serving(server):
    with server:
        t = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        t.start()
        try:
            yield server
        finally:
            server.shutdown()
            t.join()


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.up = self.enterContext(
            serving(ThreadingHTTPServer(("127.0.0.1", 0), Receiver))
        )
        self.up.received = []
        self.up.reply = 200
        self.g = self.enterContext(
            serving(Gateway("http://127.0.0.1:" + str(self.up.server_port)))
        )

    def post(self, body, path="/v1/messages", session="one"):
        client = http.client.HTTPConnection("127.0.0.1", self.g.server_port, timeout=3)
        try:
            client.request(
                "POST",
                path,
                json.dumps(body),
                {
                    "Content-Type": "application/json",
                    "x-deepseek-harness-session-id": session,
                    "X-Other": VALUES[0],
                },
            )
            response = client.getresponse()
            return response.status, response.read()
        finally:
            client.close()

    def test_wire(self):
        data = {
            "messages": [
                {"role": "user", "content": "，".join(VALUES)},
                {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "input": {
                                "手机号": int(VALUES[0]),
                                "订单号": int(VALUES[0]),
                                "amount": 42,
                            },
                        }
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "is_error": True,
                            "content": json.dumps(
                                {"邮箱": VALUES[2], "note": VALUES[7]}
                            ),
                        }
                    ],
                },
            ]
        }
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            for session in ("one", "one", "two"):
                self.assertEqual(
                    self.post(data, session=session), (200, b"data: ok\n\n")
                )
        for item in VALUES:
            self.assertNotIn(item, str(self.up.received) + log.getvalue())
        a, b, c = [msg["messages"] for msg, h in self.up.received]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        fields = a[1]["content"][0]["input"]
        self.assertEqual(fields["amount"], 42)
        self.assertNotEqual(fields["手机号"], fields["订单号"])
        self.assertIn(fields["手机号"], a[0]["content"])

    def test_closed(self):
        data = {"messages": [{"role": "user", "content": VALUES[0]}]}
        for path in ["/v1/files", "/unrecognized", "/v1/messages?unsafe"]:
            self.assertGreaterEqual(self.post(data, path)[0], 400)
        for block in ("file", "image", "document", "input_audio", "unknown"):
            self.assertGreaterEqual(
                self.post(
                    {
                        "messages": [
                            {
                                "role": "user",
                                "content": [{"type": block, "data": "AA=="}],
                            }
                        ]
                    }
                )[0],
                400,
            )
        with patch(
            "privacy_guard.gateway.Scope.mask", side_effect=RuntimeError(VALUES[0])
        ):
            self.assertGreaterEqual(self.post(data)[0], 400)
        self.assertEqual(self.up.received, [])
        for code in (307, 503, 200):
            self.up.reply = code
            status, _body = self.post(data)
            self.assertEqual(status, 502 if code == 307 else code)
        self.assertEqual(len(self.up.received), 3)
        self.assertNotIn(VALUES[0], str(self.up.received))
        self.up.shutdown()
        self.up.server_close()
        self.assertEqual(self.post(data)[0], 502)

    def test_forget(self):
        data = {"messages": [{"role": "user", "content": VALUES[0]}]}
        self.post(data)
        self.g.end("one")
        self.assertEqual(self.g._sessions, {})
        self.post(data)
        self.assertNotEqual(self.up.received[0][0], self.up.received[1][0])

    def test_prefixed_unicode_escape_rejected(self):
        data = {
            "messages": [
                {
                    "role": "user",
                    "content": 'result: {"phone": "\\u0031\\u0033\\u003800001234"}',
                }
            ]
        }
        status, _body = self.post(data)
        self.assertEqual(status, 422)
        self.assertEqual(self.up.received, [])

    def test_local_auth_token_enforced_and_stripped(self):
        from privacy_guard.gateway import Gateway

        with Gateway("http://127.0.0.1:" + str(self.up.server_port), auth_token="secret-local") as authed:
            t = threading.Thread(target=authed.serve_forever, daemon=True)
            t.start()
            payload = json.dumps({"messages": [{"role": "user", "content": VALUES[0]}]}).encode()
            for headers, expected in (
                ({"Content-Type": "application/json", "x-deepseek-harness-session-id": "s1"}, 403),
                ({"Content-Type": "application/json", "x-deepseek-harness-session-id": "s1", "x-ds-privacy-local-token": "wrong"}, 403),
                ({"Content-Type": "application/json", "x-deepseek-harness-session-id": "s1", "x-ds-privacy-local-token": "secret-local"}, 200),
            ):
                conn = http.client.HTTPConnection("127.0.0.1", authed.server_port, timeout=5)
                conn.request("POST", "/v1/messages", payload, headers)
                resp = conn.getresponse()
                resp.read()
                conn.close()
                self.assertEqual(resp.status, expected)
            self.assertEqual(len(authed._sessions), 1)
            self.assertNotIn("x-ds-privacy-local-token", str(self.up.received))
            authed.shutdown()
