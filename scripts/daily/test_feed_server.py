#!/usr/bin/env python3
"""Tests for feed_server.py access rules. Run: python3 scripts/daily/test_feed_server.py"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

TMP = tempfile.mkdtemp()
os.environ["SIEMA_OUT"] = TMP
os.environ["SIEMA_FEED_HOST"] = "127.0.0.1"
os.environ["SIEMA_FEED_PORT"] = "0"
os.environ["SIEMA_FEED_ORIGINS"] = "https://abc.example"
sys.path.insert(0, str(Path(__file__).parent))
import feed_server as fs  # noqa: E402

SET = "2026-12-29"
(Path(TMP) / SET).mkdir()
(Path(TMP) / SET / "manifest.json").write_text(json.dumps({"id": SET, "date": SET, "items": [{"rank": 6, "title": "t"}]}))


class FeedAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = fs.ThreadingHTTPServer(("127.0.0.1", 0), fs.H)
        cls.port = cls.srv.server_address[1]
        fs.PORT = cls.port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def req(self, method, path, body=None, host=None, origin=None, ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        if origin:
            h["Origin"] = origin
        if body is not None:
            h["Content-Type"] = ctype
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse()
        r.read()
        return r

    def vote(self, **kw):
        return self.req("POST", f"/siema/sets/{SET}/review", {"rank": 6, "decision": "approved"}, **kw)

    def test_foreign_origin_refused(self):
        r = self.vote(origin="https://evil.example")
        self.assertEqual(r.status, 403)
        self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))

    def test_own_page_allowed(self):
        r = self.vote(origin=f"http://127.0.0.1:{self.port}")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), f"http://127.0.0.1:{self.port}")

    def test_listed_origin_allowed(self):
        r = self.vote(origin="https://abc.example")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), "https://abc.example")

    def test_no_origin_allowed(self):
        r = self.vote()
        self.assertEqual(r.status, 200)
        self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))

    def test_form_post_refused(self):
        r = self.vote(ctype="text/plain")
        self.assertEqual(r.status, 415)

    def test_unknown_host_refused(self):
        self.assertEqual(self.req("GET", "/health", host="attacker.example").status, 421)
        self.assertEqual(self.vote(host="attacker.example").status, 421)

    def test_get_never_wildcard(self):
        r = self.req("GET", "/health", origin="https://evil.example")
        self.assertEqual(r.status, 200)
        self.assertNotEqual(r.getheader("Access-Control-Allow-Origin"), "*")
        self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))

    def test_default_bind_is_loopback(self):
        self.assertEqual(fs.os.environ.get("SIEMA_FEED_HOST"), "127.0.0.1")
        src = (Path(__file__).parent / "feed_server.py").read_text()
        self.assertIn('os.environ.get("SIEMA_FEED_HOST", "127.0.0.1")', src)
        self.assertNotIn("100.", src.split("HOST =", 1)[1].splitlines()[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
