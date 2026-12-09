#!/usr/bin/env python3
"""Example setup: today's agenda in the notes card and a ring for the next event in the pomodoro card.

    python3 example.py                      # made-up events, to try it out
    python3 example.py https://…/basic.ics  # your calendar's private .ics link

Then put `@import url("http://127.0.0.1:7788/bonjourr.css");` in Bonjourr's custom CSS.
"""
import sys

from calendars import IcsCalendar, demo
from engine import Engine
from widgets.agenda import Agenda
from widgets.next_event import NextEvent

events = IcsCalendar(sys.argv[1]) if len(sys.argv) > 1 else demo

Engine([
    Agenda(events),
    NextEvent(events, note=lambda e: "Click the ring to join the call" if e.link else None),
]).serve()
