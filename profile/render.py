#!/usr/bin/env python3
"""
Cybersecurity SOC-themed animated SVG card generator for HIRUSHAN0831/HIRUSHAN0831.

Generates all SVG cards into profile/cards/ using:
- Embedded subsetted WOFF fonts (Bricolage Grotesque 500/700/800, Fragment Mono)
- Exact hmtx glyph width measurement
- Simple Icons brand SVG paths from profile/icons.json
- Live GitHub GraphQL API data via GITHUB_TOKEN (with clearly labelled sample fallback)
- Pure CSS keyframes & SMIL animations (zero JS, GitHub sandbox compatible)
- prefers-reduced-motion support and STATIC=1 final-frame mode
"""

from __future__ import annotations

import base64
import datetime as dt
import io
import json
import math
import os
import random
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from fontTools.subset import Options as SubsetOptions
from fontTools.subset import Subsetter
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Paths & Runtime Flags
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = Path(__file__).resolve().parent
FONTS_DIR = PROFILE_DIR / "fonts"
CARDS_DIR = PROFILE_DIR / "cards"
ICONS_PATH = PROFILE_DIR / "icons.json"

STATIC_MODE = os.environ.get("STATIC", "0").strip() in ("1", "true", "TRUE", "yes")
USERNAME = os.environ.get("GITHUB_USERNAME", "HIRUSHAN0831").strip() or "HIRUSHAN0831"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# Color Palette (SOC Cybersecurity Theme)
# ---------------------------------------------------------------------------
BG = "#080C10"
CARD_BG = "#0D1117"
CARD_BORDER = "#263238"
TEXT_PRIMARY = "#E6EDF3"
TEXT_MUTED = "#8B949E"
CYBER_GREEN = "#39E58C"
INTEL_BLUE = "#58A6FF"
WARN_AMBER = "#FFB454"
THREAT_RED = "#FF5252"
METALLIC_SILVER = "#B0BEC5"

HEAT_SCALE = [
    "#161B22",
    "#123524",
    "#1B6740",
    "#269E5E",
    "#39E58C",
    "#9AFFBD",
]

LANG_COLORS = {
    "Python": "#3572A5",
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "C": "#A8B9CC",
    "C#": "#9B4F96",
    "HTML": "#E34C26",
    "CSS": "#38BDF8",
    "Shell": "#89E051",
    "SQL": "#58A6FF",
    "Java": "#B07219",
    "C++": "#F34B7D",
    "PHP": "#4F5D95",
}

# ---------------------------------------------------------------------------
# Personal Profile Metadata
# ---------------------------------------------------------------------------
PROFILE = {
    "name": "Hirushan Rajapaksha",
    "username": USERNAME,
    "role": "Computer Science Undergraduate",
    "specialization": "Cybersecurity",
    "university": "University of Kelaniya",
    "location": "Sri Lanka",
    "exploring": "Currently exploring Cybersecurity and Full-Stack Development",
    "email": "hirushanpramuditha36@gmail.com",
    "portfolio": "https://hirushanrajapaksha.dev/",
    "linkedin": "https://www.linkedin.com/in/hirushan-rajapaksha-432023332",
    "github": f"https://github.com/{USERNAME}",
    "roles_cycle": [
        "Computer Science Undergraduate",
        "Cybersecurity Enthusiast",
        "MERN Stack Developer",
        "CTF Enthusiast",
        "Graphic Designer",
    ],
}

# ---------------------------------------------------------------------------
# XML & Formatting Utilities
# ---------------------------------------------------------------------------
def esc(text: Any) -> str:
    return _xml_escape(str(text), {'"': "&quot;", "'": "&apos;"})


def fmt_num(n: int | float) -> str:
    n_int = int(round(n))
    if n_int >= 1_000_000:
        return f"{n_int / 1_000_000:.1f}M"
    if n_int >= 10_000:
        return f"{n_int / 1_000:.1f}K"
    return f"{n_int:,}"


def fmt_date_short(iso_date: str) -> str:
    try:
        d = dt.date.fromisoformat(iso_date[:10])
        return d.strftime("%b %d, %Y")
    except Exception:
        return iso_date


def fmt_month_day(iso_date: str) -> str:
    try:
        d = dt.date.fromisoformat(iso_date[:10])
        return d.strftime("%b %d")
    except Exception:
        return iso_date


# ---------------------------------------------------------------------------
# Font Manager: hmtx Exact Width Measurement + FontTools WOFF Subsetting
# ---------------------------------------------------------------------------
class FontManager:
    FONT_FILES = {
        ("Bricolage Grotesque", 500): FONTS_DIR / "BricolageGrotesque-500.woff",
        ("Bricolage Grotesque", 700): FONTS_DIR / "BricolageGrotesque-700.woff",
        ("Bricolage Grotesque", 800): FONTS_DIR / "BricolageGrotesque-800.woff",
        ("Fragment Mono", 400): FONTS_DIR / "FragmentMono-400.woff",
    }

    def __init__(self) -> None:
        self._metrics: dict[tuple[str, int], dict[str, Any]] = {}
        for key, path in self.FONT_FILES.items():
            if not path.exists():
                raise FileNotFoundError(f"Missing font file: {path}")
            font = TTFont(str(path))
            upm = font["head"].unitsPerEm
            cmap = font.getBestCmap() or {}
            hmtx = font["hmtx"].metrics
            default_adv = hmtx.get("space", (int(upm * 0.5), 0))[0]
            self._metrics[key] = {
                "path": path,
                "upm": upm,
                "cmap": cmap,
                "hmtx": hmtx,
                "default_adv": default_adv,
            }
            font.close()

    def measure(self, text: str, family: str, weight: int, size: float, letter_spacing: float = 0.0) -> float:
        info = self._metrics[(family, weight)]
        cmap = info["cmap"]
        hmtx = info["hmtx"]
        upm = info["upm"]
        default_adv = info["default_adv"]
        total_units = 0
        for ch in text:
            gname = cmap.get(ord(ch))
            if gname and gname in hmtx:
                total_units += hmtx[gname][0]
            else:
                total_units += default_adv
        width = (total_units / upm) * size
        if len(text) > 1 and letter_spacing:
            width += (len(text) - 1) * letter_spacing
        return width

    def wrap_text(self, text: str, family: str, weight: int, size: float, max_width: float) -> list[str]:
        words = text.split(" ")
        lines: list[str] = []
        current = ""
        for w in words:
            candidate = w if not current else f"{current} {w}"
            if self.measure(candidate, family, weight, size) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = w
        if current:
            lines.append(current)
        return lines

    def subset_css(self, char_map: dict[tuple[str, int], set[str]]) -> str:
        rules: list[str] = []
        for (family, weight), chars in char_map.items():
            if not chars:
                continue
            path = self._metrics[(family, weight)]["path"]
            font = TTFont(str(path))
            opts = SubsetOptions()
            opts.flavor = "woff"
            opts.layout_features = ["kern", "liga"]
            opts.desubroutinize = True
            subsetter = Subsetter(options=opts)
            subsetter.populate(text="".join(sorted(chars)))
            subsetter.subset(font)
            buf = io.BytesIO()
            font.save(buf)
            font.close()
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            rules.append(
                f"@font-face{{"
                f"font-family:'{family}';"
                f"font-style:normal;"
                f"font-weight:{weight};"
                f"src:url(data:font/woff;base64,{b64}) format('woff');"
                f"}}"
            )
        return "\n".join(rules)


class CardCharTracker:
    """Tracks exact characters used per (family, weight) for minimal WOFF subsetting."""

    def __init__(self) -> None:
        self.chars: dict[tuple[str, int], set[str]] = {
            ("Bricolage Grotesque", 500): set(),
            ("Bricolage Grotesque", 700): set(),
            ("Bricolage Grotesque", 800): set(),
            ("Fragment Mono", 400): set(),
        }

    def add(self, text: str, family: str, weight: int) -> str:
        self.chars[(family, weight)].update(str(text))
        return str(text)


# ---------------------------------------------------------------------------
# Icons Loader
# ---------------------------------------------------------------------------
def load_icons() -> dict[str, dict[str, str]]:
    with ICONS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# GitHub Data Retrieval (GraphQL primary + REST fallback + Sample fallback)
# ---------------------------------------------------------------------------
GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    createdAt
    avatarUrl(size: 400)
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) {
      totalCount
    }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            weekday
          }
        }
      }
    }
  }
}
"""


def _http_json(url: str, headers: dict[str, str], payload: dict | None = None, timeout: int = 12) -> Any:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_profile_views(username: str) -> int | None:
    """Fetch live profile view count from Komarev ghpvc badge SVG."""
    try:
        req = urllib.request.Request(
            f"https://komarev.com/ghpvc/?username={username}",
            headers={"User-Agent": f"{username}-profile-renderer"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            svg_text = resp.read().decode("utf-8", errors="ignore")
        matches = re.findall(r"<text[^>]*>\s*([0-9][0-9,]*)\s*</text>", svg_text)
        if matches:
            return int(matches[-1].replace(",", ""))
    except Exception:
        pass
    return None


def compute_streaks(days: list[dict[str, Any]]) -> dict[str, Any]:
    if not days:
        return {
            "total": 0,
            "current": 0,
            "current_start": "",
            "current_end": "",
            "longest": 0,
            "longest_start": "",
            "longest_end": "",
            "first_date": "",
            "last_date": "",
        }
    total = sum(d["count"] for d in days)
    longest = 0
    longest_start = longest_end = ""
    run = 0
    run_start = ""
    for d in days:
        if d["count"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run > longest:
                longest = run
                longest_start = run_start
                longest_end = d["date"]
        else:
            run = 0

    # Current streak: allow today (last day) to be 0 if yesterday > 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    current = 0
    current_end = days[idx]["date"] if idx >= 0 and days[idx]["count"] > 0 else days[-1]["date"]
    current_start = current_end
    while idx >= 0 and days[idx]["count"] > 0:
        current += 1
        current_start = days[idx]["date"]
        idx -= 1

    return {
        "total": total,
        "current": current,
        "current_start": current_start,
        "current_end": current_end,
        "longest": longest,
        "longest_start": longest_start or days[0]["date"],
        "longest_end": longest_end or days[-1]["date"],
        "first_date": days[0]["date"],
        "last_date": days[-1]["date"],
    }


def compute_rank(stats: dict[str, int]) -> tuple[str, float]:
    # Weighted logarithmic score -> rank coin (S, A+, A, A-, B+, B)
    score = (
        math.log10(stats["commits"] + 1) * 28
        + math.log10(stats["prs"] + 1) * 18
        + math.log10(stats["issues"] + 1) * 10
        + math.log10(stats["stars"] + 1) * 22
        + math.log10(stats["repos"] + 1) * 12
        + math.log10(stats["followers"] + 1) * 10
    )
    if score >= 145:
        return "S", min(99.0, score / 1.6)
    if score >= 115:
        return "A+", min(95.0, score / 1.5)
    if score >= 88:
        return "A", min(88.0, score / 1.4)
    if score >= 65:
        return "A-", min(80.0, score / 1.3)
    if score >= 42:
        return "B+", min(72.0, score / 1.2)
    return "B", max(55.0, score)


def build_sample_data() -> dict[str, Any]:
    """Clearly labelled deterministic sample data used only when real GitHub data is unavailable."""
    rng = random.Random(20260831)
    today = dt.date.today()
    # Align 53 weeks ending on today
    start = today - dt.timedelta(days=52 * 7 + today.weekday() + 1)
    if (today - start).days >= 53 * 7:
        start += dt.timedelta(days=7)
    days: list[dict[str, Any]] = []
    cur = start
    while cur <= today:
        dow = (cur.weekday() + 1) % 7  # 0=Sun..6=Sat
        base_prob = 0.62 if dow in (1, 2, 3, 4, 5) else 0.42
        if (today - cur).days < 14:
            base_prob = 0.85
        if rng.random() < base_prob:
            c = rng.choices([1, 2, 3, 4, 6, 9, 14], weights=[25, 22, 18, 14, 10, 7, 4])[0]
        else:
            c = 0
        days.append({"date": cur.isoformat(), "count": c, "weekday": dow})
        cur += dt.timedelta(days=1)

    # Ensure a clear memorable peak day and active streak
    if len(days) > 40:
        days[-23]["count"] = 18
        for k in range(1, 8):
            days[-k]["count"] = max(days[-k]["count"], 3 + (k % 4))

    # Group into 53 weeks (each list of up to 7 days)
    weeks: list[list[dict[str, Any]]] = []
    week: list[dict[str, Any]] = []
    for d in days:
        if d["weekday"] == 0 and week:
            weeks.append(week)
            week = []
        week.append(d)
    if week:
        weeks.append(week)
    weeks = weeks[-53:]
    flat_days = [d for w in weeks for d in w]

    streaks = compute_streaks(flat_days)
    languages = [
        {"name": "Python", "bytes": 184200, "color": LANG_COLORS["Python"]},
        {"name": "JavaScript", "bytes": 152400, "color": LANG_COLORS["JavaScript"]},
        {"name": "C", "bytes": 86500, "color": LANG_COLORS["C"]},
        {"name": "C#", "bytes": 62100, "color": LANG_COLORS["C#"]},
        {"name": "HTML", "bytes": 44800, "color": LANG_COLORS["HTML"]},
        {"name": "CSS", "bytes": 32900, "color": LANG_COLORS["CSS"]},
    ]
    total_bytes = sum(x["bytes"] for x in languages)
    for x in languages:
        x["pct"] = (x["bytes"] / total_bytes) * 100.0

    stats = {
        "commits": streaks["total"],
        "prs": 38,
        "issues": 24,
        "stars": 42,
        "repos": 22,
        "followers": 34,
        "contributed_to": 9,
        "yearly_contributions": streaks["total"],
        "profile_views": 871,
        "account_age_years": 2.4,
    }
    rank, rank_score = compute_rank(stats)
    return {
        "is_sample": True,
        "data_label": "SAMPLE TELEMETRY",
        "stats": stats,
        "rank": rank,
        "rank_score": rank_score,
        "languages": languages,
        "weeks": weeks,
        "days": flat_days,
        "streaks": streaks,
    }


def fetch_github_data() -> dict[str, Any]:
    """Fetch real GitHub data via GraphQL API when GITHUB_TOKEN is provided."""
    if GITHUB_TOKEN:
        try:
            res = _http_json(
                "https://api.github.com/graphql",
                headers={
                    "Authorization": f"Bearer {GITHUB_TOKEN}",
                    "Content-Type": "application/json",
                    "User-Agent": f"{USERNAME}-profile-renderer",
                },
                payload={"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}},
                timeout=15,
            )
            user = (res.get("data") or {}).get("user")
            if user:
                cal = user["contributionsCollection"]["contributionCalendar"]
                weeks_raw = cal["weeks"][-53:]
                weeks: list[list[dict[str, Any]]] = []
                flat_days: list[dict[str, Any]] = []
                for w in weeks_raw:
                    w_list = []
                    for d in w["contributionDays"]:
                        item = {
                            "date": d["date"],
                            "count": int(d["contributionCount"]),
                            "weekday": int(d["weekday"]),
                        }
                        w_list.append(item)
                        flat_days.append(item)
                    weeks.append(w_list)

                repo_nodes = user["repositories"]["nodes"] or []
                total_stars = sum(int(r.get("stargazerCount", 0)) for r in repo_nodes)
                lang_bytes: dict[str, int] = {}
                lang_colors: dict[str, str] = {}
                for r in repo_nodes:
                    for edge in (r.get("languages") or {}).get("edges") or []:
                        lname = edge["node"]["name"]
                        lsize = int(edge["size"])
                        lang_bytes[lname] = lang_bytes.get(lname, 0) + lsize
                        if edge["node"].get("color"):
                            lang_colors[lname] = edge["node"]["color"]

                sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
                total_bytes = sum(b for _, b in sorted_langs) or 1
                languages = [
                    {
                        "name": name,
                        "bytes": sz,
                        "pct": (sz / total_bytes) * 100.0,
                        "color": LANG_COLORS.get(name, lang_colors.get(name, INTEL_BLUE)),
                    }
                    for name, sz in sorted_langs
                ]
                if not languages:
                    languages = build_sample_data()["languages"]

                created_dt = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
                age_years = max(0.1, (dt.datetime.now(dt.timezone.utc) - created_dt).days / 365.25)

                cc = user["contributionsCollection"]
                commits = int(cc["totalCommitContributions"]) + int(cc.get("restrictedContributionsCount", 0))
                prs = max(int(user["pullRequests"]["totalCount"]), int(cc["totalPullRequestContributions"]))
                issues = max(int(user["issues"]["totalCount"]), int(cc["totalIssueContributions"]))
                streaks = compute_streaks(flat_days)

                profile_views = fetch_profile_views(USERNAME)
                stats = {
                    "commits": commits,
                    "prs": prs,
                    "issues": issues,
                    "stars": total_stars,
                    "repos": int(user["repositories"]["totalCount"]),
                    "followers": int(user["followers"]["totalCount"]),
                    "contributed_to": int(user["repositoriesContributedTo"]["totalCount"]),
                    "yearly_contributions": int(cal["totalContributions"]),
                    "profile_views": profile_views if profile_views is not None else 871,
                    "account_age_years": round(age_years, 1),
                }
                rank, rank_score = compute_rank(stats)
                return {
                    "is_sample": False,
                    "data_label": "LIVE TELEMETRY",
                    "stats": stats,
                    "rank": rank,
                    "rank_score": rank_score,
                    "languages": languages,
                    "weeks": weeks,
                    "days": flat_days,
                    "streaks": streaks,
                }
        except Exception as e:
            print(f"[warn] GraphQL fetch failed ({type(e).__name__}); using sample fallback.")

    # Public REST fallback for basic stats if reachable, else clearly labelled sample data
    sample = build_sample_data()
    try:
        user = _http_json(
            f"https://api.github.com/users/{USERNAME}",
            headers={"User-Agent": f"{USERNAME}-profile-renderer", "Accept": "application/vnd.github+json"},
            timeout=8,
        )
        repos = _http_json(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
            headers={"User-Agent": f"{USERNAME}-profile-renderer", "Accept": "application/vnd.github+json"},
            timeout=8,
        )
        if isinstance(user, dict) and user.get("login"):
            sample["stats"]["followers"] = int(user.get("followers", sample["stats"]["followers"]))
            sample["stats"]["repos"] = int(user.get("public_repos", sample["stats"]["repos"]))
            if isinstance(repos, list):
                own_repos = [r for r in repos if not r.get("fork")]
                sample["stats"]["stars"] = sum(int(r.get("stargazers_count", 0)) for r in own_repos)
                lang_bytes: dict[str, int] = {}
                for r in own_repos:
                    lurl = r.get("languages_url")
                    if not lurl:
                        continue
                    try:
                        lmap = _http_json(
                            lurl,
                            headers={"User-Agent": f"{USERNAME}-profile-renderer", "Accept": "application/vnd.github+json"},
                            timeout=6,
                        )
                        if isinstance(lmap, dict):
                            for lg, sz in lmap.items():
                                lang_bytes[lg] = lang_bytes.get(lg, 0) + int(sz)
                    except Exception:
                        lg = r.get("language")
                        if lg:
                            lang_bytes[lg] = lang_bytes.get(lg, 0) + 1
                if lang_bytes:
                    top = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
                    tot = sum(v for _, v in top) or 1
                    sample["languages"] = [
                        {
                            "name": k,
                            "bytes": v,
                            "pct": (v / tot) * 100.0,
                            "color": LANG_COLORS.get(k, INTEL_BLUE),
                        }
                        for k, v in top
                    ]
            sample["rank"], sample["rank_score"] = compute_rank(sample["stats"])
            sample["data_label"] = "PARTIAL SAMPLE · SET GITHUB_TOKEN"
    except Exception:
        pass
    pv = fetch_profile_views(USERNAME)
    if pv is not None:
        sample["stats"]["profile_views"] = pv
    return sample


# ---------------------------------------------------------------------------
# Matching Cybersecurity Holographic 3D Earth & ~450-Tile Sampling
# ---------------------------------------------------------------------------
def build_cyber_emblem_image() -> Image.Image:
    """Render a matching 240x240 raster of the Holographic Cyber Earth for 450-tile sampling."""
    size = 240
    cx = cy = size / 2.0
    img = Image.new("RGB", (size, size), (6, 12, 20))
    px = img.load()
    for y in range(size):
        for x in range(size):
            nx = (x - cx) / (size * 0.46)
            ny = (y - cy) / (size * 0.46)
            d = math.hypot(nx, ny)
            if d <= 1.0:
                # 3D sphere lighting from top-left (-0.42, -0.42, 0.80)
                nz = math.sqrt(max(0.0, 1.0 - d * d))
                light = max(0.08, min(1.0, -nx * 0.42 - ny * 0.42 + nz * 0.82))
                rim = (1.0 - nz) ** 2.4
                r = int(min(255, 8 + light * 14 + rim * 26))
                g = int(min(255, 22 + light * 48 + rim * 120))
                b = int(min(255, 42 + light * 92 + rim * 115))
                px[x, y] = (r, g, b)
            else:
                px[x, y] = (6, 12, 20)

    draw = ImageDraw.Draw(img)
    # Stylized emerald continents matching the vector globe
    land_polys = [
        # Europe + Africa
        [(94, 54), (118, 48), (132, 62), (124, 82), (102, 86), (92, 72)],
        [(98, 92), (128, 94), (138, 120), (128, 160), (112, 174), (98, 146), (90, 114)],
        # Asia + India/Sri Lanka + SE Asia
        [(134, 52), (178, 56), (194, 78), (186, 108), (166, 118), (154, 134), (144, 114), (132, 92)],
        # Australia
        [(168, 146), (192, 144), (196, 166), (176, 172)],
        # Americas (left edge)
        [(36, 62), (64, 58), (74, 84), (62, 104), (44, 96)],
        [(56, 114), (74, 120), (78, 154), (64, 176), (52, 152)],
    ]
    for poly in land_polys:
        draw.polygon(poly, fill=(32, 148, 96), outline=(57, 229, 140))

    # Bright telemetry ping near Sri Lanka / Indian Ocean
    draw.ellipse((150, 126, 162, 138), fill=(154, 255, 189))
    return img


def cyber_emblem_svg(scale: float = 1.0, id_prefix: str = "emb") -> str:
    """Crisp animated 3D Holographic Cyber Earth centered at (0, 0) in a 200x200 space."""
    # Seamless 240px-wide stylized world continent strip (repeated twice for smooth infinite rotation)
    land_paths = (
        # North & South America
        "M -98 -44 L -76 -52 L -60 -38 L -56 -16 L -70 -2 L -84 -10 L -94 -26 Z "
        "M -68 6 L -50 12 L -44 38 L -54 64 L -66 56 L -72 28 Z "
        # Europe & Africa
        "M -18 -54 L 8 -60 L 22 -44 L 16 -24 L -4 -20 L -18 -34 Z "
        "M -12 -12 L 16 -10 L 28 14 L 18 52 L 2 64 L -12 36 L -20 8 Z "
        # Asia, India, Sri Lanka & SE Asia
        "M 24 -56 L 70 -52 L 92 -32 L 88 -4 L 68 8 L 54 24 L 46 28 L 38 10 L 24 -8 Z "
        # Australia
        "M 66 34 L 92 32 L 98 54 L 76 62 L 62 48 Z "
        # Greenland / Arctic accent
        "M -46 -72 L -20 -74 L -16 -60 L -42 -58 Z"
    )
    spin_cls = "" if STATIC_MODE else "earth-spin"
    ping_cls = "" if STATIC_MODE else "earth-ping"
    return f"""
    <g transform="scale({scale:.4f})">
      <!-- Deep Ocean 3D Sphere Base -->
      <circle cx="0" cy="0" r="100" fill="url(#{id_prefix}Ocean)"/>

      <!-- Subtle Latitude & Longitude Telemetry Grid -->
      <g fill="none" stroke="{INTEL_BLUE}" stroke-opacity="0.22" stroke-width="0.9">
        <ellipse cx="0" cy="0" rx="100" ry="34"/>
        <ellipse cx="0" cy="0" rx="100" ry="68"/>
        <line x1="-100" y1="0" x2="100" y2="0"/>
        <ellipse cx="0" cy="0" rx="34" ry="100"/>
        <ellipse cx="0" cy="0" rx="68" ry="100"/>
        <line x1="0" y1="-100" x2="0" y2="100"/>
      </g>

      <!-- Rotating Stylized Cyber-Green Continents (seamless 240px wrap) -->
      <g class="{spin_cls}">
        <g transform="translate(0, 0)">
          <path d="{land_paths}" fill="url(#{id_prefix}LandGrad)" stroke="{CYBER_GREEN}" stroke-opacity="0.7" stroke-width="1.1" stroke-linejoin="round"/>
          <!-- Cyber Network Arcs across Globe -->
          <path d="M 48 26 Q 12 -18 -64 -24" fill="none" stroke="{CYBER_GREEN}" stroke-opacity="0.65" stroke-width="1.2" stroke-dasharray="3 3"/>
          <path d="M 48 26 Q 28 -16 4 -36" fill="none" stroke="{INTEL_BLUE}" stroke-opacity="0.7" stroke-width="1.2" stroke-dasharray="3 3"/>
          <path d="M 48 26 Q 68 38 80 46" fill="none" stroke="{WARN_AMBER}" stroke-opacity="0.65" stroke-width="1.1" stroke-dasharray="3 3"/>
          <!-- Sri Lanka Primary SOC Node Ping -->
          <circle class="{ping_cls}" cx="48" cy="26" r="7" fill="none" stroke="{CYBER_GREEN}" stroke-width="1.4"/>
          <circle cx="48" cy="26" r="3" fill="#9AFFBD"/>
          <circle cx="-64" cy="-24" r="2.2" fill="{INTEL_BLUE}"/>
          <circle cx="4" cy="-36" r="2.2" fill="{CYBER_GREEN}"/>
          <circle cx="80" cy="46" r="2.2" fill="{WARN_AMBER}"/>
        </g>
        <g transform="translate(240, 0)">
          <path d="{land_paths}" fill="url(#{id_prefix}LandGrad)" stroke="{CYBER_GREEN}" stroke-opacity="0.7" stroke-width="1.1" stroke-linejoin="round"/>
          <path d="M 48 26 Q 12 -18 -64 -24" fill="none" stroke="{CYBER_GREEN}" stroke-opacity="0.65" stroke-width="1.2" stroke-dasharray="3 3"/>
          <path d="M 48 26 Q 28 -16 4 -36" fill="none" stroke="{INTEL_BLUE}" stroke-opacity="0.7" stroke-width="1.2" stroke-dasharray="3 3"/>
          <circle cx="48" cy="26" r="3" fill="#9AFFBD"/>
          <circle cx="-64" cy="-24" r="2.2" fill="{INTEL_BLUE}"/>
          <circle cx="4" cy="-36" r="2.2" fill="{CYBER_GREEN}"/>
        </g>
      </g>

      <!-- 3D Planetary Shading (Day/Night Terminator + Atmospheric Rim Glow) -->
      <circle cx="0" cy="0" r="100" fill="url(#{id_prefix}Shadow)"/>
      <circle cx="0" cy="0" r="99" fill="none" stroke="url(#{id_prefix}AtmosRim)" stroke-width="3.2"/>

      <!-- Crisp Specular Atmospheric Highlight -->
      <ellipse cx="-34" cy="-38" rx="34" ry="18" transform="rotate(-32 -34 -38)" fill="#FFFFFF" opacity="0.14"/>
    </g>"""


def sample_avatar_tiles(img: Image.Image, radius: float = 100.0, grid_n: int = 24) -> list[dict[str, Any]]:
    """Sample ~450 circular tiles from the avatar image."""
    small = img.resize((grid_n, grid_n), Image.Resampling.LANCZOS)
    rng = random.Random(831450)
    cell = (radius * 2.0) / grid_n
    tiles: list[dict[str, Any]] = []
    for gy in range(grid_n):
        for gx in range(grid_n):
            cx = -radius + (gx + 0.5) * cell
            cy = -radius + (gy + 0.5) * cell
            if math.hypot(cx, cy) <= radius - cell * 0.15:
                r, g, b = small.getpixel((gx, gy))
                angle = rng.uniform(0, math.tau)
                dist = rng.uniform(55.0, 155.0)
                dx = math.cos(angle) * dist
                dy = math.sin(angle) * dist
                rot = rng.uniform(-160.0, 160.0)
                delay = rng.uniform(0.0, 1.35)
                tiles.append(
                    {
                        "x": cx - cell / 2.0,
                        "y": cy - cell / 2.0,
                        "w": cell + 0.45,
                        "color": f"#{r:02X}{g:02X}{b:02X}",
                        "dx": dx,
                        "dy": dy,
                        "rot": rot,
                        "delay": delay,
                    }
                )
    return tiles


# ---------------------------------------------------------------------------
# Shared SVG Card Chrome & Boilerplate
# ---------------------------------------------------------------------------
def svg_shell(
    width: int,
    height: int,
    css: str,
    defs: str,
    body: str,
    fonts: FontManager,
    tracker: CardCharTracker,
    title: str,
) -> str:
    font_css = fonts.subset_css(tracker.chars)
    reduced_motion_css = """
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.001ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.001ms !important;
  }
}
"""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">\n'
        f"<title>{esc(title)}</title>\n"
        f"<defs>\n"
        f"  <linearGradient id=\"cardBgGrad\" x1=\"0%\" y1=\"0%\" x2=\"100%\" y2=\"100%\">\n"
        f"    <stop offset=\"0%\" stop-color=\"#0E141B\"/>\n"
        f"    <stop offset=\"55%\" stop-color=\"{CARD_BG}\"/>\n"
        f"    <stop offset=\"100%\" stop-color=\"#0A0F15\"/>\n"
        f"  </linearGradient>\n"
        f"  <linearGradient id=\"borderSheen\" x1=\"0%\" y1=\"0%\" x2=\"100%\" y2=\"100%\">\n"
        f"    <stop offset=\"0%\" stop-color=\"#39E58C\" stop-opacity=\"0.35\"/>\n"
        f"    <stop offset=\"35%\" stop-color=\"{CARD_BORDER}\" stop-opacity=\"0.95\"/>\n"
        f"    <stop offset=\"75%\" stop-color=\"#37474F\" stop-opacity=\"0.8\"/>\n"
        f"    <stop offset=\"100%\" stop-color=\"#58A6FF\" stop-opacity=\"0.3\"/>\n"
        f"  </linearGradient>\n"
        f"  <pattern id=\"scanlines\" width=\"4\" height=\"4\" patternUnits=\"userSpaceOnUse\">\n"
        f"    <rect width=\"4\" height=\"1\" fill=\"#E6EDF3\" fill-opacity=\"0.018\"/>\n"
        f"  </pattern>\n"
        f"  <pattern id=\"microGrid\" width=\"32\" height=\"32\" patternUnits=\"userSpaceOnUse\">\n"
        f"    <path d=\"M 32 0 L 0 0 0 32\" fill=\"none\" stroke=\"#263238\" stroke-width=\"0.6\" stroke-opacity=\"0.32\"/>\n"
        f"  </pattern>\n"
        f"  <clipPath id=\"cardClip\">\n"
        f"    <rect x=\"1\" y=\"1\" width=\"{width - 2}\" height=\"{height - 2}\" rx=\"18\"/>\n"
        f"  </clipPath>\n"
        f"{defs}\n"
        f"</defs>\n"
        f"<style>\n{font_css}\n{css}\n{reduced_motion_css}\n</style>\n"
        f"<g clip-path=\"url(#cardClip)\">\n"
        f"  <rect x=\"0\" y=\"0\" width=\"{width}\" height=\"{height}\" fill=\"{BG}\"/>\n"
        f"  <rect x=\"1\" y=\"1\" width=\"{width - 2}\" height=\"{height - 2}\" rx=\"18\" fill=\"url(#cardBgGrad)\"/>\n"
        f"  <rect x=\"1\" y=\"1\" width=\"{width - 2}\" height=\"{height - 2}\" rx=\"18\" fill=\"url(#microGrid)\"/>\n"
        f"  <rect x=\"1\" y=\"1\" width=\"{width - 2}\" height=\"{height - 2}\" rx=\"18\" fill=\"url(#scanlines)\"/>\n"
        f"{circuit_accents(width, height)}\n"
        f"{body}\n"
        f"</g>\n"
        f"<rect x=\"1\" y=\"1\" width=\"{width - 2}\" height=\"{height - 2}\" rx=\"18\" "
        f"fill=\"none\" stroke=\"url(#borderSheen)\" stroke-width=\"1.5\"/>\n"
        f"</svg>\n"
    )


def circuit_accents(w: int, h: int) -> str:
    return (
        f'  <g stroke="#263238" stroke-width="1" fill="none" opacity="0.55">\n'
        f'    <path d="M 18 38 L 42 38 L 54 26 L 96 26"/>\n'
        f'    <circle cx="98" cy="26" r="2.2" fill="{CYBER_GREEN}" stroke="none" opacity="0.5"/>\n'
        f'    <path d="M {w - 18} {h - 32} L {w - 48} {h - 32} L {w - 62} {h - 18} L {w - 110} {h - 18}"/>\n'
        f'    <circle cx="{w - 112}" cy="{h - 18}" r="2.2" fill="{INTEL_BLUE}" stroke="none" opacity="0.5"/>\n'
        f"  </g>"
    )


def smil_or_empty(tag: str) -> str:
    return "" if STATIC_MODE else tag


# ---------------------------------------------------------------------------
# 1. Unified Minimal SOC Hero + Embedded Kali Terminal Card (1280 x 652)
# ---------------------------------------------------------------------------
def render_header(
    fonts: FontManager,
    icons: dict[str, dict[str, str]],
    data: dict[str, Any],
    avatar_img: Image.Image,
) -> str:
    W, H = 1280, 652
    tr = CardCharTracker()
    kali_ic = icons["kalilinux"]

    # Atom center in upper-left hero zone
    cx, cy = 228.0, 230.0

    # 52 weekly contribution radial bars
    weeks = data["weeks"][-52:]
    week_totals = [sum(d["count"] for d in w) for w in weeks]
    while len(week_totals) < 52:
        week_totals.insert(0, 0)
    max_week = max(week_totals) if max(week_totals) > 0 else 1

    radial_bars = []
    for i, total in enumerate(week_totals):
        angle_deg = (i / 52.0) * 360.0 - 90.0
        angle_rad = math.radians(angle_deg)
        ratio = math.sqrt(total / max_week) if total > 0 else 0.0
        r_in = 128.0
        r_out = r_in + 5.0 + ratio * 19.0
        x1 = cx + math.cos(angle_rad) * r_in
        y1 = cy + math.sin(angle_rad) * r_in
        x2 = cx + math.cos(angle_rad) * r_out
        y2 = cy + math.sin(angle_rad) * r_out
        if total == 0:
            col = "#1D2830"
        elif ratio < 0.35:
            col = HEAT_SCALE[2]
        elif ratio < 0.7:
            col = HEAT_SCALE[3]
        else:
            col = HEAT_SCALE[4]
        radial_bars.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{col}" stroke-width="2.2" stroke-linecap="round" opacity="0.82"/>'
        )

    # 8 orbiting technology logos on dashed outer circle r=168
    orbit_keys = ["python", "c", "csharp", "javascript", "react", "nodedotjs", "kalilinux", "wireshark"]
    orbit_r = 168.0
    orbit_nodes = []
    for idx, key in enumerate(orbit_keys):
        ic = icons[key]
        ang = (idx / len(orbit_keys)) * math.tau - math.pi / 2.0
        ox = math.cos(ang) * orbit_r
        oy = math.sin(ang) * orbit_r
        counter_anim = smil_or_empty(
            '<animateTransform attributeName="transform" type="rotate" '
            'from="0" to="-360" dur="36s" repeatCount="indefinite"/>'
        )
        orbit_nodes.append(
            f'<g transform="translate({ox:.1f},{oy:.1f})">\n'
            f'  <g>\n'
            f'    {counter_anim}\n'
            f'    <circle r="14.5" fill="#0B1219" stroke="{CARD_BORDER}" stroke-width="1.2"/>\n'
            f'    <circle r="12.8" fill="none" stroke="{ic["hex"]}" stroke-opacity="0.35" stroke-width="0.9"/>\n'
            f'    <g transform="translate(-7.8,-7.8) scale(0.65)">\n'
            f'      <path d="{ic["path"]}" fill="{ic["hex"]}"/>\n'
            f'    </g>\n'
            f'  </g>\n'
            f'</g>'
        )

    # 3D Cyber-Atom: 3 tilted elliptical shells + 6 orbiting glowing electrons + clustered 3D nucleus
    atom_rx, atom_ry = 114.0, 42.0
    atom_ellipse_d = f"M {-atom_rx:.1f} 0 A {atom_rx:.1f} {atom_ry:.1f} 0 1 0 {atom_rx:.1f} 0 A {atom_rx:.1f} {atom_ry:.1f} 0 1 0 {-atom_rx:.1f} 0 Z"
    atom_shells = [
        (-58.0, CYBER_GREEN, 5.4, 0.0, -2.7),
        (0.0, INTEL_BLUE, 6.6, -1.1, -4.4),
        (58.0, WARN_AMBER, 5.9, -2.0, -4.95),
    ]
    atom_orbits_svg = []
    for s_idx, (tilt, col, dur, begin1, begin2) in enumerate(atom_shells):
        if STATIC_MODE:
            e1 = f'<circle cx="{atom_rx * 0.82:.1f}" cy="{atom_ry * 0.56:.1f}" r="5.5" fill="{col}" stroke="#FFFFFF" stroke-width="1.2"/>'
            e2 = f'<circle cx="{-atom_rx * 0.78:.1f}" cy="{-atom_ry * 0.62:.1f}" r="4.5" fill="#E6EDF3" stroke="{col}" stroke-width="1.4"/>'
        else:
            e1 = (
                f'<g>\n'
                f'  <animateMotion dur="{dur:.2f}s" begin="{begin1:.2f}s" repeatCount="indefinite">\n'
                f'    <mpath href="#atomPath"/>\n'
                f'  </animateMotion>\n'
                f'  <circle r="11" fill="{col}" opacity="0.28"/>\n'
                f'  <circle r="5.2" fill="{col}" stroke="#FFFFFF" stroke-width="1.2"/>\n'
                f'</g>'
            )
            e2 = (
                f'<g>\n'
                f'  <animateMotion dur="{dur:.2f}s" begin="{begin2:.2f}s" repeatCount="indefinite">\n'
                f'    <mpath href="#atomPath"/>\n'
                f'  </animateMotion>\n'
                f'  <circle r="9" fill="{col}" opacity="0.22"/>\n'
                f'  <circle r="4.2" fill="#E6EDF3" stroke="{col}" stroke-width="1.3"/>\n'
                f'</g>'
            )
        atom_orbits_svg.append(
            f'<g transform="rotate({tilt:.1f})">\n'
            f'  <path d="{atom_ellipse_d}" fill="none" stroke="{col}" stroke-opacity="0.16" stroke-width="5"/>\n'
            f'  <path d="{atom_ellipse_d}" fill="none" stroke="{col}" stroke-opacity="0.72" stroke-width="1.6"/>\n'
            f'  <path d="{atom_ellipse_d}" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="0.7" stroke-dasharray="14 26"/>\n'
            f'  {e1}\n'
            f'  {e2}\n'
            f'</g>'
        )

    # Clustered 3D metallic-emerald & blue nucleons
    nucleons = [
        (-10, -8, 10.5, "nucGreen"),
        (11, -7, 10.0, "nucBlue"),
        (-11, 9, 9.8, "nucBlue"),
        (10, 10, 10.2, "nucGreen"),
        (0, -14, 9.2, "nucSilver"),
        (0, 14, 9.2, "nucSilver"),
        (0, 0, 12.0, "nucCore"),
    ]
    nucleus_svg = []
    for nx, ny, nr, gid in nucleons:
        nucleus_svg.append(
            f'<circle cx="{nx}" cy="{ny}" r="{nr:.1f}" fill="url(#{gid})" stroke="#080C10" stroke-opacity="0.5" stroke-width="0.9"/>'
            f'<ellipse cx="{nx - nr * 0.28:.1f}" cy="{ny - nr * 0.32:.1f}" rx="{nr * 0.34:.1f}" ry="{nr * 0.18:.1f}" '
            f'transform="rotate(-25 {nx - nr * 0.28:.1f} {ny - nr * 0.32:.1f})" fill="#FFFFFF" opacity="0.32"/>'
        )

    # Top slim Kali window bar
    top_cmd = tr.add("hirushan@kali: ~", "Fragment Mono", 400)
    online_txt = tr.add("online · usually replies in a commit", "Fragment Mono", 400)
    online_w = fonts.measure(online_txt, "Fragment Mono", 400, 11.0)
    live_tag = tr.add(data["data_label"], "Fragment Mono", 400)
    live_tag_w = fonts.measure(live_tag, "Fragment Mono", 400, 10.5) + 24.0

    # Right hero column
    rx = 456.0
    cmd_text = tr.add("hirushan@kali:~$ whoami", "Fragment Mono", 400)
    name_text = tr.add(PROFILE["name"], "Bricolage Grotesque", 800)
    name_w = fonts.measure(name_text, "Bricolage Grotesque", 800, 68.0)
    name_size = 68.0 if name_w <= 785.0 else round(68.0 * (785.0 / name_w), 1)

    roles = [tr.add(r, "Fragment Mono", 400) for r in PROFILE["roles_cycle"]]
    role_widths = [fonts.measure(r, "Fragment Mono", 400, 19.5) for r in roles]

    tw_css_parts = []
    tw_elements = []
    if STATIC_MODE:
        w0 = role_widths[0]
        tw_elements.append(
            f'<text x="{rx:.1f}" y="220" font-family="Fragment Mono" font-size="19.5" fill="{CYBER_GREEN}">{esc(roles[0])}</text>'
            f'<rect x="{rx + w0 + 6:.1f}" y="203" width="10" height="21" rx="2" fill="{CYBER_GREEN}"/>'
        )
    else:
        n_roles = max(1, len(roles))
        slot_p = 100.0 / n_roles
        tw_dur = n_roles * 3.5
        for i, (rtxt, rw) in enumerate(zip(roles, role_widths)):
            start_p = i * slot_p
            in_p = start_p + slot_p * 0.04
            cur_in_p = start_p + slot_p * 0.012
            typed_p = start_p + slot_p * 0.36
            hold_p = start_p + slot_p * 0.80
            erase_p = start_p + slot_p * 0.94
            end_p = start_p + slot_p * 0.98
            tw_css_parts.append(
                f"@keyframes twClip{i} {{\n"
                f"  0%, {start_p:.2f}% {{ width: 0px; }}\n"
                f"  {in_p:.2f}% {{ width: 0px; }}\n"
                f"  {typed_p:.2f}%, {hold_p:.2f}% {{ width: {rw + 4:.1f}px; }}\n"
                f"  {erase_p:.2f}%, 100% {{ width: 0px; }}\n"
                f"}}\n"
                f"@keyframes twCur{i} {{\n"
                f"  0%, {start_p:.2f}% {{ opacity: 0; transform: translateX(0px); }}\n"
                f"  {cur_in_p:.2f}% {{ opacity: 1; transform: translateX(0px); }}\n"
                f"  {typed_p:.2f}%, {hold_p:.2f}% {{ opacity: 1; transform: translateX({rw + 6:.1f}px); }}\n"
                f"  {erase_p:.2f}% {{ opacity: 1; transform: translateX(0px); }}\n"
                f"  {end_p:.2f}%, 100% {{ opacity: 0; transform: translateX(0px); }}\n"
                f"}}\n"
                f".tw-clip-{i} {{ animation: twClip{i} {tw_dur:.1f}s steps({max(len(rtxt), 10)}, end) infinite; }}\n"
                f".tw-cur-{i} {{ animation: twCur{i} {tw_dur:.1f}s steps({max(len(rtxt), 10)}, end) infinite; }}\n"
            )
            tw_elements.append(
                f'<clipPath id="twClipPath{i}"><rect class="tw-clip-{i}" x="{rx:.1f}" y="196" width="0" height="32"/></clipPath>\n'
                f'<text x="{rx:.1f}" y="220" clip-path="url(#twClipPath{i})" '
                f'font-family="Fragment Mono" font-size="19.5" fill="{CYBER_GREEN}">{esc(rtxt)}</text>\n'
                f'<g class="tw-cur-{i}">\n'
                f'  <rect class="blink-cur" x="{rx:.1f}" y="203" width="10" height="21" rx="2" fill="{CYBER_GREEN}"/>\n'
                f'</g>'
            )

    # Ultra-clean minimal credential strip
    cred_line = tr.add("University of Kelaniya  ·  Computer Science (Cybersecurity)  ·  Sri Lanka", "Bricolage Grotesque", 500)
    sub_explore = tr.add("Exploring Cybersecurity, Ethical Hacking & Full-Stack Engineering", "Fragment Mono", 400)

    # 4 Individual 3D Machined Cyber Badges (Stars removed)
    st = data["stats"]
    metrics = [
        (
            "FOLLOWERS",
            fmt_num(st["followers"]),
            INTEL_BLUE,
            "#153257",
            (
                f'<circle cx="7.5" cy="5.5" r="2.6" fill="none" stroke="{INTEL_BLUE}" stroke-width="1.4"/>'
                f'<path d="M 2.5 13.5 C 2.5 10.6 4.7 9.2 7.5 9.2 C 10.3 9.2 12.5 10.6 12.5 13.5" fill="none" stroke="{INTEL_BLUE}" stroke-width="1.4" stroke-linecap="round"/>'
                f'<circle cx="12.6" cy="6.2" r="1.8" fill="none" stroke="{INTEL_BLUE}" stroke-opacity="0.75" stroke-width="1.2"/>'
                f'<path d="M 12.8 9.6 C 14.3 9.9 15.4 11.1 15.5 13.1" fill="none" stroke="{INTEL_BLUE}" stroke-opacity="0.75" stroke-width="1.2" stroke-linecap="round"/>'
            ),
        ),
        (
            "REPOSITORIES",
            fmt_num(st["repos"]),
            WARN_AMBER,
            "#4C3311",
            (
                f'<path d="M 3.2 3.2 C 3.2 2.4 3.8 1.8 4.6 1.8 L 12.6 1.8 L 12.6 13.8 L 4.6 13.8 C 3.8 13.8 3.2 13.2 3.2 12.4 Z" fill="none" stroke="{WARN_AMBER}" stroke-width="1.35" stroke-linejoin="round"/>'
                f'<line x1="3.2" y1="11.0" x2="12.6" y2="11.0" stroke="{WARN_AMBER}" stroke-width="1.2"/>'
                f'<line x1="6.0" y1="5.0" x2="10.2" y2="5.0" stroke="{WARN_AMBER}" stroke-width="1.2" stroke-linecap="round"/>'
                f'<line x1="6.0" y1="7.6" x2="9.4" y2="7.6" stroke="{WARN_AMBER}" stroke-opacity="0.75" stroke-width="1.2" stroke-linecap="round"/>'
            ),
        ),
        (
            "YEARLY CONTRIBS",
            fmt_num(st["yearly_contributions"]),
            CYBER_GREEN,
            "#11452C",
            (
                f'<path d="M 1.8 10.2 L 5.0 10.2 L 7.0 4.2 L 9.8 12.2 L 11.8 7.8 L 14.2 7.8" fill="none" stroke="{CYBER_GREEN}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<circle cx="14.2" cy="7.8" r="1.4" fill="#9AFFBD"/>'
            ),
        ),
        (
            "PROFILE VIEWS",
            fmt_num(st.get("profile_views", 0)),
            "#38BDF8",
            "#103B52",
            (
                '<path d="M 1.5 8.0 C 3.4 4.4 5.7 3.2 8.0 3.2 C 10.3 3.2 12.6 4.4 14.5 8.0 C 12.6 11.6 10.3 12.8 8.0 12.8 C 5.7 12.8 3.4 11.6 1.5 8.0 Z" fill="none" stroke="#38BDF8" stroke-width="1.35" stroke-linejoin="round"/>'
                '<circle cx="8.0" cy="8.0" r="2.2" fill="none" stroke="#38BDF8" stroke-width="1.35"/>'
                '<circle cx="8.0" cy="8.0" r="0.9" fill="#E0F2FE"/>'
            ),
        ),
    ]
    bar_w = 782.0
    badge_gap = 14.0
    badge_w = (bar_w - badge_gap * (len(metrics) - 1)) / len(metrics)  # 185.0px
    badge_h = 70.0
    bar_y = 309.0
    metric_cells = []
    badge_defs = []
    badge_css_parts = []
    for idx, (lbl, val, col, dark_col, icon_svg) in enumerate(metrics):
        bx = rx + idx * (badge_w + badge_gap)
        tr.add(lbl, "Fragment Mono", 400)
        tr.add(val, "Bricolage Grotesque", 800)
        delay_s = idx * 1.15
        badge_defs.append(
            f'  <clipPath id="badgeClip{idx}"><rect x="{bx:.1f}" y="{bar_y:.1f}" width="{badge_w:.1f}" height="{badge_h:.1f}" rx="13"/></clipPath>\n'
            f'  <linearGradient id="badgeRim{idx}" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" stop-color="{col}" stop-opacity="0.72"/>\n'
            f'    <stop offset="45%" stop-color="#334352" stop-opacity="0.85"/>\n'
            f'    <stop offset="100%" stop-color="{col}" stop-opacity="0.38"/>\n'
            f'  </linearGradient>\n'
            f'  <radialGradient id="badgeGlow{idx}" cx="82%" cy="76%" r="65%">\n'
            f'    <stop offset="0%" stop-color="{col}" stop-opacity="0.16"/>\n'
            f'    <stop offset="100%" stop-color="{col}" stop-opacity="0"/>\n'
            f'  </radialGradient>'
        )
        if not STATIC_MODE:
            badge_css_parts.append(
                f".badge-shine-{idx} {{ animation: badgeShine 7.2s ease-in-out infinite {delay_s:.2f}s; opacity: 0; }}"
            )
        shine_el = (
            ""
            if STATIC_MODE
            else (
                f'    <g transform="translate({bx:.1f}, {bar_y:.1f})">\n'
                f'      <rect class="badge-shine-{idx}" x="-60" y="-6" width="48" height="{badge_h + 12:.1f}" fill="url(#badgeShineGrad)"/>\n'
                f'    </g>'
            )
        )
        metric_cells.append(
            f'<g>\n'
            f'  <!-- Soft Grounded 3D Cast Shadow -->\n'
            f'  <rect x="{bx + 2:.1f}" y="{bar_y + 9:.1f}" width="{badge_w - 4:.1f}" height="{badge_h:.1f}" rx="14" fill="#000000" opacity="0.52"/>\n'
            f'  <!-- 3D Extruded Bottom Chassis / Edge Depth -->\n'
            f'  <rect x="{bx:.1f}" y="{bar_y + 5.5:.1f}" width="{badge_w:.1f}" height="{badge_h:.1f}" rx="13" fill="{dark_col}" stroke="{col}" stroke-opacity="0.35" stroke-width="0.9"/>\n'
            f'  <!-- Sculpted Metallic Top Face -->\n'
            f'  <rect x="{bx:.1f}" y="{bar_y:.1f}" width="{badge_w:.1f}" height="{badge_h:.1f}" rx="13" fill="url(#badgeFaceGrad)" stroke="url(#badgeRim{idx})" stroke-width="1.25"/>\n'
            f'  <g clip-path="url(#badgeClip{idx})">\n'
            f'    <rect x="{bx:.1f}" y="{bar_y:.1f}" width="{badge_w:.1f}" height="{badge_h:.1f}" fill="url(#badgeGlow{idx})"/>\n'
            f'    <!-- Subtle Diagonal Glass Specular Reflection -->\n'
            f'    <polygon points="{bx:.1f},{bar_y:.1f} {bx + badge_w * 0.62:.1f},{bar_y:.1f} {bx + badge_w * 0.36:.1f},{bar_y + badge_h:.1f} {bx:.1f},{bar_y + badge_h:.1f}" fill="#FFFFFF" opacity="0.032"/>\n'
            f'    <!-- Top Machined Bevel Highlight -->\n'
            f'    <line x1="{bx + 14:.1f}" y1="{bar_y + 1.2:.1f}" x2="{bx + badge_w - 14:.1f}" y2="{bar_y + 1.2:.1f}" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1"/>\n'
            f'{shine_el}\n'
            f'    <!-- Bottom Glowing LED Accent Strip -->\n'
            f'    <rect x="{bx + 16:.1f}" y="{bar_y + badge_h - 3.2:.1f}" width="42" height="2.4" rx="1.2" fill="{col}" opacity="0.9"/>\n'
            f'  </g>\n'
            f'  <!-- Metric Label -->\n'
            f'  <circle cx="{bx + 16:.1f}" cy="{bar_y + 18.5:.1f}" r="3" fill="{col}"/>\n'
            f'  <text x="{bx + 25:.1f}" y="{bar_y + 22:.1f}" font-family="Fragment Mono" font-size="9.8" fill="#9AA7B5" letter-spacing="0.6">{esc(lbl)}</text>\n'
            f'  <!-- 3D Lifted Numeric Value -->\n'
            f'  <text x="{bx + 16:.1f}" y="{bar_y + 56.5:.1f}" font-family="Bricolage Grotesque" font-weight="800" font-size="27" fill="#04070B" opacity="0.75">{esc(val)}</text>\n'
            f'  <text x="{bx + 16:.1f}" y="{bar_y + 55:.1f}" font-family="Bricolage Grotesque" font-weight="800" font-size="27" fill="#F0F6FC">{esc(val)}</text>\n'
            f'  <!-- Recessed 3D Icon Socket -->\n'
            f'  <g transform="translate({bx + badge_w - 44:.1f}, {bar_y + 30:.1f})">\n'
            f'    <rect x="0" y="1.5" width="30" height="30" rx="9" fill="#05080C" opacity="0.8"/>\n'
            f'    <rect x="0" y="0" width="30" height="30" rx="9" fill="url(#badgeIconWell)" stroke="{col}" stroke-opacity="0.4" stroke-width="1"/>\n'
            f'    <g transform="translate(7, 7)">\n'
            f'      {icon_svg}\n'
            f'    </g>\n'
            f'  </g>\n'
            f'</g>'
        )

    # -----------------------------------------------------------------------
    # Lower Minimal Kali Terminal 2x2 About Matrix (120% speed: 15.6s loop)
    # -----------------------------------------------------------------------
    section_lbl = tr.add("KALI.ZSH // ABOUT ME", "Fragment Mono", 400)
    section_lbl_w = fonts.measure(section_lbl, "Fragment Mono", 400, 10.5, letter_spacing=1.2)

    qa_cards = [
        (
            "$ whoami",
            "IDENTITY",
            CYBER_GREEN,
            "#0A1713",
            "Computer Science undergraduate at the University of Kelaniya, specializing in Cybersecurity.",
        ),
        (
            "$ cat passions.log",
            "PASSION",
            INTEL_BLUE,
            "#0A131F",
            "Cybersecurity, ethical hacking, CTF competitions and full-stack development.",
        ),
        (
            "$ ./stack --core",
            "STACK",
            WARN_AMBER,
            "#19130A",
            "Python, C, C#, JavaScript and the MERN stack.",
        ),
        (
            "$ cat mission.cfg",
            "GOAL",
            "#9AFFBD",
            "#0B1814",
            "Become a skilled cybersecurity professional and build secure, innovative software solutions.",
        ),
    ]

    qa_x0 = 40.0
    qa_y0 = 434.0
    qa_gap_x = 18.0
    qa_gap_y = 14.0
    qa_w = (W - 80.0 - qa_gap_x) / 2.0  # 591px each
    qa_h = 82.0

    qa_loop = 9.0  # synchronized simultaneous reveal + hold + repeat
    p_card = (0.27 / qa_loop) * 100.0
    p_tw0 = (0.15 / qa_loop) * 100.0
    p_tw = (1.05 / qa_loop) * 100.0
    p_ans = (1.45 / qa_loop) * 100.0
    p_hold = (8.00 / qa_loop) * 100.0
    p_end = (8.65 / qa_loop) * 100.0

    qa_css = []
    qa_clips = []
    qa_svgs = []

    if not STATIC_MODE:
        qa_css.append(
            f"@keyframes qaCardAll {{\n"
            f"  0% {{ opacity: 0.28; }}\n"
            f"  {p_card:.2f}%, {p_hold:.2f}% {{ opacity: 1; }}\n"
            f"  {p_end:.2f}%, 100% {{ opacity: 0.28; }}\n"
            f"}}\n"
            f"@keyframes qaAnsAll {{\n"
            f"  0%, {p_tw:.2f}% {{ opacity: 0; transform: translateY(4px); }}\n"
            f"  {p_ans:.2f}%, {p_hold:.2f}% {{ opacity: 1; transform: translateY(0px); }}\n"
            f"  {p_end:.2f}%, 100% {{ opacity: 0; }}\n"
            f"}}\n"
            f".qa-card-all {{ animation: qaCardAll {qa_loop:.2f}s ease-out infinite; }}\n"
            f".qa-ans-all {{ animation: qaAnsAll {qa_loop:.2f}s ease-out infinite; opacity: 0; }}\n"
        )

    for idx, (cmd, tag, accent, tint, ans) in enumerate(qa_cards):
        col_i = idx % 2
        row_i = idx // 2
        qx = qa_x0 + col_i * (qa_w + qa_gap_x)
        qy = qa_y0 + row_i * (qa_h + qa_gap_y)

        tr.add(cmd, "Fragment Mono", 400)
        tr.add(tag, "Fragment Mono", 400)
        tr.add(ans, "Bricolage Grotesque", 500)

        cmd_w = fonts.measure(cmd, "Fragment Mono", 400, 12.5) + 12.0
        tag_w = fonts.measure(tag, "Fragment Mono", 400, 9.5, letter_spacing=0.9) + 16.0
        ans_lines = fonts.wrap_text(ans, "Bricolage Grotesque", 500, 14.2, qa_w - 42.0)

        if not STATIC_MODE:
            qa_css.append(
                f"@keyframes qaType{idx} {{\n"
                f"  0%, {p_tw0:.2f}% {{ width: 0px; }}\n"
                f"  {p_tw:.2f}%, {p_hold:.2f}% {{ width: {cmd_w:.1f}px; }}\n"
                f"  {p_end:.2f}%, 100% {{ width: 0px; }}\n"
                f"}}\n"
                f".qa-tw-{idx} {{ animation: qaType{idx} {qa_loop:.2f}s steps(20, end) infinite; }}\n"
            )

        cw_str = f"{cmd_w:.1f}" if STATIC_MODE else "0"
        tw_c = "" if STATIC_MODE else f' class="qa-tw-{idx}"'
        qa_clips.append(
            f'  <clipPath id="qaCmdClip{idx}"><rect{tw_c} x="{qx + 18:.1f}" y="{qy + 8:.1f}" width="{cw_str}" height="20"/></clipPath>'
        )

        ans_svg = []
        base_ay = qy + (49.0 if len(ans_lines) > 1 else 56.0)
        for li, ln in enumerate(ans_lines[:2]):
            ans_svg.append(
                f'<text x="{qx + 18:.1f}" y="{base_ay + li * 19.5:.1f}" font-family="Bricolage Grotesque" '
                f'font-weight="500" font-size="14.2" fill="{TEXT_PRIMARY}">{esc(ln)}</text>'
            )

        c_cls = "" if STATIC_MODE else ' class="qa-card-all"'
        a_cls = "" if STATIC_MODE else ' class="qa-ans-all"'
        qa_svgs.append(
            f'<g{c_cls}>\n'
            f'  <rect x="{qx:.1f}" y="{qy:.1f}" width="{qa_w:.1f}" height="{qa_h:.1f}" rx="12" fill="{tint}" stroke="{accent}" stroke-opacity="0.24" stroke-width="1"/>\n'
            f'  <rect x="{qx:.1f}" y="{qy + 12:.1f}" width="3" height="{qa_h - 24:.1f}" rx="1.5" fill="{accent}" opacity="0.9"/>\n'
            f'  <text x="{qx + 18:.1f}" y="{qy + 24:.1f}" clip-path="url(#qaCmdClip{idx})" font-family="Fragment Mono" font-size="12.5" fill="{accent}">{esc(cmd)}</text>\n'
            f'  <g transform="translate({qx + qa_w - tag_w - 14:.1f}, {qy + 11:.1f})">\n'
            f'    <rect width="{tag_w:.1f}" height="18" rx="9" fill="#0B1117" stroke="{accent}" stroke-opacity="0.45" stroke-width="0.9"/>\n'
            f'    <text x="{tag_w / 2:.1f}" y="12.2" text-anchor="middle" font-family="Fragment Mono" font-size="9.5" fill="{accent}" letter-spacing="0.9">{esc(tag)}</text>\n'
            f'  </g>\n'
            f'  <g{a_cls}>\n'
            f'    {"".join(ans_svg)}\n'
            f'  </g>\n'
            f'</g>'
        )

    # Bottom ultra-slim tmux status bar
    tmux_left = tr.add("KALI // SOC", "Fragment Mono", 400)
    tmux_mid = tr.add("0:profile*   1:about-me", "Fragment Mono", 400)
    tmux_right = tr.add("hirushan@kali:~$", "Fragment Mono", 400)
    tmux_right_w = fonts.measure(tmux_right, "Fragment Mono", 400, 11.0)

    defs = f"""
  <path id="atomPath" d="{atom_ellipse_d}"/>
  <linearGradient id="topHairline" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="{INTEL_BLUE}" stop-opacity="0.9"/>
    <stop offset="45%" stop-color="{CYBER_GREEN}" stop-opacity="0.9"/>
    <stop offset="100%" stop-color="{INTEL_BLUE}" stop-opacity="0.25"/>
  </linearGradient>
  <radialGradient id="avatarGlow" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0.24"/>
    <stop offset="48%" stop-color="{INTEL_BLUE}" stop-opacity="0.10"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="nucCore" cx="35%" cy="30%" r="70%">
    <stop offset="0%" stop-color="#E9FFF4"/>
    <stop offset="45%" stop-color="{CYBER_GREEN}"/>
    <stop offset="100%" stop-color="#114A31"/>
  </radialGradient>
  <radialGradient id="nucGreen" cx="35%" cy="30%" r="70%">
    <stop offset="0%" stop-color="#9AFFBD"/>
    <stop offset="50%" stop-color="{CYBER_GREEN}"/>
    <stop offset="100%" stop-color="#144D34"/>
  </radialGradient>
  <radialGradient id="nucBlue" cx="35%" cy="30%" r="70%">
    <stop offset="0%" stop-color="#B8DEFF"/>
    <stop offset="50%" stop-color="{INTEL_BLUE}"/>
    <stop offset="100%" stop-color="#173A66"/>
  </radialGradient>
  <radialGradient id="nucSilver" cx="35%" cy="30%" r="70%">
    <stop offset="0%" stop-color="#ECEFF1"/>
    <stop offset="55%" stop-color="{METALLIC_SILVER}"/>
    <stop offset="100%" stop-color="#37474F"/>
  </radialGradient>
  <linearGradient id="badgeFaceGrad" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#1A2634"/>
    <stop offset="52%" stop-color="#101821"/>
    <stop offset="100%" stop-color="#0A1017"/>
  </linearGradient>
  <linearGradient id="badgeIconWell" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#0A1017"/>
    <stop offset="100%" stop-color="#15212E"/>
  </linearGradient>
  <linearGradient id="badgeShineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
    <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.12"/>
    <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
  </linearGradient>
{chr(10).join(badge_defs)}
{chr(10).join(qa_clips)}
"""

    css = f"""
@keyframes spinCW {{
  from {{ transform: rotate(0deg); }}
  to {{ transform: rotate(360deg); }}
}}
@keyframes atomPulse {{
  0%, 100% {{ transform: scale(1); opacity: 0.95; }}
  50% {{ transform: scale(1.06); opacity: 1; }}
}}
@keyframes atomDrift {{
  from {{ transform: rotate(0deg); }}
  to {{ transform: rotate(360deg); }}
}}
@keyframes badgeShine {{
  0%, 66% {{ transform: translateX(0px) skewX(-20deg); opacity: 0; }}
  70% {{ opacity: 1; }}
  88% {{ transform: translateX(260px) skewX(-20deg); opacity: 1; }}
  92%, 100% {{ transform: translateX(260px) skewX(-20deg); opacity: 0; }}
}}
@keyframes blinkCur {{
  0%, 49% {{ opacity: 1; }}
  50%, 100% {{ opacity: 0.15; }}
}}
.orbit-group {{ transform-origin: 0px 0px; animation: {'none' if STATIC_MODE else 'spinCW 36s linear infinite'}; }}
.atom-nucleus {{ transform-origin: 0px 0px; animation: {'none' if STATIC_MODE else 'atomPulse 3.2s ease-in-out infinite'}; }}
.atom-shell-ring {{ transform-origin: 0px 0px; animation: {'none' if STATIC_MODE else 'atomDrift 48s linear infinite'}; }}
.blink-cur {{ animation: {'none' if STATIC_MODE else 'blinkCur 0.8s steps(2, start) infinite'}; }}
{chr(10).join(badge_css_parts)}
{''.join(tw_css_parts)}
{''.join(qa_css)}
"""

    body = f"""
  <!-- Top Slim Kali SOC Window Bar -->
  <rect x="1" y="1" width="{W - 2}" height="44" fill="#0A1017"/>
  <rect x="1" y="1" width="{W - 2}" height="2" fill="url(#topHairline)"/>
  <line x1="1" y1="45" x2="{W - 1}" y2="45" stroke="{CARD_BORDER}" stroke-width="1"/>

  <!-- Left Kali Dragon + Session Path -->
  <g transform="translate(22, 11)">
    <rect width="24" height="24" rx="6" fill="#0E1E2E" stroke="{INTEL_BLUE}" stroke-opacity="0.55" stroke-width="1"/>
    <g transform="translate(4, 4) scale(0.67)">
      <path d="{kali_ic["path"]}" fill="{INTEL_BLUE}"/>
    </g>
  </g>
  <text x="56" y="27.5" font-family="Fragment Mono" font-size="12.5" fill="{TEXT_PRIMARY}">{esc(top_cmd)}</text>

  <!-- Right Online Indicator + Telemetry Status -->
  <g transform="translate({W - 32 - live_tag_w - online_w - 34:.1f}, 11)">
    <circle cx="8" cy="11.5" r="3.2" fill="{CYBER_GREEN}"/>
    <text x="18" y="15.5" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(online_txt)}</text>
  </g>
  <g transform="translate({W - 24 - live_tag_w:.1f}, 11)">
    <rect width="{live_tag_w:.1f}" height="23" rx="11.5" fill="#0D1E17" stroke="{CYBER_GREEN if not data['is_sample'] else WARN_AMBER}" stroke-opacity="0.55" stroke-width="1"/>
    <circle cx="11.5" cy="11.5" r="3" fill="{CYBER_GREEN if not data['is_sample'] else WARN_AMBER}"/>
    <text x="20" y="15" font-family="Fragment Mono" font-size="10.5" fill="{CYBER_GREEN if not data['is_sample'] else WARN_AMBER}">{esc(live_tag)}</text>
  </g>

  <!-- UPPER HERO ZONE -->
  <!-- Ambient avatar radar glow -->
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="185" fill="url(#avatarGlow)"/>

  <!-- 52-week contribution radial halo -->
  <g>{''.join(radial_bars)}</g>

  <!-- Orbiting tech logos + 3D Cyber-Atom Structure -->
  <g transform="translate({cx:.1f},{cy:.1f})">
    <circle r="{orbit_r:.1f}" fill="none" stroke="{CARD_BORDER}" stroke-width="1.1" stroke-dasharray="4 6"/>
    <g class="orbit-group">
      {''.join(orbit_nodes)}
    </g>

    <!-- Subtle Outer Quantum Ring -->
    <g class="atom-shell-ring">
      <circle r="118" fill="none" stroke="{METALLIC_SILVER}" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="10 18"/>
    </g>

    <!-- 3 Tilted 3D Elliptical Atom Orbits + Orbiting Electrons -->
    <g>{''.join(atom_orbits_svg)}</g>

    <!-- Glowing 3D Nucleus Cluster -->
    <g class="atom-nucleus">
      <circle r="32" fill="{CYBER_GREEN}" opacity="0.16"/>
      {''.join(nucleus_svg)}
    </g>
  </g>

  <!-- Right Identity Column -->
  <g>
    <text x="{rx:.1f}" y="100" font-family="Fragment Mono" font-size="14.5">
      <tspan fill="{CYBER_GREEN}">hirushan@kali</tspan><tspan fill="{TEXT_MUTED}">:~$</tspan><tspan fill="{TEXT_PRIMARY}"> whoami</tspan>
    </text>

    <text x="{rx:.1f}" y="174" font-family="Bricolage Grotesque" font-weight="800" font-size="{name_size:.1f}" fill="{TEXT_PRIMARY}" letter-spacing="-1.2">{esc(name_text)}</text>

    <!-- Monospace Typewriter Cycling Roles -->
    {''.join(tw_elements)}

    <!-- Minimal Single-Line Credentials + Exploration -->
    <text x="{rx:.1f}" y="260" font-family="Bricolage Grotesque" font-weight="500" font-size="16" fill="{TEXT_PRIMARY}">{esc(cred_line)}</text>
    <text x="{rx:.1f}" y="286" font-family="Fragment Mono" font-size="12.5" fill="{TEXT_MUTED}">{esc(sub_explore)}</text>

    <!-- 4 Machined 3D Metric Badges -->
    {''.join(metric_cells)}
  </g>

  <!-- Subtle Horizontal Divider with Centered Kali Label -->
  <line x1="40" y1="414" x2="{W / 2 - section_lbl_w / 2 - 16:.1f}" y2="414" stroke="{CARD_BORDER}" stroke-width="1"/>
  <text x="{W / 2:.1f}" y="418" text-anchor="middle" font-family="Fragment Mono" font-size="10.5" fill="{TEXT_MUTED}" letter-spacing="1.2">{esc(section_lbl)}</text>
  <line x1="{W / 2 + section_lbl_w / 2 + 16:.1f}" y1="414" x2="{W - 40}" y2="414" stroke="{CARD_BORDER}" stroke-width="1"/>

  <!-- LOWER EMBEDDED KALI TERMINAL 2x2 ABOUT MATRIX -->
  <g>{''.join(qa_svgs)}</g>

  <!-- Ultra-Slim Bottom tmux Status Bar -->
  <g transform="translate(0, {H - 28})">
    <rect x="1" y="0" width="{W - 2}" height="27" fill="#080F16"/>
    <line x1="1" y1="0" x2="{W - 1}" y2="0" stroke="{CARD_BORDER}" stroke-width="1"/>
    <path d="M 1 0 L 112 0 L 122 13.5 L 112 27 L 1 27 Z" fill="{CYBER_GREEN}"/>
    <text x="16" y="17.5" font-family="Fragment Mono" font-size="10.5" fill="#080C10" font-weight="700">{esc(tmux_left)}</text>
    <text x="138" y="17.5" font-family="Fragment Mono" font-size="10.5" fill="{TEXT_MUTED}">{esc(tmux_mid)}</text>
    <text x="{W - 34 - tmux_right_w:.1f}" y="17.5" font-family="Fragment Mono" font-size="11" fill="{INTEL_BLUE}">{esc(tmux_right)}</text>
    <rect class="blink-cur" x="{W - 28:.1f}" y="7.5" width="7.5" height="12.5" rx="1.2" fill="{CYBER_GREEN}"/>
  </g>
"""
    return svg_shell(W, H, css, defs, body, fonts, tr, f"{PROFILE['name']} - Unified SOC Profile & About Me")


# ---------------------------------------------------------------------------
# 2. About Me — Eye-Catching Kali Linux + tmux Terminal UI (1280 x 596)
# ---------------------------------------------------------------------------
def render_about(fonts: FontManager, icons: dict[str, dict[str, str]]) -> str:
    W, H = 1280, 596
    tr = CardCharTracker()
    kali_ic = icons["kalilinux"]

    tab1_txt = tr.add("hirushan@kali: ~/about-me", "Fragment Mono", 400)
    tab2_txt = tr.add("zsh · tty1", "Fragment Mono", 400)
    status_txt = tr.add("online · usually replies in a commit", "Fragment Mono", 400)
    status_w = fonts.measure(status_txt, "Fragment Mono", 400, 11.5)
    tab1_w = fonts.measure(tab1_txt, "Fragment Mono", 400, 12.5)
    tab2_w = fonts.measure(tab2_txt, "Fragment Mono", 400, 11.5)

    # Kali 2-line prompt strings
    p_user = tr.add("hirushan", "Fragment Mono", 400)
    p_at = tr.add("@", "Fragment Mono", 400)
    p_host = tr.add("kali", "Fragment Mono", 400)
    p_path = tr.add("~/about-me", "Fragment Mono", 400)
    p_paren_l = tr.add("(", "Fragment Mono", 400)
    p_paren_r = tr.add(")-[", "Fragment Mono", 400)
    p_brack_r = tr.add("]", "Fragment Mono", 400)
    p_dollar = tr.add("$", "Fragment Mono", 400)

    # Bottom tmux status bar strings
    tmux_left = tr.add("KALI // SOC", "Fragment Mono", 400)
    tmux_mid = tr.add("[0] 0:zsh*   1:recon   2:ctf", "Fragment Mono", 400)
    tmux_right = tr.add("ENC: TLS-1.3  |  SRI LANKA  |  LIVE", "Fragment Mono", 400)
    tmux_right_w = fonts.measure(tmux_right, "Fragment Mono", 400, 11.0)

    entries = [
        (
            "cat whoami.txt",
            "# Who are you?",
            "IDENTITY",
            CYBER_GREEN,
            "#0A1C16",
            "I'm Hirushan Rajapaksha, a Computer Science undergraduate at the University of Kelaniya, specializing in Cybersecurity.",
        ),
        (
            "cat passions.log",
            "# What are you passionate about?",
            "FOCUS",
            INTEL_BLUE,
            "#0B1624",
            "Cybersecurity, ethical hacking, CTF competitions and full-stack development.",
        ),
        (
            "./stack --list",
            "# What technologies do you work with?",
            "ARSENAL",
            WARN_AMBER,
            "#1E170C",
            "Python, C, C#, JavaScript and the MERN stack.",
        ),
        (
            "cat mission.cfg",
            "# What's your goal?",
            "MISSION",
            "#9AFFBD",
            "#0C1F18",
            "To become a skilled cybersecurity professional and build secure, innovative software solutions.",
        ),
    ]

    left_x = 40.0
    max_out_w = W - 210.0
    laid_out = []
    cur_y = 82.0

    for cmd, comment, tag, accent, bg_tint, answer in entries:
        tr.add(cmd, "Fragment Mono", 400)
        tr.add(comment, "Fragment Mono", 400)
        tr.add(tag, "Fragment Mono", 400)
        tr.add(answer, "Bricolage Grotesque", 500)
        cmd_full = f"{cmd}  {comment}"
        cmd_w = fonts.measure(cmd, "Fragment Mono", 400, 14.0)
        full_w = fonts.measure(cmd_full, "Fragment Mono", 400, 14.0)
        tag_w = fonts.measure(tag, "Fragment Mono", 400, 10.5) + 18.0
        out_lines = fonts.wrap_text(answer, "Bricolage Grotesque", 500, 15.5, max_out_w)
        out_h = len(out_lines) * 22.0 + 18.0
        block_h = 40.0 + out_h + 14.0
        laid_out.append(
            {
                "cmd": cmd,
                "cmd_w": cmd_w,
                "full_w": full_w,
                "comment": comment,
                "tag": tag,
                "tag_w": tag_w,
                "accent": accent,
                "bg_tint": bg_tint,
                "lines": out_lines,
                "y": cur_y,
                "out_h": out_h,
                "h": block_h,
            }
        )
        cur_y += block_h + 4.0

    # 120% speed: 22.0s / 1.2 = 18.3s loop with snappy typewriter + output reveal
    loop_s = 18.3
    slot = 3.45  # 4 * 3.45 = 13.8s, hold until 17.0s, clean reset 17.8..18.3s
    css_parts = [
        "@keyframes dotPulse { 0%, 80%, 100% { opacity: 0.2; transform: scale(0.85); } 40% { opacity: 1; transform: scale(1.15); } }",
        ".k-d1 { transform-box: fill-box; transform-origin: center; animation: " + ("none" if STATIC_MODE else "dotPulse 0.65s ease-in-out infinite 0s") + "; }",
        ".k-d2 { transform-box: fill-box; transform-origin: center; animation: " + ("none" if STATIC_MODE else "dotPulse 0.65s ease-in-out infinite 0.13s") + "; }",
        ".k-d3 { transform-box: fill-box; transform-origin: center; animation: " + ("none" if STATIC_MODE else "dotPulse 0.65s ease-in-out infinite 0.26s") + "; }",
        "@keyframes termBlink { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0.12; } }",
        ".k-cursor { animation: " + ("none" if STATIC_MODE else "termBlink 0.72s steps(2, start) infinite") + "; }",
        "@keyframes onlineBlink { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }",
        ".online-dot { animation: " + ("none" if STATIC_MODE else "onlineBlink 1.8s ease-in-out infinite") + "; }",
        "@keyframes termScan { 0% { transform: translateY(-40px); opacity: 0; } 12% { opacity: 0.55; } 88% { opacity: 0.55; } 100% { transform: translateY(560px); opacity: 0; } }",
        ".term-scanline { animation: " + ("none" if STATIC_MODE else "termScan 9s linear infinite") + "; opacity: 0; }",
    ]

    clip_defs = []
    blocks_svg = []
    cmd_x0 = left_x + 34.0

    for i, b in enumerate(laid_out):
        y = b["y"]
        out_y = y + 40.0
        t0 = i * slot
        t_type_end = t0 + 0.75
        t_out_start = t0 + 1.10
        t_out_show = t_out_start + 0.25

        p_c0 = (t0 / loop_s) * 100.0
        p_c1 = ((t0 + 0.10) / loop_s) * 100.0
        p_tw = (t_type_end / loop_s) * 100.0
        p_ld_end = ((t_out_start - 0.06) / loop_s) * 100.0
        p_o0 = (t_out_start / loop_s) * 100.0
        p_o1 = (t_out_show / loop_s) * 100.0
        p_hold = (17.0 / loop_s) * 100.0
        p_end = (17.85 / loop_s) * 100.0

        tw_w = b["full_w"] + 24.0
        if not STATIC_MODE:
            css_parts.append(
                f"@keyframes kPrompt{i} {{\n"
                f"  0%, {p_c0:.2f}% {{ opacity: 0; transform: translateY(3px); }}\n"
                f"  {p_c1:.2f}%, {p_hold:.2f}% {{ opacity: 1; transform: translateY(0px); }}\n"
                f"  {p_end:.2f}%, 100% {{ opacity: 0; }}\n"
                f"}}\n"
                f"@keyframes kType{i} {{\n"
                f"  0%, {p_c1:.2f}% {{ width: 0px; }}\n"
                f"  {p_tw:.2f}%, {p_hold:.2f}% {{ width: {tw_w:.1f}px; }}\n"
                f"  {p_end:.2f}%, 100% {{ width: 0px; }}\n"
                f"}}\n"
                f"@keyframes kLoad{i} {{\n"
                f"  0%, {p_tw:.2f}% {{ opacity: 0; }}\n"
                f"  {p_tw + 0.35:.2f}%, {p_ld_end:.2f}% {{ opacity: 1; }}\n"
                f"  {p_o0:.2f}%, 100% {{ opacity: 0; }}\n"
                f"}}\n"
                f"@keyframes kOut{i} {{\n"
                f"  0%, {p_o0:.2f}% {{ opacity: 0; transform: translateX(-8px); }}\n"
                f"  {p_o1:.2f}%, {p_hold:.2f}% {{ opacity: 1; transform: translateX(0px); }}\n"
                f"  {p_end:.2f}%, 100% {{ opacity: 0; }}\n"
                f"}}\n"
                f".k-pr-{i} {{ animation: kPrompt{i} {loop_s:.2f}s ease-out infinite; opacity: 0; }}\n"
                f".k-tw-{i} {{ animation: kType{i} {loop_s:.2f}s steps(28, end) infinite; }}\n"
                f".k-ld-{i} {{ animation: kLoad{i} {loop_s:.2f}s linear infinite; opacity: 0; }}\n"
                f".k-out-{i} {{ animation: kOut{i} {loop_s:.2f}s cubic-bezier(0.22, 1, 0.36, 1) infinite; opacity: 0; }}\n"
            )

        clip_w = f"{tw_w:.1f}" if STATIC_MODE else "0"
        tw_cls = "" if STATIC_MODE else f' class="k-tw-{i}"'
        clip_defs.append(
            f'  <clipPath id="kaliCmdClip{i}"><rect{tw_cls} x="{cmd_x0:.1f}" y="{y + 14:.1f}" width="{clip_w}" height="24"/></clipPath>'
        )

        pr_cls = "" if STATIC_MODE else f' class="k-pr-{i}"'
        out_cls = "" if STATIC_MODE else f' class="k-out-{i}"'

        line_tags = []
        for li, ln in enumerate(b["lines"]):
            line_tags.append(
                f'<text x="{left_x + 30:.1f}" y="{out_y + 23 + li * 22:.1f}" '
                f'font-family="Bricolage Grotesque" font-weight="500" font-size="15.5" fill="{TEXT_PRIMARY}">{esc(ln)}</text>'
            )

        loader_svg = ""
        if not STATIC_MODE:
            loader_svg = (
                f'<g class="k-ld-{i}" transform="translate({left_x + 30:.1f}, {out_y + 14:.1f})">\n'
                f'  <circle class="k-d1" cx="4" cy="4" r="3.2" fill="{b["accent"]}"/>\n'
                f'  <circle class="k-d2" cx="16" cy="4" r="3.2" fill="{b["accent"]}"/>\n'
                f'  <circle class="k-d3" cx="28" cy="4" r="3.2" fill="{b["accent"]}"/>\n'
                f'</g>'
            )

        out_box_w = W - 82.0
        tag_x = left_x + 14.0 + out_box_w - b["tag_w"] - 14.0

        blocks_svg.append(
            f'<g>\n'
            f'  <g{pr_cls}>\n'
            f'    <!-- Kali 2-line zsh prompt connector -->\n'
            f'    <path d="M {left_x + 14:.1f} {y + 6:.1f} L {left_x:.1f} {y + 6:.1f} L {left_x:.1f} {y + 27:.1f} L {left_x + 12:.1f} {y + 27:.1f}" fill="none" stroke="{INTEL_BLUE}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>\n'
            f'    <circle cx="{left_x:.1f}" cy="{y + 6:.1f}" r="2.2" fill="{INTEL_BLUE}"/>\n'
            f'    <text x="{left_x + 18:.1f}" y="{y + 10:.1f}" font-family="Fragment Mono" font-size="13.5">\n'
            f'      <tspan fill="{INTEL_BLUE}">{esc(p_paren_l)}</tspan><tspan fill="{CYBER_GREEN}">{esc(p_user)}</tspan><tspan fill="{INTEL_BLUE}">{esc(p_at)}</tspan><tspan fill="{CYBER_GREEN}">{esc(p_host)}</tspan><tspan fill="{INTEL_BLUE}">{esc(p_paren_r)}</tspan><tspan fill="{TEXT_PRIMARY}">{esc(p_path)}</tspan><tspan fill="{INTEL_BLUE}">{esc(p_brack_r)}</tspan>\n'
            f'    </text>\n'
            f'    <text x="{left_x + 18:.1f}" y="{y + 31:.1f}" font-family="Fragment Mono" font-size="14" fill="{INTEL_BLUE}">{esc(p_dollar)}</text>\n'
            f'    <g clip-path="url(#kaliCmdClip{i})">\n'
            f'      <text x="{cmd_x0:.1f}" y="{y + 31:.1f}" font-family="Fragment Mono" font-size="14" fill="{TEXT_PRIMARY}">{esc(b["cmd"])}</text>\n'
            f'      <text x="{cmd_x0 + b["cmd_w"] + 16:.1f}" y="{y + 31:.1f}" font-family="Fragment Mono" font-size="13" fill="{TEXT_MUTED}">{esc(b["comment"])}</text>\n'
            f'    </g>\n'
            f'  </g>\n'
            f'  {loader_svg}\n'
            f'  <g{out_cls}>\n'
            f'    <rect x="{left_x + 14:.1f}" y="{out_y:.1f}" width="{out_box_w:.1f}" height="{b["out_h"]:.1f}" rx="9" fill="{b["bg_tint"]}" stroke="{b["accent"]}" stroke-opacity="0.28" stroke-width="1"/>\n'
            f'    <line x1="{left_x + 26:.1f}" y1="{out_y + 0.8:.1f}" x2="{left_x + 190:.1f}" y2="{out_y + 0.8:.1f}" stroke="{b["accent"]}" stroke-opacity="0.45" stroke-width="1"/>\n'
            f'    <rect x="{left_x + 14:.1f}" y="{out_y:.1f}" width="4" height="{b["out_h"]:.1f}" rx="2" fill="{b["accent"]}"/>\n'
            f'    {"".join(line_tags)}\n'
            f'    <!-- Right Category Pill -->\n'
            f'    <g transform="translate({tag_x:.1f}, {out_y + (b["out_h"] - 22.0) / 2.0:.1f})">\n'
            f'      <rect width="{b["tag_w"]:.1f}" height="22" rx="11" fill="#0B1117" stroke="{b["accent"]}" stroke-opacity="0.55" stroke-width="1"/>\n'
            f'      <text x="{b["tag_w"] / 2:.1f}" y="14.5" text-anchor="middle" font-family="Fragment Mono" font-size="10.5" fill="{b["accent"]}" letter-spacing="0.8">{esc(b["tag"])}</text>\n'
            f'    </g>\n'
            f'  </g>\n'
            f'</g>'
        )

    idle_y = cur_y + 2.0
    idle_cls = "" if STATIC_MODE else ' class="k-pr-3"'

    defs = f"""
  <linearGradient id="kaliTitleBar" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#0D1622"/>
    <stop offset="50%" stop-color="#0B121A"/>
    <stop offset="100%" stop-color="#0D1820"/>
  </linearGradient>
  <linearGradient id="kaliTopGlow" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="{INTEL_BLUE}" stop-opacity="0.9"/>
    <stop offset="45%" stop-color="{CYBER_GREEN}" stop-opacity="0.9"/>
    <stop offset="100%" stop-color="{INTEL_BLUE}" stop-opacity="0.35"/>
  </linearGradient>
  <linearGradient id="termScanGrad" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
    <stop offset="50%" stop-color="{CYBER_GREEN}" stop-opacity="0.06"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="kaliDragonGlow" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{INTEL_BLUE}" stop-opacity="0.45"/>
    <stop offset="100%" stop-color="{INTEL_BLUE}" stop-opacity="0"/>
  </radialGradient>
{chr(10).join(clip_defs)}
"""

    body = f"""
  <!-- Ambient Terminal Scan Sweep -->
  <rect class="term-scanline" x="1" y="54" width="{W - 2}" height="52" fill="url(#termScanGrad)"/>

  <!-- Kali Linux Window Titlebar -->
  <rect x="1" y="1" width="{W - 2}" height="54" fill="url(#kaliTitleBar)"/>
  <rect x="1" y="1" width="{W - 2}" height="2.2" fill="url(#kaliTopGlow)"/>
  <line x1="1" y1="55" x2="{W - 1}" y2="55" stroke="{CARD_BORDER}" stroke-width="1.2"/>

  <!-- Glowing Kali Dragon Badge -->
  <g transform="translate(22, 13)">
    <circle cx="15" cy="15" r="22" fill="url(#kaliDragonGlow)"/>
    <rect width="30" height="30" rx="8" fill="#0E2034" stroke="{INTEL_BLUE}" stroke-opacity="0.65" stroke-width="1.2"/>
    <g transform="translate(5, 5) scale(0.83)">
      <path d="{kali_ic["path"]}" fill="{INTEL_BLUE}"/>
    </g>
  </g>

  <!-- Active Kali Tab + Secondary Tab -->
  <g transform="translate(64, 12)">
    <rect width="{tab1_w + 34:.1f}" height="32" rx="8" fill="#0D141C" stroke="{CYBER_GREEN}" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="13" cy="16" r="3.2" fill="{CYBER_GREEN}"/>
    <text x="24" y="20.5" font-family="Fragment Mono" font-size="12.5" fill="{TEXT_PRIMARY}">{esc(tab1_txt)}</text>
  </g>
  <g transform="translate({64 + tab1_w + 44:.1f}, 14)">
    <rect width="{tab2_w + 22:.1f}" height="28" rx="7" fill="#0A1016" stroke="{CARD_BORDER}" stroke-width="1" opacity="0.8"/>
    <text x="11" y="18.5" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(tab2_txt)}</text>
  </g>

  <!-- Right Online Status Pill -->
  <g transform="translate({W - 144 - status_w - 30:.1f}, 15)">
    <rect width="{status_w + 30:.1f}" height="26" rx="13" fill="#0D1F18" stroke="{CYBER_GREEN}" stroke-opacity="0.55" stroke-width="1"/>
    <circle class="online-dot" cx="13" cy="13" r="3.8" fill="{CYBER_GREEN}"/>
    <text x="23" y="17" font-family="Fragment Mono" font-size="11.5" fill="{CYBER_GREEN}">{esc(status_txt)}</text>
  </g>

  <!-- Kali Window Controls (Min / Max / Close) -->
  <g transform="translate({W - 108}, 28)">
    <circle cx="0" cy="0" r="10" fill="#16202B" stroke="{CARD_BORDER}" stroke-width="1"/>
    <line x1="-4" y1="0" x2="4" y2="0" stroke="{TEXT_MUTED}" stroke-width="1.5" stroke-linecap="round"/>

    <circle cx="28" cy="0" r="10" fill="#16202B" stroke="{CARD_BORDER}" stroke-width="1"/>
    <rect x="-3.8" y="-3.8" width="7.6" height="7.6" rx="1.2" fill="none" stroke="{TEXT_MUTED}" stroke-width="1.3" transform="translate(28, 0)"/>

    <circle cx="56" cy="0" r="10" fill="#2D1519" stroke="{THREAT_RED}" stroke-opacity="0.65" stroke-width="1"/>
    <g transform="translate(56, 0)" stroke="{THREAT_RED}" stroke-width="1.5" stroke-linecap="round">
      <line x1="-3.5" y1="-3.5" x2="3.5" y2="3.5"/>
      <line x1="3.5" y1="-3.5" x2="-3.5" y2="3.5"/>
    </g>
  </g>

  <!-- Terminal Session Commands & Output Panels -->
  {"".join(blocks_svg)}

  <!-- Idle Bottom Kali Prompt + Blinking Green Cursor -->
  <g{idle_cls}>
    <path d="M {left_x + 14:.1f} {idle_y + 6:.1f} L {left_x:.1f} {idle_y + 6:.1f} L {left_x:.1f} {idle_y + 27:.1f} L {left_x + 12:.1f} {idle_y + 27:.1f}" fill="none" stroke="{INTEL_BLUE}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="{left_x:.1f}" cy="{idle_y + 6:.1f}" r="2.2" fill="{INTEL_BLUE}"/>
    <text x="{left_x + 18:.1f}" y="{idle_y + 10:.1f}" font-family="Fragment Mono" font-size="13.5">
      <tspan fill="{INTEL_BLUE}">{esc(p_paren_l)}</tspan><tspan fill="{CYBER_GREEN}">{esc(p_user)}</tspan><tspan fill="{INTEL_BLUE}">{esc(p_at)}</tspan><tspan fill="{CYBER_GREEN}">{esc(p_host)}</tspan><tspan fill="{INTEL_BLUE}">{esc(p_paren_r)}</tspan><tspan fill="{TEXT_PRIMARY}">{esc(p_path)}</tspan><tspan fill="{INTEL_BLUE}">{esc(p_brack_r)}</tspan>
    </text>
    <text x="{left_x + 18:.1f}" y="{idle_y + 31:.1f}" font-family="Fragment Mono" font-size="14" fill="{INTEL_BLUE}">{esc(p_dollar)}</text>
    <rect class="k-cursor" x="{left_x + 34:.1f}" y="{idle_y + 18:.1f}" width="10" height="17" rx="2" fill="{CYBER_GREEN}"/>
  </g>

  <!-- Bottom tmux / SOC Status Bar -->
  <g transform="translate(0, {H - 32})">
    <rect x="1" y="0" width="{W - 2}" height="31" fill="#091118"/>
    <line x1="1" y1="0" x2="{W - 1}" y2="0" stroke="{CARD_BORDER}" stroke-width="1"/>
    <path d="M 1 0 L 122 0 L 134 15.5 L 122 31 L 1 31 Z" fill="{CYBER_GREEN}"/>
    <text x="18" y="20" font-family="Fragment Mono" font-size="11.5" fill="#080C10" font-weight="700">{esc(tmux_left)}</text>
    <text x="150" y="20" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(tmux_mid)}</text>
    <text x="{W - 24 - tmux_right_w:.1f}" y="20" font-family="Fragment Mono" font-size="11" fill="{INTEL_BLUE}">{esc(tmux_right)}</text>
  </g>
"""
    return svg_shell(W, H, "\n".join(css_parts), defs, body, fonts, tr, "About Me - Kali Linux SOC Terminal")


# ---------------------------------------------------------------------------
# 3. Languages and Tools — 3 Tilted 3D Orbital Rings (1280 x 540)
# ---------------------------------------------------------------------------
def render_tech_stack(fonts: FontManager, icons: dict[str, dict[str, str]]) -> str:
    W, H = 1280, 508
    tr = CardCharTracker()

    title_tag = tr.add("ARSENAL.ORBITAL // VERIFIED TECHNOLOGY STACK", "Fragment Mono", 400)
    sub_tag = tr.add("3 ORBITAL RINGS · 22 TOOLS", "Fragment Mono", 400)
    sub_tag_w = fonts.measure(sub_tag, "Fragment Mono", 400, 11.5)

    rings = [
        {
            "title": "PROGRAMMING LANGUAGES",
            "color": CYBER_GREEN,
            "cx": 228.0,
            "cy": 258.0,
            "rx": 162.0,
            "ry": 64.0,
            "tilt": -13.0,
            "dir": 1,
            "dur": 22.0,
            "items": [
                ("html5", "HTML5"),
                ("css", "CSS3"),
                ("javascript", "JavaScript"),
                ("c", "C"),
                ("csharp", "C#"),
                ("python", "Python"),
                ("sql", "SQL"),
            ],
        },
        {
            "title": "FULL-STACK DEVELOPMENT",
            "color": INTEL_BLUE,
            "cx": 640.0,
            "cy": 268.0,
            "rx": 168.0,
            "ry": 66.0,
            "tilt": 12.0,
            "dir": -1,
            "dur": 26.0,
            "items": [
                ("mongodb", "MongoDB"),
                ("express", "Express.js"),
                ("react", "React"),
                ("nodedotjs", "Node.js"),
                ("mysql", "MySQL"),
                ("git", "Git"),
                ("github", "GitHub"),
            ],
        },
        {
            "title": "CYBERSECURITY & SYSTEMS",
            "color": WARN_AMBER,
            "cx": 1052.0,
            "cy": 258.0,
            "rx": 162.0,
            "ry": 64.0,
            "tilt": -13.0,
            "dir": 1,
            "dur": 24.0,
            "items": [
                ("kalilinux", "Kali Linux"),
                ("linux", "Linux"),
                ("windows", "Windows"),
                ("wireshark", "Wireshark"),
                ("nmap", "Nmap"),
                ("yara", "YARA"),
                ("burpsuite", "Burp Suite"),
                ("gnubash", "Bash"),
            ],
        },
    ]

    def sphere_node(icon_key: str, label: str, x_vals: str, y_vals: str, s_vals: str, op_vals: str, dur: float, static_pos: tuple[float, float, float, float]) -> str:
        ic = icons[icon_key]
        sx, sy, sc, op = static_pos
        if STATIC_MODE:
            return (
                f'<g transform="translate({sx:.1f},{sy:.1f}) scale({sc:.2f})" opacity="{op:.2f}">\n'
                f'  <ellipse cx="0" cy="24" rx="16" ry="5" fill="#000000" opacity="0.45"/>\n'
                f'  <circle r="22" fill="url(#sphereBody)" stroke="url(#sphereRim)" stroke-width="1.4"/>\n'
                f'  <circle r="20.5" fill="url(#sphereCyberReflect)"/>\n'
                f'  <ellipse cx="-6.5" cy="-9.5" rx="8.5" ry="4.5" transform="rotate(-24 -6.5 -9.5)" fill="#FFFFFF" opacity="0.28"/>\n'
                f'  <g transform="translate(-10,-10) scale(0.833)">\n'
                f'    <path d="{ic["path"]}" fill="{ic["hex"]}"/>\n'
                f'  </g>\n'
                f'</g>'
            )
        return (
            f'<g>\n'
            f'  <animateTransform attributeName="transform" type="translate" values="{x_vals}" dur="{dur:.1f}s" repeatCount="indefinite"/>\n'
            f'  <g>\n'
            f'    <animateTransform attributeName="transform" type="scale" values="{s_vals}" dur="{dur:.1f}s" repeatCount="indefinite"/>\n'
            f'    <animate attributeName="opacity" values="{op_vals}" dur="{dur:.1f}s" repeatCount="indefinite"/>\n'
            f'    <ellipse cx="0" cy="24" rx="16" ry="5" fill="#000000" opacity="0.45"/>\n'
            f'    <circle r="22" fill="url(#sphereBody)" stroke="url(#sphereRim)" stroke-width="1.4"/>\n'
            f'    <circle r="20.5" fill="url(#sphereCyberReflect)"/>\n'
            f'    <ellipse cx="-6.5" cy="-9.5" rx="8.5" ry="4.5" transform="rotate(-24 -6.5 -9.5)" fill="#FFFFFF" opacity="0.28"/>\n'
            f'    <g transform="translate(-10,-10) scale(0.833)">\n'
            f'      <path d="{ic["path"]}" fill="{ic["hex"]}"/>\n'
            f'    </g>\n'
            f'  </g>\n'
            f'</g>'
        )

    rings_svg = []
    legends_svg = []
    steps = 36

    for r_idx, rg in enumerate(rings):
        tr.add(rg["title"], "Fragment Mono", 400)
        cx, cy, rx, ry = rg["cx"], rg["cy"], rg["rx"], rg["ry"]
        tilt_rad = math.radians(rg["tilt"])
        cos_t, sin_t = math.cos(tilt_rad), math.sin(tilt_rad)
        n = len(rg["items"])

        back_nodes = []
        front_nodes = []

        for idx, (ikey, lbl) in enumerate(rg["items"]):
            tr.add(lbl, "Fragment Mono", 400)
            base_ang = (idx / n) * math.tau
            trans_list = []
            scale_list = []
            op_back_list = []
            op_front_list = []

            for st in range(steps + 1):
                theta = base_ang + rg["dir"] * (st / steps) * math.tau
                ex = math.cos(theta) * rx
                ey = math.sin(theta) * ry
                px = cx + ex * cos_t - ey * sin_t
                py = cy + ex * sin_t + ey * cos_t
                depth = math.sin(theta)  # -1 = back, +1 = front
                sc = 0.72 + (depth + 1.0) * 0.22  # 0.72 .. 1.16
                base_op = 0.50 + (depth + 1.0) * 0.25  # 0.50 .. 1.00
                trans_list.append(f"{px:.1f} {py:.1f}")
                scale_list.append(f"{sc:.3f}")
                if depth >= 0.0:
                    op_front_list.append(f"{base_op:.2f}")
                    op_back_list.append("0")
                else:
                    op_front_list.append("0")
                    op_back_list.append(f"{base_op:.2f}")

            # Static snapshot position
            st_ex = math.cos(base_ang) * rx
            st_ey = math.sin(base_ang) * ry
            st_px = cx + st_ex * cos_t - st_ey * sin_t
            st_py = cy + st_ex * sin_t + st_ey * cos_t
            st_depth = math.sin(base_ang)
            st_sc = 0.72 + (st_depth + 1.0) * 0.22
            st_op = 0.50 + (st_depth + 1.0) * 0.25

            t_vals = ";".join(trans_list)
            s_vals = ";".join(scale_list)
            if STATIC_MODE:
                if st_depth < 0:
                    back_nodes.append(sphere_node(ikey, lbl, t_vals, "", s_vals, "", rg["dur"], (st_px, st_py, st_sc, st_op)))
                else:
                    front_nodes.append(sphere_node(ikey, lbl, t_vals, "", s_vals, "", rg["dur"], (st_px, st_py, st_sc, st_op)))
            else:
                back_nodes.append(sphere_node(ikey, lbl, t_vals, "", s_vals, ";".join(op_back_list), rg["dur"], (st_px, st_py, st_sc, st_op)))
                front_nodes.append(sphere_node(ikey, lbl, t_vals, "", s_vals, ";".join(op_front_list), rg["dur"], (st_px, st_py, st_sc, st_op)))

        # Back arc (upper half of ellipse, sin(theta) <= 0) & Front arc (lower half, sin(theta) >= 0)
        back_arc = f"M {-rx:.1f} 0 A {rx:.1f} {ry:.1f} 0 0 1 {rx:.1f} 0"
        front_arc = f"M {rx:.1f} 0 A {rx:.1f} {ry:.1f} 0 0 1 {-rx:.1f} 0"

        title_w = fonts.measure(rg["title"], "Fragment Mono", 400, 11.5, letter_spacing=1.0)
        rings_svg.append(
            f'<g>\n'
            f'  <!-- Ring Title Pill -->\n'
            f'  <g transform="translate({cx - (title_w + 26) / 2:.1f}, 86)">\n'
            f'    <rect width="{title_w + 26:.1f}" height="24" rx="12" fill="#0B1219" stroke="{rg["color"]}" stroke-opacity="0.45" stroke-width="1"/>\n'
            f'    <text x="{(title_w + 26) / 2:.1f}" y="16" text-anchor="middle" font-family="Fragment Mono" font-size="11.5" fill="{rg["color"]}" letter-spacing="1.0">{esc(rg["title"])}</text>\n'
            f'  </g>\n'
            f'  <!-- Back half of orbital track -->\n'
            f'  <g transform="translate({cx:.1f},{cy:.1f}) rotate({rg["tilt"]:.1f})">\n'
            f'    <path d="{back_arc}" fill="none" stroke="{rg["color"]}" stroke-opacity="0.22" stroke-width="2" stroke-dasharray="5 5"/>\n'
            f'  </g>\n'
            f'  <!-- Back-half orbiting spheres (occluded behind core & front ring) -->\n'
            f'  <g>{"".join(back_nodes)}</g>\n'
            f'  <!-- Central SOC Telemetry Core -->\n'
            f'  <g transform="translate({cx:.1f},{cy:.1f})">\n'
            f'    <circle r="38" fill="url(#coreGlow{r_idx})"/>\n'
            f'    <circle r="24" fill="#0A1017" stroke="{rg["color"]}" stroke-opacity="0.55" stroke-width="1.3"/>\n'
            f'    <circle r="16" fill="none" stroke="{METALLIC_SILVER}" stroke-opacity="0.3" stroke-width="1" stroke-dasharray="3 4"/>\n'
            f'    <circle r="5" fill="{rg["color"]}" opacity="0.85"/>\n'
            f'  </g>\n'
            f'  <!-- Front half of orbital track -->\n'
            f'  <g transform="translate({cx:.1f},{cy:.1f}) rotate({rg["tilt"]:.1f})">\n'
            f'    <path d="{front_arc}" fill="none" stroke="{rg["color"]}" stroke-opacity="0.62" stroke-width="2.2"/>\n'
            f'  </g>\n'
            f'  <!-- Front-half orbiting spheres (in front of ring) -->\n'
            f'  <g>{"".join(front_nodes)}</g>\n'
            f'</g>'
        )

        # Clean categorized footer roster below each orbital ring
        roster_text = " · ".join(lbl for _, lbl in rg["items"])
        tr.add(roster_text, "Fragment Mono", 400)
        roster_lines = fonts.wrap_text(roster_text, "Fragment Mono", 400, 11.5, 368.0)
        r_y = 434.0
        l_items = []
        for li, ln in enumerate(roster_lines):
            l_items.append(
                f'<text x="{cx:.1f}" y="{r_y + li * 19:.1f}" text-anchor="middle" '
                f'font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(ln)}</text>'
            )
        legends_svg.append(
            f'<g>\n'
            f'  <rect x="{cx - 190:.1f}" y="408" width="380" height="66" rx="12" fill="#0A1016" stroke="{CARD_BORDER}" stroke-width="1"/>\n'
            f'  <rect x="{cx - 190:.1f}" y="408" width="380" height="3" rx="1.5" fill="{rg["color"]}" opacity="0.65"/>\n'
            f'  {"".join(l_items)}\n'
            f'</g>'
        )

    defs = f"""
  <radialGradient id="sphereBody" cx="35%" cy="30%" r="70%">
    <stop offset="0%" stop-color="#33414D"/>
    <stop offset="45%" stop-color="#18212A"/>
    <stop offset="85%" stop-color="#0C1218"/>
    <stop offset="100%" stop-color="#070B0F"/>
  </radialGradient>
  <linearGradient id="sphereRim" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#CFD8DC" stop-opacity="0.75"/>
    <stop offset="50%" stop-color="#455A64" stop-opacity="0.45"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0.55"/>
  </linearGradient>
  <radialGradient id="sphereCyberReflect" cx="65%" cy="88%" r="55%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0.22"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="coreGlow0" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0.32"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="coreGlow1" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{INTEL_BLUE}" stop-opacity="0.32"/>
    <stop offset="100%" stop-color="{INTEL_BLUE}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="coreGlow2" cx="50%" cy="50%" r="50%">
    <stop offset="0%" stop-color="{WARN_AMBER}" stop-opacity="0.32"/>
    <stop offset="100%" stop-color="{WARN_AMBER}" stop-opacity="0"/>
  </radialGradient>
"""

    body = f"""
  <!-- Header Telemetry Bar -->
  <text x="36" y="42" font-family="Fragment Mono" font-size="12" fill="{CYBER_GREEN}" letter-spacing="1.2">{esc(title_tag)}</text>
  <text x="{W - 36 - sub_tag_w:.1f}" y="42" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(sub_tag)}</text>
  <line x1="36" y1="56" x2="{W - 36}" y2="56" stroke="{CARD_BORDER}" stroke-width="1"/>

  <!-- Subtle column dividers -->
  <line x1="434" y1="78" x2="434" y2="392" stroke="{CARD_BORDER}" stroke-width="1" stroke-dasharray="4 6" opacity="0.5"/>
  <line x1="846" y1="78" x2="846" y2="392" stroke="{CARD_BORDER}" stroke-width="1" stroke-dasharray="4 6" opacity="0.5"/>

  {"".join(rings_svg)}
  {"".join(legends_svg)}
"""
    return svg_shell(W, H, "", defs, body, fonts, tr, "Languages and Tools - 3D Orbital Technology Stack")


# ---------------------------------------------------------------------------
# 4. Connect with Me — 4 Animated Social Link Buttons (305 x 92 each)
# ---------------------------------------------------------------------------
def render_social_button(
    fonts: FontManager,
    icons: dict[str, dict[str, str]],
    icon_key: str,
    label: str,
    handle: str,
    delay_s: float,
) -> str:
    W, H = 305, 92
    tr = CardCharTracker()
    ic = icons[icon_key]
    tr.add(label, "Bricolage Grotesque", 700)
    tr.add(handle, "Fragment Mono", 400)

    defs = f"""
  <linearGradient id="btnMetal" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#17202A"/>
    <stop offset="50%" stop-color="#0E141B"/>
    <stop offset="100%" stop-color="#090D12"/>
  </linearGradient>
  <linearGradient id="shineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
    <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.14"/>
    <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="greenLineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0.25"/>
    <stop offset="50%" stop-color="{CYBER_GREEN}" stop-opacity="1"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0.25"/>
  </linearGradient>
"""
    css = f"""
@keyframes shineSweep {{
  0%, 62% {{ transform: translateX(-140px) skewX(-22deg); opacity: 0; }}
  66% {{ opacity: 1; }}
  86% {{ transform: translateX(380px) skewX(-22deg); opacity: 1; }}
  90%, 100% {{ transform: translateX(380px) skewX(-22deg); opacity: 0; }}
}}
@keyframes lineGlow {{
  0%, 100% {{ opacity: 0.65; }}
  50% {{ opacity: 1; }}
}}
.shine-bar {{ animation: {'none' if STATIC_MODE else f'shineSweep 6s ease-in-out infinite {delay_s:.1f}s'}; opacity: 0; }}
.glow-line {{ animation: {'none' if STATIC_MODE else f'lineGlow 3.2s ease-in-out infinite {delay_s:.1f}s'}; }}
"""
    body = f"""
  <rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="17" fill="url(#btnMetal)"/>
  <!-- Subtle metallic top reflection -->
  <path d="M 18 3 L {W - 18} 3" stroke="{METALLIC_SILVER}" stroke-opacity="0.28" stroke-width="1"/>

  <!-- Platform Icon Badge -->
  <g transform="translate(22, 20)">
    <rect width="50" height="50" rx="13" fill="#0B1117" stroke="{CARD_BORDER}" stroke-width="1.2"/>
    <g transform="translate(13, 13) scale(1.0)">
      <path d="{ic["path"]}" fill="{ic["hex"]}"/>
    </g>
  </g>

  <!-- Label & Handle -->
  <text x="86" y="42" font-family="Bricolage Grotesque" font-weight="700" font-size="19" fill="{TEXT_PRIMARY}">{esc(label)}</text>
  <text x="86" y="63" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(handle)}</text>

  <!-- Animated Shine Sweep -->
  <rect class="shine-bar" x="0" y="0" width="76" height="{H}" fill="url(#shineGrad)"/>

  <!-- Glowing Cyber-Green Underline -->
  <rect class="glow-line" x="22" y="{H - 7}" width="{W - 44}" height="3" rx="1.5" fill="url(#greenLineGrad)"/>
"""
    return svg_shell(W, H, css, defs, body, fonts, tr, f"Connect on {label}")


# ---------------------------------------------------------------------------
# 5a. GitHub Statistics — Isometric 3D Bars + Flipping Rank Coin (630 x 380)
# ---------------------------------------------------------------------------
def render_stats(fonts: FontManager, data: dict[str, Any]) -> str:
    W, H = 630, 380
    tr = CardCharTracker()
    st = data["stats"]
    rank = data["rank"]

    header_title = tr.add("GITHUB STATISTICS", "Bricolage Grotesque", 700)
    header_sub = tr.add(f"TELEMETRY // {data['data_label']}", "Fragment Mono", 400)
    rank_lbl = tr.add("RANK", "Fragment Mono", 400)
    rank_val = tr.add(rank, "Bricolage Grotesque", 800)

    metrics = [
        ("Commits", st["commits"], CYBER_GREEN, "#1B6740", "#269E5E"),
        ("PRs", st["prs"], INTEL_BLUE, "#1F4E8C", "#3A7BD5"),
        ("Issues", st["issues"], WARN_AMBER, "#8F5A14", "#D48B28"),
        ("Stars", st["stars"], "#9AFFBD", "#1B6740", "#39E58C"),
        ("Repos", st["repos"], METALLIC_SILVER, "#455A64", "#78909C"),
        ("Followers", st["followers"], "#79C0FF", "#22538F", "#58A6FF"),
    ]

    log_vals = [math.log10(max(0, m[1]) + 1.0) for m in metrics]
    max_log = max(log_vals) if max(log_vals) > 0 else 1.0
    max_bar_h = 152.0

    # Isometric floor grid lines
    floor_lines = []
    for gy in range(5):
        y = 266 + gy * 15
        floor_lines.append(f'<line x1="42" y1="{y}" x2="{W - 42}" y2="{y}" stroke="#1E2B34" stroke-width="1"/>')
    for gx in range(9):
        x_top = 74 + gx * 60
        x_bot = 42 + gx * 68
        floor_lines.append(f'<line x1="{x_top}" y1="266" x2="{x_bot}" y2="326" stroke="#1E2B34" stroke-width="1"/>')

    # Isometric 3D bars
    bars_svg = []
    css_parts = []
    start_x = 68.0
    step_x = 86.0
    base_y = 294.0
    bw = 38.0
    dx = 14.0
    dy = -9.0

    for i, (lbl, val, top_col, right_col, front_col) in enumerate(metrics):
        tr.add(lbl, "Fragment Mono", 400)
        val_str = tr.add(fmt_num(val), "Bricolage Grotesque", 700)
        h = max(18.0, (log_vals[i] / max_log) * max_bar_h)
        bx = start_x + i * step_x
        top_y = base_y - h
        delay = i * 0.16

        if not STATIC_MODE:
            css_parts.append(
                f"@keyframes barRise{i} {{\n"
                f"  0%, 4% {{ transform: scaleY(0.04); opacity: 0.2; }}\n"
                f"  24%, 84% {{ transform: scaleY(1); opacity: 1; }}\n"
                f"  94%, 100% {{ transform: scaleY(0.04); opacity: 0.2; }}\n"
                f"}}\n"
                f".iso-bar-{i} {{ transform-origin: {bx + bw / 2:.1f}px {base_y:.1f}px; animation: barRise{i} 10s cubic-bezier(0.22, 1, 0.36, 1) infinite {delay:.2f}s; }}\n"
            )

        b_cls = "" if STATIC_MODE else f' class="iso-bar-{i}"'
        # Front face, Right face, Top face
        front_pts = f"{bx:.1f},{top_y:.1f} {bx + bw:.1f},{top_y:.1f} {bx + bw:.1f},{base_y:.1f} {bx:.1f},{base_y:.1f}"
        right_pts = f"{bx + bw:.1f},{top_y:.1f} {bx + bw + dx:.1f},{top_y + dy:.1f} {bx + bw + dx:.1f},{base_y + dy:.1f} {bx + bw:.1f},{base_y:.1f}"
        top_pts = f"{bx:.1f},{top_y:.1f} {bx + dx:.1f},{top_y + dy:.1f} {bx + bw + dx:.1f},{top_y + dy:.1f} {bx + bw:.1f},{top_y:.1f}"

        bars_svg.append(
            f'<g>\n'
            f'  <!-- Floor shadow -->\n'
            f'  <polygon points="{bx - 2:.1f},{base_y + 2:.1f} {bx + bw + 2:.1f},{base_y + 2:.1f} {bx + bw + dx + 3:.1f},{base_y + dy + 2:.1f} {bx + dx - 1:.1f},{base_y + dy + 2:.1f}" fill="#000000" opacity="0.42"/>\n'
            f'  <g{b_cls}>\n'
            f'    <polygon points="{front_pts}" fill="{front_col}" opacity="0.9"/>\n'
            f'    <polygon points="{right_pts}" fill="{right_col}"/>\n'
            f'    <polygon points="{top_pts}" fill="{top_col}"/>\n'
            f'    <line x1="{bx:.1f}" y1="{top_y:.1f}" x2="{bx + bw:.1f}" y2="{top_y:.1f}" stroke="#FFFFFF" stroke-opacity="0.35" stroke-width="1"/>\n'
            f'    <text x="{bx + bw / 2 + dx / 2:.1f}" y="{top_y + dy - 10:.1f}" text-anchor="middle" font-family="Bricolage Grotesque" font-weight="700" font-size="14.5" fill="{TEXT_PRIMARY}">{esc(val_str)}</text>\n'
            f'  </g>\n'
            f'  <text x="{bx + bw / 2 + 4:.1f}" y="{base_y + 26:.1f}" text-anchor="middle" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(lbl)}</text>\n'
            f'</g>'
        )

    # 3D Metallic Performance Rank Coin (flips every 6 seconds)
    css_parts.append(
        "@keyframes coinFlip {\n"
        "  0%, 72% { transform: scaleX(1); }\n"
        "  84% { transform: scaleX(0.06); }\n"
        "  96%, 100% { transform: scaleX(1); }\n"
        "}\n"
        f".rank-coin {{ transform-origin: 0px 0px; animation: {'none' if STATIC_MODE else 'coinFlip 6s ease-in-out infinite'}; }}\n"
    )

    # Footer metadata: contributed-to repos + account age
    footer_meta = tr.add(
        f"Contributed repos: {st['contributed_to']}  ·  Account age: {st['account_age_years']} yrs  ·  Log scale",
        "Fragment Mono",
        400,
    )

    defs = f"""
  <radialGradient id="coinGoldGreen" cx="32%" cy="28%" r="72%">
    <stop offset="0%" stop-color="#FFE082"/>
    <stop offset="38%" stop-color="#D4AF37"/>
    <stop offset="72%" stop-color="#2E7D5B"/>
    <stop offset="100%" stop-color="#0E2A1F"/>
  </radialGradient>
  <linearGradient id="coinRim" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#FFF5C0"/>
    <stop offset="50%" stop-color="{CYBER_GREEN}"/>
    <stop offset="100%" stop-color="#B8860B"/>
  </linearGradient>
"""

    body = f"""
  <!-- Header -->
  <text x="30" y="40" font-family="Bricolage Grotesque" font-weight="700" font-size="21" fill="{TEXT_PRIMARY}">{esc(header_title)}</text>
  <text x="30" y="59" font-family="Fragment Mono" font-size="11" fill="{CYBER_GREEN}" letter-spacing="0.8">{esc(header_sub)}</text>

  <!-- 3D Flipping Metallic Rank Coin -->
  <g transform="translate(556, 58)">
    <g class="rank-coin">
      <circle r="34" fill="url(#coinGoldGreen)" stroke="url(#coinRim)" stroke-width="2.4"/>
      <circle r="28" fill="none" stroke="#FFF8DC" stroke-opacity="0.4" stroke-width="1" stroke-dasharray="3 3"/>
      <ellipse cx="-8" cy="-12" rx="11" ry="5" transform="rotate(-24 -8 -12)" fill="#FFFFFF" opacity="0.28"/>
      <text x="0" y="-8" text-anchor="middle" font-family="Fragment Mono" font-size="9" fill="#FFF8DC" letter-spacing="1.2">{esc(rank_lbl)}</text>
      <text x="0" y="16" text-anchor="middle" font-family="Bricolage Grotesque" font-weight="800" font-size="25" fill="#FFFFFF">{esc(rank_val)}</text>
    </g>
  </g>

  <!-- Isometric Floor Plane -->
  <polygon points="62,266 {W - 62},266 {W - 34},326 34,326" fill="#0A1017" stroke="{CARD_BORDER}" stroke-width="1"/>
  <g>{"".join(floor_lines)}</g>

  <!-- 3D Isometric Bars -->
  <g>{"".join(bars_svg)}</g>

  <!-- Bottom Telemetry Strip -->
  <text x="30" y="{H - 18}" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(footer_meta)}</text>
"""
    return svg_shell(W, H, "\n".join(css_parts), defs, body, fonts, tr, "GitHub Statistics - Isometric 3D Telemetry")


# ---------------------------------------------------------------------------
# 5b. Most Used Languages — Tilted 3D Donut Chart (630 x 380)
# ---------------------------------------------------------------------------
def _darken_hex(hex_col: str, factor: float = 0.55) -> str:
    h = hex_col.lstrip("#")
    if len(h) != 6:
        return "#1E293B"
    r = int(int(h[0:2], 16) * factor)
    g = int(int(h[2:4], 16) * factor)
    b = int(int(h[4:6], 16) * factor)
    return f"#{r:02X}{g:02X}{b:02X}"


def render_languages(fonts: FontManager, data: dict[str, Any]) -> str:
    W, H = 630, 380
    tr = CardCharTracker()

    header_title = tr.add("MOST USED LANGUAGES", "Bricolage Grotesque", 700)
    header_sub = tr.add("CODEBASE COMPOSITION // BY BYTES", "Fragment Mono", 400)

    langs = data["languages"][:6]
    total_pct = sum(l["pct"] for l in langs) or 100.0

    cx, cy = 186.0, 206.0
    rx_o, ry_o = 122.0, 74.0
    rx_i, ry_i = 62.0, 38.0
    depth = 22.0

    # Build slices starting from 18deg (front-right) so largest slice sits prominently in front
    cur_angle = 18.0
    slices = []
    for idx, lg in enumerate(langs):
        sweep = (lg["pct"] / total_pct) * 360.0
        if sweep < 2.0:
            sweep = 2.0
        slices.append(
            {
                "idx": idx,
                "name": lg["name"],
                "pct": lg["pct"],
                "color": lg["color"],
                "dark": _darken_hex(lg["color"], 0.52),
                "a0": cur_angle,
                "a1": cur_angle + sweep,
            }
        )
        cur_angle += sweep

    def arc_point(angle_deg: float, rx: float, ry: float, y_off: float = 0.0) -> tuple[float, float]:
        rad = math.radians(angle_deg)
        return cx + math.cos(rad) * rx, cy + y_off + math.sin(rad) * ry

    def slice_top_path(a0: float, a1: float) -> str:
        large = 1 if (a1 - a0) > 180.0 else 0
        x0, y0 = arc_point(a0, rx_o, ry_o)
        x1, y1 = arc_point(a1, rx_o, ry_o)
        xi1, yi1 = arc_point(a1, rx_i, ry_i)
        xi0, yi0 = arc_point(a0, rx_i, ry_i)
        return (
            f"M {x0:.2f} {y0:.2f} "
            f"A {rx_o:.2f} {ry_o:.2f} 0 {large} 1 {x1:.2f} {y1:.2f} "
            f"L {xi1:.2f} {yi1:.2f} "
            f"A {rx_i:.2f} {ry_i:.2f} 0 {large} 0 {xi0:.2f} {yi0:.2f} Z"
        )

    def front_wall_path(a0: float, a1: float) -> str:
        # Extruded outer wall visible where sin(angle) > 0 (angles in 0..180 mod 360)
        segments = []
        # Split across 360 boundary
        spans = []
        if a1 <= 360.0:
            spans.append((a0, a1))
        else:
            spans.append((a0, 360.0))
            spans.append((0.0, a1 - 360.0))
        for s0, s1 in spans:
            f0 = max(s0, 0.0)
            f1 = min(s1, 180.0)
            if f1 - f0 > 0.5:
                large = 1 if (f1 - f0) > 180.0 else 0
                tx0, ty0 = arc_point(f0, rx_o, ry_o, 0.0)
                tx1, ty1 = arc_point(f1, rx_o, ry_o, 0.0)
                bx1, by1 = arc_point(f1, rx_o, ry_o, depth)
                bx0, by0 = arc_point(f0, rx_o, ry_o, depth)
                segments.append(
                    f"M {tx0:.2f} {ty0:.2f} "
                    f"A {rx_o:.2f} {ry_o:.2f} 0 {large} 1 {tx1:.2f} {ty1:.2f} "
                    f"L {bx1:.2f} {by1:.2f} "
                    f"A {rx_o:.2f} {ry_o:.2f} 0 {large} 0 {bx0:.2f} {by0:.2f} Z"
                )
        return " ".join(segments)

    # Sort slices back-to-front by midpoint sin(angle) so front slices overlap back slices cleanly
    ordered_slices = sorted(slices, key=lambda s: math.sin(math.radians((s["a0"] + s["a1"]) / 2.0)))

    css_parts = []
    slice_svgs = []
    for s in ordered_slices:
        idx = s["idx"]
        wall_d = front_wall_path(s["a0"], s["a1"])
        top_d = slice_top_path(s["a0"], s["a1"])
        delay = idx * 0.14

        if not STATIC_MODE:
            if idx == 0:
                # Top language drops in, then lifts smoothly during each 10s loop
                css_parts.append(
                    "@keyframes sliceTopLift {\n"
                    "  0% { transform: translateY(-28px); opacity: 0; }\n"
                    "  16% { transform: translateY(0px); opacity: 1; }\n"
                    "  36% { transform: translateY(0px); opacity: 1; }\n"
                    "  52%, 68% { transform: translateY(-13px); opacity: 1; }\n"
                    "  82%, 94% { transform: translateY(0px); opacity: 1; }\n"
                    "  100% { transform: translateY(-28px); opacity: 0; }\n"
                    "}\n"
                    ".donut-slice-0 { animation: sliceTopLift 10s ease-in-out infinite; }\n"
                )
            else:
                css_parts.append(
                    f"@keyframes sliceDrop{idx} {{\n"
                    f"  0%, {delay * 6:.1f}% {{ transform: translateY(-24px); opacity: 0; }}\n"
                    f"  {16 + delay * 6:.1f}%, 92% {{ transform: translateY(0px); opacity: 1; }}\n"
                    f"  100% {{ transform: translateY(-24px); opacity: 0; }}\n"
                    f"}}\n"
                    f".donut-slice-{idx} {{ animation: sliceDrop{idx} 10s ease-out infinite; }}\n"
                )

        s_cls = "" if STATIC_MODE else f' class="donut-slice-{idx}"'
        wall_el = f'<path d="{wall_d}" fill="{s["dark"]}" stroke="#080C10" stroke-width="0.8"/>' if wall_d else ""
        slice_svgs.append(
            f'<g{s_cls}>\n'
            f'  {wall_el}\n'
            f'  <path d="{top_d}" fill="{s["color"]}" stroke="#080C10" stroke-width="1"/>\n'
            f'</g>'
        )

    # Top language badge in donut center
    top_lg = langs[0]
    top_pct_str = tr.add(f"{top_lg['pct']:.1f}%", "Bricolage Grotesque", 800)
    top_name_str = tr.add(top_lg["name"], "Fragment Mono", 400)

    # Right-hand Percentage Legend
    legend_x = 360.0
    legend_y = 104.0
    legend_svgs = []
    for idx, lg in enumerate(langs):
        ly = legend_y + idx * 41.0
        lname = tr.add(lg["name"], "Bricolage Grotesque", 500)
        lpct = tr.add(f"{lg['pct']:.1f}%", "Fragment Mono", 400)
        bar_w = max(8.0, (lg["pct"] / 100.0) * 224.0)
        legend_svgs.append(
            f'<g transform="translate({legend_x:.1f},{ly:.1f})">\n'
            f'  <circle cx="6" cy="8" r="5" fill="{lg["color"]}"/>\n'
            f'  <text x="19" y="13" font-family="Bricolage Grotesque" font-weight="500" font-size="14.5" fill="{TEXT_PRIMARY}">{esc(lname)}</text>\n'
            f'  <text x="234" y="13" text-anchor="end" font-family="Fragment Mono" font-size="13" fill="{METALLIC_SILVER}">{esc(lpct)}</text>\n'
            f'  <rect x="0" y="21" width="234" height="5" rx="2.5" fill="#161E27"/>\n'
            f'  <rect x="0" y="21" width="{bar_w:.1f}" height="5" rx="2.5" fill="{lg["color"]}" opacity="0.9"/>\n'
            f'</g>'
        )

    body = f"""
  <!-- Header -->
  <text x="30" y="40" font-family="Bricolage Grotesque" font-weight="700" font-size="21" fill="{TEXT_PRIMARY}">{esc(header_title)}</text>
  <text x="30" y="59" font-family="Fragment Mono" font-size="11" fill="{INTEL_BLUE}" letter-spacing="0.8">{esc(header_sub)}</text>

  <!-- Donut Shadow & Base Ring -->
  <ellipse cx="{cx:.1f}" cy="{cy + depth + 12:.1f}" rx="{rx_o + 4:.1f}" ry="{ry_o + 4:.1f}" fill="#000000" opacity="0.45"/>
  <ellipse cx="{cx:.1f}" cy="{cy + depth:.1f}" rx="{rx_i:.1f}" ry="{ry_i:.1f}" fill="#090E14" stroke="{CARD_BORDER}" stroke-width="1"/>

  <!-- 3D Extruded Donut Slices -->
  <g>{"".join(slice_svgs)}</g>

  <!-- Center Readout -->
  <text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" font-family="Bricolage Grotesque" font-weight="800" font-size="21" fill="{TEXT_PRIMARY}">{esc(top_pct_str)}</text>
  <text x="{cx:.1f}" y="{cy + 21:.1f}" text-anchor="middle" font-family="Fragment Mono" font-size="11" fill="{CYBER_GREEN}">{esc(top_name_str)}</text>

  <!-- Vertical Divider -->
  <line x1="336" y1="88" x2="336" y2="344" stroke="{CARD_BORDER}" stroke-width="1" stroke-dasharray="4 6"/>

  <!-- Percentage Legend -->
  <g>{"".join(legend_svgs)}</g>
"""
    return svg_shell(W, H, "\n".join(css_parts), "", body, fonts, tr, "Most Used Languages - 3D Donut Chart")


# ---------------------------------------------------------------------------
# 5c. GitHub Streak — Full-Width Telemetry Card (1280 x 240)
# ---------------------------------------------------------------------------
def render_streak(fonts: FontManager, data: dict[str, Any]) -> str:
    W, H = 1280, 260
    tr = CardCharTracker()
    sk = data["streaks"]

    tag = tr.add("CONTINUITY.MONITOR // GITHUB CONTRIBUTION STREAK", "Fragment Mono", 400)
    total_val = tr.add(fmt_num(sk["total"]), "Bricolage Grotesque", 800)
    total_lbl = tr.add("TOTAL CONTRIBUTIONS", "Fragment Mono", 400)
    total_rng = tr.add(f"{fmt_date_short(sk['first_date'])} — Present", "Fragment Mono", 400)

    curr_val = tr.add(str(sk["current"]), "Bricolage Grotesque", 800)
    curr_unit = tr.add("DAYS", "Fragment Mono", 400)
    curr_lbl = tr.add("CURRENT STREAK", "Fragment Mono", 400)
    curr_rng = tr.add(
        f"{fmt_month_day(sk['current_start'])} — {fmt_month_day(sk['current_end'])}" if sk["current"] > 0 else "No active streak",
        "Fragment Mono",
        400,
    )

    long_val = tr.add(f"{sk['longest']} days", "Bricolage Grotesque", 800)
    long_lbl = tr.add("LONGEST STREAK", "Fragment Mono", 400)
    long_rng = tr.add(f"{fmt_month_day(sk['longest_start'])} — {fmt_month_day(sk['longest_end'])}", "Fragment Mono", 400)

    # Progress ring around current streak (relative to longest streak)
    ring_r = 56.0
    circ = math.tau * ring_r
    ratio = min(1.0, max(0.12, (sk["current"] / max(1, sk["longest"]))))
    target_offset = circ * (1.0 - ratio)

    css = f"""
@keyframes ringDraw {{
  0% {{ stroke-dashoffset: {circ:.1f}; }}
  28%, 85% {{ stroke-dashoffset: {target_offset:.1f}; }}
  100% {{ stroke-dashoffset: {circ:.1f}; }}
}}
@keyframes flameFlicker {{
  0%, 100% {{ transform: scale(1) translateY(0px); opacity: 0.95; }}
  35% {{ transform: scale(1.08, 1.14) translateY(-2px); opacity: 1; }}
  70% {{ transform: scale(0.95, 1.03) translateY(1px); opacity: 0.88; }}
}}
@keyframes radarSpin {{
  from {{ transform: rotate(0deg); }}
  to {{ transform: rotate(360deg); }}
}}
.streak-ring {{ stroke-dasharray: {circ:.1f}; stroke-dashoffset: {target_offset:.1f}; animation: {'none' if STATIC_MODE else 'ringDraw 8s ease-in-out infinite'}; }}
.flame-anim {{ transform-origin: 0px 8px; animation: {'none' if STATIC_MODE else 'flameFlicker 1.8s ease-in-out infinite'}; }}
.streak-radar {{ transform-origin: 0px 0px; animation: {'none' if STATIC_MODE else 'radarSpin 12s linear infinite'}; }}
"""

    defs = f"""
  <linearGradient id="flameGrad" x1="0%" y1="100%" x2="0%" y2="0%">
    <stop offset="0%" stop-color="#1B6740"/>
    <stop offset="55%" stop-color="{CYBER_GREEN}"/>
    <stop offset="100%" stop-color="#9AFFBD"/>
  </linearGradient>
  <linearGradient id="ringStreakGrad" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#9AFFBD"/>
    <stop offset="55%" stop-color="{CYBER_GREEN}"/>
    <stop offset="100%" stop-color="{INTEL_BLUE}"/>
  </linearGradient>
"""

    body = f"""
  <!-- Top Telemetry Tag -->
  <text x="36" y="34" font-family="Fragment Mono" font-size="11.5" fill="{CYBER_GREEN}" letter-spacing="1.1">{esc(tag)}</text>
  <line x1="36" y1="46" x2="{W - 36}" y2="46" stroke="{CARD_BORDER}" stroke-width="1"/>

  <!-- Left Column: Total Contributions -->
  <g transform="translate(220, 144)">
    <text x="0" y="-12" text-anchor="middle" font-family="Bricolage Grotesque" font-weight="800" font-size="44" fill="{TEXT_PRIMARY}">{esc(total_val)}</text>
    <text x="0" y="20" text-anchor="middle" font-family="Fragment Mono" font-size="12.5" fill="{CYBER_GREEN}" letter-spacing="1.0">{esc(total_lbl)}</text>
    <text x="0" y="42" text-anchor="middle" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(total_rng)}</text>
  </g>

  <!-- Dividers -->
  <line x1="436" y1="68" x2="436" y2="232" stroke="{CARD_BORDER}" stroke-width="1" stroke-dasharray="4 6"/>
  <line x1="844" y1="68" x2="844" y2="232" stroke="{CARD_BORDER}" stroke-width="1" stroke-dasharray="4 6"/>

  <!-- Center Column: Current Streak + Progress Ring + Animated Green Flame -->
  <g transform="translate(640, 128)">
    <g class="streak-radar">
      <circle r="69" fill="none" stroke="{CYBER_GREEN}" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="14 22"/>
    </g>
    <circle r="{ring_r:.1f}" fill="#0A1017" stroke="#1A252F" stroke-width="6.5"/>
    <circle class="streak-ring" r="{ring_r:.1f}" fill="none" stroke="url(#ringStreakGrad)" stroke-width="6.5" stroke-linecap="round" transform="rotate(-90)"/>

    <!-- Animated Green Flame at top of ring -->
    <g transform="translate(0, -56)">
      <circle r="14" fill="{CARD_BG}"/>
      <g class="flame-anim">
        <path d="M 0 -13 C 6 -7 9 -2 8 4 C 7 10 3 12 0 12 C -4 12 -8 9 -8 3 C -8 -2 -5 -5 -3 -8 C -3 -5 -1 -4 0 -13 Z" fill="url(#flameGrad)"/>
        <path d="M 0 -4 C 3 0 4 3 3 6 C 2 9 -2 9 -3 6 C -4 3 -2 0 0 -4 Z" fill="#E9FFF4" opacity="0.85"/>
      </g>
    </g>

    <text x="0" y="9" text-anchor="middle" font-family="Bricolage Grotesque" font-weight="800" font-size="38" fill="{TEXT_PRIMARY}">{esc(curr_val)}</text>
    <text x="0" y="29" text-anchor="middle" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}" letter-spacing="1.4">{esc(curr_unit)}</text>
    <text x="0" y="86" text-anchor="middle" font-family="Fragment Mono" font-size="12.5" fill="{CYBER_GREEN}" letter-spacing="1.0">{esc(curr_lbl)}</text>
    <text x="0" y="106" text-anchor="middle" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(curr_rng)}</text>
  </g>

  <!-- Right Column: Longest Streak -->
  <g transform="translate(1060, 144)">
    <text x="0" y="-12" text-anchor="middle" font-family="Bricolage Grotesque" font-weight="800" font-size="40" fill="{TEXT_PRIMARY}">{esc(long_val)}</text>
    <text x="0" y="20" text-anchor="middle" font-family="Fragment Mono" font-size="12.5" fill="{WARN_AMBER}" letter-spacing="1.0">{esc(long_lbl)}</text>
    <text x="0" y="42" text-anchor="middle" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(long_rng)}</text>
  </g>
"""
    return svg_shell(W, H, css, defs, body, fonts, tr, "GitHub Contribution Streak")


# ---------------------------------------------------------------------------
# 6a. Contribution Tetris — 53x7 Cyber Monitoring Grid (1280 x 370)
# ---------------------------------------------------------------------------
def _heat_color(count: int, max_count: int) -> str:
    if count <= 0:
        return HEAT_SCALE[0]
    ratio = count / max(1, max_count)
    if ratio <= 0.18:
        return HEAT_SCALE[1]
    if ratio <= 0.38:
        return HEAT_SCALE[2]
    if ratio <= 0.62:
        return HEAT_SCALE[3]
    if ratio <= 0.85:
        return HEAT_SCALE[4]
    return HEAT_SCALE[5]


def render_contrib_tetris(fonts: FontManager, data: dict[str, Any]) -> str:
    W, H = 1280, 370
    tr = CardCharTracker()

    weeks = data["weeks"][-53:]
    flat_days = [d for w in weeks for d in w]
    max_day = max(flat_days, key=lambda d: d["count"]) if flat_days else {"date": "", "count": 0}
    max_count = max(1, max_day["count"])
    today_date = flat_days[-1]["date"] if flat_days else ""

    title = tr.add("CONTRIBUTION TETRIS", "Bricolage Grotesque", 700)
    sub = tr.add(f"53x7 MATRIX // {fmt_num(data['streaks']['total'])} CONTRIBUTIONS · {data['data_label']}", "Fragment Mono", 400)

    cell = 17.0
    gap = 4.5
    step = cell + gap  # 21.5
    grid_x = 96.0
    grid_y = 148.0
    grid_w = len(weeks) * step - gap

    # Month labels across top
    month_labels = []
    last_month = ""
    for wi, w in enumerate(weeks):
        if not w:
            continue
        m_str = dt.date.fromisoformat(w[0]["date"]).strftime("%b")
        if m_str != last_month:
            tr.add(m_str, "Fragment Mono", 400)
            mx = grid_x + wi * step
            month_labels.append(
                f'<text x="{mx:.1f}" y="{grid_y - 12:.1f}" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(m_str)}</text>'
            )
            last_month = m_str

    # Weekday labels
    wd_labels = []
    for row, lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        tr.add(lbl, "Fragment Mono", 400)
        wy = grid_y + row * step + 12.5
        wd_labels.append(
            f'<text x="{grid_x - 14:.1f}" y="{wy:.1f}" text-anchor="end" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(lbl)}</text>'
        )

    # Build 53x7 cells + track busiest day & today coordinates
    cells_svg = []
    mask_rects = []
    busiest_pos = (grid_x, grid_y)
    today_pos = (grid_x, grid_y)

    loop_s = 16.0
    for wi, w in enumerate(weeks):
        col_delay = (wi / max(1, len(weeks))) * 6.4  # columns drop 0..6.4s
        for d in w:
            row = d["weekday"]
            x = grid_x + wi * step
            y = grid_y + row * step
            col = _heat_color(d["count"], max_count)
            delay = col_delay + (6 - row) * 0.045

            if d["date"] == max_day["date"]:
                busiest_pos = (x + cell / 2.0, y + cell / 2.0)
            if d["date"] == today_date:
                today_pos = (x + cell / 2.0, y + cell / 2.0)

            mask_rects.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="3.5" fill="#FFFFFF"/>')
            if STATIC_MODE:
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="3.5" fill="{col}" stroke="#0A0F14" stroke-width="0.6"/>'
                )
            else:
                cells_svg.append(
                    f'<rect class="t-cell" x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
                    f'rx="3.5" fill="{col}" stroke="#0A0F14" stroke-width="0.6" style="animation-delay:{delay:.2f}s"/>'
                )

    # Busiest day annotation
    peak_txt = tr.add(f"PEAK: {max_day['count']} on {fmt_month_day(max_day['date'])}", "Fragment Mono", 400)
    peak_w = fonts.measure(peak_txt, "Fragment Mono", 400, 11.5) + 20.0
    px_box = max(grid_x, min(W - 44 - peak_w, busiest_pos[0] - peak_w / 2.0))

    # Legend (Less ... More)
    less_txt = tr.add("Less", "Fragment Mono", 400)
    more_txt = tr.add("More", "Fragment Mono", 400)
    today_txt = tr.add("TODAY", "Fragment Mono", 400)

    legend_boxes = []
    lx0 = W - 210.0
    for idx, hcol in enumerate(HEAT_SCALE):
        legend_boxes.append(
            f'<rect x="{lx0 + idx * 18:.1f}" y="{H - 36}" width="13" height="13" rx="3" fill="{hcol}" stroke="#263238" stroke-width="0.6"/>'
        )

    css = f"""
@keyframes tetrisDrop {{
  0% {{ opacity: 0; transform: translateY(-76px); }}
  8% {{ opacity: 1; transform: translateY(3px); }}
  11% {{ opacity: 1; transform: translateY(-3px); }}
  14%, 82% {{ opacity: 1; transform: translateY(0px); }}
  90%, 100% {{ opacity: 0; transform: translateY(18px); }}
}}
@keyframes craneMove {{
  0% {{ transform: translateX({grid_x:.1f}px); }}
  44% {{ transform: translateX({grid_x + grid_w - 20:.1f}px); }}
  52%, 82% {{ transform: translateX({busiest_pos[0] - 10:.1f}px); }}
  100% {{ transform: translateX({grid_x:.1f}px); }}
}}
@keyframes radarSweep {{
  0%, 45% {{ transform: translateX(-220px); opacity: 0; }}
  50% {{ opacity: 1; }}
  84% {{ transform: translateX({W + 120}px); opacity: 1; }}
  88%, 100% {{ transform: translateX({W + 120}px); opacity: 0; }}
}}
@keyframes todayPulse {{
  0%, 100% {{ transform: scale(1); opacity: 0.9; }}
  50% {{ transform: scale(1.65); opacity: 0.15; }}
}}
.t-cell {{ animation: {'none' if STATIC_MODE else f'tetrisDrop {loop_s:.1f}s cubic-bezier(0.22, 1, 0.36, 1) infinite'}; opacity: {'1' if STATIC_MODE else '0'}; }}
.gantry-trolley {{ animation: {'none' if STATIC_MODE else f'craneMove {loop_s:.1f}s ease-in-out infinite'}; transform: translateX({busiest_pos[0] - 10:.1f}px); }}
.radar-beam {{ animation: {'none' if STATIC_MODE else f'radarSweep {loop_s:.1f}s linear infinite'}; opacity: 0; }}
.today-ring {{ transform-box: fill-box; transform-origin: center; animation: {'none' if STATIC_MODE else 'todayPulse 2s ease-out infinite'}; }}
"""

    defs = f"""
  <mask id="gridCellsMask">
    <rect x="0" y="0" width="{W}" height="{H}" fill="#000000"/>
    <g>{"".join(mask_rects)}</g>
  </mask>
  <linearGradient id="radarBeamGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
    <stop offset="55%" stop-color="#9AFFBD" stop-opacity="0.55"/>
    <stop offset="100%" stop-color="{CYBER_GREEN}" stop-opacity="0"/>
  </linearGradient>
"""

    body = f"""
  <!-- Header -->
  <text x="36" y="38" font-family="Bricolage Grotesque" font-weight="700" font-size="21" fill="{TEXT_PRIMARY}">{esc(title)}</text>
  <text x="36" y="57" font-family="Fragment Mono" font-size="11.5" fill="{CYBER_GREEN}" letter-spacing="0.8">{esc(sub)}</text>

  <!-- Busiest Day Annotation Badge -->
  <g transform="translate({px_box:.1f}, 24)">
    <rect width="{peak_w:.1f}" height="26" rx="13" fill="#1C1910" stroke="{WARN_AMBER}" stroke-opacity="0.7" stroke-width="1"/>
    <text x="{peak_w / 2:.1f}" y="17" text-anchor="middle" font-family="Fragment Mono" font-size="11.5" fill="{WARN_AMBER}">{esc(peak_txt)}</text>
  </g>

  <!-- Animated Gantry Crane Rail & Amber Trolley -->
  <g>
    <rect x="{grid_x - 8:.1f}" y="78" width="{grid_w + 16:.1f}" height="6" rx="3" fill="#1C252E" stroke="#37474F" stroke-width="1"/>
    <line x1="{grid_x - 8:.1f}" y1="81" x2="{grid_x + grid_w + 8:.1f}" y2="81" stroke="{WARN_AMBER}" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="8 8"/>
    <g class="gantry-trolley">
      <!-- Amber trolley -->
      <rect x="-12" y="72" width="44" height="16" rx="4" fill="{WARN_AMBER}" stroke="#080C10" stroke-width="1.2"/>
      <circle cx="-3" cy="80" r="2.5" fill="#080C10"/>
      <circle cx="23" cy="80" r="2.5" fill="#080C10"/>
      <!-- Cable & Claw -->
      <line x1="10" y1="88" x2="10" y2="108" stroke="{METALLIC_SILVER}" stroke-width="1.8"/>
      <path d="M 1 112 L 10 106 L 19 112" fill="none" stroke="{METALLIC_SILVER}" stroke-width="2" stroke-linecap="round"/>
      <!-- Held Glowing Contribution Block -->
      <rect x="2" y="112" width="16" height="16" rx="3.5" fill="{CYBER_GREEN}" stroke="#9AFFBD" stroke-width="1"/>
    </g>
  </g>

  <!-- Month & Weekday Labels -->
  <g>{"".join(month_labels)}</g>
  <g>{"".join(wd_labels)}</g>

  <!-- 53x7 Contribution Cells -->
  <g>{"".join(cells_svg)}</g>

  <!-- Radar Light Sweep Masked Through Contribution Squares -->
  <g mask="url(#gridCellsMask)">
    <rect class="radar-beam" x="0" y="{grid_y - 10:.1f}" width="180" height="170" fill="url(#radarBeamGrad)"/>
  </g>

  <!-- Busiest Day Highlight Ring -->
  <rect x="{busiest_pos[0] - cell / 2 - 1.5:.1f}" y="{busiest_pos[1] - cell / 2 - 1.5:.1f}" width="{cell + 3:.1f}" height="{cell + 3:.1f}" rx="4.5" fill="none" stroke="{WARN_AMBER}" stroke-width="1.6"/>

  <!-- Pulsing Today Indicator -->
  <circle class="today-ring" cx="{today_pos[0]:.1f}" cy="{today_pos[1]:.1f}" r="11" fill="none" stroke="{CYBER_GREEN}" stroke-width="1.8"/>
  <circle cx="{today_pos[0]:.1f}" cy="{today_pos[1]:.1f}" r="3.5" fill="#FFFFFF"/>

  <!-- Bottom Legend & Today Key -->
  <g>
    <circle cx="104" cy="{H - 29}" r="4.5" fill="{CYBER_GREEN}"/>
    <text x="116" y="{H - 25}" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(today_txt)} ({esc(fmt_month_day(today_date))})</text>
    <text x="{lx0 - 12:.1f}" y="{H - 25}" text-anchor="end" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(less_txt)}</text>
    {"".join(legend_boxes)}
    <text x="{lx0 + len(HEAT_SCALE) * 18 + 6:.1f}" y="{H - 25}" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(more_txt)}</text>
  </g>
"""
    return svg_shell(W, H, css, defs, body, fonts, tr, "GitHub Contribution Tetris Grid")


# ---------------------------------------------------------------------------
# 6b. Contribution Activity — Last 365 Days 3D Telemetry Ribbon (1280 x 360)
# ---------------------------------------------------------------------------
def _lerp_color(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02X}{int(g1 + (g2 - g1) * t):02X}{int(b1 + (b2 - b1) * t):02X}"


def render_contrib_activity(fonts: FontManager, data: dict[str, Any]) -> str:
    W, H = 1280, 360
    tr = CardCharTracker()

    days365 = data["days"][-365:]
    if not days365:
        days365 = [{"date": dt.date.today().isoformat(), "count": 0}]
    max_c = max(1, max(d["count"] for d in days365))
    peak_idx = max(range(len(days365)), key=lambda i: days365[i]["count"])
    peak_day = days365[peak_idx]

    title = tr.add("CONTRIBUTION ACTIVITY", "Bricolage Grotesque", 700)
    sub = tr.add(f"SOC TELEMETRY RIBBON // LAST {len(days365)} DAYS", "Fragment Mono", 400)
    peak_lbl = tr.add(f"PEAK SIGNAL: {peak_day['count']} ON {fmt_month_day(peak_day['date']).upper()}", "Fragment Mono", 400)
    peak_lbl_w = fonts.measure(peak_lbl, "Fragment Mono", 400, 11.5) + 22.0

    # Floor & ribbon geometry
    x0 = 76.0
    x1 = W - 96.0
    base_y = 286.0
    max_h = 158.0
    ext_dx = 26.0
    ext_dy = -22.0
    n = len(days365)
    dx_step = (x1 - x0) / max(1, n - 1)

    front_pts = []
    back_pts = []
    for i, d in enumerate(days365):
        px = x0 + i * dx_step
        ratio = d["count"] / max_c
        h = 6.0 + ratio * max_h
        py = base_y - h
        front_pts.append((px, py, ratio))
        back_pts.append((px + ext_dx, py + ext_dy, ratio))

    # Isometric floor grid
    floor_svg = []
    for row in range(5):
        fy = base_y + ext_dy + row * 12.0
        fx_l = x0 + (4 - row) * 6.5
        fx_r = x1 + (4 - row) * 6.5
        floor_svg.append(f'<line x1="{fx_l:.1f}" y1="{fy:.1f}" x2="{fx_r:.1f}" y2="{fy:.1f}" stroke="#1D2A33" stroke-width="1"/>')
    for col in range(13):
        fx = x0 + col * ((x1 - x0) / 12.0)
        floor_svg.append(
            f'<line x1="{fx:.1f}" y1="{base_y + 24:.1f}" x2="{fx + ext_dx:.1f}" y2="{base_y + ext_dy:.1f}" stroke="#1D2A33" stroke-width="1"/>'
        )

    # 3D Extruded roof quads (shaded emerald green -> amber by intensity)
    roof_quads = []
    for i in range(n - 1):
        p0, p1 = front_pts[i], front_pts[i + 1]
        b0, b1 = back_pts[i], back_pts[i + 1]
        avg_r = (p0[2] + p1[2]) * 0.5
        roof_col = _lerp_color(CYBER_GREEN, WARN_AMBER, avg_r ** 1.15)
        pts = f"{p0[0]:.1f},{p0[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} {b0[0]:.1f},{b0[1]:.1f}"
        roof_quads.append(f'<polygon points="{pts}" fill="{roof_col}" fill-opacity="0.88" stroke="{roof_col}" stroke-width="0.35"/>')

    # Front face path & ridge path for animateMotion
    ridge_path = "M " + " L ".join(f"{p[0]:.1f} {p[1]:.1f}" for p in front_pts)
    front_area_d = ridge_path + f" L {front_pts[-1][0]:.1f} {base_y:.1f} L {front_pts[0][0]:.1f} {base_y:.1f} Z"

    # Peak coordinates
    pk_x, pk_y, _ = front_pts[peak_idx]
    pk_box_x = max(54.0, min(W - 44.0 - peak_lbl_w, pk_x - peak_lbl_w / 2.0))

    # 7 evenly spaced date ticks across the 365-day floor
    date_ticks = []
    tick_indices = sorted({int(round(i * (n - 1) / 6.0)) for i in range(7)}) if n > 1 else [0]
    for idx in tick_indices:
        lbl = tr.add(fmt_month_day(days365[idx]["date"]), "Fragment Mono", 400)
        tx = front_pts[idx][0]
        date_ticks.append(
            f'<text x="{tx:.1f}" y="{base_y + 38:.1f}" text-anchor="middle" font-family="Fragment Mono" font-size="11" fill="{TEXT_MUTED}">{esc(lbl)}</text>'
        )

    css = f"""
@keyframes ribbonRise {{
  0% {{ transform: scaleY(0.05); opacity: 0.15; }}
  18%, 88% {{ transform: scaleY(1); opacity: 1; }}
  100% {{ transform: scaleY(0.05); opacity: 0.15; }}
}}
.ribbon-body {{ transform-origin: {W / 2:.1f}px {base_y:.1f}px; animation: {'none' if STATIC_MODE else 'ribbonRise 12s cubic-bezier(0.22, 1, 0.36, 1) infinite'}; }}
"""

    defs = f"""
  <linearGradient id="frontRibbonGrad" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="{CYBER_GREEN}" stop-opacity="0.55"/>
    <stop offset="55%" stop-color="#1B6740" stop-opacity="0.32"/>
    <stop offset="100%" stop-color="#0D1117" stop-opacity="0.08"/>
  </linearGradient>
  <linearGradient id="ridgeStrokeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="{CYBER_GREEN}"/>
    <stop offset="50%" stop-color="#9AFFBD"/>
    <stop offset="100%" stop-color="{WARN_AMBER}"/>
  </linearGradient>
  <path id="ridgeMotionPath" d="{ridge_path}"/>
"""

    motion_dot = (
        f'<circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="5.5" fill="#FFFFFF" stroke="{CYBER_GREEN}" stroke-width="2.5"/>'
        if STATIC_MODE
        else (
            f'<g>\n'
            f'  <animateMotion dur="8s" repeatCount="indefinite" rotate="auto">\n'
            f'    <mpath href="#ridgeMotionPath"/>\n'
            f'  </animateMotion>\n'
            f'  <circle r="11" fill="{CYBER_GREEN}" opacity="0.28"/>\n'
            f'  <circle r="5" fill="#FFFFFF" stroke="{CYBER_GREEN}" stroke-width="2.2"/>\n'
            f'</g>'
        )
    )

    body = f"""
  <!-- Header -->
  <text x="36" y="38" font-family="Bricolage Grotesque" font-weight="700" font-size="21" fill="{TEXT_PRIMARY}">{esc(title)}</text>
  <text x="36" y="57" font-family="Fragment Mono" font-size="11.5" fill="{CYBER_GREEN}" letter-spacing="0.8">{esc(sub)}</text>

  <!-- Isometric Floor Grid -->
  <polygon points="{x0:.1f},{base_y + 24:.1f} {x1:.1f},{base_y + 24:.1f} {x1 + ext_dx:.1f},{base_y + ext_dy:.1f} {x0 + ext_dx:.1f},{base_y + ext_dy:.1f}" fill="#0A1016" stroke="{CARD_BORDER}" stroke-width="1"/>
  <g>{"".join(floor_svg)}</g>

  <!-- Rising 3D Extruded Telemetry Ribbon -->
  <g class="ribbon-body">
    <g>{"".join(roof_quads)}</g>
    <path d="{front_area_d}" fill="url(#frontRibbonGrad)"/>
    <path d="{ridge_path}" fill="none" stroke="url(#ridgeStrokeGrad)" stroke-width="2.4" stroke-linejoin="round"/>

    <!-- Peak Marker & Callout -->
    <line x1="{pk_x:.1f}" y1="{pk_y:.1f}" x2="{pk_x:.1f}" y2="{max(72.0, pk_y - 34):.1f}" stroke="{WARN_AMBER}" stroke-width="1.3" stroke-dasharray="3 3"/>
    <circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="4.5" fill="{WARN_AMBER}" stroke="#080C10" stroke-width="1.5"/>
    <g transform="translate({pk_box_x:.1f}, {max(44.0, pk_y - 62):.1f})">
      <rect width="{peak_lbl_w:.1f}" height="26" rx="13" fill="#1C1910" stroke="{WARN_AMBER}" stroke-opacity="0.75" stroke-width="1"/>
      <text x="{peak_lbl_w / 2:.1f}" y="17" text-anchor="middle" font-family="Fragment Mono" font-size="11.5" fill="{WARN_AMBER}">{esc(peak_lbl)}</text>
    </g>

    <!-- Glowing Data Point Moving Along Ridge -->
    {motion_dot}
  </g>

  <!-- Floor Date Labels -->
  <g>{"".join(date_ticks)}</g>
"""
    return svg_shell(W, H, css, defs, body, fonts, tr, "GitHub Contribution Activity - 60-Day 3D Telemetry")


# ---------------------------------------------------------------------------
# 7. Animated Footer — Monospace Terminal Typing (1280 x 110)
# ---------------------------------------------------------------------------
def render_footer(fonts: FontManager) -> str:
    W, H = 1280, 110
    tr = CardCharTracker()

    prompt_txt = tr.add("hirushan@soc:~$ ", "Fragment Mono", 400)
    msg_txt = tr.add("Thanks for stopping by — let's build something secure.", "Fragment Mono", 400)
    status_txt = tr.add("EOF // SECURE SESSION", "Fragment Mono", 400)

    prompt_w = fonts.measure(prompt_txt, "Fragment Mono", 400, 18.0)
    msg_w = fonts.measure(msg_txt, "Fragment Mono", 400, 18.0)
    start_x = 46.0
    msg_x = start_x + prompt_w
    status_w = fonts.measure(status_txt, "Fragment Mono", 400, 11.5)

    css = f"""
@keyframes footType {{
  0%, 6% {{ width: 0px; }}
  52%, 88% {{ width: {msg_w + 4:.1f}px; }}
  96%, 100% {{ width: 0px; }}
}}
@keyframes footCursorMove {{
  0%, 6% {{ transform: translateX(0px); }}
  52%, 88% {{ transform: translateX({msg_w + 6:.1f}px); }}
  96%, 100% {{ transform: translateX(0px); }}
}}
@keyframes footBlink {{
  0%, 49% {{ opacity: 1; }}
  50%, 100% {{ opacity: 0.15; }}
}}
.foot-clip {{ animation: {'none' if STATIC_MODE else f'footType 11s steps({len(msg_txt)}, end) infinite'}; }}
.foot-cur-wrap {{ animation: {'none' if STATIC_MODE else f'footCursorMove 11s steps({len(msg_txt)}, end) infinite'}; }}
.foot-cur {{ animation: {'none' if STATIC_MODE else 'footBlink 0.85s steps(2, start) infinite'}; }}
"""

    clip_w = f"{msg_w + 6:.1f}" if STATIC_MODE else "0"
    cur_x = f"{msg_x + msg_w + 6:.1f}" if STATIC_MODE else f"{msg_x:.1f}"
    defs = f"""
  <clipPath id="footerTypeClip">
    <rect class="foot-clip" x="{msg_x:.1f}" y="34" width="{clip_w}" height="40"/>
  </clipPath>
"""

    body = f"""
  <!-- Top Green Accent Rule -->
  <rect x="36" y="16" width="54" height="3" rx="1.5" fill="{CYBER_GREEN}" opacity="0.8"/>

  <!-- Terminal Prompt + Typed Message -->
  <text x="{start_x:.1f}" y="62" font-family="Fragment Mono" font-size="18" fill="{CYBER_GREEN}">{esc(prompt_txt)}</text>
  <text x="{msg_x:.1f}" y="62" clip-path="url(#footerTypeClip)" font-family="Fragment Mono" font-size="18" fill="{TEXT_PRIMARY}">{esc(msg_txt)}</text>

  <!-- Blinking Green Block Cursor -->
  <g class="foot-cur-wrap">
    <rect class="foot-cur" x="{cur_x}" y="44" width="11" height="22" rx="2" fill="{CYBER_GREEN}"/>
  </g>

  <!-- Right Session Tag -->
  <text x="{W - 42 - status_w:.1f}" y="60" font-family="Fragment Mono" font-size="11.5" fill="{TEXT_MUTED}">{esc(status_txt)}</text>
"""
    return svg_shell(W, H, css, defs, body, fonts, tr, "Animated Terminal Footer")


# ---------------------------------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------------------------------
def main() -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    fonts = FontManager()
    icons = load_icons()

    print(f"[info] Rendering cards for {USERNAME} (STATIC={int(STATIC_MODE)})...")
    data = fetch_github_data()
    print(f"[info] Data source: {data['data_label']}")
    avatar_img = build_cyber_emblem_image()

    outputs: dict[str, str] = {
        "header.svg": render_header(fonts, icons, data, avatar_img),
        "tech-stack.svg": render_tech_stack(fonts, icons),
        "social-github.svg": render_social_button(fonts, icons, "github", "GitHub", "HIRUSHAN0831", 0.0),
        "social-linkedin.svg": render_social_button(fonts, icons, "linkedin", "LinkedIn", "hirushan-rajapaksha", 1.2),
        "social-portfolio.svg": render_social_button(fonts, icons, "portfolio", "Portfolio", "hirushanrajapaksha.dev", 2.4),
        "social-email.svg": render_social_button(fonts, icons, "gmail", "Email", "hirushanpramuditha36", 3.6),
        "stats.svg": render_stats(fonts, data),
        "languages.svg": render_languages(fonts, data),
        "streak.svg": render_streak(fonts, data),
        "contrib-tetris.svg": render_contrib_tetris(fonts, data),
        "contrib-activity.svg": render_contrib_activity(fonts, data),
        "footer.svg": render_footer(fonts),
    }

    for fname, svg_content in outputs.items():
        out_path = CARDS_DIR / fname
        out_path.write_text(svg_content, encoding="utf-8")
        print(f"  wrote {out_path.relative_to(ROOT_DIR)} ({len(svg_content.encode('utf-8')):,} bytes)")

    print(f"[done] Generated {len(outputs)} SVG cards into {CARDS_DIR}")


if __name__ == "__main__":
    main()
