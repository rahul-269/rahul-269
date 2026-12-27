"""Cron is the small wizard with a clock for a face, and this is what he does every night: he counts the day,
turns the circles in the sky and fills the moons.

    GITHUB_TOKEN=... python3 cron/cron.py rahul-269
    python3 cron/cron.py --sample        made-up numbers, to look at the pictures

Standard library only. The pictures in assets/ are finished. The parts that change are marked like this:
<!--wheel--> ... <!--/wheel-->, and only what is between the marks is drawn again. wheel.py draws the
circles, moons.py the clock of moons.
"""

import json
import os
import pathlib
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta

import moons
import wheel

ASSETS = pathlib.Path(__file__).parent.parent / 'assets'
LEVELS = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}


# ---- numbers


def ask(query, tries=4):
    """One question to GitHub's API. A bad night on their side shouldn't turn into an email on yours."""
    request = urllib.request.Request(
        'https://api.github.com/graphql',
        json.dumps({'query': query}).encode(),
        {'Authorization': f'Bearer {os.environ["GITHUB_TOKEN"]}', 'User-Agent': 'profile-readme'},
    )
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                answer = json.load(response)
            if answer.get('errors'):
                raise SystemExit(f'GitHub did not like the question: {answer["errors"]}')
            return answer['data']
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429:
                raise SystemExit(f'GitHub said no: {error}')
        except (OSError, ValueError):
            pass
        time.sleep(5 * 3**attempt)
    print("GitHub is not answering tonight, so yesterday's pictures stay.")
    raise SystemExit(0)


def fetch(login, today):
    """Every day so far as {date: (contributions, level)}, and GitHub's own count for the past year."""
    user = f'user(login:{json.dumps(login)})'
    first = ask(
        f'{{{user}{{contributionsCollection{{contributionYears contributionCalendar{{totalContributions}}}}}}}}'
    )['user']['contributionsCollection']
    years = sorted(set(first['contributionYears']) | {today.year, (today - timedelta(days=365)).year})
    calendar = 'contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}'
    parts = ' '.join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{{calendar}}}'
        for y in years
    )
    days = {}
    for year in ask(f'{{{user}{{{parts}}}}}')['user'].values():
        for week in year['contributionCalendar']['weeks']:
            for day in week['contributionDays']:
                when = date.fromisoformat(day['date'])
                if when <= today:
                    days[when] = day['contributionCount'], LEVELS[day['contributionLevel']]
    return days, first['contributionCalendar']['totalContributions']


def sample(today):
    r, days = random.Random(12), {}
    for back in range(1700):
        when = today - timedelta(days=back)
        busy = r.random() > (0.8 if when.weekday() > 4 else 0.2 + 0.2 * (when.month % 3))
        days[when] = (r.randint(1, 14), r.randint(1, 4)) if busy else (0, 0)
    return days, sum(count for when, (count, _) in days.items() if (today - when).days < 365)


# ---- pictures


def fill(svg, parts):
    """Puts new parts between their marks and leaves everything else as it is."""
    for name, new in parts.items():
        start, end = f'<!--{name}-->', f'<!--/{name}-->'
        if svg.count(start) != 1 or svg.count(end) != 1:
            raise SystemExit(f'The marks for "{name}" are missing.')
        svg = svg[: svg.index(start) + len(start)] + new + svg[svg.index(end) :]
    return svg


def paint(days, year, today):
    run = moons.streak(days)
    pictures = {}
    for size in ('desktop', 'phone'):
        changes = {
            'hero': {'wheel': wheel.wheel(days, today, *wheel.SIZES[size])},
            'moons': moons.draw(days, today, moons.SHAPES[size]),
            'numbers': moons.numbers(days, year, run, today, moons.SHAPES[size]),
        }
        for scene, parts in changes.items():
            for theme in ('dark', 'light'):
                name = f'{scene}-{size}-{theme}.svg'
                pictures[name] = fill((ASSETS / name).read_text(), parts)
    return pictures


if __name__ == '__main__':
    now = datetime.now(UTC).date()
    pictures = paint(*(sample(now) if '--sample' in sys.argv else fetch(sys.argv[1], now)), now)
    # Nothing is written until everything has been drawn.
    for name, svg in pictures.items():
        (ASSETS / name).write_text(svg)
    print(f'The sky is up to date for {now:%-d %B %Y}.')
