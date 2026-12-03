"""SVG stat cards for GitHub READMEs. Pure functions: summary dict in, SVG string out."""
from datetime import date, timedelta
from html import escape

THEMES = {
    "dark": dict(bg="#0d1117", border="#30363d", text="#e6edf3", muted="#8b949e", bar_bg="#21262d",
                 accent="#58a6ff", heat=["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]),
    "light": dict(bg="#ffffff", border="#d0d7de", text="#1f2328", muted="#656d76", bar_bg="#eaeef2",
                  accent="#0969da", heat=["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]),
}
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
W = 495


def dur(s: float) -> str:
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} hrs {m} mins" if h else f"{m} mins"


def n(v: int) -> str:
    return f"{v / 1e6:.1f}M" if v >= 1e6 else f"{v / 1e3:.1f}k" if v >= 1e3 else str(v)


def frame(title: str, body: str, height: int, th: dict) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" '
        f'font-family="{FONT}" role="img" aria-label="{escape(title)}">'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="8" fill="{th["bg"]}" stroke="{th["border"]}"/>'
        f'<text x="20" y="30" font-size="15" font-weight="700" fill="{th["text"]}">{escape(title)}</text>{body}</svg>'
    )


def bar_rows(rows: list[tuple[str, float, str]], th: dict, y0: int = 56) -> tuple[str, int]:
    """rows: (label, seconds, right_text). Bars scaled to the share of the total."""
    total = sum(r[1] for r in rows) or 1
    out, y = [], y0
    bw = 150
    for label, v, right in rows:
        pct = v / total
        out.append(
            f'<text x="20" y="{y + 11}" font-size="12" fill="{th["text"]}">{escape(label[:14])}</text>'
            f'<text x="130" y="{y + 11}" font-size="11" fill="{th["muted"]}">{escape(right)}</text>'
            f'<rect x="262" y="{y + 2}" width="{bw}" height="11" rx="5" fill="{th["bar_bg"]}"/>'
            f'<rect x="262" y="{y + 2}" width="{max(pct * bw, 2):.1f}" height="11" rx="5" fill="{th["accent"]}"/>'
            f'<text x="{W - 20}" y="{y + 11}" font-size="11" text-anchor="end" fill="{th["muted"]}">{pct * 100:.1f} %</text>'
        )
        y += 24
    return "".join(out), y


def span(days: int) -> str:
    return "all time" if days <= 0 else f"last {days} days"


def languages(s: dict, days: int, th: dict) -> str:
    langs = sorted(((k, v) for k, v in s["languages"].items() if k != "unknown"), key=lambda kv: -kv[1])[:6]
    rows = [(k, v, dur(v)) for k, v in langs] or [("No data", 1, "")]
    body, y = bar_rows(rows, th)
    return frame(f"Languages, {span(days)}", body, y + 14, th)


def dayparts(s: dict, days: int, th: dict) -> str:
    d = s["dayparts"]
    order = ["Morning", "Daytime", "Evening", "Night"]
    rows = [(k, d.get(k, 0), dur(d.get(k, 0))) for k in order]
    body, y = bar_rows(rows, th)
    top = max(order, key=lambda k: d.get(k, 0))
    title = {"Morning": "I'm an Early Bird", "Night": "I'm a Night Owl"}.get(top, f"I code mostly in the {top.lower()}")
    return frame(f"{title} ({span(days)})", body, y + 14, th)


def weekdays(s: dict, days: int, th: dict) -> str:
    d = s["weekdays"]
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    rows = [(k, d.get(k, 0), dur(d.get(k, 0))) for k in order]
    body, y = bar_rows(rows, th)
    top = max(order, key=lambda k: d.get(k, 0))
    return frame(f"I'm Most Productive on {top} ({span(days)})", body, y + 14, th)


def summary(s: dict, days: int, th: dict) -> str:
    ai_in = sum(a["input"] for a in s["ai"])
    ai_out = sum(a["output"] for a in s["ai"])
    active = len([v for v in s["days"].values() if v > 0])
    body = (
        f'<text x="20" y="66" font-size="26" font-weight="700" fill="{th["accent"]}">{dur(s["total_seconds"])}</text>'
        f'<text x="20" y="86" font-size="11" fill="{th["muted"]}">coding time · {active} active days</text>'
        f'<text x="270" y="66" font-size="26" font-weight="700" fill="{th["accent"]}">{n(ai_in + ai_out)}</text>'
        f'<text x="270" y="86" font-size="11" fill="{th["muted"]}">AI tokens · {n(ai_in)} in, {n(ai_out)} out</text>'
    )
    return frame(f"Coding stats, {span(days)}", body, 108, th)


def heatmap(s: dict, th: dict, weeks: int = 53) -> str:
    cell, gap, left, top = 8, 3, 38, 52
    step = cell + gap
    today = date.today()
    start = today - timedelta(days=(today.weekday() + 1) % 7 + 7 * (weeks - 1))  # a Sunday
    vals = sorted(v for v in s["days"].values() if v > 0)

    def q(p):
        return vals[int(p * (len(vals) - 1))] if vals else 1

    cuts = [q(0.25), q(0.5), q(0.75)]
    out, months = [], []
    last_month = None
    for w in range(weeks):
        for r in range(7):
            d = start + timedelta(days=w * 7 + r)
            if d > today:
                continue
            v = s["days"].get(d.isoformat(), 0)
            lvl = 0 if v <= 0 else 1 if v <= cuts[0] else 2 if v <= cuts[1] else 3 if v <= cuts[2] else 4
            out.append(
                f'<rect x="{left + w * step}" y="{top + r * step}" width="{cell}" height="{cell}" rx="2" '
                f'fill="{th["heat"][lvl]}"><title>{d.isoformat()}: {dur(v) if v else "no activity"}</title></rect>'
            )
        first = start + timedelta(days=w * 7)
        if first.month != last_month and w < weeks - 2:
            months.append(f'<text x="{left + w * step}" y="46" font-size="10" fill="{th["muted"]}">{first.strftime("%b")}</text>')
            last_month = first.month
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        months.append(f'<text x="20" y="{top + r * step + 8}" font-size="10" fill="{th["muted"]}">{name}</text>')
    width_needed = left + weeks * step + 14
    ly = top + 7 * step + 16
    legend = f'<text x="{width_needed - 150}" y="{ly + 8}" font-size="10" fill="{th["muted"]}">Less</text>'
    for i, c in enumerate(th["heat"]):
        legend += f'<rect x="{width_needed - 118 + i * 14}" y="{ly}" width="10" height="10" rx="2" fill="{c}"/>'
    legend += f'<text x="{width_needed - 44}" y="{ly + 8}" font-size="10" fill="{th["muted"]}">More</text>'
    svg = frame("Coding Activity", "".join(months) + "".join(out) + legend, ly + 26, th)
    return svg.replace(f'width="{W}"', f'width="{width_needed}"', 1).replace(f"0 0 {W} ", f"0 0 {width_needed} ", 1).replace(
        f'width="{W - 1}"', f'width="{width_needed - 1}"', 1)


def badge(s: dict, days: int, th: dict) -> str:
    """Flat badge like WakaTime's: CodeClock | 1,234 hrs. Same colours in light and dark mode."""
    hrs = int(s["total_seconds"] // 3600)
    left, right = "CodeClock", f"{hrs:,} hrs" if hrs else dur(s["total_seconds"])
    lw, rw = 10 + 7 * len(left), 10 + 7 * len(right)  # ~7px per char at 11px Verdana
    w = lw + rw
    label = f"{left}: {right}" + ("" if days <= 0 else f" ({span(days)})")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="20" role="img" aria-label="{escape(label)}">'
        f'<title>{escape(label)}</title>'
        f'<linearGradient id="g" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        f'<stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="r"><rect width="{w}" height="20" rx="3" fill="#fff"/></clipPath>'
        f'<g clip-path="url(#r)"><rect width="{lw}" height="20" fill="#555"/>'
        f'<rect x="{lw}" width="{rw}" height="20" fill="#007ec6"/><rect width="{w}" height="20" fill="url(#g)"/></g>'
        f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">'
        f'<text x="{lw / 2}" y="15" fill="#010101" fill-opacity=".3">{left}</text>'
        f'<text x="{lw / 2}" y="14">{left}</text>'
        f'<text x="{lw + rw / 2}" y="15" fill="#010101" fill-opacity=".3">{escape(right)}</text>'
        f'<text x="{lw + rw / 2}" y="14">{escape(right)}</text></g></svg>'
    )


CARDS = {
    "languages": lambda s, days, th: languages(s, days, th),
    "dayparts": lambda s, days, th: dayparts(s, days, th),
    "weekdays": lambda s, days, th: weekdays(s, days, th),
    "summary": lambda s, days, th: summary(s, days, th),
    "heatmap": lambda s, days, th: heatmap(s, th),
    "badge": lambda s, days, th: badge(s, days, th),
}
