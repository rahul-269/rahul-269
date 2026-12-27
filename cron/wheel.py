"""The circles in the sky. Every ring is a year on GitHub and every mark a day; the busier the day, the longer the mark.

The sky really does turn like this: at the same hour of every night the stars have moved on by about one
degree, so a year is one full circle.

The rings are drawn dot by dot, right here. A browser has to work out the edge of every outline again each
time something moves, and a thousand of them are too much for some graphics cards. A finished picture only
has to be put in its place. It is also why a year that is over never changes again: only the ring turns.
"""

import base64
import calendar
import math
import struct
import zlib
from datetime import date

SIZES = {'desktop': (58, 148, 1.8), 'phone': (44, 124, 2.6)}  # radius of the inner and the outer ring, dots per unit
QUIET, BUSY = 0, 1
COLOURS = (255, 198, 114), (255, 241, 208)


def num(value):
    """A number the way it is written in a picture: no more digits than anyone can see."""
    text = f'{value:.2f}'.rstrip('0').rstrip('.')
    return '0' if text == '-0' else text


class Dots:
    """A square picture with 0,0 in the middle. A dot is one byte: which of two colours, and how much of it."""

    def __init__(self, reach, sharp):
        self.sharp, self.half = sharp, math.ceil(reach * sharp) + 1
        self.size = 2 * self.half
        self.dots = bytearray(self.size**2)

    def put(self, x, y, covered, colour):
        if covered <= 0:
            return
        spot = (y + self.half) * self.size + x + self.half
        before = (self.dots[spot] & 127) / 127
        if covered < before:
            colour = self.dots[spot] >> 7
        self.dots[spot] = colour << 7 | round(127 * (1 - (1 - before) * (1 - min(1, covered))))

    def line(self, radius, start, end, colour, half=0.4):
        """A thin line round the middle. Turns run from 0 to 1, clockwise from the top."""
        near = set()
        steps = math.ceil(math.tau * radius * self.sharp * 2 * (end - start))
        for n in range(steps + 1):
            a = math.tau * (start + (end - start) * n / steps) - math.pi / 2
            for off in (-1, 0, 1):
                r = radius * self.sharp + off
                near.add((math.floor(r * math.cos(a)), math.floor(r * math.sin(a))))
        for x, y in near:
            away = abs(math.hypot(x + 0.5, y + 0.5) - radius * self.sharp)
            self.put(x, y, min(1, half * self.sharp - away + 0.5), colour)

    def mark(self, radius, length, turn, colour, half=0.72):
        """A day: a little box that stands on its ring. A dot gets as much colour as the box covers of it."""
        a = math.tau * turn - math.pi / 2
        c, s = math.cos(a), math.sin(a)
        low, high, wide = radius * self.sharp, (radius + length) * self.sharp, half * self.sharp
        xs = [r * c - w * s for r in (low, high) for w in (-wide, wide)]
        ys = [r * s + w * c for r in (low, high) for w in (-wide, wide)]
        for y in range(math.floor(min(ys)) - 1, math.ceil(max(ys)) + 1):
            for x in range(math.floor(min(xs)) - 1, math.ceil(max(xs)) + 1):
                along, across = (x + 0.5) * c + (y + 0.5) * s, (y + 0.5) * c - (x + 0.5) * s
                lengthways = min(1, max(0, min(along - low, high - along) + 0.5))
                self.put(x, y, lengthways * min(1, wide - abs(across) + 0.5), colour)

    def png(self):
        def part(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))

        rows = b''.join(b'\0' + self.dots[y * self.size : (y + 1) * self.size] for y in range(self.size))
        return b'\x89PNG\r\n\x1a\n' + b''.join(
            (
                part(b'IHDR', struct.pack('>2I5B', self.size, self.size, 8, 3, 0, 0, 0)),
                part(b'PLTE', b''.join(bytes(colour) * 128 for colour in COLOURS)),
                part(b'tRNS', bytes(round(255 * n / 127) for n in range(128)) * 2),
                part(b'IDAT', zlib.compress(rows, 9)),
                part(b'IEND', b''),
            )
        )


def place(day, year, radius):
    """Where a day is on its ring. There's room for the year's name between New Year's Eve and New Year's Day."""
    length = 366 if calendar.isleap(year) else 365
    seam = 25 / (math.tau * radius)
    return seam / 2 + (1 - seam) * day / length


def ring(year, days, radius, room, today, sharp):
    """One year, with January at the top."""
    first = date(year, 1, 1)
    # The current year is still being drawn, so its line stops today.
    until = min((today - first).days + 1, 366 if calendar.isleap(year) else 365)
    dots = Dots(radius + room + 1, sharp)
    dots.line(radius, place(0, year, radius), place(until, year, radius), QUIET)
    for day in range(until):
        level = days.get(date.fromordinal(first.toordinal() + day), (0, 0))[1]
        if level:
            colour = BUSY if level > 2 else QUIET
            dots.mark(radius, room * (0.2 + 0.2 * level), place(day + 0.5, year, radius), colour)
    return dots


def rings(days, today, inner, outer):
    """The years there is something to show for, from the inside out: (year, radius, room for the marks)"""
    years = sorted({when.year for when, (count, _) in days.items() if count} | {today.year})[-9:]
    gap = min(26, (outer - inner) / max(1, len(years) - 1))
    return [(year, outer - gap * (len(years) - 1 - n), gap * 0.62) for n, year in enumerate(years)]


def wheel(days, today, inner, outer, sharp):
    """All the years round 0,0, turned until today is at the top."""
    now = -360 * place((today - date(today.year, 1, 1)).days + 0.5, today.year, outer)
    circles = ''
    for n, (year, radius, room) in enumerate(rings(days, today, inner, outer), 1):
        dots = ring(year, days, radius, room, today, sharp)
        half, whole = num(dots.half / sharp), num(dots.size / sharp)
        circles += (
            f'<g class="r r{n}"><g transform="rotate({num(now)})">'
            f'<image x="-{half}" y="-{half}" width="{whole}" height="{whole}" href="data:image/png;base64,{base64.b64encode(dots.png()).decode()}"/>'
            f'<text y="{num(2.9 - radius)}">{year}</text></g></g>'
        )
    return circles
