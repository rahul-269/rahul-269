"""The clock in the clouds. Its twelve hours are the last twelve months, and every hour carries a moon: new
if nothing happened that month, full if something happened every single day.

One frame of the moon's film strip is one day out of 31.
"""

import calendar
import json
import math
import pathlib
from datetime import date

SIGNS = json.loads((pathlib.Path(__file__).parent / 'signs.json').read_text())
FRAME = 104  # width of one moon in the film strip
STEP = 2.75  # seconds until the next month comes to the front

# Sizes on the picture. c is the middle of the clock, rx and ry its radius seen at an angle.
SHAPES = {
    'desktop': {
        'W': 846, 'H': 668, 'ink': 560, 'c': (423, 308), 'rx': 318, 'ry': 112, 'far': 0.56, 'moon': 88, 'lift': 58, 'names': 356, 'letters': 38,
        'cap': (423, 464, 17), 'figures': 46, 'wrap': False, 'sums': [(141, 606), (423, 606), (705, 606)], 'cron': 0.94, 'feet': 8,
    },
    'phone': {
        'W': 358, 'H': 622, 'ink': 520, 'c': (179, 316), 'rx': 140, 'ry': 76, 'far': 0.60, 'moon': 44, 'lift': 32, 'names': 160, 'letters': 19,
        'cap': (176, 427, 13), 'figures': 31, 'wrap': True, 'sums': [(60, 562), (179, 562), (298, 562)], 'cron': 0.70, 'feet': 5,
    },
}  # fmt: skip


def num(value):
    text = f'{value:.1f}'.rstrip('0').rstrip('.')
    return '0' if text in ('-0', '') else text


def place(hour, shape):
    """Where an hour of the clock is on the picture, and how big things look there. Hour 0 is in front."""
    a = math.tau * hour / 12
    depth = (1 + math.cos(a)) / 2
    return shape['rx'] * math.sin(a), shape['ry'] * math.cos(a), shape['far'] + (1 - shape['far']) * depth


def orbit(shape):
    """The way a moon goes round, as keyframes: wait, move on by an hour, wait again."""
    frames = []
    for hour in range(12):
        for part in [0, 0.62] + [0.62 + 0.38 * k / 8 for k in range(1, 8)]:
            t = max(0, (part - 0.62) / 0.38)
            x, y, size = place(-hour - t * t * (3 - 2 * t), shape)
            frames.append(
                f'{(hour + part) / 12 * 100:.2f}%{{transform:translate({num(x)}px,{num(y)}px) scale({size:.3f})}}'
            )
    x, y, size = place(0, shape)
    return ''.join(frames) + f'to{{transform:translate({num(x)}px,{num(y)}px) scale({size:.3f})}}'


def turning():
    """The same for the clock itself."""
    frames = []
    for hour in range(12):
        for part in [0, 0.62] + [0.62 + 0.38 * k / 8 for k in range(1, 8)]:
            t = max(0, (part - 0.62) / 0.38)
            frames.append(
                f'{(hour + part) / 12 * 100:.2f}%{{transform:rotate({num(30 * (hour + t * t * (3 - 2 * t)))}deg)}}'
            )
    return ''.join(frames) + 'to{transform:rotate(360deg)}'


def last_months(days, today):
    """(year, month, active days, days in it) twelve times, this month first and then back in time."""
    months = []
    for back in range(12):
        year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
        length = calendar.monthrange(year, month + 1)[1]
        until = today.day if back == 0 else length
        active = sum(days.get(date(year, month + 1, day), (0, 0))[0] > 0 for day in range(1, until + 1))
        months.append((year, month + 1, active, length))
    return months


def streak(days):
    """The longest run of days in a row."""
    best = run = 0
    previous = None
    for when in sorted(days):
        if days[when][0]:
            run = run + 1 if previous and (when - previous).days == 1 else 1
            previous, best = when, max(best, run)
    return best


def caption(active, length, running):
    """What is written under the moon in front."""
    if active == length:
        return 'every single day'
    so_far = ' so far' if running else ''
    if not active:
        return f'a quiet month{so_far}'
    return f'{active} active day{"" if active == 1 else "s"}{so_far}'


def word(parts, size, x=0, y=0):
    """Outlined letters. parts is [(x, path)] at size 100."""
    letters = ''.join(f'<path transform="translate({num(dx)})" d="{d}"/>' for dx, d in parts)
    return f'<g transform="translate({num(x)} {num(y)}) scale({size / 100:g})">{letters}</g>'


def figure(text, size, x, y):
    """A number in the lettering of the name, centred on x."""
    parts, width = [], 0
    for c in text:
        parts.append((width, SIGNS['digits'][c][0]))
        width += SIGNS['digits'][c][1]
    return word(parts, size, x - width * size / 200, y)


def lines(words, x, y, wrap):
    """A label in one line, or one line for each part where there's little room."""
    rows = words if wrap else [' '.join(words)]
    return ''.join(f'<text x="{num(x)}" y="{num(y + 17 * n)}">{row}</text>' for n, row in enumerate(rows))


def draw(days, year, run, today, shape):
    """The parts that change every night, by name. year: contributions in the past year. run: the longest streak."""
    months = last_months(days, today)
    numbers = year, sum(active for _, _, active, _ in months), run
    far = near = names = lights = captions = ''
    for hour, (_, month, active, length) in enumerate(months):
        full = active / length
        phase = 31 if active >= length else round(31 * full)
        x, y, size = place(hour, shape)
        wait = f'animation-delay:-{(12 - hour) % 12 * STEP:g}s'
        moon = (
            f'<circle r="{shape["moon"] * 0.95:g}" fill="url(#ha)" fill-opacity="{0.12 + 0.75 * full:.2f}"/>'
            f'<svg x="-{shape["moon"] / 2:g}" y="-{shape["moon"] / 2:g}" width="{shape["moon"]:g}" height="{shape["moon"]:g}" viewBox="0 0 {FRAME} {FRAME}">'
            f'<g class="wx" style="--x:-{phase * FRAME}px;animation-timing-function:steps({max(1, phase)});animation-delay:{0.6 + hour * 0.12:.2f}s"><use href="#ms"/></g></svg>'
        )
        at = f'transform:translate({num(x)}px,{num(y)}px) scale({size:.3f})'
        for front in (False, True):
            shown = (math.cos(math.tau * hour / 12) > -0.01) == front
            body = f'<g class="or" style="{at};{wait}"><g class="{"nr" if front else "fr"}" style="visibility:{"visible" if shown else "hidden"};{wait}"><g transform="translate(0 -{shape["lift"]:g})">{moon}</g></g></g>'
            if front:
                near += body
            else:
                far += body
        a = math.tau * hour / 12
        name = calendar.month_abbr[month]
        names += f'<g transform="rotate({-30 * hour}) translate(0 {shape["names"]:g})">{word(SIGNS["months"][name], shape["letters"])}</g>'
        lights += f'<circle cx="{num(shape["rx"] * math.sin(a))}" cy="{num(shape["rx"] * math.cos(a))}" r="{shape["moon"] * 0.9:g}" fill="url(#ha)" fill-opacity="{0.1 + 0.6 * full:.2f}"/>'
        text = caption(active, length, running=hour == 0 and today.day < length)
        captions += f'<g class="ca" style="opacity:{int(hour == 0)};{wait}"><text>{calendar.month_name[month]}: {text}</text></g>'
    labels = [
        ('contributions', 'in the last year'),
        ('active days', 'in twelve moons'),
        ('days in a row,', 'my longest streak'),
    ]
    sums = ''.join(
        f'<g>{figure(f"{n:,}", shape["figures"], x, y)}</g>{lines(label, x, y + shape["figures"] * 0.62, shape["wrap"])}'
        for n, label, (x, y) in zip(numbers, labels, shape['sums'])
    )
    return {'names': names, 'lights': lights, 'far': far, 'near': near, 'captions': captions, 'sums': sums}
