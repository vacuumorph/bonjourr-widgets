import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import calendars  # noqa: E402

SP = ZoneInfo("America/Sao_Paulo")

ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:weekly
DTSTART;TZID=America/Sao_Paulo:20261201T090000
DTEND;TZID=America/Sao_Paulo:20261201T093000
RRULE:FREQ=WEEKLY;BYDAY=TU,TH
EXDATE;TZID=America/Sao_Paulo:20261210T090000
SUMMARY:Standup\\, team
DESCRIPTION:Join: https://meet.google.com/abc-defg-hij
END:VEVENT
BEGIN:VEVENT
UID:weekly
RECURRENCE-ID;TZID=America/Sao_Paulo:20261215T090000
DTSTART;TZID=America/Sao_Paulo:20261215T110000
DTEND;TZID=America/Sao_Paulo:20261215T113000
SUMMARY:Standup (moved)
END:VEVENT
BEGIN:VEVENT
UID:once
DTSTART:20261208T170000Z
DURATION:PT1H
SUMMARY:Review
URL:https://example.com/review
END:VEVENT
BEGIN:VEVENT
UID:allday
DTSTART;VALUE=DATE:20261208
SUMMARY:Holiday
END:VEVENT
BEGIN:VEVENT
UID:gone
DTSTART:20261208T190000Z
DTEND:20261208T200000Z
STATUS:CANCELLED
SUMMARY:Cancelled
END:VEVENT
BEGIN:VEVENT
UID:daily3
DTSTART;TZID=America/Sao_Paulo:20261207T200000
DTEND;TZID=America/Sao_Paulo:20261207T203000
RRULE:FREQ=DAILY;COUNT=3
SUMMARY:Course
END:VEVENT
END:VCALENDAR
"""


def day(y, m, d):
    with mock.patch.object(calendars, "local_tz", return_value=SP):
        return [(e.title, e.start.strftime("%H:%M"), e.link) for e in calendars.events_on(calendars.parse(ICS), dt.date(y, m, d))]


class EventsOn(unittest.TestCase):
    def test_single_repeat_utc_and_duration(self):
        self.assertEqual(day(2026, 12, 8), [
            ("Standup, team", "09:00", "https://meet.google.com/abc-defg-hij"),
            ("Review", "14:00", "https://example.com/review"),
            ("Course", "20:00", ""),
        ])

    def test_exdate_skips_an_occurrence(self):
        self.assertNotIn("Standup, team", [t for t, *_ in day(2026, 12, 10)])

    def test_moved_occurrence_replaces_the_original(self):
        self.assertEqual([(t, s) for t, s, _ in day(2026, 12, 15)], [("Standup (moved)", "11:00")])

    def test_weekly_byday(self):
        self.assertEqual(day(2026, 12, 11), [])  # Friday
        self.assertEqual([t for t, *_ in day(2026, 12, 17)], ["Standup, team"])  # Thursday

    def test_count_limits_repeats(self):
        self.assertIn("Course", [t for t, *_ in day(2026, 12, 9)])
        self.assertNotIn("Course", [t for t, *_ in day(2026, 12, 10)])


if __name__ == "__main__":
    unittest.main()
