"""Today's agenda: one row per event. Clicking a row opens the event's call.

Past events are struck through, the current or next one is highlighted. `mark(event)` puts a
dot on a past event that still needs something from you (a note to write, a form to send).
"""
from __future__ import annotations

import datetime as dt
import html
from typing import Callable

from calendars import Event, local_tz
from engine import Region, Render, Widget

ROW, HEAD, W = 30, 46, 320  # row height, header height, text width
PADX = 12                   # the row highlight reaches a little into the card's padding
FONT = "JetBrains Mono, ui-monospace, monospace"
ACCENT, TEXT, DIM, FAINT, DOT = "#b4befe", "#cdd6f4", "#7f849c", "#585b70", "#fab387"


class Agenda(Widget):
    id, host = "agenda", "#notes_container"
    live = 5

    def __init__(self, events: Callable[[], list[Event]], title: str = "TODAY",
                 mark: Callable[[Event], bool] = lambda e: False, empty: str = "Nothing else today"):
        self.events, self.title, self.mark, self.empty = events, title, mark, empty

    def render(self) -> Render:
        now = dt.datetime.now(local_tz())
        try:
            evs, err = self.events(), ""
        except Exception as exc:  # offline, bad URL: say so on the card itself
            evs, err = [], f"Calendar unavailable: {exc}"[:42]
        nxt = next((i for i, e in enumerate(evs) if e.end > now), None)
        h = HEAD + max(len(evs), 1) * ROW + 6
        width = W + 2 * PADX
        p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" viewBox="{-PADX} 0 {width} {h}" font-family="{FONT}">',
             f'<text x="0" y="16" font-size="12" font-weight="700" letter-spacing="1.6" fill="{ACCENT}">{html.escape(self.title)}</text>',
             f'<text x="{W}" y="16" font-size="12" fill="{DIM}" text-anchor="end">{len(evs) or ""}</text>']
        if not evs:
            p.append(f'<text x="0" y="{HEAD + 14}" font-size="13" fill="{DIM}">{html.escape(err or self.empty)}</text>')
        regions = []
        for i, e in enumerate(evs):
            y = HEAD + i * ROW
            past, cur = e.end <= now, i == nxt
            if cur:
                p.append(f'<rect x="{-PADX}" y="{y - 5}" width="{width}" height="{ROW - 2}" rx="{(ROW - 2) / 2}" fill="{ACCENT}" fill-opacity=".11"/>')
                p.append(f'<circle cx="{W - 2}" cy="{y + 9}" r="3.5" fill="{ACCENT}"/>')
            elif past and self.mark(e):
                p.append(f'<circle cx="{W - 2}" cy="{y + 9}" r="3.5" fill="{DOT}"/>')
            title = e.title if len(e.title) <= 26 else e.title[:25] + "…"
            p.append(f'<text x="0" y="{y + 14}" font-size="13" fill="{FAINT if past else ACCENT if cur else DIM}">{e.start:%H:%M}</text>')
            strike = ' text-decoration="line-through"' if past else ""
            p.append(f'<text x="58" y="{y + 14}" font-size="13" fill="{FAINT if past else TEXT}"{strike}>{html.escape(title)}</text>')
            if e.link:
                regions.append(Region(0, y - 5, width, ROW - 2, e.link, radius=(ROW - 2) / 2))
        p.append("</svg>")
        return Render("".join(p), width, h, regions, offset_x=-PADX)
