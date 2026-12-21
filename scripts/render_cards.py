#!/usr/bin/env python3
"""Render the animated SVG cards used in README.md. Standard library only.

  GITHUB_TOKEN=... python3 scripts/render_cards.py    fetch contributions and render
  python3 scripts/render_cards.py --data cal.json     render from a saved API response
  STATIC=1 python3 scripts/render_cards.py ...        render end states only (screenshots)
  python3 scripts/render_cards.py --check             self-test
"""
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

LOGIN = "254binaryninja"
OUT = Path(__file__).resolve().parent.parent / "assets" / "cards"
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

STILL = ".a{animation:none!important}"
STYLE = """
text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.t{font-weight:600;fill:#e6edf3}
.s{fill:#7d8590}
.bar{transform-box:fill-box;transform-origin:bottom;animation:grow .7s cubic-bezier(.2,.8,.2,1) backwards}
.in{animation:in .4s ease-out backwards}
.f{opacity:0;animation:frame .06s steps(1)}
@keyframes grow{from{transform:scaleY(0)}}
@keyframes in{from{opacity:0}}
@keyframes frame{from,to{opacity:1}}
"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "readme-cards"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def parse(payload):
    """Return (total, [(date, count), ...]) oldest first, or exit if there is no data."""
    try:
        cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        days = sorted(
            (date.fromisoformat(d["date"]), d["contributionCount"])
            for w in cal["weeks"] for d in w["contributionDays"]
        )
    except (KeyError, TypeError):
        sys.exit(f"unexpected API response: {str(payload)[:300]}")
    if not days or not cal["totalContributions"]:
        sys.exit("no contribution data; keeping existing cards")
    return cal["totalContributions"], days


def streaks(days):
    """Return (current, longest). A zero today does not end the current streak."""
    longest = run = before_today = 0
    for _, n in days:
        before_today = run
        run = run + 1 if n else 0
        longest = max(longest, run)
    return run or before_today, longest


def months(days):
    """Return [((year, month), count), ...] for the latest 12 calendar months."""
    y, m = days[-1][0].year, days[-1][0].month
    keys = [divmod(y * 12 + m - 1 - i, 12) for i in range(11, -1, -1)]
    totals = {(yy, mm + 1): 0 for yy, mm in keys}
    for d, n in days:
        if (d.year, d.month) in totals:
            totals[d.year, d.month] += n
    return list(totals.items())


def svg(w, h, label, body):
    still = STILL if os.environ.get("STATIC") else f"@media (prefers-reduced-motion:reduce){{{STILL}}}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{label}">\n<style>{STYLE}{still}\n</style>\n'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="#0d1117" stroke="#30363d"/>\n'
        + "\n".join(body) + "\n</svg>\n"
    )


def text(x, y, size, cls, content, anchor="start", extra=""):
    return f'<text class="{cls}" x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}"{extra}>{content}</text>'


def tile(frames, final, label, color, delay):
    """A number that steps through frames once, then rests on final."""
    style = ' style="fill:{};animation-delay:{:.2f}s"'
    body = [
        text(140, 68, 52, "t a f", v, "middle", style.format(color, delay + i * 0.06))
        for i, v in enumerate(frames)
    ]
    end = delay + len(frames) * 0.06
    body.append(text(140, 68, 52, "t a in", final, "middle",
                     f' style="fill:{color};animation-duration:.01s;animation-delay:{end:.2f}s"'))
    body.append(text(140, 104, 20, "s", label, "middle"))
    return svg(280, 130, f"{final} {label}", body)


def activity(total, days):
    current, longest = streaks(days)
    busy_day, busy = max(days, key=lambda d: d[1])
    by_month = months(days)
    best = max(n for _, n in by_month) or 1

    body = [f'<circle cx="{x}" cy="20" r="5" fill="{c}"/>'
            for x, c in ((22, "#ff5f56"), (40, "#ffbd2e"), (58, "#27c93f"))]
    body.append(text(440, 24, 11, "s", "~/arnold — contributions, last 12 months", "middle"))
    body.append('<line x1="0" y1="38" x2="880" y2="38" stroke="#21262d"/>')

    plural = lambda n: f"{n} day" + ("" if n == 1 else "s")
    stats = (
        (f"{total:,}", "in the last year"),
        (plural(current), "current streak"),
        (plural(longest), "longest streak"),
        (f"{busy}", f"busiest day, {busy_day:%b} {busy_day.day}"),
    )
    for i, (value, label) in enumerate(stats):
        x, extra = 40 + i * 210, f' style="animation-delay:{i * 0.12:.2f}s"'
        body.append(text(x, 80, 26, "t a in", value, extra=extra))
        body.append(text(x, 102, 13, "s", label))

    base, tall, step = 270, 120, 800 / 12
    for i, ((year, month), n) in enumerate(by_month):
        h = max(2, tall * n / best)
        x, mid = 40 + i * step + 8, 40 + (i + 0.5) * step
        top, last = n == best, i == 11
        delay = 0.3 + i * 0.08
        color = "#39d353" if top else "#1f6feb"
        faint = ' opacity=".55"' if last else ""
        # The current month is incomplete, so it is drawn fainter.
        body.append(
            f'<rect class="a bar" x="{x:.1f}" y="{base - h:.1f}" width="{step - 16:.1f}" height="{h:.1f}" rx="3" '
            f'fill="{color}"{faint} style="animation-delay:{delay:.2f}s"/>'
        )
        body.append(text(f"{mid:.1f}", f"{base - h - 8:.1f}", 12, "t a in" if top else "s a in", n, "middle",
                         f' style="animation-delay:{delay + 0.5:.2f}s"'))
        body.append(text(f"{mid:.1f}", base + 20, 12, "s", f"{date(year, month, 1):%b}", "middle"))
    body.append(f'<line x1="40" y1="{base}" x2="840" y2="{base}" stroke="#30363d"/>')
    return svg(880, 310, f"{total:,} GitHub contributions in the last year, shown by month", body)


def render(total, days):
    return {
        "users.svg": tile([f"{n}K" for n in range(50, 1000, 50)], "1M+", "users", "#39d353", 0),
        "products.svg": tile([str(n) for n in range(6) for _ in range(3)], "6", "live products", "#58a6ff", 0.15),
        "students.svg": tile([str(n) for n in range(10, 200, 10)], "200+", "students", "#d29922", 0.3),
        "activity.svg": activity(total, days),
    }


def check():
    def run(end, counts):
        return [(end - timedelta(len(counts) - 1 - i), n) for i, n in enumerate(counts)]

    end = date(2026, 2, 10)
    assert streaks(run(end, [1, 1, 1, 0, 2, 2])) == (2, 3)
    assert streaks(run(end, [1, 0, 2, 2, 0])) == (2, 2), "zero today keeps the streak"
    assert streaks(run(end, [1, 2, 0, 0])) == (0, 2)
    year = run(end, [1] * 370)
    got = months(year)
    assert len(got) == 12
    assert got[0] == ((2025, 3), 31) and got[9] == ((2025, 12), 31)
    assert got[10] == ((2026, 1), 31) and got[11] == ((2026, 2), 10)
    for name, content in render(370, year).items():
        ET.fromstring(content)
    for bad in ({"errors": ["x"]}, {"data": {"user": None}}):
        try:
            parse(bad)
        except SystemExit:
            continue
        raise AssertionError("bad response accepted")
    print("ok")


def main():
    if "--check" in sys.argv:
        return check()
    if "--data" in sys.argv:
        payload = json.loads(Path(sys.argv[sys.argv.index("--data") + 1]).read_text())
    else:
        payload = fetch()
    total, days = parse(payload)
    cards = render(total, days)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in cards.items():
        (OUT / name).write_text(content, encoding="utf-8")
    print(f"rendered {len(cards)} cards, {total:,} contributions")


if __name__ == "__main__":
    main()
