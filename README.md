# bonjourr-widgets

Live widgets for [Bonjourr](https://bonjourr.fr), drawn by a small Python server on your machine. No browser extension, no JavaScript on the page: only Bonjourr's own custom CSS box.

![The author's new tab, with made-up events: the agenda on the left, the next-event ring on the right](docs/screenshot.png)

Two widgets come with it:

- **Agenda**: today's events from your calendar. Past ones are struck through and the next one is highlighted. Click a row to join its call.
- **Next event**: a ring that fills up until your next event starts, then follows the event itself. Click it to join.

Both update by themselves while the tab is open.

> Not affiliated with Bonjourr. Tested with Bonjourr 22.3 on Chromium-based browsers.

## How it works

Bonjourr will not run code you give it, but it will load CSS. That is enough:

```
Bonjourr custom CSS                  your machine
@import url(127.0.0.1:7788/…)  ───►  engine.py ──► widget.render() → SVG
                                        │
card::before { background: url(…svg) } ◄┘  (kept open, new frame on every change)
```

1. **Drawing.** Each widget returns an SVG. The engine puts it as the background of one of Bonjourr's cards (notes, pomodoro…) and hides what the card had inside.
2. **Live.** The SVG is sent as `multipart/x-mixed-replace`, the same way an MJPEG webcam streams. The browser keeps the connection open and swaps the picture each time the engine sends a new one, which only happens when the drawing changes. Animations inside the SVG (SMIL) keep running between frames.
3. **Clicks.** An image has no links, so the setup creates a pinned link group with 16 invisible links (`/slot/0` … `/slot/15`). The generated CSS anchors each one over a clickable area of a widget. Clicking slot 3 asks the server, which redirects to whatever the widget put there (a Meet link, for example).

## Setup

You need Python 3.10 or newer. Nothing else to install.

```sh
git clone https://github.com/vacuumorph/bonjourr-widgets
cd bonjourr-widgets
python3 example.py                         # made-up events, to try it out
python3 example.py "https://…/basic.ics"   # or your calendar's private .ics link
```

Google Calendar: *Settings → your calendar → Integrate calendar → Secret address in iCal format*. Outlook and Apple Calendar have the same thing under "publish" or "share".

Then, once:

1. In Bonjourr's settings, turn on **Notes**, **Pomodoro** and **Quick links**. The agenda is drawn in the notes card and the ring in the pomodoro card.
2. Open a new tab, press <kbd>F12</kbd>, go to **Console**, paste the contents of [`setup.js`](setup.js) and press <kbd>Enter</kbd>. Chrome may ask you to type `allow pasting` first. The script only adds things: the pinned "widgets" group and the `@import` line at the top of your custom CSS.

To start the server with your session, see [docs/autostart.md](docs/autostart.md).

## Your own widget

A widget says which card it lives in and returns an SVG with its clickable areas:

```python
import datetime as dt
from engine import Engine, Region, Render, Widget

class Clock(Widget):
    id, host = "clock", "#notes_container"
    live = 1  # check every second; a frame is sent only when the SVG changes

    def render(self):
        now = dt.datetime.now().strftime("%H:%M:%S")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="300" height="60">'
               f'<text x="0" y="40" font-size="32" fill="white">{now}</text></svg>')
        return Render(svg, 300, 60, [Region(0, 0, 300, 60, "https://time.is")])

Engine([Clock()]).serve()
```

| Attribute | Meaning |
|---|---|
| `host` | CSS selector of the Bonjourr card that receives the drawing |
| `keep` | children of the card to keep visible, e.g. `"#pmdr_modes"` to keep the pomodoro tabs |
| `top` | height in px of what `keep` leaves above the drawing |
| `when` | condition on `#interface` for the widget to show, e.g. `":has(#pmdr-pomodoro:checked)"` |
| `live` | seconds between checks while a tab is open; `0` draws once per new tab |

`Engine(..., theme=Path("my.css"))` serves your own CSS together with the widgets, and `routes=` adds extra files (a wallpaper, icons).

If your theme changes the padding or border of the cards that host widgets, set `--bw-pad-y`, `--bw-pad-x` and `--bw-border` to match, so the click areas line up.

## Limits

- Tested only on Chromium-based browsers (Chrome, Brave, Edge). Firefox and Safari are untested.
- A live connection lasts one hour; after that the picture freezes until you open a new tab.
- Chrome allows six connections per host. Live images use `localhost` and everything else `127.0.0.1`, but each open tab holds one connection per live widget: with two live widgets, from the fourth open tab on, images wait in line.
- A card keeps the height it had when the tab opened. If a widget grows (more events), the bottom is cut until the next tab.

## License

MIT
