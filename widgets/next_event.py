"""Next event: a ring that fills up until the event starts, then tracks the event itself.

No numbers: time is just the ring. Before the event it fills from the end of the previous one
(at most 2 h back) to the start, in green. During the event it starts over in peach and turns
pink in the last 5 minutes. The motion is SMIL inside the SVG, so it moves on its own without
JavaScript; the server only works out where it starts. Clicking the card opens the call.
"""
from __future__ import annotations

import datetime as dt
import html
import math
import textwrap
from typing import Callable

from calendars import Event, local_tz
from engine import Region, Render, Widget

FONT = "JetBrains Mono, ui-monospace, monospace"
GREEN, PEACH, PINK, TRACK, TEXT, DIM = "#a6e3a1", "#fab387", "#f38ba8", "#45475a", "#cdd6f4", "#a6adc8"
W, H = 318, 118
R, CX, CY = 40, 52, H / 2  # ring radius and centre
TEXT_X = 120
CIRC = 2 * math.pi * R
WINDOW = dt.timedelta(hours=2)
ENDING = dt.timedelta(minutes=5)


class NextEvent(Widget):
    id, host = "next-event", "#pomodoro_container"
    live = 60  # the ring moves by itself (SMIL); once a minute it is redrawn from the real time

    def __init__(self, events: Callable[[], list[Event]], pick: Callable[[Event], bool] = lambda e: True,
                 note: Callable[[Event], str | None] = lambda e: None, empty: str = "Nothing else today"):
        self.events, self.pick, self.note, self.empty = events, pick, note, empty

    def render(self) -> Render:
        now = dt.datetime.now(local_tz())
        try:
            evs = self.events()
        except Exception:
            evs = []
        ev = next((e for e in evs if self.pick(e) and e.end > now), None)
        svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
               '<defs><filter id="glow" x="-1" y="-1" width="3" height="3"><feGaussianBlur stdDeviation="3"/></filter></defs>',
               f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="none" stroke="{TRACK}" stroke-opacity=".45" stroke-width="2"/>']
        if not ev:
            svg += [f'<text x="{TEXT_X}" y="{CY + 5}" font-size="13" fill="#7f849c">{html.escape(self.empty)}</text>', "</svg>"]
            return Render("".join(svg), W, H)

        start, end = ev.start, ev.end
        if now < start:  # before the event: from the end of the previous one to the start
            prev = max((e.end for e in evs if e.end <= start), default=start - WINDOW)
            anchor = max(prev, start - WINDOW)
            p0 = min(max((now - anchor) / (start - anchor), 0), 1) if start > anchor else 1
            t1 = (start - now).total_seconds()
            phases = [(0, t1, p0, GREEN), (t1, (end - start).total_seconds(), 0, PEACH)]
        else:
            phases = [(0, (end - now).total_seconds(), (now - start) / (end - start), PEACH)]
        t_pink = max((end - ENDING - now).total_seconds(), 0)
        first, p0 = phases[0][3], phases[0][2]

        # a growing arc with a glowing dot at its tip; each phase restarts both and changes colour
        arc, dot, paint = [], [], []
        for begin, dur, p, color in phases:
            d = f'begin="{begin:.0f}s" dur="{max(dur, 1):.0f}s" fill="freeze"'
            arc.append(f'<animate attributeName="stroke-dashoffset" from="{CIRC * (1 - p):.1f}" to="0" {d}/>')
            dot.append(f'<animateTransform attributeName="transform" type="rotate" from="{360 * p:.2f} {CX} {CY}" to="360 {CX} {CY}" {d}/>')
            if begin:
                paint.append((begin, color))
        paint.append((t_pink, PINK))
        sets = lambda attr: "".join(f'<set attributeName="{attr}" to="{c}" begin="{b:.0f}s" fill="freeze"/>' for b, c in paint)
        svg.append(f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="none" stroke="{first}" stroke-width="3" stroke-linecap="round" '
                   f'stroke-dasharray="{CIRC:.1f}" stroke-dashoffset="{CIRC * (1 - p0):.1f}" '
                   f'transform="rotate(-90 {CX} {CY})">{"".join(arc)}{sets("stroke")}</circle>')
        svg.append(f'<g transform="rotate({360 * p0:.2f} {CX} {CY})">{"".join(dot)}'
                   f'<circle cx="{CX}" cy="{CY - R}" r="6" fill="{first}" opacity=".55" filter="url(#glow)">{sets("fill")}</circle>'
                   f'<circle cx="{CX}" cy="{CY - R}" r="3.5" fill="{first}">{sets("fill")}</circle></g>')

        lines = textwrap.wrap(self.note(ev) or "", 26)  # a reminder, not a summary: two lines at most
        if len(lines) > 2:
            lines = [lines[0], lines[1][:25] + "…"]
        y = CY - (len(lines) * 17) / 2 - 4
        title = ev.title if len(ev.title) <= 22 else ev.title[:21] + "…"
        svg.append(f'<text x="{TEXT_X}" y="{y:.0f}" font-size="15" fill="{TEXT}">{html.escape(title)}</text>')
        for i, line in enumerate(lines):
            svg.append(f'<text x="{TEXT_X}" y="{y + 22 + i * 17:.0f}" font-size="12" fill="{DIM}">{html.escape(line)}</text>')
        svg.append("</svg>")
        return Render("".join(svg), W, H, [Region(0, 0, W, H, ev.link, radius=12)] if ev.link else [])
