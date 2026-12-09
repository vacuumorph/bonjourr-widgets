"""A tiny widget engine for Bonjourr, the browser start page.

Bonjourr does not run third-party JavaScript, but it does accept custom CSS. The engine
builds on that and nothing else:

1. Bonjourr's custom CSS holds one line: `@import url("http://127.0.0.1:7788/bonjourr.css");`
2. Each widget draws an SVG. The SVG becomes the background of the `::before` of one of
   Bonjourr's cards (the notes card, for example); the card's own content is hidden.
3. Clicks: a pinned link group in Bonjourr holds N generic links, `/slot/0` ... `/slot/N-1`.
   The generated CSS anchors each link, invisible, over a clickable region of a widget
   (CSS anchor positioning). Clicking `/slot/k` redirects to the URL the widget gave that region.
4. Live: a widget with `live` set is served as `multipart/x-mixed-replace`, the same trick as
   an MJPEG webcam. The connection stays open and the engine sends a new frame only when the
   drawing changes. The browser swaps the image in place. No JavaScript on the page.

A widget only says where it lives and returns a `Render`. Standard library only.
"""
from __future__ import annotations

import re
import time
import urllib.parse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

GROUP = "widgets"   # title of the pinned link group that holds the click slots (see setup.js)
STREAM_MAX = 3600   # a live connection lasts up to 1 h; after that the image freezes until a new tab
# Chrome opens at most 6 connections per host. Live images go to "localhost" so they never
# starve the CSS and the clicks, which go to 127.0.0.1.
LIVE_HOST = "localhost"
PAD = 2048

# Card geometry the slots are measured from. Override the variables in your theme if you
# change the padding or border of the cards that host widgets.
BASE_CSS = f"""
:root {{ --bw-pad-y: 18px; --bw-pad-x: 20px; --bw-border: 0px; }}
/* The pinned group takes no room; its links are placed one by one over the widgets. */
#linkblocks .link-group.pinned:has(a[href*="/slot/"]) {{ height: 0 !important; min-height: 0 !important; margin: 0 !important; padding: 0 !important; overflow: visible !important; }}
/* Nothing between the links and #interface may be a containing block, or the anchors are out of reach. */
#linkblocks, #linkblocks .link-group.pinned:has(a[href*="/slot/"]), #linkblocks .link-group.pinned:has(a[href*="/slot/"]) .link-list {{ position: static !important; transform: none !important; filter: none !important; backdrop-filter: none !important; contain: none !important; }}
#linkblocks .link-group.pinned:has(a[href*="/slot/"]) > :not(.link-list) {{ display: none !important; }}
#linkblocks .link-group.pinned:has(a[href*="/slot/"]) li {{ display: none !important; margin: 0 !important; padding: 0 !important; }}
#linkblocks .link-group.pinned a[href*="/slot/"] {{ display: block !important; width: 100% !important; height: 100% !important; padding: 0 !important; transition: background .2s; }}
#linkblocks .link-group.pinned a[href*="/slot/"]:hover {{ background: rgb(255 255 255 / .06); }}
#linkblocks .link-group.pinned a[href*="/slot/"] > * {{ display: none !important; }}
#link-mini [title="{GROUP}"] {{ display: none !important; }}
""".strip()


@dataclass
class Region:
    """A clickable area, in pixels from the top left corner of the SVG."""
    x: float
    y: float
    w: float
    h: float
    url: str
    radius: float = 8


@dataclass
class Render:
    svg: str
    width: float
    height: float
    regions: list[Region] = field(default_factory=list)
    offset_x: float = 0  # horizontal shift of the SVG inside the card (negative = into the padding)


class Widget:
    id = "widget"
    host = "#notes_container"  # Bonjourr card that receives the drawing
    keep = ""                  # children of the card that stay visible (CSS selector), e.g. "#pmdr_modes"
    top = 0                    # px between the top of the card's content and the SVG (height of `keep`)
    when = ""                  # condition on #interface for the widget to show, e.g. ":has(#pmdr-pomodoro:checked)"
    live = 0                   # seconds between redraw checks while a tab is open; 0 = only when a tab opens

    def render(self) -> Render:
        raise NotImplementedError


class Engine:
    def __init__(self, widgets: list[Widget], port: int = 7788, theme: Path | None = None,
                 extra_css: Callable[[], str] = lambda: "",
                 routes: dict[str, Callable[[str], tuple[bytes, str] | None]] | None = None):
        self.widgets, self.port, self.theme = widgets, port, theme
        self.extra_css, self.routes = extra_css, routes or {}
        self.slots: list[str] = []  # slot k -> URL, as of the last CSS served

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def css(self) -> str:
        stamp = int(time.time() // 60)  # changes every minute, so Bonjourr fetches static SVGs again
        out = [BASE_CSS, self.theme.read_text() if self.theme else "", "/* generated */", self.extra_css()]
        slots: list[str] = []
        for w in self.widgets:
            r = w.render()
            on = f"#interface{w.when}"
            hide = f":not({w.keep})" if w.keep else ""
            anchor = f"--bw-{w.id}"
            out.append(
                f"{w.host} {{ anchor-name: {anchor}; padding: var(--bw-pad-y) var(--bw-pad-x) !important; }}\n"
                f"{on} {w.host} > *{hide} {{ display: none !important; }}\n"
                f'{on} {w.host}::before {{ content: ""; display: block; order: 1; flex: none; width: {r.width}px; height: {r.height}px; '
                f"margin-left: {r.offset_x}px; background: url(\"{self.svg_url(w, stamp)}\") left top no-repeat; }}")
            for reg in r.regions:
                slots.append(reg.url)
                li = f"{on} #linkblocks .link-group.pinned li:has(a[href$=\"/slot/{len(slots) - 1}\"])"
                out.append(
                    f"{li} {{ display: block !important; position: absolute !important; position-anchor: {anchor}; z-index: 2; "
                    f"top: calc(anchor(top) + var(--bw-border) + var(--bw-pad-y) + {w.top + reg.y}px) !important; "
                    f"left: calc(anchor(left) + var(--bw-border) + var(--bw-pad-x) + {r.offset_x + reg.x}px) !important; "
                    f"width: {reg.w}px !important; height: {reg.h}px !important; }}\n"
                    f"{li} a {{ border-radius: {reg.radius}px; }}")
        self.slots = slots
        return "\n".join(out) + "\n"

    def svg_url(self, w: Widget, stamp: int) -> str:
        if w.live:
            return f"http://{LIVE_HOST}:{self.port}/w/{w.id}.svg?live"
        return self.url(f"/w/{w.id}.svg?t={stamp}")

    def stream(self, wid: str, out) -> None:
        """Send the widget's SVG again whenever it changes, until the tab closes."""
        w = next(w for w in self.widgets if w.id == wid)
        last, end = None, time.time() + STREAM_MAX
        head = b"--frame\r\nContent-Type: image/svg+xml\r\n\r\n"
        try:
            out.write(head)
            while time.time() < end:
                svg = w.render().svg.encode()
                if svg != last:
                    # Chrome only shows a part once it has buffered about 2 KB; small drawings get padded.
                    frame = svg.replace(b"</svg>", b"<!--" + b" " * max(0, PAD - len(svg)) + b"--></svg>")
                    # Chrome only paints a part once the headers of the next one arrive, so they
                    # are sent right after each drawing and the image swaps immediately.
                    out.write(frame + b"\r\n" + head)
                    out.flush()
                    last = svg
                time.sleep(w.live)
        except (BrokenPipeError, ConnectionResetError):
            pass  # tab closed

    def svg(self, wid: str) -> str | None:
        w = next((w for w in self.widgets if w.id == wid), None)
        return w.render().svg if w else None

    def slot(self, k: int) -> str | None:
        if not self.slots:  # server restarted after the page loaded
            self.css()
        return self.slots[k] if k < len(self.slots) else None

    def serve(self):
        engine = self

        class Handler(BaseHTTPRequestHandler):
            def send(self, body: bytes, ctype: str, status: int = 200, location: str = ""):
                self.send_response(status)
                if location:
                    self.send_header("Location", location)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path = urllib.parse.urlparse(self.path).path
                if path == "/bonjourr.css":
                    return self.send(engine.css().encode(), "text/css; charset=utf-8")
                if m := re.fullmatch(r"/w/([\w-]+)\.svg", path):
                    if self.path.endswith("?live") and any(w.id == m[1] and w.live for w in engine.widgets):
                        self.send_response(200)
                        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        return engine.stream(m[1], self.wfile)
                    if (svg := engine.svg(m[1])) is not None:
                        return self.send(svg.encode(), "image/svg+xml; charset=utf-8")
                if m := re.fullmatch(r"/slot/(\d+)", path):
                    return self.send(b"", "text/plain", 302, engine.slot(int(m[1])) or "about:blank")
                for prefix, handler in engine.routes.items():
                    if path.startswith(prefix) and (res := handler(path)):
                        return self.send(*res)
                self.send_error(404)

            def log_message(self, *a):
                pass

        print(f"bonjourr-widgets on http://127.0.0.1:{self.port}/bonjourr.css")
        ThreadingHTTPServer(("127.0.0.1", self.port), Handler).serve_forever()
