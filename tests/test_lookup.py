import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from privacy_guard.lookup import Query
from tests.test_gateway import serving


class CRM(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path, body))
        self.send_response(self.server.code)
        self.send_header("Location", "/elsewhere")
        self.end_headers()
        self.wfile.write(
            json.dumps(
                {
                    "status": "ACTIVE",
                    "customer": body["phone"],
                    "email": "fake@example.net",
                }
            ).encode()
        )


class Lookup(unittest.TestCase):
    def setUp(self):
        self.crm = self.enterContext(
            serving(ThreadingHTTPServer(("127.0.0.1", 0), CRM))
        )
        self.crm.code = 200
        self.crm.seen = []
        self.url = "http://127.0.0.1:" + str(self.crm.server_port) + "/lookup"
        self.query = Query(self.url)
        self.session = "test"
        self.raw = "13800001234"

    def issue(self):
        return self.query.authorize(
            self.session,
            "+86 138-0000-1234",
            lambda prompt: self.raw not in prompt and self.url in prompt,
        )

    def test_reject(self):
        self.assertIsNone(self.query.authorize(self.session, self.raw, lambda p: False))
        for invalid in ["138****1234", "1234", "13800001234 or 1", "12313800001234"]:
            with self.assertRaises(ValueError):
                self.query.authorize(self.session, invalid, lambda p: True)
        token = self.issue()
        for sid, url, ref in [
            ("other", self.url, token),
            (self.session, self.url + "2", token),
            (self.session, self.url, "fake"),
        ]:
            with self.assertRaises(PermissionError):
                self.query.use(sid, url, ref)
        with (
            patch("privacy_guard.lookup.time.monotonic", return_value=1e20),
            self.assertRaises(PermissionError),
        ):
            self.query.use(self.session, self.url, token)
        token = self.issue()
        self.query.close()
        with self.assertRaises(PermissionError):
            self.query.use(self.session, self.url, token)
        self.assertEqual(self.crm.seen, [])

    def test_single(self):
        token = self.issue()
        barrier = threading.Barrier(5)

        def invoke(_):
            barrier.wait()
            try:
                return self.query.use(self.session, self.url, token)
            except PermissionError:
                return None

        with ThreadPoolExecutor(5) as pool:
            results = list(pool.map(invoke, range(5)))
        self.assertEqual(results.count({"status": "ACTIVE"}), 1)
        self.assertEqual(results.count(None), 4)
        self.assertEqual(self.crm.seen, [("/lookup", {"phone": self.raw})])

    def test_redirect(self):
        self.crm.code = 307
        token = self.issue()
        with self.assertRaises(ValueError):
            self.query.use(self.session, self.url, token)
        with self.assertRaises(PermissionError):
            self.query.use(self.session, self.url, token)
        self.assertEqual(len(self.crm.seen), 1)
