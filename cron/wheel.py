"""The circles in the sky. Every ring is a year on GitHub and every mark a day; the busier the day, the longer the mark.

The sky really does turn like this: at the same hour of every night the stars have moved on by about one
degree, so a year is one full circle.
"""

import calendar
import json
import math
import pathlib
from datetime import date

SIGNS = json.loads((pathlib.Path(__file__).parent / 'signs.json').read_text())
GOLD = {1: ('#ffb95e', 0.8), 2: ('#ffcd80', 0.92), 3: ('#ffe3ac', 1), 4: ('#fffaea', 1)}
SIZES = {'desktop': (58, 148), 'phone': (44, 124)}  # radius of the innermost and the outermost ring
RUNES = ['{', '}', '=>', ';', '//', '&&', '[', ']', '<>', '||', '#', '(', ')', '!=', '::', '*', '0x', '~', '+']


def num(value):
    return (
        f'{value:.1f}'.rstrip('0').rstrip('.').replace('-0', '0')
        if abs(value) < 0.05
        else f'{value:.1f}'.rstrip('0').rstrip('.')
    )


def at(radius, turn):
    """A point on a circle. turn runs from 0 to 1, clockwise from the top."""
    a = math.tau * turn - math.pi / 2
    return f'{num(radius * math.cos(a))} {num(radius * math.sin(a))}'


def arc(radius, start, end):
    if end - start > 0.9999:
        return f'M{at(radius, 0)}A{num(radius)} {num(radius)} 0 1 1 {at(radius, 0.5)}A{num(radius)} {num(radius)} 0 1 1 {at(radius, 0)}'
    return f'M{at(radius, start)}A{num(radius)} {num(radius)} 0 {int(end - start > 0.5)} 1 {at(radius, end)}'


def circle(year, days, radius, room, today):
    """One year. The current one is still being drawn, so its line stops today."""
    length = 366 if calendar.isleap(year) else 365
    until = (today - date(year, 1, 1)).days + 1 if year == today.year else length
    marks = {level: '' for level in GOLD}
    seam = 25 / (math.tau * radius)  # room for the year's name

    def place(n):
        return seam / 2 + (1 - seam) * n / length

    for n in range(until):
        level = days.get(date.fromordinal(date(year, 1, 1).toordinal() + n), (0, 0))[1]
        if level:
            turn = place(n + 0.5)
            marks[level] += f'M{at(radius, turn)}L{at(radius + room * (0.2 + 0.2 * level), turn)}'
    line = (
        f'<path d="{arc(radius, place(0), place(until))}" stroke="#ffd89a" stroke-width=".8" stroke-opacity=".75"/>'
    )
    soft = ''.join(
        f'<path d="{d}" stroke="#ffa53c" stroke-width="4.2" stroke-opacity=".16"/>'
        for l, d in marks.items()
        if d and l > 2
    )
    name = ''.join(
        f'<path transform="rotate({num((m - 1.5) * 330 / radius)}) translate(0 {num(2.9 - radius)}) scale(.082)" d="{SIGNS["runes"][c]}"/>'
        for m, c in enumerate(str(year))
    )
    return f'{line}<g fill="#ffdca3">{name}</g>{soft}' + ''.join(
        f'<path d="{d}" stroke="{GOLD[level][0]}" stroke-width="1.45" stroke-opacity="{GOLD[level][1]}"/>'
        for level, d in marks.items()
        if d
    )


def signs(words, radius, size):
    """Signs that follow a circle."""
    path, k = '', size / 100
    for n, word in enumerate(words):
        a = 360 * n / len(words)
        path += f'<g transform="rotate({num(a)}) translate(0 {num(-radius)}) scale({k:g})">'
        for m, c in enumerate(word):
            path += f'<path transform="translate({num((m - (len(word) - 1) / 2) * 60)})" d="{SIGNS["runes"][c]}"/>'
        path += '</g>'
    return f'<g fill="#ffd89a" fill-opacity=".8">{path}</g>'


def star(points, skip, radius):
    return 'M' + 'L'.join(at(radius, n * skip / points) for n in range(points)) + 'z'


def wheel(days, today, inner, outer):
    """The whole spell, drawn round 0,0. The styles r0, r1 ... unfold the rings, x and y turn them."""
    years = sorted({when.year for when, (count, _) in days.items() if count} | {today.year})[-9:]
    gap = min(26, (outer - inner) / max(1, len(years) - 1))
    first = outer - gap * (len(years) - 1)
    turn = -360 * ((today - date(today.year, 1, 1)).days + 0.5) / 365
    rings = ''.join(
        f'<g class="r r{n}"><g transform="rotate({num(turn)})">{circle(year, days, first + gap * n, gap * 0.62, today)}</g></g>'
        for n, year in enumerate(years)
    )
    spark = first + gap * (len(years) - 1)
    heart = min(first - 12, 56)
    core = (
        f'<g class="r r0"><g class="y" fill="none"><path d="{arc(heart, 0, 1)}{arc(heart - 4, 0, 1)}" stroke="#ffd89a" stroke-width=".7" stroke-opacity=".8"/>'
        f'<path d="{star(12, 5, heart - 4)}" stroke="#ffc26a" stroke-width=".6" stroke-opacity=".55"/></g></g>'
    )
    rim = f'<g class="r r{len(years)}"><g class="y">{signs(RUNES, outer + 17, 11.5)}</g></g>'
    now = f'<g class="r r{len(years) - 1}"><circle class="n" cy="{num(-spark)}" r="9" fill="url(#o)"/></g>'
    return f'{core}<g class="x" fill="none">{rings}{now}</g>{rim}'
