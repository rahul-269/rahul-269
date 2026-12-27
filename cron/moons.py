"""The clock in the clouds. Its twelve hours are the last twelve months, and every hour carries a moon: new
if nothing happened that month, full if something happened every single day.

The 32 looks of a moon lie side by side in one picture, eight in a row, and one step is one day out of 31.
The digits come out of such a picture as well. Nothing here is an outline: a graphics card can shift finished
pictures around all day long, while it struggles with hundreds of outlines.
"""

import calendar
import math
from datetime import date

from wheel import num

FRAME, ROW = 104, 8  # width of one moon in the picture with all its looks, and how many are in a row
STEP = 2.75  # seconds until the next month comes to the front
# How wide each digit is, in hundredths of its size. In the picture with all of them each one has a box to itself.
DIGITS = {
    '0': 65.7,
    '1': 32.6,
    '2': 50.4,
    '3': 53.4,
    '4': 60.1,
    '5': 54.7,
    '6': 62.2,
    '7': 50.5,
    '8': 62,
    '9': 62.2,
    ',': 22,
}
WIDE, HIGH, LEFT, BASE = 84, 110, 9, 85  # the box, and where in it a digit begins and stands

# Sizes on the picture. c is the middle of the clock, rx and ry its radius seen at an angle.
SHAPES = {
    'desktop': {
        'W': 846, 'H': 562, 'ink': 560, 'c': (423, 308), 'rx': 318, 'ry': 112, 'far': 0.56, 'moon': 88, 'lift': 58, 'names': 356, 'letters': 38,
        'cap': (423, 464, 17), 'figures': 46, 'wrap': False, 'sums': [(141, 44), (423, 44), (705, 44)], 'low': 92, 'cron': 0.94, 'feet': 8,
    },
    'phone': {
        'W': 358, 'H': 522, 'ink': 520, 'c': (179, 316), 'rx': 140, 'ry': 76, 'far': 0.60, 'moon': 44, 'lift': 32, 'names': 160, 'letters': 19,
        'cap': (176, 422, 13), 'figures': 31, 'wrap': True, 'sums': [(60, 34), (179, 34), (298, 34)], 'low': 84, 'cron': 0.70, 'feet': 5,
    },
}  # fmt: skip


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
    """The names of the months go round with the moons."""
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


def figure(text, size, x, y):
    """A number in the lettering of the name, centred on x. All the edges come first, so none covers a digit."""
    k = size / 100
    edges = digits = ''
    at = x - sum(DIGITS[c] for c in text) * k / 2
    for c in text:
        column = list(DIGITS).index(c) * WIDE
        box = f'<svg x="{num(at - LEFT * k)}" y="{num(y - BASE * k)}" width="{num(WIDE * k)}" height="{num(HIGH * k)}" viewBox="{column} {{}} {WIDE} {HIGH}"><use href="#dg"/></svg>'
        edges += box.format(0)
        digits += box.format(HIGH)
        at += DIGITS[c] * k
    return edges + digits


def lines(words, x, y, wrap):
    """A label in one line, or one line for each part where there's little room."""
    rows = words if wrap else [' '.join(words)]
    return ''.join(f'<text x="{num(x)}" y="{num(y + 17 * n)}">{row}</text>' for n, row in enumerate(rows))


def draw(days, today, shape):
    """The parts of the moving picture that change every night, by name."""
    months = last_months(days, today)
    far = near = captions = ''
    for hour, (_, month, active, length) in enumerate(months):
        full = active / length
        look = 31 if active >= length else round(31 * full)
        x, y, size = place(hour, shape)
        wait = f'animation-delay:-{(12 - hour) % 12 * STEP:g}s'
        half = shape['moon'] / 2
        moon = (
            f'<use href="#ha" transform="scale({num(shape["moon"] * 0.95)})" opacity="{0.12 + 0.75 * full:.2f}"/>'
            f'<svg x="-{half:g}" y="-{half:g}" width="{shape["moon"]:g}" height="{shape["moon"]:g}" viewBox="{look % ROW * FRAME} {look // ROW * FRAME} {FRAME} {FRAME}"><use href="#ms"/></svg>'
        )
        at = f'transform:translate({num(x)}px,{num(y)}px) scale({size:.3f})'
        for front in (False, True):
            shown = (math.cos(math.tau * hour / 12) > -0.01) == front
            body = f'<g class="{"nr" if front else "fr"}" style="visibility:{"visible" if shown else "hidden"};{wait}"><g class="or" style="{at};{wait}"><g transform="translate(0 -{shape["lift"]:g})">{moon}</g></g></g>'
            if front:
                near += body
            else:
                far += body
        text = caption(active, length, running=hour == 0 and today.day < length)
        captions += f'<text class="ca" style="visibility:{"visible" if hour == 0 else "hidden"};{wait}">{calendar.month_name[month]}: {text}</text>'
    # The names of the months stand round a circle that only has to be turned until this month is in front.
    names = f'<use href="#nm" transform="rotate({-30 * today.month})"/>'
    return {'names': names, 'far': far, 'near': near, 'captions': captions}


def numbers(days, year, run, today, shape):
    """The three numbers. year: contributions in the past year. run: the longest streak."""
    active = sum(month[2] for month in last_months(days, today))
    labels = [
        ('contributions', 'in the last year'),
        ('active days', 'in twelve moons'),
        ('days in a row,', 'my longest streak'),
    ]
    places = list(zip((year, active, run), labels, shape['sums']))
    return {
        'digits': ''.join(figure(f'{n:,}', shape['figures'], x, y) for n, _, (x, y) in places),
        'labels': ''.join(lines(label, x, y + shape['figures'] * 0.62, shape['wrap']) for _, label, (x, y) in places),
    }
