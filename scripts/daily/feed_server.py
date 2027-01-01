#!/usr/bin/env python3
"""xps-siema review feed — tiny stdlib HTTP server over Tailscale.
Same API shape as xps-top100 (:34021/top100/…) so one ABC page pattern serves both.

  GET  /siema/feed.json                      index of sets (+ latest manifest inline)
  GET  /siema/sets/<id>/manifest.json        manifest merged with review decisions
  GET  /siema/sets/<id>/images/<file>        review images (JPEG, <=1440px)
  POST /siema/sets/<id>/review               {"rank": 12, "decision": "approved"|"rejected"|"pending"}
                                             {"set": "approved"|"rejected"|"pending"}
  GET  /siema/approved.json                  approved items, unless their set is rejected (publish input)
  GET  /siema/                               built-in vertical scroller for review

Data lives on D: (SIEMA_OUT). No secrets or local paths in responses.

Binds 127.0.0.1 by default; set SIEMA_FEED_HOST to the machine's own tailnet address in its own
environment (never in this public repo). Requests must name an allowed Host (stops DNS rebinding).
A POST must be JSON and may only come from the feed's own page or an origin in SIEMA_FEED_ORIGINS
(comma-separated, e.g. "https://abc.example"); CORS is sent only for those origins, never "*".
Extra host names the feed answers to (e.g. a MagicDNS name) go in SIEMA_FEED_HOSTS.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import siema_daily as sd  # noqa: E402

HOST = os.environ.get("SIEMA_FEED_HOST", "127.0.0.1")
PORT = int(os.environ.get("SIEMA_FEED_PORT", "34017"))


def _list(name: str) -> list[str]:
    return [x.strip().rstrip("/") for x in os.environ.get(name, "").split(",") if x.strip()]


def allowed_hosts() -> set[str]:
    names = {HOST, "127.0.0.1", "localhost", *_list("SIEMA_FEED_HOSTS")}
    return {n.lower() for n in names} | {f"{n}:{PORT}".lower() for n in names}


def allowed_origins(host: str) -> set[str]:
    """The feed's own page (same host) plus the configured list."""
    return {f"http://{host}", f"https://{host}", *_list("SIEMA_FEED_ORIGINS")}
SET_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DECISIONS = {"approved", "rejected", "pending"}
SCROLLER = Path(__file__).with_name("scroller.html")
PRIVATE = ("source_path", "gen")  # local paths stay local


def set_dir(sid: str) -> Path | None:
    if not SET_RE.match(sid):
        return None
    d = sd.OUT_ROOT / sid
    return d if (d / "manifest.json").exists() else None


def merged_manifest(d: Path) -> dict:
    man = json.loads((d / "manifest.json").read_text())
    review = sd.load_review(d)
    base = f"/siema/sets/{d.name}/"
    for it in man["items"]:
        it["decision"] = review["items"].get(str(it["rank"]), "pending")
        it["image_url"] = base + it["image"] if it.get("image") else None
        for k in PRIVATE:
            it.pop(k, None)
    man["review"] = {"set": review.get("set", "pending"), "updated": review.get("updated")}
    return man


class H(BaseHTTPRequestHandler):
    server_version = "xps-siema/1"

    def _host_ok(self) -> bool:
        return (self.headers.get("Host") or "").lower() in allowed_hosts()

    def _origin_ok(self) -> bool:
        """No Origin (curl, same-origin GET) is fine; a browser Origin must be on the list."""
        o = (self.headers.get("Origin") or "").rstrip("/")
        return not o or o in allowed_origins(self.headers.get("Host") or "")

    def _send(self, code: int, body: bytes, ctype: str, cache: str = "no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        origin = (self.headers.get("Origin") or "").rstrip("/")
        if origin and self._host_ok() and self._origin_ok():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, indent=1, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_OPTIONS(self):
        if not self._host_ok():
            return self._json({"error": "unknown host"}, 421)
        if not self._origin_ok():
            return self._json({"error": "origin not allowed"}, 403)
        self._send(204, b"", "text/plain")

    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "unknown host"}, 421)
        p = self.path.split("?")[0].rstrip("/")
        if p in ("", "/siema"):
            return self._send(200, SCROLLER.read_bytes(), "text/html; charset=utf-8")
        if p in ("/siema/feed.json", "/siema/index.json"):
            idx = sd.rebuild_index()
            if idx["sets"]:
                d = set_dir(idx["sets"][0]["id"])
                idx["latest"] = merged_manifest(d) if d else None
            return self._json(idx)
        if p == "/siema/approved.json":
            out = []
            for s in sd.rebuild_index()["sets"]:
                d = set_dir(s["id"])
                # a swipe-yes is enough; only an explicit set-level reject vetoes its items
                if d and s["status"] != "rejected":
                    out += [dict(it, set=s["id"]) for it in merged_manifest(d)["items"] if it["decision"] == "approved"]
            return self._json({"agent": "xps-siema", "items": out})
        if p == "/health":
            return self._json({"ok": True})
        m = re.match(r"^/siema/sets/([^/]+)/(manifest\.json|images/[A-Za-z0-9._-]+\.jpg)$", p)
        if m and (d := set_dir(m.group(1))):
            if m.group(2) == "manifest.json":
                return self._json(merged_manifest(d))
            f = d / m.group(2)
            if f.is_file():
                return self._send(200, f.read_bytes(), "image/jpeg", "public, max-age=86400")
        self._json({"error": "not found"}, 404)

    do_HEAD = do_GET

    def do_POST(self):
        if not self._host_ok():
            return self._json({"error": "unknown host"}, 421)
        if not self._origin_ok():
            return self._json({"error": "origin not allowed"}, 403)
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            return self._json({"error": "send application/json"}, 415)
        m = re.match(r"^/siema/sets/([^/]+)/review$", self.path.split("?")[0])
        d = set_dir(m.group(1)) if m else None
        if not d:
            return self._json({"error": "not found"}, 404)
        try:
            n = min(int(self.headers.get("Content-Length", 0)), 65536)
            body = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json({"error": "bad json"}, 400)
        review = sd.load_review(d)
        ranks = {str(i["rank"]) for i in json.loads((d / "manifest.json").read_text())["items"]}
        if body.get("set") in DECISIONS:
            review["set"] = body["set"]
        if "rank" in body:
            if str(body["rank"]) not in ranks or body.get("decision") not in DECISIONS:
                return self._json({"error": "bad rank/decision"}, 400)
            review["items"][str(body["rank"])] = body["decision"]
        review["updated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        sd.save_json(d / "review.json", review)
        self._json({"ok": True, "review": review})

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    print(f"xps-siema feed on http://{HOST}:{PORT}/siema/feed.json  root={sd.OUT_ROOT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
