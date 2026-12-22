#!/usr/bin/env python3
"""Production entry overlay for the ziping site (three entries on top of serve.py).

Routes added without modifying the reviewed production bundle:
  /, /index.html        -> landing page, channel label 网站直达
  /app, /app/           -> landing page, channel label 主屏入口
  /go/<channel>         -> landing page with the channel label (unknown = expired)
  /legacy               -> original app root page (serve.HTML)
  /manifest.webmanifest, /sw.js, /entry.js, /icon192.png, /icon512.png
Everything else is handled by serve.H unchanged.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

APP = Path(__file__).resolve().parent
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import serve  # noqa: E402

ENTRY = APP / "entry"
CHANNELS = {
    "web": "网站直达",
    "card": "图文卡片",
    "poster": "线下海报",
    "app": "主屏入口",
}
EXPIRED = "入口已过期 · 请从下方重新进入"
ASSETS = {
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/entry.js": ("entry.js", "text/javascript; charset=utf-8"),
    "/icon192.png": ("icon192.png", "image/png"),
    "/icon512.png": ("icon512.png", "image/png"),
}


class EntryHandler(serve.H):
    def do_GET(self):
        path = self.path.partition("?")[0]
        if path in ("/", "/index.html", "/app", "/app/") or path.startswith("/go/"):
            source = parse_qs(urlsplit(self.path).query).get("from", [""])[0]
            if re.fullmatch(r"[A-Za-z0-9_-]{1,32}", source):
                serve._log("ENTRY %s from=%s" % (path, source))
            else:
                serve._log("ENTRY %s" % path)
            if path in ("/", "/index.html"):
                slug = "web"
            elif path.startswith("/app"):
                slug = "app"
            else:
                slug = path[4:].strip("/")
            label = CHANNELS.get(slug, EXPIRED)
            data = (ENTRY / "home.html").read_text(encoding="utf-8").replace(
                "@@CHANNEL@@", label
            )
            return self._send(
                200,
                data.encode("utf-8"),
                "text/html; charset=utf-8",
                {"Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"},
            )
        if path in ASSETS:
            name, ctype = ASSETS[path]
            return self._send(200, (ENTRY / name).read_bytes(), ctype)
        if path == "/legacy":
            return self._send(200, serve.HTML.read_bytes(), "text/html; charset=utf-8")
        return super().do_GET()


def main() -> None:
    try:
        serve.validate_production_config()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    host = os.environ.get("ZIPING_BIND_HOST", "").strip() or "127.0.0.1"
    with serve.LocalHTTPServer((host, port), EntryHandler) as http:
        print("http://%s:%d" % http.server_address[:2], flush=True)
        http.serve_forever()


if __name__ == "__main__":
    main()
