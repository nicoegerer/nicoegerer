"""Generates profile/activity.svg and profile/trophies.svg in the hero-banner style.

Runs in the "Update profile cards" workflow. Needs GH_TOKEN (STATS_TOKEN, so private
contributions count) and USERNAME. `python3 scripts/profile_cards.py --mock` renders sample data.
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

BG, PANEL, BORDER = "#0d1117", "#161b22", "#30363d"
TEXT, MUTED, BLUE, VIOLET = "#e6edf3", "#8b949e", "#58a6ff", "#a371f7"
FONT = "'Segoe UI', Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
OUT = Path(__file__).resolve().parent.parent / "profile"

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(ownerAffiliations: OWNER, first: 100) { totalCount nodes { stargazerCount } }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        sys.exit(f"GraphQL error: {body['errors']}")
    u = body["data"]["user"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return {
        "days": [(d["date"], d["contributionCount"]) for d in days],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
        "followers": u["followers"]["totalCount"],
        "years": (dt.datetime.now(dt.timezone.utc)
                  - dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))).days // 365,
    }


def mock():
    random.seed(3)
    today = dt.date.today()
    days = [((today - dt.timedelta(days=i)).isoformat(), max(0, int(random.gauss(3, 3)))) for i in range(364, -1, -1)]
    return {"days": days, "commits": 126, "prs": 22, "issues": 18, "repos": 14, "stars": 1, "followers": 3, "years": 2}


# ---------------------------------------------------------------- activity graph
def activity_svg(days, n=31):
    days = days[-n:]
    W, H, L, R, T, B = 860, 260, 50, 25, 62, 40
    vals = [c for _, c in days]
    top = max(4, max(vals))
    top = top + (-top) % 4                      # nice round axis max
    pw, ph = W - L - R, H - T - B
    pts = [(L + i * pw / (n - 1), T + ph - v / top * ph) for i, v in enumerate(vals)]

    def smooth(p):                               # Catmull-Rom -> cubic Bezier
        d = f"M{p[0][0]:.1f},{p[0][1]:.1f}"
        for i in range(len(p) - 1):
            p0, p1, p2 = p[max(i - 1, 0)], p[i], p[i + 1]
            p3 = p[min(i + 2, len(p) - 1)]
            c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(T + ph, p1[1] + (p2[1] - p0[1]) / 6))
            c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(T + ph, p2[1] - (p3[1] - p1[1]) / 6))
            d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
        return d

    line = smooth(pts)
    area = f"{line} L{pts[-1][0]:.1f},{T + ph} L{pts[0][0]:.1f},{T + ph} Z"
    grid = "".join(
        f'<line x1="{L}" x2="{W - R}" y1="{T + ph - k / 4 * ph:.1f}" y2="{T + ph - k / 4 * ph:.1f}" stroke="{BORDER}" stroke-dasharray="3 5"/>'
        f'<text x="{L - 12}" y="{T + ph - k / 4 * ph + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{top * k // 4}</text>'
        for k in range(5))
    labels = "".join(
        f'<text x="{pts[i][0]:.1f}" y="{H - 16}" text-anchor="middle" font-size="11" fill="{MUTED}">'
        f'{dt.date.fromisoformat(days[i][0]).strftime("%b %d")}</text>'
        for i in range(0, n, 5))
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{BG}" stroke="{VIOLET}" stroke-width="2"/>'
        for (x, y), v in zip(pts, vals) if v)
    total = sum(vals)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<title>Contribution activity – last {n} days</title>
<defs>
  <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f6feb" stop-opacity=".45"/><stop offset="1" stop-color="#1f6feb" stop-opacity="0"/></linearGradient>
  <linearGradient id="stroke" x1="0" x2="1"><stop offset="0" stop-color="{BLUE}"/><stop offset="1" stop-color="{VIOLET}"/></linearGradient>
  <clipPath id="reveal"><rect x="0" y="0" width="0" height="{H}"><animate attributeName="width" from="0" to="{W}" dur="1.6s" fill="freeze"/></rect></clipPath>
</defs>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
<text x="25" y="36" font-size="18" font-weight="600" fill="{BLUE}">Contribution activity</text>
<text x="{W - 25}" y="36" text-anchor="end" font-size="13" fill="{MUTED}"><tspan fill="{TEXT}" font-weight="600">{total}</tspan> contributions · last {n} days</text>
{grid}{labels}
<g clip-path="url(#reveal)"><path d="{area}" fill="url(#fill)"/><path d="{line}" fill="none" stroke="url(#stroke)" stroke-width="2.5" stroke-linecap="round"/>{dots}</g>
</svg>'''


# ---------------------------------------------------------------- trophies
RANKS = ["C", "B", "A", "AA", "AAA", "S", "SS", "SSS"]
RANK_COLOR = {"C": ("#6e7681", "#30363d"), "B": ("#58a6ff", "#1f4f99"), "A": ("#a371f7", "#5a32a3"),
              "S": ("#f2cc60", "#9e6a03")}
TROPHIES = [  # title, key, thresholds for B, A, AA, AAA, S, SS, SSS
    ("Commits", "commits", [20, 100, 200, 500, 1000, 2000, 4000]),
    ("Pull Requests", "prs", [5, 20, 50, 100, 200, 500, 1000]),
    ("Issues", "issues", [5, 20, 50, 100, 200, 500, 1000]),
    ("Repositories", "repos", [5, 10, 20, 30, 50, 80, 100]),
    ("Stars", "stars", [1, 10, 30, 50, 100, 200, 1000]),
    ("Experience", "years", [1, 2, 3, 4, 5, 7, 10]),
]


def rank(value, th):
    r = 0
    for i, t in enumerate(th):
        if value >= t:
            r = i + 1
    return RANKS[r]


def trophies_svg(s):
    tw, gap, H = 132, 10, 150
    W = len(TROPHIES) * tw + (len(TROPHIES) - 1) * gap
    tiles = ""
    for i, (title, key, th) in enumerate(TROPHIES):
        x, v = i * (tw + gap), s[key]
        rk = rank(v, th)
        hi, lo = RANK_COLOR[rk[0]]  # SSS/SS/S -> gold, AAA/AA/A -> violet
        cx = x + tw / 2
        val = f"{v} yr{'s' if v != 1 else ''}" if key == "years" else str(v)
        tiles += f'''<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{i * 0.12:.2f}s" dur=".5s" fill="freeze"/>
  <rect x="{x + .5}" y=".5" width="{tw - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  <linearGradient id="cup{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{hi}"/><stop offset="1" stop-color="{lo}"/></linearGradient>
  <g transform="translate({cx - 22},18)">
    <path d="M8 0h28v14c0 9-6 16-14 16S8 23 8 14z" fill="url(#cup{i})"/>
    <path d="M8 4H2v5c0 6 4 9 8 9M36 4h6v5c0 6-4 9-8 9" fill="none" stroke="{hi}" stroke-width="2.5"/>
    <rect x="19" y="30" width="6" height="6" fill="{lo}"/><rect x="12" y="36" width="20" height="5" rx="2" fill="{hi}"/>
  </g>
  <text x="{cx}" y="83" text-anchor="middle" font-size="18" font-weight="800" fill="{hi}">{rk}</text>
  <text x="{cx}" y="108" text-anchor="middle" font-size="13" font-weight="600" fill="{TEXT}">{title}</text>
  <text x="{cx}" y="128" text-anchor="middle" font-size="12" fill="{MUTED}">{val}</text>
</g>'''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">
<title>GitHub trophies</title>{tiles}</svg>'''


def main():
    stats = mock() if "--mock" in sys.argv else fetch(os.environ["USERNAME"], os.environ["GH_TOKEN"])
    OUT.mkdir(exist_ok=True)
    (OUT / "activity.svg").write_text(activity_svg(stats["days"]))
    (OUT / "trophies.svg").write_text(trophies_svg(stats))
    print({k: v for k, v in stats.items() if k != "days"})


if __name__ == "__main__":
    main()
