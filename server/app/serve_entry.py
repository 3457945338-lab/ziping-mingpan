#!/usr/bin/env python3
"""Public entry point. Keep the preview namespace available for existing bookmarks."""
from __future__ import annotations

import os
import re
import hashlib
from html import escape
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import serve  # noqa: E402

ENTRY = APP / "entry"
CHANNELS = {
    "web": "网站直达",
    "gh-zh": "GitHub 中文", "gh-en": "GitHub English",
    "xhs": "小红书", "dy": "抖音", "xy": "闲鱼", "x": "X",
    "card": "图文卡片",
    "poster": "线下海报",
    "app": "主屏入口",
}
ASSETS = {
    "/favicon.ico": ("icon192.png", "image/png"),
    "/cover.png": ("cover.png", "image/png"),
    "/privacy.js": ("privacy.js", "text/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/entry.js": ("entry.js", "text/javascript; charset=utf-8"),
    "/icon192.png": ("icon192.png", "image/png"),
    "/icon512.png": ("icon512.png", "image/png"),
}


PUBLIC = os.environ.get("RELVIEW_PUBLIC_INDEXING", "0").strip() == "1"
ORIGIN = escape(os.environ.get("RELVIEW_PUBLIC_BASE_URL") or "https://ziping.twocharts.app").rstrip("/")
# Only these public, parameter-free pages may be indexed.
PAGES = ("/", "/app/", "/app/form", "/privacy")
ASSET_PATHS = {url: ENTRY / name for url, (name, _) in ASSETS.items()}
for asset in serve.G6C_PREVIEW.iterdir():
    if asset.suffix in {".css", ".js"}:
        for prefix in ("/preview/g6c/", "/app/"):
            ASSET_PATHS[prefix + asset.name] = asset
ASSET_PATHS["/preview/g6a/assets/system.js"] = APP / "preview-g6a/assets/system.js"
for name in ("g6b.js", "g6b.css"):
    ASSET_PATHS["/app/facts/" + name] = APP / "preview-g6b" / name
for css in ("assets/system", "assets/ui/cards", "assets/motion/motion", "assets/layout/layout", "prototype"):
    ASSET_PATHS[f"/preview/g6a/{css}.css"] = APP / "preview-g6a" / (css + ".css")


def asset_bytes(url):
    data = ASSET_PATHS[url].read_bytes()
    if url.startswith("/app/") and url.endswith(".js"):
        # Same client, including its route matching, for old and canonical links.
        data = (data.replace(b"/preview/g6c/", b"/app/")
                .replace(rb"\/preview\/g6c\/", rb"\/app\/")
                .replace(b"/preview/g6b/", b"/app/facts/"))
    if url == "/manifest.webmanifest":
        return versioned(data.decode()).encode()
    return data


def versioned(text):
    def replace(match):
        path = match[1]
        if path not in ASSET_PATHS:
            return match[0]
        digest = hashlib.sha256(asset_bytes(path)).hexdigest()[:12]
        return f'"{path}?v={digest}"'
    return re.sub(r'"(/[-a-zA-Z0-9_./]+)"', replace, text)


class EntryHandler(serve.H):
    def send_header(self, keyword, value):
        if getattr(self, "_public_asset", False):
            if keyword.lower() == "pragma":
                return
            if keyword.lower() == "cache-control":
                value = "public, max-age=86400" if "?v=" in self.path else "public, max-age=0, must-revalidate"
        super().send_header(keyword, value)

    def _send(self, code, body, ctype, headers=None):
        if ctype.startswith("text/html"):
            headers = dict(headers or {})
            if not PUBLIC or self.path not in PAGES:
                headers["X-Robots-Tag"] = "noindex, nofollow"
        return super()._send(code, body, ctype, headers)

    def do_GET(self):
        self._public_asset = False
        path = self.path.partition("?")[0]
        html = "text/html; charset=utf-8"
        if path.rstrip("/") == "/robots.txt":
            rules = "User-agent: *\nDisallow: /\n"
            if PUBLIC:
                rules += "".join(f"Allow: {p}$\n" for p in PAGES) + f"Sitemap: {ORIGIN}/sitemap.xml\n"
            return self._send(200, rules.encode(), "text/plain; charset=utf-8")
        if path.rstrip("/") == "/sitemap.xml":
            if not PUBLIC:
                return self._send(404, b"not found", "text/plain")
            urls = "".join(f"<url><loc>{ORIGIN}{p}</loc></url>" for p in PAGES)
            return self._send(200, ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                                    urls + '</urlset>').encode(), "application/xml")
        if path in ASSET_PATHS:
            data = asset_bytes(path)
            self._public_asset = path != "/sw.js"
            ctype = ASSETS[path][1] if path in ASSETS else (
                "text/css; charset=utf-8" if path.endswith(".css") else "text/javascript; charset=utf-8")
            return self._send(200, data, ctype)
        if path in ("/", "/index.html", "/app") or path.startswith("/go/"):
            slug = "app" if path == "/app" else path[4:].strip("/") if path.startswith("/go/") else "web"
            data = (ENTRY / "home.html").read_text("utf-8").replace(
                "@@CHANNEL@@", slug if slug in CHANNELS else "unknown")
            cover = ORIGIN + versioned('"/cover.png"')[1:-1]
            data = data.replace("@@ORIGIN@@", ORIGIN).replace("@@COVER@@", cover)
            return self._send(200, versioned(data).encode(), html, {"Referrer-Policy": "no-referrer"})
        if path.rstrip("/") in ("/privacy", "/app/privacy", "/preview/g6c/privacy"):
            data = serve._render_privacy_html().replace('/preview/g6c/form','/app/form').replace('/preview/g6c/','/')
            data = data.replace("</nav>", '<button class="privacy-btn" id="language">EN</button></nav>')
            data = data.replace("</body>", '<script src="/privacy.js"></script></body>')
            return self._send(200, versioned(data).encode(), html)
        if path in ("/app/facts/", "/app/facts/index.html"):
            data = (APP / "preview-g6b/index.html").read_text("utf-8")
            data = data.replace("/preview/g6c/", "/app/").replace("返回新版", "返回首页")
            for name in ("g6b.css", "g6b.js"):
                data = data.replace(f'"{name}"', f'"/app/facts/{name}"')
            return self._send(200, versioned(data).encode(), html)
        for prefix in ("/app/", "/preview/g6c/"):
            if not path.startswith(prefix):
                continue
            tail = path[len(prefix):]
            if tail in {"", "index.html", "form", "single", "pair", "evidence", "tools",
                        "tools/rhythm", "tools/pair-sync", "academy"} or (
                    tail.startswith("academy/") and tail[8:].strip("/") in serve.g8_05_academy.BY_SLUG):
                data = (serve.G6C_PREVIEW / "index.html").read_text("utf-8")
                data = data.replace("/preview/g6c/", prefix).replace('href="data:,"', 'href="/favicon.ico"')
                if prefix == "/app/":
                    data = data.replace("/preview/g6b/", "/app/facts/")
                return self._send(200, versioned(data).encode(), html)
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
