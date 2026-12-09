"""Render the public GitHub contribution calendar as an isometric skyline."""
import datetime as dt
import json
import math
import os
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

WIDTH = 900
HEIGHT = 365
OUTPUT = Path("assets/contribution-map.svg")
PALETTE = ("#263845", "#31696e", "#3d9291", "#5bc5b7", "#82e8d4")


def frame(content, description):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img">
<title>GitHub contribution activity</title><desc>{escape(description)}</desc>
<defs><pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0V28" fill="none" stroke="#7799b5" stroke-opacity=".09"/></pattern></defs>
<rect x="1" y="1" width="898" height="363" rx="22" fill="#10192a" stroke="#2b3f55"/><rect x="2" y="2" width="896" height="361" rx="21" fill="url(#grid)"/>
<g font-family="Segoe UI,Arial,sans-serif">{content}</g></svg>"""


def fetch_calendar():
    query = """query($login: String!) {
      user(login: $login) { contributionsCollection {
        contributionCalendar { totalContributions weeks {
          contributionDays { date contributionCount }
        } }
      } }
    }"""
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": os.environ["GITHUB_REPOSITORY_OWNER"]}}).encode(),
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json", "User-Agent": "profile-contribution-map"},
    )
    with urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise RuntimeError(f"GitHub GraphQL returned errors: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def render(calendar):
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    maximum = max((day["contributionCount"] for day in days), default=0)
    total = calendar["totalContributions"]
    active = sum(day["contributionCount"] > 0 for day in days)
    body = [f'<text x="34" y="42" fill="#edf5ff" font-size="25" font-weight="600">Contribution landscape</text>',
            f'<text x="34" y="65" fill="#93acc5" font-size="13">GitHub contribution calendar · Last year</text>',
            f'<text x="866" y="43" text-anchor="end" fill="#64e8d9" font-size="28" font-weight="700">{total:,}</text>',
            f'<text x="866" y="65" text-anchor="end" fill="#93acc5" font-size="12">contributions · {active} active days</text>']
    pitch = min(14.6, 760 / max(1, len(weeks)))
    for week_index, week in enumerate(weeks):
        # Draw the far row first so near faces remain visible.
        for day in reversed(week["contributionDays"]):
            count = day["contributionCount"]
            date = dt.date.fromisoformat(day["date"])
            weekday = (date.weekday() + 1) % 7
            x = 49 + week_index * pitch + weekday * 7
            y = 181 + week_index * .95 - weekday * 6
            height = 0 if count == 0 else 5 + 66 * math.sqrt(count / maximum)
            level = 0 if not count else min(4, 1 + math.floor(3 * count / maximum))
            top = PALETTE[level]
            # Isometric tile with right and front faces.
            a, b, c = 6.4, 3.5, 5.8
            points = f"{x:.1f},{y-height:.1f} {x+a:.1f},{y-height-b:.1f} {x+a+c:.1f},{y-height:.1f} {x+c:.1f},{y-height+b:.1f}"
            title = f"{date.isoformat()}: {count} contributions"
            if height:
                body.append(f'<path d="M{x:.1f} {y-height:.1f}L{x+c:.1f} {y-height+b:.1f}V{y+b:.1f}L{x:.1f} {y:.1f}Z" fill="{top}" opacity=".55"/>')
                body.append(f'<path d="M{x+c:.1f} {y-height+b:.1f}L{x+a+c:.1f} {y-height:.1f}V{y:.1f}L{x+c:.1f} {y+b:.1f}Z" fill="{top}" opacity=".78"/>')
            body.append(f'<polygon points="{points}" fill="{top}" stroke="#10192a" stroke-width=".5"><title>{title}</title></polygon>')
    body.append('<path d="M34 244H866" stroke="#294255"/>')
    body.append('<text x="34" y="267" font-size="13" fill="#b7cadf">Last 31 days</text>')
    recent = days[-31:]
    values = [day["contributionCount"] for day in recent]
    recent_max = max(values, default=0) or 1
    if values:
        coords = [(37 + i*826/max(1,len(values)-1), 337 - 52*v/recent_max) for i,v in enumerate(values)]
        points = " ".join(f"{x:.1f},{y:.1f}" for x,y in coords)
        body.append(f'<polygon points="37,337 {points} {coords[-1][0]:.1f},337" fill="#64e8d9" opacity=".10"/>')
        body.append(f'<polyline points="{points}" fill="none" stroke="#64e8d9" stroke-width="2" stroke-linejoin="round"/>')
        for (x,y), value in zip(coords, values):
            body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2" fill="#a99dfa"><title>{value} contributions</title></circle>')
        body.append(f'<text x="37" y="353" font-size="10" fill="#93acc5">{recent[0]["date"]}</text>')
        body.append(f'<text x="863" y="353" text-anchor="end" font-size="10" fill="#93acc5">{recent[-1]["date"]}</text>')
    body.append('<text x="866" y="267" text-anchor="end" font-size="12" fill="#93acc5">Daily contributions</text>')
    return frame("".join(body), f"{total} contributions and {active} active days in the displayed calendar. Each tile represents one day.")


if __name__ == "__main__":
    calendar = fetch_calendar()
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(render(calendar), encoding="utf-8")
