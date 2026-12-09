"""Generate animated profile SVGs (stats, languages, skills) from the GitHub API.

Replaces third-party stat cards that were failing. Uses only the standard library.
Runs in the profile workflow with GITHUB_TOKEN; locally, set GITHUB_TOKEN from `gh auth token`.
"""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "Cesar-Duque")
TOKEN = os.environ["GITHUB_TOKEN"]
ASSETS = Path("assets")
BG, CARD, LINE = "#10192a", "#16233a", "#2b3f55"
TEXT, MUTED = "#e6fbf8", "#8ea3b8"
ACCENTS = ["#64e8d9", "#a79bff", "#5bc5b7", "#f4b860", "#ff7a9c", "#7fb4ff", "#9be38b", "#ffd166"]

def api(path, body=None):
    req = Request(
        f"https://api.github.com{path}",
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "profile-svgs",
                 "Accept": "application/vnd.github+json"},
    )
    with urlopen(req, timeout=30) as r:
        return json.load(r)


def wrap(width, height, title, body):
    css = f"""
    text {{ font-family: 'Segoe UI', Arial, sans-serif; fill: {TEXT}; }}
    .muted {{ fill: {MUTED}; font-size: 13px; }}
    .big {{ font-size: 30px; font-weight: 700; }}
    .card {{ opacity: 0; animation: rise .7s ease-out forwards; }}
    .bar {{ transform-box: fill-box; transform-origin: left; transform: scaleX(0); animation: grow 1s ease-out forwards; }}
    .tile {{ opacity: 0; animation: pop .5s ease-out forwards; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(12px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes grow {{ to {{ transform: scaleX(1); }} }}
    @keyframes pop {{ from {{ opacity: 0; transform: scale(.85); }} to {{ opacity: 1; transform: none; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; opacity: 1 !important; transform: none !important; }} }}
    """
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
            f'<style>{css}</style>'
            f'<rect width="{width}" height="{height}" rx="18" fill="{BG}" stroke="{LINE}"/>{body}</svg>')


def fetch_stats():
    repos = api(f"/users/{LOGIN}/repos?per_page=100&type=owner")
    own = [r for r in repos if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in own)
    query = ("query($l:String!){user(login:$l){followers{totalCount} "
             "contributionsCollection{totalCommitContributions totalPullRequestContributions}}}")
    data = api("/graphql", {"query": query, "variables": {"l": LOGIN}})["data"]["user"]
    return {
        "Repositórios": len(own),
        "Estrelas": stars,
        "Seguidores": data["followers"]["totalCount"],
        "Commits (1 ano)": data["contributionsCollection"]["totalCommitContributions"],
        "PRs (1 ano)": data["contributionsCollection"]["totalPullRequestContributions"],
    }, own


def stats_svg(stats):
    cards = []
    w = 900 / len(stats)
    for i, (label, value) in enumerate(stats.items()):
        x = i * w + 20
        delay = i * 0.12
        cards.append(
            f'<g class="card" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{x:.0f}" y="28" width="{w - 40:.0f}" height="124" rx="14" fill="{CARD}"/>'
            f'<rect x="{x:.0f}" y="28" width="{w - 40:.0f}" height="4" rx="2" fill="{ACCENTS[i]}"/>'
            f'<text x="{x + 18:.0f}" y="84" class="big" fill="{ACCENTS[i]}">{value}</text>'
            f'<text x="{x + 18:.0f}" y="120" class="muted">{escape(label)}</text></g>')
    return wrap(900, 180, "Estatísticas do GitHub", "".join(cards))


def languages_svg(own):
    totals = {}
    for r in own:
        for lang, n in api(f"/repos/{LOGIN}/{r['name']}/languages").items():
            totals[lang] = totals.get(lang, 0) + n
    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:6]
    whole = sum(totals.values()) or 1
    rows = []
    for i, (lang, n) in enumerate(top):
        pct = 100 * n / whole
        y = 52 + i * 34
        rows.append(
            f'<text x="36" y="{y + 12}" font-size="14">{escape(lang)}</text>'
            f'<rect x="170" y="{y}" width="560" height="14" rx="7" fill="{LINE}"/>'
            f'<rect class="bar" style="animation-delay:{i * 0.1:.1f}s" x="170" y="{y}" '
            f'width="{560 * pct / 100:.1f}" height="14" rx="7" fill="{ACCENTS[i]}"/>'
            f'<text x="750" y="{y + 12}" class="muted">{pct:.1f}%</text>')
    return wrap(900, 60 + 34 * len(top), "Linguagens mais usadas", "".join(rows))


LANES = [
    ("Front-end", ["React", "TypeScript", "Vue"]),
    ("Back-end", ["PHP", "Laravel", "MySQL", "Docker", "DataGrip"]),
    ("IA & dados", ["Python", "LLMs", "RAG", "Claude"]),
]


def flow_svg():
    """Animated pipelines: a pulse travels along each link, staggered per node."""
    NW, NH, GAP, X0 = 128, 44, 40, 50
    parts = []
    for li, (label, nodes) in enumerate(LANES):
        y = 56 + li * 92
        parts.append(f'<text x="{X0}" y="{y - 14}" class="muted" font-size="12" letter-spacing="2">{escape(label.upper())}</text>')
        for ni, name in enumerate(nodes):
            x = X0 + ni * (NW + GAP)
            color = ACCENTS[(li * 4 + ni) % len(ACCENTS)]
            parts.append(
                f'<g class="tile" style="animation-delay:{(li * 4 + ni) * 0.08:.2f}s">'
                f'<rect x="{x}" y="{y}" width="{NW}" height="{NH}" rx="12" fill="{CARD}" stroke="{color}" stroke-opacity=".6"/>'
                f'<text x="{x + NW / 2}" y="{y + 27}" text-anchor="middle" font-size="14">{escape(name)}</text></g>')
            if ni < len(nodes) - 1:
                x1, x2, yc = x + NW, x + NW + GAP, y + NH / 2
                path = f"M{x1} {yc} L{x2} {yc}"
                parts.append(f'<path d="{path}" stroke="{LINE}" stroke-width="2"/>')
                parts.append(
                    f'<circle r="4" fill="{color}"><animateMotion dur="2.4s" repeatCount="indefinite" '
                    f'begin="{ni * 0.8 + li * 0.3:.1f}s" path="{path}"/></circle>')
    height = 56 + (len(LANES) - 1) * 92 + NH + 28
    return wrap(900, height, "Stack atual em fluxo", "".join(parts))


def main():
    ASSETS.mkdir(exist_ok=True)
    stats, own = fetch_stats()
    (ASSETS / "stats.svg").write_text(stats_svg(stats), encoding="utf-8")
    (ASSETS / "languages.svg").write_text(languages_svg(own), encoding="utf-8")
    (ASSETS / "stack-flow.svg").write_text(flow_svg(), encoding="utf-8")


if __name__ == "__main__":
    main()
