#!/usr/bin/env python3
"""Render the animated SVG cards used in README.md. Standard library only.

  GITHUB_TOKEN=... python3 scripts/render_cards.py    fetch contributions and render
  python3 scripts/render_cards.py --data cal.json     render from a saved API response
  STATIC=1 python3 scripts/render_cards.py ...        render end states only (screenshots)
  python3 scripts/render_cards.py --check             self-test
"""
import base64
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

LOGIN = "254binaryninja"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

PAPER, INK, MUTED, RULE, BLUE, RUST = "#f4f3ef", "#141414", "#66645e", "#d9d6cd", "#2450e6", "#b4481e"

# SVGs in <img> cannot load external files, so the fonts are embedded. The files hold
# printable ASCII plus a few symbols; add glyphs there before using new characters.
FONTS = {
    "serif": ("InstrumentSerif", "normal", 400),
    "serif-italic": ("InstrumentSerif", "italic", 400),
    "sans": ("Geist", "normal", 400),
    "sans-500": ("Geist", "normal", 500),
}

STILL = ".a{animation:none!important}.pk{display:none}"
STYLE = """
.n{font-family:InstrumentSerif,Georgia,serif}
.i{font-family:InstrumentSerif,Georgia,serif;font-style:italic}
.s{font-family:Geist,system-ui,sans-serif}
.m{font-family:Geist,system-ui,sans-serif;font-weight:500}
.bar{transform-box:fill-box;transform-origin:bottom;animation:grow .7s cubic-bezier(.2,.8,.2,1) backwards}
.in{animation:in .5s ease-out backwards}
.f{opacity:0;animation:frame .06s steps(1)}
.pk{opacity:0}
.go{animation:go 3.6s linear infinite}
.fork{animation:fork 5.4s linear infinite}
@keyframes grow{from{transform:scaleY(0)}}
@keyframes in{from{opacity:0}}
@keyframes frame{from,to{opacity:1}}
@keyframes go{0%{opacity:0}5%,92%{opacity:1}to{opacity:0;transform:translateX(720px)}}
@keyframes fork{0%{opacity:0;transform:none}4%{opacity:1}56%{opacity:1;transform:translate(540px,0)}66%{opacity:1;transform:translate(540px,84px)}72%,to{opacity:0;transform:translate(540px,84px)}}
"""


def font_css():
    rules = []
    for name, (family, style, weight) in FONTS.items():
        data = base64.b64encode((ROOT / "fonts" / f"{name}.woff2").read_bytes()).decode()
        rules.append(f"@font-face{{font-family:{family};font-style:{style};font-weight:{weight};"
                     f"src:url(data:font/woff2;base64,{data})}}")
    return "\n".join(rules)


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


def svg(w, h, label, body, fill=PAPER):
    still = STILL if os.environ.get("STATIC") else f"@media (prefers-reduced-motion:reduce){{{STILL}}}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{label}">\n<style>{font_css()}{STYLE}{still}\n</style>\n'
        f'<rect width="{w}" height="{h}" rx="16" fill="{fill}"/>\n' + "\n".join(body) + "\n</svg>\n"
    )


def text(x, y, size, cls, content, fill=INK, anchor="start", delay=None, extra=""):
    if delay is not None:
        extra += f' style="animation-delay:{delay:.2f}s"'
    return (f'<text class="{cls}" x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}"{extra}>{content}</text>')


def tile(frames, final, label, fill, ink, delay):
    """A number that steps through frames once, then rests on final."""
    body = [text(20, 90, 96, "n a f", v, ink, delay=delay + i * 0.06) for i, v in enumerate(frames)]
    body.append(text(20, 90, 96, "n a in", final, ink, delay=delay + len(frames) * 0.06))
    body.append(text(22, 134, 21, "m", label, ink))
    body.append(text(258, 134, 21, "m", "→", ink, "end"))
    return svg(280, 160, f"{final} {label}", body, fill)


def trace():
    y, xs = 190, (80, 260, 440, 620, 800)
    nodes = (("Client", "web and app"), ("Cloudflare", "edge"), ("Kong", "gateway"),
             ("Go service", "tucheze-core"), ("Postgres", "tuned plans"))
    body = [
        text(40, 80, 64, "n", 'One request, <tspan class="i">edge to database</tspan>'),
        f'<path d="M80 {y}H800" stroke="{INK}" stroke-width="1.5"/>',
        f'<path d="M620 {y}v84" stroke="{RUST}" stroke-width="1.5" stroke-dasharray="3 5"/>',
    ]
    for i in range(3):
        body.append(f'<circle class="a pk go" cx="80" cy="{y}" r="5" fill="{BLUE}" style="animation-delay:{i * 1.2:.1f}s"/>')
    body.append(f'<circle class="a pk fork" cx="80" cy="{y}" r="5" fill="{RUST}" style="animation-delay:.6s"/>')
    for x, (name, note) in zip(xs, nodes):
        body.append(f'<circle cx="{x}" cy="{y}" r="9" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>')
        body.append(text(x, y - 26, 18, "m", name, anchor="middle"))
        # The fork leaves the Go service downwards, so its note sits beside the line.
        body.append(text(x - 14, y + 34, 15, "s", note, MUTED, "end") if x == 620
                    else text(x, y + 34, 15, "s", note, MUTED, "middle"))
    body.append(f'<circle cx="620" cy="{y + 84}" r="7" fill="{PAPER}" stroke="{RUST}" stroke-width="2"/>')
    body.append(text(638, y + 89, 16, "m", "Fraud detection", RUST))
    body.append(text(40, 282, 29, "i", "Fast, observable, boring in production.", MUTED))
    return svg(880, 316, "Animated request trace: client to Cloudflare to Kong to Go service to Postgres, "
               "with a fraud detection branch", body)


def activity(total, days):
    current, longest = streaks(days)
    busy_day, busy = max(days, key=lambda d: d[1])
    by_month = months(days)
    best = max(n for _, n in by_month) or 1
    unit = lambda n: f'{n} <tspan class="i">day{"" if n == 1 else "s"}</tspan>'

    body = [
        text(40, 80, 64, "n a in", f'{total:,} <tspan class="i">contributions</tspan>', delay=0),
        text(42, 106, 16, "s", "on GitHub in the last year", MUTED),
    ]
    base, tall, step = 304, 136, 560 / 12
    for i, ((year, month), n) in enumerate(by_month):
        h = max(2, tall * n / best)
        x, mid, delay = 40 + i * step, 40 + (i + 0.5) * step - 4, 0.3 + i * 0.08
        # The current month is incomplete, so it is drawn in grey.
        color = BLUE if n == best else "#bdb9ae" if i == 11 else INK
        body.append(f'<rect class="a bar" x="{x:.1f}" y="{base - h:.1f}" width="{step - 8:.1f}" height="{h:.1f}" '
                    f'rx="3" fill="{color}" style="animation-delay:{delay:.2f}s"/>')
        body.append(text(mid, base - h - 8, 14, "m a in", n, BLUE if n == best else MUTED, "middle", delay + 0.5))
        body.append(text(mid, base + 24, 15, "s", f"{date(year, month, 1):%b}", MUTED, "middle"))
    stats = (
        (unit(longest), "longest streak"),
        (unit(current), "current streak"),
        (busy, f"on the busiest day, {busy_day:%b} {busy_day.day}"),
    )
    for i, (value, label) in enumerate(stats):
        top = 40 + i * 100
        if i:
            body.append(f'<path d="M650 {top - 7}H840" stroke="{RULE}"/>')
        body.append(text(650, top + 38, 48, "n a in", value, delay=0.4 + i * 0.2))
        body.append(text(651, top + 66, 15, "s", label, MUTED))
    return svg(880, 356, f"{total:,} GitHub contributions in the last year, shown by month", body)


def render(total, days):
    """Return {path under assets/: svg}."""
    return {
        "request-trace.svg": trace(),
        "cards/users.svg": tile([f"{n}K" for n in range(50, 1000, 50)], "1M+", "users", BLUE, "#fff", 0),
        "cards/products.svg": tile([str(n) for n in range(6) for _ in range(3)], "6", "live products", "#3a3732", "#fff", 0.15),
        "cards/students.svg": tile([str(n) for n in range(10, 200, 10)], "200+", "students", PAPER, INK, 0.3),
        "cards/activity.svg": activity(total, days),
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
    for name, content in cards.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
    print(f"rendered {len(cards)} cards, {total:,} contributions")


if __name__ == "__main__":
    main()
