import io
import json
import unittest
from threading import Lock
from types import SimpleNamespace

from cluster import Cluster
from server import Handler, HOST


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.server = SimpleNamespace(cluster=Cluster(), lock=Lock())

    def request(self, path="/api/state", data=None, headers=None, host=HOST):
        body = b"" if data is None else data
        method = "GET" if data is None else "POST"
        fields = {"Host": host, "Content-Length": len(body), "Content-Type": "application/json"}
        fields.update(headers or {})
        start = f"{method} {path} HTTP/1.0\r\n"
        message = start + "".join(f"{k}: {v}\r\n" for k, v in fields.items()) + "\r\n"
        request = io.BytesIO(message.encode() + body)
        response = io.BytesIO()
        stream = SimpleNamespace(makefile=lambda *args: request, sendall=response.write,
                                 settimeout=lambda t: None)

        class Quiet(Handler):
            def log_message(self, *args):
                pass

        Quiet(stream, ("127.0.0.1", 0), self.server)
        head, body = response.getvalue().split(b"\r\n\r\n", 1)
        return int(head.split()[1]), body

    def test_snapshot_polling_and_write_conflict(self):
        code, response = self.request()
        self.assertEqual(code, 200)
        version = json.loads(response)["version"]
        headers = {"X-Quorum-Version": version}
        self.assertEqual(self.request(headers=headers), (204, b""))
        data = json.dumps(dict(version=version, op="put", node="B", key="k", value="v")).encode()
        code, response = self.request("/api/command", data)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(response)["result"]["index"], 2)
        self.assertEqual(self.request("/api/command", data)[0], 409)
        self.assertEqual(self.request(headers=headers)[0], 200)

    def test_reject_foreign_and_invalid_requests(self):
        initial = self.server.cluster.version
        self.assertEqual(self.request(host="example.invalid")[0], 403)
        self.assertEqual(self.request("/api/command", b"{}", {"Origin": "null"})[0], 403)
        for body in (b"\xff", b"[", b"{}", b"1"*2049):
            self.assertEqual(self.request("/api/command", body)[0], 400)
        self.assertEqual(self.request("/api/command", b"{}", {"Content-Type": "text/plain"})[0], 400)
        self.assertEqual(self.request("/../server.py")[0], 404)
        self.assertEqual(initial, self.server.cluster.version)

    def test_interface_assets(self):
        for path in ("/", "/style.css", "/app.js", "/network.js", "/geist.woff2"):
            code, response = self.request(path)
            self.assertEqual(code, 200)
            self.assertTrue(response)
