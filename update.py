"""Generate leetcode.svg and pwncollege.svg stat cards for a GitHub profile README.

Run `python update.py`. Settings are just below.
"""
import html
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone

import requests

# ---------- SETTINGS ----------
LEETCODE_USER = "aquatl"
PWN_USER = "aquatl"
PWN_DOJOS = [                                   # (dojo id, display name, belt)
    ("linux-luminarium", "Linux Luminarium", "white"),
    ("computing-101", "Computing 101", "white"),
    ("fundamentals", "Playing With Programs", "white"),
    ("intro-to-cybersecurity", "Intro to Cybersecurity", "orange"),
    ("program-security", "Program Security", "yellow"),
    ("system-security", "System Security", "green"),
    ("software-exploitation", "Software Exploitation", "blue"),
]
TZ = timezone(timedelta(hours=7))               # Hanoi (UTC+7)
# ------------------------------

HDRS = {"User-Agent": "Mozilla/5.0 (profile-readme-bot)"}
OPACITY = [0, 0.3, 0.5, 0.75, 1]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
W, P1_H = 640, 180

LC_QUERY = """
query($u:String!){
  allQuestionsCount{ difficulty count }
  matchedUser(username:$u){
    submitStatsGlobal{ acSubmissionNum{ difficulty count } }
    userCalendar{ streak totalActiveDays submissionCalendar }
  }
}"""


# ---------- styling ----------
def style(acc_light, acc_dark):
    return (
        "<style>"
        ".panel{fill:#f0eee6;stroke:#e3dccb}.tile{fill:#e6e2d6}.t1{fill:#141413}.t2{fill:#73726c}"
        ".ser{font-family:Georgia,'Times New Roman',serif}"
        ".mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}"
        ".c0{fill:#e2ddd0}"
        ".sw{stroke:#8c959f}.so{stroke:#d9640a}.sy{stroke:#bf8f00}.sg{stroke:#1a7f37}.sb{stroke:#0969da}"
        ".fw{fill:#8c959f}.fo{fill:#d9640a}.fy{fill:#bf8f00}.fg{fill:#1a7f37}.fb{fill:#0969da}"
        f".acc{{fill:{acc_light}}}"
        "@media (prefers-color-scheme:dark){"
        ".panel{fill:#2b2a27;stroke:#2b2a27}.tile{fill:#383632}.t1{fill:#faf9f5}.t2{fill:#a8a59b}"
        ".c0{fill:#3a3834}"
        ".sw{stroke:#e6edf3}.so{stroke:#ff8a1f}.sy{stroke:#f2cc3a}.sg{stroke:#3fb950}.sb{stroke:#4493f8}"
        ".fw{fill:#e6edf3}.fo{fill:#ff8a1f}.fy{fill:#f2cc3a}.fg{fill:#3fb950}.fb{fill:#4493f8}"
        f".acc{{fill:{acc_dark}}}"
        "}</style>"
    )


def stroke_attr(spec):      # spec: "#hex" or css class name
    return f'stroke="{spec}"' if spec.startswith("#") else f'class="{spec}"'


def fill_attr(spec):
    return f'fill="{spec}"' if spec.startswith("#") else f'class="{spec}"'


# ---------- gauge (top panel) ----------
def _pt(cx, cy, r, a):
    return cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))


def _arc(cx, cy, r, a0, a1, spec, opacity):
    x0, y0 = _pt(cx, cy, r, a0)
    x1, y1 = _pt(cx, cy, r, a1)
    large = 1 if (a1 - a0) > 180 else 0
    return (f'<path d="M{x0:.2f} {y0:.2f}A{r} {r} 0 {large} 1 {x1:.2f} {y1:.2f}" fill="none" '
            f'stroke-width="8" stroke-linecap="round" stroke-opacity="{opacity}" {stroke_attr(spec)}/>')


def gauge(segs, solved, total, cx=250, cy=92, r=64, gap=8):
    """segs: [(solved, total, color_spec)] drawn clockwise from bottom-left over 270 degrees."""
    T = sum(t for _, t, _ in segs) or 1
    span_total = 270 - gap * (len(segs) - 1)
    cap = math.degrees(4 / r)          # round cap eats 4px at each end
    a, out = 135.0, ""
    for s, t, spec in segs:
        span = t / T * span_total
        a0, a1 = a + cap, max(a + span - cap, a + cap + 1)
        if t:
            out += _arc(cx, cy, r, a0, a1, spec, 0.22)
            if s > 0:
                b1 = min(a1, a0 + max(min(s / t, 1) * (a1 - a0), 4))
                out += _arc(cx, cy, r, a0, b1, spec, 1)
        a += span + gap
    bs = 40 if len(str(solved)) <= 2 else 32          # shrink big number when it gets wide
    ss = 18 if bs == 40 else 15
    big_w, small_w = 0.6 * bs * len(str(solved)), 0.58 * ss * (len(str(total)) + 1)
    sx = cx - (big_w + small_w) / 2
    out += (f'<text x="{sx:.1f}" y="{cy + 4}" font-size="{bs}" font-weight="600" class="t1">{solved}</text>'
            f'<text x="{sx + big_w + 2:.1f}" y="{cy + 4}" font-size="{ss}" class="t2">/{total}</text>')
    out += (f'<polyline points="{cx - 31},{cy + 31} {cx - 27},{cy + 35} {cx - 20},{cy + 26}" fill="none" '
            f'stroke="#2cbb5d" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<text x="{cx - 12}" y="{cy + 36}" font-size="16" class="t1">Solved</text>')
    return out


def tiles_two_line(items, x=476, w=140, h=44, gap=8):
    y0 = (P1_H - (len(items) * h + (len(items) - 1) * gap)) / 2
    out = ""
    for i, (label, spec, text) in enumerate(items):
        y = y0 + i * (h + gap)
        out += (f'<rect x="{x}" y="{y:.1f}" width="{w}" height="{h}" rx="8" class="tile"/>'
                f'<text x="{x + w / 2}" y="{y + 19:.1f}" text-anchor="middle" font-size="14" '
                f'font-weight="500" {fill_attr(spec)}>{html.escape(label)}</text>'
                f'<text x="{x + w / 2}" y="{y + 36:.1f}" text-anchor="middle" font-size="15" '
                f'font-weight="500" class="t1">{html.escape(text)}</text>')
    return out


def tiles_one_line(items, x=476, w=140, h=26, gap=6):
    y0 = (P1_H - (len(items) * h + (len(items) - 1) * gap)) / 2
    out = ""
    for i, (label, spec, text) in enumerate(items):
        y = y0 + i * (h + gap)
        out += (f'<rect x="{x}" y="{y:.1f}" width="{w}" height="{h}" rx="7" class="tile"/>'
                f'<text x="{x + 12}" y="{y + 18:.1f}" font-size="13" font-weight="500" '
                f'{fill_attr(spec)}>{html.escape(label)}</text>'
                f'<text x="{x + w - 12}" y="{y + 18:.1f}" text-anchor="end" font-size="13" '
                f'font-weight="500" class="t1">{html.escape(text)}</text>')
    return out


# ---------- heatmap (bottom panel) ----------
def longest_run(days):
    days, best, run, prev = sorted(set(days)), 0, 0, None
    for d in days:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best, prev = max(best, run), d
    return best


def heat_grid(counts, x0, y0, width, acc_class="acc"):
    today = datetime.now(TZ).date()
    months, y, m = [], today.year, today.month
    for _ in range(12):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    blocks = []
    for yy, mm in months:
        first = date(yy, mm, 1)
        nxt = date(yy + (mm == 12), mm % 12 + 1, 1)
        last = min(nxt - timedelta(days=1), today)
        n = (last - first).days + 1
        r0 = (first.weekday() + 1) % 7
        blocks.append((first, n, r0, (r0 + n - 1) // 7 + 1))
    MG = 8
    pitch = (width - MG * (len(blocks) - 1)) / sum(b[3] for b in blocks)
    cell = pitch * 0.8
    mx = max(counts.values(), default=0)
    out, bx = "", x0
    for first, n, r0, ncols in blocks:
        for d in range(n):
            day = first + timedelta(days=d)
            col, row = (r0 + d) // 7, (r0 + d) % 7
            v = counts.get(day, 0)
            cx, cy = bx + col * pitch, y0 + row * pitch
            if v and mx:
                lvl = max(1, math.ceil(4 * v / mx))
                out += (f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2" '
                        f'class="{acc_class}" fill-opacity="{OPACITY[lvl]}"/>')
            else:
                out += (f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
                        f'rx="2" class="c0"/>')
        out += (f'<text x="{bx + ncols * pitch / 2 - 1:.1f}" y="{y0 + 7 * pitch + 17:.1f}" '
                f'text-anchor="middle" font-size="12" class="t2">{MONTHS[first.month - 1]}</text>')
        bx += ncols * pitch + MG
    return out, 7 * pitch + 17


def heat_panel(y, header, stats, counts):
    """header: (big_text, rest_text) or None. stats: [(label, value)]."""
    out = ""
    ty = y + 34
    if header:
        out += (f'<text x="24" y="{y + 36}" class="t1"><tspan font-size="24" font-weight="600">'
                f'{html.escape(header[0])}</tspan><tspan font-size="17" dx="7">{html.escape(header[1])}'
                f'</tspan></text>')
        ty = y + 62
    line = ""
    for i, (label, value) in enumerate(stats):
        dx = ' dx="22"' if i else ""
        line += (f'<tspan{dx}>{html.escape(label)}: </tspan>'
                 f'<tspan font-weight="600" class="t1">{value}</tspan>')
    out += f'<text x="24" y="{ty}" font-size="13" class="t2">{line}</text>'
    gy = ty + 18
    grid, gh = heat_grid(counts, 24, gy, W - 48)
    out += grid
    h = gy - y + gh + 14
    return f'<rect y="{y}" width="{W}" height="{h:.0f}" rx="12" class="panel"/>' + out, h


HEAD_H = 60


def brand_header(title, sub, glyph, handle):
    """Top strip that says whose track record this is and from where."""
    stamp = datetime.now(TZ).strftime("%d %b %Y").lstrip("0")
    return (
        '<rect y="4" width="40" height="40" rx="10" class="acc" fill-opacity=".16"/>'
        f'<text x="20" y="29" text-anchor="middle" font-size="15" font-weight="700" '
        f'class="acc mono">{html.escape(glyph)}</text>'
        f'<text x="54" y="22" font-size="22" class="t1 ser">{html.escape(title)}</text>'
        f'<text x="54" y="40" font-size="12.5" class="t2">{html.escape(sub)}</text>'
        f'<text x="{W - 4}" y="22" text-anchor="end" font-size="13" class="t1">@{html.escape(handle)}</text>'
        f'<text x="{W - 4}" y="40" text-anchor="end" font-size="12.5" class="t2">Updated {stamp}</text>'
    )


def write_card(path, label, acc_light, acc_dark, gauge_svg, tiles_svg, header, stats, counts, brand=None):
    y2 = P1_H + 12
    p2, h2 = heat_panel(y2, header, stats, counts)
    # panels are drawn first so text sits on top; heat_panel returns rect+content together
    top = HEAD_H if brand else 0
    H = top + y2 + h2
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:.0f}" viewBox="0 0 {W} {H:.0f}" '
        f'role="img" aria-label="{html.escape(label)}" font-family="Segoe UI,Helvetica,Arial,sans-serif">'
        f"{style(acc_light, acc_dark)}"
        f'{brand_header(*brand) if brand else ""}'
        f'<g transform="translate(0 {top})">'
        f'<rect width="{W}" height="{P1_H}" rx="12" class="panel"/>'
        f"{gauge_svg}{tiles_svg}{p2}</g></svg>"
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


def streak_days(days):
    days = set(days)
    d, n = datetime.now(TZ).date(), 0
    if d not in days:          # today not done yet doesn't break the streak
        d -= timedelta(days=1)
    while d in days:
        n += 1
        d -= timedelta(days=1)
    return n


def stats_line(active, max_streak, current):
    s = [("Total active days", active), ("Max streak", max_streak)]
    if current > 0:
        s.append(("Current streak", current))
    return s


# ---------- LeetCode ----------
def leetcode():
    r = requests.post(
        "https://leetcode.com/graphql",
        json={"query": LC_QUERY, "variables": {"u": LEETCODE_USER}},
        headers={"Referer": "https://leetcode.com", **HDRS},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()["data"]
    m = data["matchedUser"]
    solved = {x["difficulty"]: x["count"] for x in m["submitStatsGlobal"]["acSubmissionNum"]}
    totals = {x["difficulty"]: x["count"] for x in data["allQuestionsCount"]}
    cal = m["userCalendar"]
    raw = json.loads(cal.get("submissionCalendar") or "{}")
    counts = {datetime.fromtimestamp(int(ts), timezone.utc).date(): n for ts, n in raw.items()}
    leetcode_render(solved, totals, cal["streak"], cal["totalActiveDays"], counts)


def leetcode_render(solved, totals, streak, active_days, counts):
    cols = {"Easy": "#00b8a3", "Medium": "#ffc01e", "Hard": "#ef4743"}
    segs = [(solved.get(k, 0), totals.get(k, 0), cols[k]) for k in ("Easy", "Medium", "Hard")]
    tiles = [(lbl, cols[k], f"{solved.get(k, 0)}/{totals.get(k, 0)}")
             for lbl, k in (("Easy", "Easy"), ("Med.", "Medium"), ("Hard", "Hard"))]
    g = gauge(segs, solved.get("All", sum(s for s, _, _ in segs)),
              totals.get("All", sum(t for _, t, _ in segs)))
    today = datetime.now(TZ).date()
    wstart = date(today.year - (today.month < 12), (today.month % 12) + 1, 1)
    n_sub = sum(v for d, v in counts.items() if wstart <= d <= today)
    write_card("leetcode.svg", "LeetCode stats", "#e08600", "#ffa116", g,
               tiles_two_line(tiles), (str(n_sub), "submissions in the past one year"),
               stats_line(active_days, max(longest_run(counts), streak), streak), counts,
               brand=("LeetCode", "Problem-solving track record", "{ }", LEETCODE_USER))


# ---------- pwn.college ----------
BELT = {"white": "w", "orange": "o", "yellow": "y", "green": "g", "blue": "b"}


def pwncollege_from_dojos(data):
    """data: [(name, total_challenges, solves_list, belt)]."""
    solves = [x for _, _, sv, _ in data for x in sv]
    days = [datetime.fromisoformat(x["timestamp"]).astimezone(TZ).date() for x in solves]
    counts = {}
    for d in days:
        counts[d] = counts.get(d, 0) + 1
    segs = [(len(sv), t, "s" + BELT[b]) for _, t, sv, b in data]
    tiles = []
    for belt in BELT:
        grp = [(len(sv), t) for _, t, sv, b in data if b == belt]
        if grp:
            tiles.append((belt.capitalize(), "f" + BELT[belt], f"{sum(s for s, _ in grp)}/{sum(t for _, t in grp)}"))
    g = gauge(segs, len(solves), sum(t for _, t, _, _ in data), gap=7)
    write_card("pwncollege.svg", "pwn.college stats", "#1a7f37", "#3fb950", g,
               tiles_one_line(tiles), None,
               stats_line(len(set(days)), longest_run(days), streak_days(days)), counts,
               brand=("pwn.college", "Cybersecurity training track record", "$_", PWN_USER))


def pwncollege():
    base = "https://pwn.college/pwncollege_api/v1"
    dojos = requests.get(f"{base}/dojos", headers=HDRS, timeout=30).json()["dojos"]
    totals = {d["id"]: d["challenges_count"] for d in dojos}
    data = []
    for dojo_id, name, belt in PWN_DOJOS:
        solves = []
        try:
            r = requests.get(f"{base}/dojos/{dojo_id}/solves", params={"username": PWN_USER},
                             headers=HDRS, timeout=30)
            r.raise_for_status()
            solves = r.json()["solves"]
        except Exception as e:
            print(f"warning: {dojo_id}: {e!r}", file=sys.stderr)
        data.append((name, totals.get(dojo_id, 0), solves, belt))
    pwncollege_from_dojos(data)


if __name__ == "__main__":
    failed = False
    for name, fn in (("leetcode", leetcode), ("pwncollege", pwncollege)):
        try:
            fn()
            print(f"ok: {name}")
        except Exception as e:   # one card failing shouldn't block the other
            failed = True
            print(f"FAILED: {name}: {e!r}", file=sys.stderr)
    sys.exit(1 if failed else 0)
