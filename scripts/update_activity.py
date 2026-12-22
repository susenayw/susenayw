import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ROOT / "scripts" / "fonts"

USERNAME = os.environ.get("GITHUB_USERNAME", "susenayw")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

THEMES = {
    "dark": {
        "bg": "#0c0c0e",
        "surface": "#141418",
        "hairline": "#26262c",
        "ink": "#f2f2f5",
        "ink2": "#b4b4be",
        "ink3": "#7c7c88",
        "accent": "#f43f5e",
        "dot": "#26262d",
        "cal0": "#141418",
        "cal1": "#4c1d2b",
        "cal2": "#be185d",
        "cal3": "#f2f2f5",
        "cal3_text": "#0c0c0e",
    },
    "light": {
        "bg": "#f4f4f6",
        "surface": "#ebecef",
        "hairline": "#dcdce0",
        "ink": "#141416",
        "ink2": "#44444a",
        "ink3": "#6e6e77",
        "accent": "#e11d48",
        "dot": "#d8d8de",
        "cal0": "#ebecef",
        "cal1": "#fce7f3",
        "cal2": "#f472b6",
        "cal3": "#141416",
        "cal3_text": "#ffffff",
    },
}

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 3,
}

FONT_SANS = "'SUSE', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, monospace"

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
            weekday
          }
        }
      }
    }
  }
}
"""


def load_font_style() -> str:
    suse_b64 = base64.b64encode((FONTS / "suse-400.woff2").read_bytes()).decode("ascii")
    jb_b64 = base64.b64encode((FONTS / "jbmono-500.woff2").read_bytes()).decode("ascii")
    return f"""  <style>
    @font-face {{
      font-family: 'SUSE';
      font-style: normal;
      font-weight: 100 900;
      src: url(data:font/woff2;base64,{suse_b64}) format('woff2');
    }}
    @font-face {{
      font-family: 'JetBrains Mono';
      font-style: normal;
      font-weight: 100 900;
      src: url(data:font/woff2;base64,{jb_b64}) format('woff2');
    }}
  </style>"""


def fetch_github_stats(username: str, token: str) -> dict:
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required to query the GitHub GraphQL API.")
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-readme-updater",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")

    user = data["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    last_3_weeks = cal["weeks"][-3:]

    grid: list[tuple[int, int] | None] = [None] * 21
    for r, week in enumerate(last_3_weeks):
        for day in week["contributionDays"]:
            c = int(day["weekday"])
            day_num = int(day["date"].split("-")[2])
            lvl = LEVEL_MAP.get(day["contributionLevel"], 0)
            grid[r * 7 + c] = (day_num, lvl)

    return {
        "contributions": int(cal["totalContributions"]),
        "public_repos": int(user["repositories"]["totalCount"]),
        "followers": int(user["followers"]["totalCount"]),
        "grid": grid,
    }


def build_activity_svg(stats: dict, theme: str, font_style: str) -> str:
    t = THEMES[theme]
    tid = f"dots_activity_{theme}"
    weekdays = ["S", "M", "T", "W", "T", "F", "S"]
    cal_svg = []

    for c, wd in enumerate(weekdays):
        cx = 408 + c * 62 + 27
        cal_svg.append(
            f'  <text x="{cx}" y="144" text-anchor="middle" fill="{t["ink3"]}" '
            f'font-family="{FONT_MONO}" font-size="11" font-weight="500">{wd}</text>'
        )

    for idx, item in enumerate(stats["grid"]):
        if item is None:
            continue
        day, lvl = item
        r, c = divmod(idx, 7)
        x = 408 + c * 62
        y = 154 + r * 36
        fill = t[f"cal{lvl}"]
        stroke = t["accent"] if lvl == 2 else (t["ink"] if lvl == 3 else t["hairline"])
        txt_col = t["cal3_text"] if lvl == 3 else (t["ink"] if lvl > 0 else t["ink3"])
        cal_svg.append(
            f'  <rect x="{x}" y="{y}" width="54" height="28" rx="6" fill="{fill}" stroke="{stroke}" />\n'
            f'  <text x="{x+27}" y="{y+18}" text-anchor="middle" fill="{txt_col}" '
            f'font-family="{FONT_MONO}" font-size="11.5" font-weight="500">{day}</text>'
        )

    w, h = 900, 290
    cal_block = "\n".join(cal_svg)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">
{font_style}
  <rect width="{w}" height="{h}" rx="18" fill="{t['bg']}" />
  <defs>
    <pattern id="{tid}" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="10" cy="10" r="1.15" fill="{t['dot']}" />
    </pattern>
  </defs>
  <rect width="{w}" height="{h}" rx="18" fill="url(#{tid})" />
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="17.5" stroke="{t['hairline']}" />
  <text x="44" y="64" fill="{t['ink']}" font-family="{FONT_SANS}" font-size="26" font-weight="800" letter-spacing="-0.5">ACTIVITY</text>
  <text x="44" y="90" fill="{t['ink2']}" font-family="{FONT_SANS}" font-size="13.5" font-weight="400">What I&apos;m listening to, up to, and shipping lately.</text>

  <rect x="44" y="114" width="320" height="150" rx="16" fill="{t['surface']}" stroke="{t['hairline']}" />
  <text x="64" y="152" fill="{t['ink2']}" font-family="{FONT_SANS}" font-size="13.5" font-weight="400">Contributions this year</text>
  <text x="344" y="154" text-anchor="end" fill="{t['ink']}" font-family="{FONT_SANS}" font-size="24" font-weight="700">{stats['contributions']}</text>
  <text x="64" y="196" fill="{t['ink2']}" font-family="{FONT_SANS}" font-size="13.5" font-weight="400">Public repos</text>
  <text x="344" y="198" text-anchor="end" fill="{t['ink']}" font-family="{FONT_SANS}" font-size="24" font-weight="700">{stats['public_repos']}</text>
  <text x="64" y="240" fill="{t['ink2']}" font-family="{FONT_SANS}" font-size="13.5" font-weight="400">Followers</text>
  <text x="344" y="242" text-anchor="end" fill="{t['ink']}" font-family="{FONT_SANS}" font-size="24" font-weight="700">{stats['followers']}</text>

  <rect x="388" y="114" width="468" height="150" rx="16" fill="{t['surface']}" stroke="{t['hairline']}" />
  <text x="408" y="128" fill="{t['ink3']}" font-family="{FONT_MONO}" font-size="11" font-weight="700">LAST 21 DAYS</text>
{cal_block}
</svg>
"""


def main() -> int:
    font_style = load_font_style()
    stats = fetch_github_stats(USERNAME, TOKEN)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        svg = build_activity_svg(stats, theme, font_style)
        (ASSETS / f"activity-{theme}.svg").write_text(svg, encoding="utf-8")
    print(
        f"Updated Activity SVGs for {USERNAME}: "
        f"{stats['contributions']} contributions, "
        f"{stats['public_repos']} public repos, "
        f"{stats['followers']} followers."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
