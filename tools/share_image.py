"""Make the picture a chat or a feed shows for a shared mnemecho.com link: the headline and
the scored card of the built home page, 1200 x 630, in English and Dutch.

Needs Playwright with Chromium (the app repo's .venv has it). Run after a build, then build
again, whenever the headline or the card changes:

    python tools/build_site.py && python tools/share_image.py && python tools/build_site.py
"""
from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LOOK = """
.top, .band, .foot, .skip, .learn-hero .cta, .learn-hero .small, .learn-hero .lead { display: none !important; }
.learn .learn-hero { height: 630px; padding: 0 64px; grid-template-columns: 1fr 520px; gap: 56px; }
.learn .learn-hero h1 { font-size: 60px; }
.learn .tagline { font-size: 32px; margin-top: 20px; }
.hero-text::before { content: ""; display: block; width: 232px; height: 48px; margin-bottom: 36px;
  background: url(/assets/mnemecho-lockup.svg) left center / contain no-repeat; }
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass


def main() -> None:
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "site")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for lang in ("en", "nl"):
                page = browser.new_page(viewport={"width": 1200, "height": 630}, color_scheme="light")
                page.goto(f"http://127.0.0.1:{server.server_port}/{lang}/", wait_until="networkidle")
                page.add_style_tag(content=LOOK)
                page.evaluate("document.fonts.ready")
                out = ROOT / "site-src" / "assets" / f"share-{lang}.png"
                page.screenshot(path=str(out))
                print(f"{out.relative_to(ROOT)}: {out.stat().st_size // 1024} KB")
            browser.close()
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
