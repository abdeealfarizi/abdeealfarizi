"""Render an animated contribution chart (dark and light SVG) for the profile README.

Reads the public contribution calendar, so no token is needed.
Usage: python scripts/contrib_anim.py <user> <out_dir> [grid|bars]
"""
import datetime as dt
import os
import re
import sys
import urllib.request

THEMES = {
    "dark": {
        "levels": ["#161b22", "#0c2d4d", "#0f4f8a", "#1f77d8", "#5fb0ff"],
        "text": "#e6edf3",
        "muted": "#7d8590",
        "accent": "#5fb0ff",
    },
    "light": {
        "levels": ["#ebedf0", "#cfe4ff", "#8cc2ff", "#3b8eea", "#0a5fc4"],
        "text": "#1f2328",
        "muted": "#656d76",
        "accent": "#0a5fc4",
    },
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def fetch(user):
    req = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={"User-Agent": "profile-contrib-anim"},
    )
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    tips = {}
    for m in re.finditer(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)', html):
        n = re.match(r"\s*(\d[\d,]*) contribution", m.group(2))
        tips[m.group(1)] = int(n.group(1).replace(",", "")) if n else 0
    days = []
    for m in re.finditer(r"<td[^>]*\bdata-date=\"[^\"]+\"[^>]*>", html):
        tag = m.group(0)
        date = re.search(r'data-date="([^"]+)"', tag).group(1)
        cid = re.search(r'\bid="([^"]+)"', tag).group(1)
        level = int(re.search(r'data-level="(\d)"', tag).group(1))
        days.append((dt.date.fromisoformat(date), level, tips.get(cid, 0)))
    if not days:
        sys.exit("No contribution data found; GitHub markup may have changed.")
    days.sort()
    return days


def stats(days):
    total = sum(c for _, _, c in days)
    longest = run = 0
    for _, _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    by_wd = [0] * 7
    for d, _, c in days:
        by_wd[d.weekday()] += c
    best = WEEKDAYS[by_wd.index(max(by_wd))] if total else "-"
    return total, longest, best


def weeks_of(days):
    """Columns of 7 (Sunday first), like GitHub's calendar."""
    start = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)
    cols = {}
    for d, lvl, c in days:
        w = (d - start).days // 7
        cols.setdefault(w, [None] * 7)[(d.weekday() + 1) % 7] = (d, lvl, c)
    return [cols[k] for k in sorted(cols)]


def month_labels(weeks, x0, step):
    out, last = [], None
    for i, col in enumerate(weeks):
        first = next((c for c in col if c), None)
        if first and first[0].month != last and first[0].day <= 7:
            last = first[0].month
            out.append((x0 + i * step, MONTHS[last - 1]))
    return out


def footer(t, total, longest, best, y, width):
    return (
        f'<text x="0" y="{y}" class="m">'
        f'<tspan class="b">{total:,}</tspan> contributions in the last year'
        f'<tspan dx="18">Longest streak </tspan><tspan class="b">{longest} days</tspan>'
        f'<tspan dx="18">Most active on </tspan><tspan class="b">{best}</tspan></text>'
    )


def svg_grid(days, theme):
    t = THEMES[theme]
    weeks = weeks_of(days)
    cell, gap, top = 11, 3, 22
    step = cell + gap
    width = len(weeks) * step
    height = top + 7 * step + 34
    rects = []
    for i, col in enumerate(weeks):
        for j, c in enumerate(col):
            if not c:
                continue
            delay = i * 0.028 + j * 0.012
            rects.append(
                f'<rect class="c" x="{i*step}" y="{top + j*step}" width="{cell}" height="{cell}" rx="2.5" '
                f'fill="{t["levels"][c[1]]}" style="animation-delay:{delay:.3f}s"/>'
            )
    labels = "".join(f'<text x="{x}" y="12" class="m">{m}</text>' for x, m in month_labels(weeks, 0, step))
    total, longest, best = stats(days)
    gw = 7 * step
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<style>
.m{{font:11px {FONT};fill:{t["muted"]}}}
.b{{font-weight:600;fill:{t["text"]}}}
.c{{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .5s cubic-bezier(.2,.9,.3,1.3) forwards}}
@keyframes pop{{from{{opacity:0;transform:scale(.3)}}to{{opacity:1;transform:scale(1)}}}}
.sheen{{animation:sweep 6s ease-in-out 2.2s infinite}}
@keyframes sweep{{0%{{transform:translateX(-{gw}px)}}45%,100%{{transform:translateX({width + gw}px)}}}}
@media (prefers-reduced-motion:reduce){{.c{{animation:none;opacity:1}}.sheen{{display:none}}}}
</style>
<defs>
<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="cells">{"".join(r.replace('class="c" ', '').replace(re.search(r'fill="[^"]+"', r).group(0), 'fill="#fff"') for r in rects)}</mask>
</defs>
{labels}
{"".join(rects)}
<g mask="url(#cells)"><rect class="sheen" x="0" y="{top}" width="{gw}" height="{7*step}" fill="url(#g)" opacity=".35"/></g>
{footer(t, total, longest, best, height - 8, width)}
</svg>'''


def svg_bars(days, theme):
    t = THEMES[theme]
    weeks = weeks_of(days)
    totals = [sum(c[2] for c in col if c) for col in weeks]
    peak = max(totals) or 1
    bw, gap, top, ch = 10, 4, 22, 110
    step = bw + gap
    width = len(weeks) * step
    height = top + ch + 40
    base = top + ch
    bars, pts = [], []
    for i, v in enumerate(totals):
        h = max(2, round(v / peak * ch)) if v else 2
        lvl = 0 if not v else min(4, 1 + int(3 * v / peak + 0.5))
        bars.append(
            f'<rect class="bar" x="{i*step}" y="{base - h}" width="{bw}" height="{h}" rx="2" '
            f'fill="{t["levels"][lvl]}" style="animation-delay:{i*0.03:.2f}s"/>'
        )
        pts.append((i * step + bw / 2, base - h - 6 if v else base - 6))
    line = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    labels = "".join(f'<text x="{x}" y="{base + 16}" class="m">{m}</text>' for x, m in month_labels(weeks, 0, step))
    total, longest, best = stats(days)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<style>
.m{{font:11px {FONT};fill:{t["muted"]}}}
.b{{font-weight:600;fill:{t["text"]}}}
.bar{{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .7s cubic-bezier(.2,.8,.2,1) forwards}}
@keyframes grow{{to{{transform:scaleY(1)}}}}
.ln{{fill:none;stroke:{t["accent"]};stroke-width:1.5;stroke-linejoin:round;stroke-dasharray:4000;stroke-dashoffset:4000;animation:draw 2.4s ease-out 1.2s forwards;opacity:.8}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@media (prefers-reduced-motion:reduce){{.bar{{animation:none;transform:none}}.ln{{animation:none;stroke-dashoffset:0}}}}
</style>
<text x="0" y="12" class="m">Weekly contributions</text>
<line x1="0" x2="{width}" y1="{base + .5}" y2="{base + .5}" stroke="{t["levels"][0]}"/>
{"".join(bars)}
<path class="ln" d="{line}"/>
{labels}
{footer(t, total, longest, best, height - 6, width)}
</svg>'''


def main():
    user, out = sys.argv[1], sys.argv[2]
    style = sys.argv[3] if len(sys.argv) > 3 else "grid"
    render = svg_grid if style == "grid" else svg_bars
    days = fetch(user)
    os.makedirs(out, exist_ok=True)
    for theme in THEMES:
        path = os.path.join(out, f"contributions-{theme}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(render(days, theme))
        print("wrote", path)


if __name__ == "__main__":
    main()
