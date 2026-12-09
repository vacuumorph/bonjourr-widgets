"""Event sources for the widgets: a calendar feed (.ics) or made-up demo events.

Any calendar app can publish a private .ics link (Google Calendar: Settings > your calendar >
"Secret address in iCal format"). The parser covers what those feeds use for a day view:
time zones, all-day events, daily/weekly/monthly repeats, exceptions and moved occurrences.
"""
from __future__ import annotations

import datetime as dt
import re
import time
import urllib.request
from dataclasses import dataclass
from zoneinfo import ZoneInfo

CALL = re.compile(r"https://(?:meet\.google\.com|[\w.]*zoom\.us|teams\.microsoft\.com|teams\.live\.com)/[^\s\"<>\\]+")
DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


@dataclass
class Event:
    title: str
    start: dt.datetime
    end: dt.datetime
    link: str = ""  # opened when the event is clicked: its video call, or its own URL


def local_tz() -> dt.tzinfo:
    return dt.datetime.now().astimezone().tzinfo


class IcsCalendar:
    """Today's timed events from an .ics URL, refetched at most every `ttl` seconds."""

    def __init__(self, url: str, ttl: int = 300):
        self.url, self.ttl = url, ttl
        self._at, self._text = 0.0, ""

    def __call__(self) -> list[Event]:
        if time.time() - self._at > self.ttl:
            req = urllib.request.Request(self.url, headers={"User-Agent": "bonjourr-widgets"})
            self._text = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
            self._at = time.time()
        return events_on(parse(self._text), dt.datetime.now(local_tz()).date())


def demo() -> list[Event]:
    """A made-up day around the current time, for screenshots and for trying the widgets out."""
    now = dt.datetime.now(local_tz()).replace(second=0, microsecond=0)
    base = now - dt.timedelta(minutes=now.minute % 15)
    call = "https://meet.google.com/"
    plan = [(-270, 30, "Standup"), (-180, 60, "Design review"), (-90, 45, "1:1 with Ana"),
            (25, 50, "Interview"), (120, 60, "Gym"), (210, 45, "Book club")]
    return [Event(t, base + dt.timedelta(minutes=m), base + dt.timedelta(minutes=m + d), call) for m, d, t in plan]


# --- .ics parsing -----------------------------------------------------------------------

def _lines(text: str) -> list[tuple[str, dict, str]]:
    text = re.sub(r"\r?\n[ \t]", "", text)  # unfold continuation lines
    out = []
    for line in text.splitlines():
        head, sep, value = line.partition(":")
        if not sep:
            continue
        name, *params = head.split(";")
        out.append((name.upper(), dict(p.split("=", 1) for p in params if "=" in p), value))
    return out


def _unescape(v: str) -> str:
    return re.sub(r"\\([,;\\nN])", lambda m: "\n" if m[1] in "nN" else m[1], v)


def _time(value: str, params: dict) -> dt.datetime | dt.date:
    if params.get("VALUE") == "DATE" or len(value) == 8:
        return dt.datetime.strptime(value[:8], "%Y%m%d").date()
    t = dt.datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return t.replace(tzinfo=dt.timezone.utc)
    try:
        return t.replace(tzinfo=ZoneInfo(params["TZID"].strip('"')))
    except (KeyError, Exception):
        return t.replace(tzinfo=local_tz())


def parse(text: str) -> list[dict]:
    """VEVENTs as dicts: start, end, title, link, rrule, exdates, recurrence_id, uid, cancelled."""
    events, cur = [], None
    for name, params, value in _lines(text):
        if name == "BEGIN" and value == "VEVENT":
            cur = {"exdates": set(), "title": "", "link": "", "text": ""}
        elif name == "END" and value == "VEVENT" and cur is not None:
            if "start" in cur:
                cur.setdefault("end", cur["start"])
                m = CALL.search(cur.pop("text"))
                cur["link"] = (m[0] if m else "") or cur["link"]
                events.append(cur)
            cur = None
        elif cur is None:
            continue
        elif name == "DTSTART":
            cur["start"] = _time(value, params)
        elif name == "DTEND":
            cur["end"] = _time(value, params)
        elif name == "DURATION" and (m := re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)):
            cur["duration"] = dt.timedelta(days=int(m[1] or 0), hours=int(m[2] or 0), minutes=int(m[3] or 0), seconds=int(m[4] or 0))
        elif name == "SUMMARY":
            cur["title"] = _unescape(value)
        elif name in ("LOCATION", "DESCRIPTION", "X-GOOGLE-CONFERENCE"):
            cur["text"] += " " + _unescape(value)
        elif name == "URL":
            cur["link"] = value
        elif name == "UID":
            cur["uid"] = value
        elif name == "RRULE":
            cur["rrule"] = dict(p.split("=", 1) for p in value.split(";") if "=" in p)
        elif name == "EXDATE":
            cur["exdates"] |= {_key(_time(v, params)) for v in value.split(",")}
        elif name == "RECURRENCE-ID":
            cur["recurrence_id"] = _key(_time(value, params))
        elif name == "STATUS":
            cur["cancelled"] = value == "CANCELLED"
    for e in events:
        if "duration" in e:
            e["end"] = e["start"] + e.pop("duration")
    return events


def _key(t: dt.datetime | dt.date) -> str:
    """Comparable identity of an occurrence, independent of how its time zone was written."""
    return t.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%S") if isinstance(t, dt.datetime) else t.isoformat()


def _occurs(e: dict, day: dt.date) -> bool:
    """Whether a repeating event has an occurrence starting on `day` (in its own time zone)."""
    first = e["start"].date()
    r = e["rrule"]
    if day < first:
        return False
    if "UNTIL" in r:
        until = _time(r["UNTIL"], {})
        if day > (until.astimezone(e["start"].tzinfo).date() if isinstance(until, dt.datetime) else until):
            return False
    every = int(r.get("INTERVAL", 1))
    freq = r.get("FREQ")
    byday = [d[-2:] for d in r.get("BYDAY", "").split(",") if d]
    if freq == "DAILY":
        ok = (day - first).days % every == 0
        ok = ok and (not byday or DAYS[day.weekday()] in byday)
    elif freq == "WEEKLY":
        days = byday or [DAYS[first.weekday()]]
        week0 = first - dt.timedelta(days=first.weekday())
        ok = DAYS[day.weekday()] in days and ((day - week0).days // 7) % every == 0
    elif freq == "MONTHLY":
        months = (day.year - first.year) * 12 + day.month - first.month
        ok = months % every == 0 and day.day == first.day and not byday
    elif freq == "YEARLY":
        ok = (day.year - first.year) % every == 0 and (day.month, day.day) == (first.month, first.day)
    else:
        return False
    if ok and "COUNT" in r:  # count the occurrences up to this day; fine for a day view
        n, d = 0, first
        while d <= day and n <= int(r["COUNT"]):
            n += _occurs({**e, "rrule": {k: v for k, v in r.items() if k != "COUNT"}}, d)
            d += dt.timedelta(days=1)
        ok = n <= int(r["COUNT"])
    return ok


def events_on(events: list[dict], day: dt.date) -> list[Event]:
    """Timed events that start on `day` (local time), sorted; all-day events are left out."""
    tz = local_tz()
    moved = {(e.get("uid"), e["recurrence_id"]) for e in events if "recurrence_id" in e}
    out = []
    for e in events:
        if not isinstance(e["start"], dt.datetime) or e.get("cancelled"):
            continue
        length = e["end"] - e["start"]
        if "rrule" in e and "recurrence_id" not in e:
            # the occurrence that would land on `day` locally may start a day earlier or later in its own zone
            for d in (day - dt.timedelta(days=1), day, day + dt.timedelta(days=1)):
                if not _occurs(e, d):
                    continue
                start = dt.datetime.combine(d, e["start"].timetz())
                if _key(start) in e["exdates"] or (e.get("uid"), _key(start)) in moved:
                    continue
                if start.astimezone(tz).date() == day:
                    out.append(Event(e["title"], start.astimezone(tz), (start + length).astimezone(tz), e["link"]))
        elif e["start"].astimezone(tz).date() == day:
            out.append(Event(e["title"], e["start"].astimezone(tz), e["end"].astimezone(tz), e["link"]))
    return sorted(out, key=lambda e: e.start)
