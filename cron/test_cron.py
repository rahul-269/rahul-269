"""python3 -m unittest discover cron"""

import contextlib
import io
import json
import math
import re
import struct
import unittest
import urllib.error
import xml.dom.minidom
import zlib
from datetime import date, timedelta
from unittest import mock

import cron
import moons
import wheel

TODAY = date(2026, 12, 26)


def busy(*days):
    return {day: (3, 2) for day in days}


class Months(unittest.TestCase):
    def test_this_month_first_then_back_in_time(self):
        months = moons.last_months({}, date(2026, 2, 3))
        self.assertEqual([m[:2] for m in months][:3], [(2026, 2), (2026, 1), (2025, 12)])
        self.assertEqual([m[3] for m in months], [28, 31, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

    def test_every_day_counts_for_its_own_month(self):
        days = busy(date(2026, 3, 9), date(2026, 3, 31), date(2025, 12, 31), date(2026, 12, 26))
        active = {m[:2]: m[2] for m in moons.last_months(days, TODAY)}
        self.assertEqual((active[2026, 3], active[2026, 12], sum(active.values())), (2, 1, 3))

    def test_a_day_without_contributions_is_not_active(self):
        self.assertEqual(sum(m[2] for m in moons.last_months({date(2026, 3, 9): (0, 0)}, TODAY)), 0)

    def test_leap_year(self):
        self.assertEqual(moons.last_months({}, date(2028, 2, 29))[0], (2028, 2, 0, 29))
        self.assertEqual(moons.last_months({}, date(2029, 1, 31))[11], (2028, 2, 0, 29))

    def test_the_number_in_the_middle_adds_up_the_moons(self):
        days = busy(*(TODAY - timedelta(days=3 * n) for n in range(300)))
        moons_say = sum(m[2] for m in moons.last_months(days, TODAY))
        shape = moons.SHAPES['desktop']
        middle = moons.figure(str(moons_say), shape['figures'], *shape['sums'][1])
        self.assertIn(middle, moons.numbers(days, 1214, 34, TODAY, shape)['digits'])

    def test_what_is_written_under_the_moon(self):
        for month, text in (
            ((17, 30, False), '17 active days'),
            ((1, 31, True), '1 active day so far'),
            ((0, 31, False), 'a quiet month'),
            ((0, 31, True), 'a quiet month so far'),
            ((30, 30, False), 'every single day'),
        ):
            self.assertEqual(moons.caption(*month), text)


class Streaks(unittest.TestCase):
    def test_longest_run(self):
        start = date(2025, 2, 24)
        self.assertEqual(moons.streak(busy(*(start + timedelta(days=i) for i in range(34)), date(2026, 1, 1))), 34)

    def test_gaps_and_missing_days_break_it(self):
        self.assertEqual(moons.streak(busy(date(2026, 1, 1), date(2026, 1, 3))), 1)
        self.assertEqual(moons.streak({}), 0)

    def test_runs_across_new_year(self):
        self.assertEqual(moons.streak(busy(date(2025, 12, 31), date(2026, 1, 1))), 2)


class Circles(unittest.TestCase):
    def test_one_ring_for_every_year_and_no_more_than_nine(self):
        for first, rings in ((2026, 1), (2022, 5), (2010, 9)):
            days = busy(*(date(year, 5, 5) for year in range(first, 2027)))
            self.assertEqual(len(wheel.rings(days, TODAY, 64, 164)), rings)
            self.assertEqual(wheel.rings(days, TODAY, 64, 164)[-1][:2], (2026, 164))

    def spots(self, year, days):
        """How many separate marks can be seen halfway up on a ring, and how many of them are bright."""
        dots = wheel.ring(year, days, 100, 20, TODAY, 2)
        seen = []
        for n in range(8000):
            a = math.tau * n / 8000 - math.pi / 2
            x, y = (math.floor(203 * f) + dots.half for f in (math.cos(a), math.sin(a)))
            seen.append(dots.dots[y * dots.size + x])
        starts = [b for a, b in zip([0, *seen], seen) if a & 127 < 40 <= b & 127]
        return len(starts), sum(b >> 7 for b in starts)

    def test_one_mark_for_every_active_day(self):
        days = {date(2026, 1, 1): (3, 2), TODAY: (1, 1), date(2026, 7, 1): (9, 4), date(2025, 6, 1): (3, 2)}
        self.assertEqual(self.spots(2026, days), (3, 1))
        self.assertEqual(self.spots(2025, days), (1, 0))
        self.assertEqual(self.spots(2024, days), (0, 0))

    def test_nothing_is_drawn_outside_the_picture(self):
        every_day = {date(2024, 1, 1) + timedelta(days=n): (9, 4) for n in range(1091)}
        for year, radius, room in wheel.rings(every_day, TODAY, 58, 148):
            dots = wheel.ring(year, every_day, radius, room, TODAY, 1.8)
            rim = dots.dots[: dots.size] + dots.dots[-dots.size :] + dots.dots[:: dots.size]
            self.assertFalse(any(rim), year)

    def test_the_picture_is_a_real_picture(self):
        dots = wheel.ring(2026, busy(TODAY), 58, 14, TODAY, 1.8)
        png = dots.png()
        self.assertEqual(png[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('>2I', png[16:24]), (dots.size, dots.size))
        at, kinds, data = 8, [], b''
        while at < len(png):
            length = struct.unpack('>I', png[at : at + 4])[0]
            kind, body = png[at + 4 : at + 8], png[at + 8 : at + 8 + length]
            self.assertEqual(struct.unpack('>I', png[at + 8 + length : at + 12 + length])[0], zlib.crc32(kind + body))
            kinds.append(kind)
            data += body if kind == b'IDAT' else b''
            at += 12 + length
        self.assertEqual(kinds, [b'IHDR', b'PLTE', b'tRNS', b'IDAT', b'IEND'])
        self.assertEqual(len(zlib.decompress(data)), dots.size * (dots.size + 1))

    def test_a_year_that_is_over_never_changes_again(self):
        days = cron.sample(TODAY)[0]
        pictures = [
            re.findall(r'base64,([^"]+)', wheel.wheel(days, today, *wheel.SIZES['desktop']))
            for today in (TODAY, TODAY + timedelta(days=3))
        ]
        self.assertEqual(pictures[0][:-1], pictures[1][:-1])

    def test_today_is_at_the_top(self):
        for today in (TODAY, date(2027, 1, 1), date(2028, 2, 29)):
            turn = float(re.search(r'rotate\(([-\d.]+)\)', wheel.wheel(busy(today), today, 58, 148, 1))[1])
            day = (today - date(today.year, 1, 1)).days
            self.assertAlmostEqual(turn, -360 * wheel.place(day + 0.5, today.year, 148), 1)


class Pictures(unittest.TestCase):
    def check(self, days, year, today):
        pictures = cron.paint(days, year, today)
        self.assertEqual(len(pictures), 12)
        for name, svg in pictures.items():
            xml.dom.minidom.parseString(svg)
            text = re.sub(r'base64,[^")]+', '', svg)
            self.assertNotRegex(re.sub(r'xmlns="[^"]+"', '', text), r'https?://', f'{name} must not load anything')
            self.assertNotRegex(text.replace('Narayan', ''), r'\b(nan|inf|None)\b')
        return pictures

    def test_any_day_of_any_month(self):
        for today in (TODAY, date(2027, 1, 1), date(2027, 2, 28), date(2028, 2, 29), date(2027, 3, 31)):
            self.check(*cron.sample(today), today)

    def test_nothing_at_all(self):
        self.assertIn('a quiet month', self.check({}, 0, TODAY)['moons-desktop-dark.svg'])

    def test_very_large_numbers(self):
        self.check({date(2020, 1, 1): (987_654, 4)}, 123_456, TODAY)

    def test_only_the_marked_parts_change(self):
        cut = lambda svg: re.sub(r'<!--(\w+)-->.*?<!--/\1-->', '', svg, flags=re.DOTALL)
        for name, svg in cron.paint(*cron.sample(TODAY), TODAY).items():
            self.assertEqual(cut(svg), cut((cron.ASSETS / name).read_text()), name)

    def test_same_day_same_picture(self):
        self.assertEqual(cron.paint(*cron.sample(TODAY), TODAY), cron.paint(*cron.sample(TODAY), TODAY))

    def test_there_are_no_outlines(self):
        for name, svg in cron.paint(*cron.sample(TODAY), TODAY).items():
            self.assertIsNone(re.search(r'<(path|polygon|polyline|ellipse|line)\b', svg), name)

    def test_a_missing_mark_stops_everything(self):
        with self.assertRaises(SystemExit):
            cron.fill('<svg><!--wheel--></svg>', {'wheel': ''})


class GitHub(unittest.TestCase):
    def answer(self, *bodies):
        replies = [
            b if isinstance(b, Exception) else contextlib.nullcontext(io.StringIO(json.dumps(b))) for b in bodies
        ]
        return mock.patch.multiple(cron.urllib.request, urlopen=mock.Mock(side_effect=replies))

    def setUp(self):
        for patch in (mock.patch.dict('os.environ', GITHUB_TOKEN='x'), mock.patch.object(cron.time, 'sleep')):
            patch.start()
            self.addCleanup(patch.stop)

    def test_reads_the_calendar(self):
        total = {'contributionYears': [2026], 'contributionCalendar': {'totalContributions': 1214}}
        week = [
            {'date': '2026-12-25', 'contributionCount': 4, 'contributionLevel': 'SECOND_QUARTILE'},
            {'date': '2026-12-26', 'contributionCount': 0, 'contributionLevel': 'NONE'},
            {'date': '2026-12-27', 'contributionCount': 0, 'contributionLevel': 'NONE'},
        ]
        year = {'contributionCalendar': {'weeks': [{'contributionDays': week}]}}
        with self.answer({'data': {'user': {'contributionsCollection': total}}}, {'data': {'user': {'y2026': year}}}):
            days, past = cron.fetch('rahul-269', TODAY)
        self.assertEqual((days, past), ({date(2026, 12, 25): (4, 2), TODAY: (0, 0)}, 1214))

    def test_a_short_outage_is_retried(self):
        with self.answer(urllib.error.URLError('down'), {'data': 'ok'}):
            self.assertEqual(cron.ask('{}'), 'ok')

    def test_a_long_outage_ends_quietly_and_a_refusal_does_not(self):
        with (
            self.answer(*[urllib.error.URLError('down')] * 4),
            contextlib.redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as quiet,
        ):
            cron.ask('{}')
        with self.answer(urllib.error.HTTPError('', 401, 'no', {}, None)), self.assertRaises(SystemExit) as loud:
            cron.ask('{}')
        self.assertEqual(quiet.exception.code, 0)
        self.assertTrue(loud.exception.code)


if __name__ == '__main__':
    unittest.main()
