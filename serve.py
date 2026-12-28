#!/usr/bin/env python3
"""Preview the site at http://127.0.0.1:4321 and refresh it whenever a file changes.

    python serve.py
    python serve.py --theme starter --port 4322
"""

import argparse
import html
import mimetypes
import os
import subprocess
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from watchfiles import watch

import build
from engine.content import ROOT, ContentError

mimetypes.add_type("text/markdown", ".md")
RELOAD = """let seen;setInterval(async()=>{try{const v=await(await fetch('/__version')).text();
if(seen&&v!==seen)location.reload();seen=v}catch{}},700);"""


class Site:
    """The latest build, kept in memory so previews never touch dist/."""

    def __init__(self, theme, url):
        self.theme, self.url, self.version = theme, url, 0
        self.files, self.rules, self.error = {}, {}, None
        self.update()

    def update(self):
        try:
            files, rules, log = build.render(self.theme, self.url)
            build.write_review(log.review)
            build.print_notices(log)
            self.files, self.rules, self.error = files, rules, None
        except ContentError as err:
            self.error = str(err)
        except Exception:  # keep the preview alive and show what broke
            self.error = traceback.format_exc()
        self.version += 1
        print(self.error or f"Ready: {self.url}", flush=True)

    def watch(self):
        folders = [ROOT / name for name in ("content", "themes", "publish-rules.yaml", "engine", "build.py", "serve.py")]
        # Polling, because file events don't reach every sandbox or container.
        for changes in watch(*[f for f in folders if f.exists()], force_polling=True, poll_delay_ms=500):
            if any(path.endswith(".py") for _, path in changes):
                # This process has the old code in memory, so start over, once the new code loads.
                if subprocess.run([sys.executable, "-c", "import serve"], cwd=ROOT).returncode == 0:
                    print("The site's code changed, so the preview is restarting.", flush=True)
                    os.execv(sys.executable, [sys.executable, *sys.argv])
            self.update()


class Handler(BaseHTTPRequestHandler):
    site = None

    def _send(self, status, body, kind, extra=None):
        self.send_response(status)
        headers = {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", **(extra or {})}
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        site, path = self.site, unquote(urlsplit(self.path).path)
        if path == "/__version":
            return self._send(200, str(site.version).encode(), "text/plain")
        if path == "/__reload.js":
            return self._send(200, RELOAD.encode(), "text/javascript")
        if site.error:
            page = ("<!doctype html><meta charset=utf-8><title>Fix this first</title><script src=/__reload.js></script>"
                    "<body style='font:17px/1.5 system-ui;max-width:46rem;margin:4rem auto;padding:0 1rem'>"
                    f"<h1>Something needs fixing</h1><pre style='white-space:pre-wrap'>{html.escape(site.error)}</pre>")
            return self._send(500, page.encode(), "text/html; charset=utf-8")
        name = path.lstrip("/")
        if path.endswith("/"):
            name += "index.html"
        elif f"{name}/index.html" in site.files:  # same as Cloudflare: /work goes to /work/
            return self._send(307, b"", "text/plain", {"Location": f"{path}/"})
        status = 200 if name in site.files and not name.startswith(("_", ".")) else 404
        name = name if status == 200 else "404.html"
        body = site.files[name]
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        if name.endswith(".html"):
            body = body.replace(b"</head>", b'<script src="/__reload.js" defer></script></head>', 1)
        if kind.startswith("text/"):
            kind += "; charset=utf-8"
        self._send(status, body, kind, {**site.rules.get("/*", {}), **site.rules.get(path, {})})

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Preview the site on this computer.")
    parser.add_argument("--theme", default=build.LIVE_THEME)
    parser.add_argument("--port", type=int, default=4321)
    args = parser.parse_args()
    # 127.0.0.1 only: the preview is never visible to the rest of the network.
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError:
        sys.exit(f"Port {args.port} is already in use, probably by another preview. Stop that one, or add --port {args.port + 1}")
    Handler.site = Site(args.theme, f"http://127.0.0.1:{args.port}")
    threading.Thread(target=Handler.site.watch, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
