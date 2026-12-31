"""Render the profile's SVG panels as glass-cockpit avionics displays.

Colour logic follows avionics convention: green = active/normal, cyan = selected/labels,
magenta = flight path, amber = caution, white = data. Font: B612 / B612 Mono (Airbus cockpit font, OFL),
embedded as base64 so it renders inside GitHub's <img> sandbox.

Outputs (repo root): pfd.svg, room.svg, neofetch.svg, strips.svg, strike.svg, tower.svg, footer.svg
Run by .github/workflows/render.yml every 6 h. Needs GITHUB_TOKEN for live stats.
Edit facts HERE, never in the generated SVGs.
"""
import base64
import collections
import datetime as dt
import json
import math
import os
import pathlib
import textwrap
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape as esc

ROOT = pathlib.Path(__file__).resolve().parent.parent
USER = os.environ.get("GH_USER", "sujal712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

# Palette taken from the website (acsu.buffalo.edu/~sujalsan): navy hero, UB-style red, win green.
C = dict(bg="#121626", panel="#171c2e", bezel="#1d2337", bezel2="#262d45", line="#2b3250",
         white="#f2f3f7", dim="#8d93a8", cyan="#ff5a5a", green="#22c55e", magenta="#ff5a5a",
         amber="#f4b740", red="#b20000", red2="#ff5a5a", sky="#3b6fd8", ground="#6b4a2b")
FONTS = {"sans": ("Inter", "Inter-var.woff2", "100 900"), "mono": ("JetBrains Mono", "JetBrainsMono-var.woff2", "100 800")}
MONO = "'JetBrains Mono',Consolas,monospace"
SANS = "Inter,'Segoe UI',sans-serif"
CW = 0.6  # JetBrains Mono advance per em


# ---------------------------------------------------------------- live data
def api(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-render",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search(q, n=100):
    return api(f"https://api.github.com/search/issues?per_page={n}&q=" + urllib.parse.quote(q))


def stats():
    q = """query($u:String!){ user(login:$u){ createdAt
      repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST]){ totalCount }
      contributionsCollection{ totalCommitContributions restrictedContributionsCount
        contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount weekday } } } } } }"""
    u = api("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})["data"]["user"]
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    years, days = divmod((dt.datetime.now(dt.timezone.utc) - created).days, 365)
    cc = u["contributionsCollection"]
    merged = search(f"author:{USER} is:pr is:merged")
    by_repo = collections.Counter(i["repository_url"].split("/repos/")[1].lower() for i in merged["items"])
    return {"uptime": f"{years}Y {days:03d}D", "contrib": u["repositoriesContributedTo"]["totalCount"],
            "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
            "merged": merged["total_count"], "open": search(f"author:{USER} is:pr is:open", 1)["total_count"],
            "by_repo": dict(by_repo), "calendar": cc["contributionCalendar"], "synced": dt.datetime.now(dt.timezone.utc).strftime("%d%H%MZ %b %Y").upper()}


# ---------------------------------------------------------------- svg helpers
def font_css(*keys):
    out = []
    for k in dict.fromkeys(("sans" if k.startswith("sans") else "mono") for k in keys):
        fam, fn, w = FONTS[k]
        b64 = base64.b64encode((ROOT / "fonts" / fn).read_bytes()).decode()
        out.append(f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "".join(out)


def doc(w, h, body, fonts=("mono", "sans"), css="", title=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{font_css(*fonts)}'
            f'.blink{{animation:bl 1.2s steps(1) infinite}}@keyframes bl{{50%{{opacity:0}}}}{css}</style>'
            f'<defs><linearGradient id="bz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{C["bezel2"]}"/>'
            f'<stop offset="1" stop-color="{C["bezel"]}"/></linearGradient>'
            f'<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#fff" opacity=".03"/></pattern>'
            f'</defs>{body}</svg>')


def t(x, y, s, size=14, fill=C["white"], fam=MONO, w=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{w}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{esc(str(s))}</text>')


def bezel(w, h, label=""):
    """Plain rounded card, like the website's cards. `label` is drawn as a small caption top-right."""
    b = [f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="{C["bg"]}" stroke="{C["line"]}" stroke-width="1.5"/>']
    return "".join(b)


def glass(w, h):
    return ""


def orbits(cx, cy, rx, ry, rot=-18, n=3, dot=True, op=.35):
    """The website's orbit motif: tilted ellipses with a red dot travelling on the outer one."""
    out = []
    for i in range(n):
        k = 1 + i * 0.45
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx*k:.0f}" ry="{ry*k:.0f}" fill="none" stroke="{C["red2"]}" '
                   f'stroke-width="1.2" opacity="{op/(1+i*.6):.2f}" transform="rotate({rot} {cx} {cy})"/>')
    if dot:
        k = 1 + (n - 1) * 0.45
        out.append(f'<path id="orb{cx}{cy}" d="M{cx-rx*k:.0f} {cy} a{rx*k:.0f} {ry*k:.0f} 0 1 0 {2*rx*k:.0f} 0 '
                   f'a{rx*k:.0f} {ry*k:.0f} 0 1 0 -{2*rx*k:.0f} 0" fill="none" transform="rotate({rot} {cx} {cy})"/>'
                   f'<g transform="rotate({rot} {cx} {cy})"><circle r="4.5" fill="{C["red2"]}">'
                   f'<animateMotion dur="26s" repeatCount="indefinite"><mpath href="#orb{cx}{cy}"/></animateMotion></circle></g>')
    return "".join(out)


def heading(x, y, txt, size=22):
    """Website-style section heading: bold caps with a short red bar under it."""
    return (t(x, y, txt.upper(), size, C["white"], SANS, 800) +
            f'<rect x="{x}" y="{y+10}" width="44" height="4" fill="{C["red"]}"/>')


def write(name, svg):
    (ROOT / name).write_text(svg, encoding="utf-8", newline="\n")


def boxed(x, y, s, size, col, pad=7):
    w = len(s) * size * CW + pad * 2
    return (f'<rect x="{x}" y="{y-size-3}" width="{w:.0f}" height="{size+10}" fill="none" stroke="{C["white"]}" stroke-width="1.6"/>'
            + t(x + pad, y + 1, s, size, col, MONO, 700)), w


# ---------------------------------------------------------------- header (title card)
STATS = [("2", "hackathon wins"), ("500+", "students trained in 3D printing"),
         ("50+", "exoplanet observations scheduled"), ("−30°C", "freeze-test validation")]


def header(s):
    W, H = 1000, 470
    b = [bezel(W, H)]
    b.append(f'<defs><radialGradient id="glow" cx=".78" cy=".35" r=".6"><stop offset="0" stop-color="#2a3358"/>'
             f'<stop offset="1" stop-color="{C["bg"]}" stop-opacity="0"/></radialGradient></defs>'
             f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="16" fill="url(#glow)"/>')
    b.append(orbits(770, 150, 120, 46, -16, 3))
    b.append(f'<circle cx="770" cy="150" r="26" fill="#1d2440" stroke="{C["line"]}"/>'
             f'<path d="M748 150 a22 8 -16 0 0 44 -12" fill="none" stroke="{C["dim"]}" stroke-width="1" opacity=".6"/>')
    x = 48
    b.append(t(x, 64, "▶  NOW BUILDING", 12, C["red2"], MONO, 700, extra='letter-spacing="2"'))
    b.append(t(x, 128, "SUJAL DHARNE", 64, C["white"], SANS, 800, extra='letter-spacing="-1"'))
    b.append(f'<rect x="{x}" y="146" width="470" height="5" fill="{C["red"]}"/>')
    b.append(t(x, 186, "Aerospace & Mechanical Engineering", 22, C["white"], SANS, 600))
    b.append(t(x, 212, "Minor in Robotics  ·  University at Buffalo", 15, C["dim"], SANS, 600))
    seasons = int(s["uptime"].split("Y")[0]) + 1
    cx = x
    for txt, hl in ((f"Season {seasons}", True), (f"{s['contrib']} repos", False), ("C++ · Python · ROS 2", False),
                    (f"{s['merged']} merged PRs", False)):
        w = len(txt) * 12.5 * CW + 20
        b.append(f'<rect x="{cx}" y="232" width="{w:.0f}" height="24" rx="5" fill="{"none" if hl else C["panel"]}" '
                 f'stroke="{C["red2"] if hl else C["line"]}"/>')
        b.append(t(cx + 10, 248.5, txt, 12.5, C["red2"] if hl else C["white"], MONO, 700))
        cx += w + 10
    b.append(t(x, 290, "Test rigs · robots · sensor systems · astronomy. Currently: Crazyflie knot-tying", 14, C["dim"], SANS))
    b.append(t(x, 310, "research at the ADAMS Lab and the UB A3M 2027 eVTOL build.", 14, C["dim"], SANS))
    tw, gap, ty = 213, 12, 340
    for i, (big, lab) in enumerate(STATS):
        tx = x + i * (tw + gap)
        b.append(f'<rect x="{tx}" y="{ty}" width="{tw}" height="96" rx="12" fill="{C["panel"]}" stroke="{C["line"]}"/>')
        b.append(t(tx + 18, ty + 46, big, 34, C["red2"], SANS, 800))
        for j, ln in enumerate(textwrap.wrap(lab.upper(), 24)):
            b.append(t(tx + 18, ty + 68 + j * 14, ln, 10, C["dim"], MONO, 700, extra='letter-spacing="1"'))
    write("header.svg", doc(W, H, "".join(b), ("mono", "sans"),
                            title="Sujal Dharne: Aerospace & Mechanical Engineering, minor in Robotics, University at Buffalo"))


# ---------------------------------------------------------------- neofetch terminal (about)
ART = r"""
       .-~~~-.                .-~~~-.
     /    |    \            /    |    \
    | ----+---- |          | ----+---- |
     \    |    /            \    |    /
       '-._.-'\              /'-._.-'
               \  .------.  /
                \ | [##] | /
                 \| o  o |/
                  | PX4  |
                 /| ==== |\
                / '------' \
       .-~~~-. /    |  |    \ .-~~~-.
     /    |    \   _|__|_   /    |    \
    | ----+---- | [_GNSS_] | ----+---- |
     \    |    /            \    |    /
       '-._.-'                '-._.-'
""".strip("\n").split("\n")


def neofetch(s):
    W, H = 1000, 470
    b = [bezel(W, H)]
    b.append(f'<rect x="14" y="14" width="{W-28}" height="30" rx="8" fill="{C["bezel"]}"/>'
             f'<rect x="14" y="34" width="{W-28}" height="10" fill="{C["bezel"]}"/>')
    for i, c in enumerate((C["red"], C["amber"], C["green"])):
        b.append(f'<circle cx="{34+i*18}" cy="29" r="5" fill="{c}"/>')
    b.append(t(W / 2, 34, f"sujal@{USER}: ~ $ neofetch --drone", 12, C["dim"], MONO, 400, "middle"))
    lh, ax, ay = 20, 40, 90
    b.append(f'<text font-family="{MONO}" font-size="13.5" fill="#c3c8d6" xml:space="preserve">')
    b += [f'<tspan x="{ax}" y="{ay+i*lh}">{esc(line)}</tspan>' for i, line in enumerate(ART)]
    b.append('</text>')
    r = s["by_repo"]
    up = f"RocketPy ×{r.get('rocketpy-team/rocketpy', 0)}, MAVSDK ×{r.get('mavlink/mavsdk-python', 0)}, ROS 2 ×{r.get('ros2/ros2_documentation', 0)}"
    rows = [("Host", "University at Buffalo"), ("Degree", "Aero + Mech Eng, robotics minor"),
            ("Research", "ADAMS Lab: debris, Vicon swarms"), ("Intern", "FLOE: freeze-test rig, -30°C"),
            ("Labs", "DREAM Lab lead, DML technician"), ("Astronomy", "ExoClock (ESA/UCL), AAVSO"),
            ("Code", "C++, Python, ROS 2, MATLAB"), ("CAD", "SolidWorks, Fusion, Onshape"),
            ("Hardware", "ESP32, RPi 5, Vicon, xArm"), ("Upstream", up),
            ("Uptime", s["uptime"].lower() + " on GitHub"), ("Speaks", "EN, MR, HI, GU")]
    tx, y, Wd = 430, 74, 52
    b.append(f'<text font-family="{MONO}" font-size="14" fill="{C["white"]}" xml:space="preserve">')
    b.append(f'<tspan x="{tx}" y="{y}" fill="{C["green"]}" font-weight="700">sujal@{USER}</tspan>')
    y += lh
    b.append(f'<tspan x="{tx}" y="{y}" fill="{C["dim"]}">{"-" * Wd}</tspan>')
    for k, v in rows:
        y += lh + 2
        d = "." * max(2, Wd - len(k) - len(v) - 3)
        b.append(f'<tspan x="{tx}" y="{y}" fill="{C["cyan"]}" font-weight="700">{esc(k)}</tspan><tspan>:</tspan>'
                 f'<tspan fill="#3a465e"> {d} </tspan><tspan>{esc(v)}</tspan>')
    y += lh * 1.7
    b.append(f'<tspan x="{tx}" y="{y}" fill="{C["green"]}" font-weight="700">sujal@{USER}:~$ </tspan>'
             f'<tspan class="blink">▮</tspan></text>')
    for i, c in enumerate((C["bg"], C["red"], C["amber"], C["green"], C["cyan"], C["sky"], C["magenta"], C["white"])):
        b.append(f'<rect x="{tx+i*28}" y="{y+16}" width="28" height="12" fill="{c}" stroke="#3a465e"/>')
    b.append(glass(W, H))
    write("neofetch.svg", doc(W, H, "".join(b), ("mono", "monob"), title="neofetch: about Sujal, live GitHub stats"))


# ---------------------------------------------------------------- projects as episode rows
ROWS = [
    ("Continue building", "in progress", [
        ("MEDDRONE", "S1:E1 · bench", "A3M medical drone, X500 V2"),
        ("A3M INSPECT", "S1:E2 · sim", "A3M '27 inspection drone"),
        ("KNOT-TYING", "S1:E3 · research", "Crazyflie swarm ties a knot"),
        ("AEROAQUA", "S1:E4 · design", "7-inch drone: flies + dives"),
    ]),
    ("Shipped", "award winners & press", [
        ("SUDO ARMS", "★ Starkhacks '26", "Space Exploration winner"),
        ("DUSTR", "★ UB Hacking '25", "Best Hardware Hack, < $80"),
        ("RIPESENSE", "In The Spectrum", "Fruit-ripeness pod + xArm 6"),
        ("SMTA", "National finalist", "Bright Electronics Challenge"),
    ]),
]


def episodes():
    W = 1000
    tw, th, gap, x0 = 213, 128, 12, 48
    H = 64 + len(ROWS) * (th + 106) - 6
    b = [bezel(W, H)]
    y = 58
    for r, (title, sub, tiles) in enumerate(ROWS):
        b.append(t(x0, y, title, 20, C["white"], SANS, 800))
        b.append(t(x0 + len(title) * 11.4 + 14, y, sub, 13, C["dim"], SANS, 600))
        ty = y + 18
        for i, (name, ep, desc) in enumerate(tiles):
            tx = x0 + i * (tw + gap)
            gid = f"g{r}{i}"
            c1, c2 = (("#3a1420", "#151a2c") if r else ("#1f2a4d", "#151a2c"))
            b.append(f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/>'
                     f'<stop offset="1" stop-color="{c2}"/></linearGradient>'
                     f'<clipPath id="c{gid}"><rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="10"/></clipPath></defs>')
            b.append(f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="10" fill="url(#{gid})" stroke="{C["line"]}"/>')
            b.append(f'<g clip-path="url(#c{gid})">' + orbits(tx + tw - 30, ty + 30, 70 + i * 6, 26, -14 - i * 5, 2, False, .45) + '</g>')
            b.append(t(tx + tw - 14, ty + 26, f"{i+1:02d}", 22, C["white"], SANS, 800, "end", 'opacity=".25"'))
            b.append(t(tx + 16, ty + th - 22, name, 21, C["white"], SANS, 800, extra='letter-spacing="-.3"'))
            b.append(f'<rect x="{tx+16}" y="{ty+th-14}" width="28" height="3" fill="{C["red"]}"/>')
            b.append(t(tx, ty + th + 22, ep, 12, C["red2"] if "★" in ep or r else C["dim"], MONO, 700))
            b.append(t(tx, ty + th + 40, desc, 12, C["dim"], SANS))
        y += th + 106
    write("episodes.svg", doc(W, H, "".join(b), ("mono", "sans"),
                              title="Projects: MedDrone, A3M inspection, knot-tying swarm, AeroAqua; shipped: sudo Arms, DUSTR, RipeSense, SMTA"))


# ---------------------------------------------------------------- contribution strike (game)
def strike(s):
    """A quadcopter sweeps the contribution graph and lasers every square that has contributions."""
    cal = s["calendar"]
    weeks = cal["weeks"]
    cell, gap = 13, 3
    W, H = 1000, 300
    gx = (W - len(weeks) * (cell + gap)) / 2
    gy, dur = 150, 14.0
    b = [bezel(W, H)]
    b.append(heading(40, 50, "Contributions", 20))
    b.append(t(W - 40, 50, f"{cal['totalContributions']} TOTAL", 12, C["dim"], MONO, 700, "end"))
    lv = ["#121a2b", "#0f5132", "#178a4c", "#26c062", C["green"]]
    mx = max([d["contributionCount"] for w in weeks for d in w["contributionDays"]] + [1])
    t0, t1 = 0.04, 0.92  # fraction of the loop spent sweeping
    for wi, w in enumerate(weeks):
        x = gx + wi * (cell + gap)
        hit = t0 + (t1 - t0) * (wi + 0.5) / len(weeks)
        for d in w["contributionDays"]:
            y = gy + d["weekday"] * (cell + gap) - 22
            n = d["contributionCount"]
            if not n:
                b.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{lv[0]}"/>')
                continue
            col = lv[min(4, 1 + int(3 * n / mx))]
            kt = f"0;{hit:.4f};{hit+0.006:.4f};{hit+0.03:.4f};0.97;1"
            b.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{col}">'
                     f'<animate attributeName="fill" dur="{dur}s" repeatCount="indefinite" keyTimes="{kt}" '
                     f'values="{col};{col};{C["magenta"]};{lv[0]};{lv[0]};{col}"/></rect>')
    # drone: top-view quad with spinning props and a laser
    x0, x1 = gx - 30, gx + len(weeks) * (cell + gap) + 10
    path = f"{x0} 0;{x0} 0;{x1} 0;{x1} 0"
    prop = lambda cx, cy: (f'<g transform="translate({cx},{cy})"><circle r="9" fill="none" stroke="{C["dim"]}" stroke-width="1"/>'
                           f'<path d="M-8 0H8" stroke="{C["white"]}" stroke-width="2"><animateTransform attributeName="transform" '
                           f'type="rotate" from="0" to="360" dur="0.25s" repeatCount="indefinite"/></path></g>')
    beam_h = 7 * (cell + gap) + 8
    b.append(f'<g><animateTransform attributeName="transform" type="translate" values="{path}" '
             f'keyTimes="0;{t0};{t1};1" dur="{dur}s" repeatCount="indefinite"/>'
             f'<rect x="-1.5" y="{gy-28}" width="3" height="{beam_h}" fill="{C["magenta"]}" opacity=".75">'
             f'<animate attributeName="opacity" values=".85;.25;.85" dur="0.18s" repeatCount="indefinite"/></rect>'
             f'<g transform="translate(0,{gy-50})">'
             f'<path d="M-13 -13L13 13M13 -13L-13 13" stroke="{C["white"]}" stroke-width="3"/>'
             + prop(-13, -13) + prop(13, -13) + prop(-13, 13) + prop(13, 13) +
             f'<rect x="-6" y="-6" width="12" height="12" rx="2" fill="{C["amber"]}" stroke="#000"/></g></g>')
    b.append(glass(W, H))
    write("strike.svg", doc(W, H, "".join(b), ("mono", "monob"),
                            title=f"Contribution graph game: a drone lasers {cal['totalContributions']} contributions"))


# ---------------------------------------------------------------- control tower (interactive)
TOWER = ROOT / "data" / "tower.json"
VOTE_OPTIONS = [("AQUA7", "fly + dive drone"), ("KNOT4", "knot-tying swarm"),
                ("MED712", "medical drone"), ("ROVER", "rover science rig")]


def tower_data():
    if TOWER.exists():
        return json.loads(TOWER.read_text(encoding="utf-8"))
    return {"votes": {}, "log": []}


def tower():
    d = tower_data()
    W, H = 1000, 330
    b = [bezel(W, H, "TOWER")]
    # votes
    b.append(heading(40, 54, "Next build", 20))
    counts = collections.Counter(d["votes"].values())
    total = sum(counts.values())
    lead = max(counts.values()) if counts else 0
    for i, (cs, what) in enumerate(VOTE_OPTIONS):
        y = 104 + i * 48
        n = counts.get(cs, 0)
        frac = n / total if total else 0
        col = C["magenta"] if n and n == lead else C["cyan"]
        b.append(t(40, y, cs, 16, col, MONO, 700))
        b.append(t(40, y + 18, what, 11, C["dim"]))
        b.append(f'<rect x="170" y="{y-14}" width="300" height="18" fill="#121a2b" stroke="{C["line"]}"/>')
        if n:
            b.append(f'<rect x="170" y="{y-14}" width="{300*frac:.1f}" height="18" fill="{col}">'
                     f'<animate attributeName="width" from="0" to="{300*frac:.1f}" dur="1.2s" fill="freeze"/></rect>')
        b.append(t(482, y, f"{n}", 15, C["white"], MONO, 700))
    b.append(t(40, H - 36, f"{total} vote{'s' if total != 1 else ''} · one per person", 11, C["dim"], MONO, 700))
    # flight log
    lx = 560
    b.append(f'<line x1="530" y1="40" x2="530" y2="{H-40}" stroke="{C["line"]}" stroke-width="1.5"/>')
    b.append(heading(lx, 54, "Signed by", 20))
    log = d["log"][-8:][::-1]
    if not log:
        b.append(t(lx, 92, "Nobody has signed yet.", 15, C["dim"], SANS, 600))
    for i, e in enumerate(log):
        y = 92 + i * 26
        b.append(t(lx, y, e["when"], 12, C["dim"]))
        b.append(t(lx + 96, y, "@" + e["login"][:24], 15, C["green"] if i else C["magenta"], MONO, 700))
    b.append(t(lx, H - 36, f"{len(d['log'])} signed", 11, C["dim"], MONO, 700))
    b.append(glass(W, H))
    write("tower.svg", doc(W, H, "".join(b), ("mono", "monob"),
                           title="Interactive: vote for the next build and sign the flight log"))


def tower_event(title, login):
    """Apply one issue to the tower data. Returns a reply line. Only fixed keywords are accepted."""
    import re
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", login or ""):
        return None
    d = tower_data()
    tt = (title or "").strip().lower()
    reply = None
    if tt.startswith("vote:"):
        pick = tt[5:].strip().upper()
        if pick in {cs for cs, _ in VOTE_OPTIONS}:
            d["votes"][login] = pick
            reply = f"Vote logged for **{pick}**, @{login}. Tower updated (one vote per pilot; voting again moves it)."
    elif tt.startswith("logbook"):
        d["log"] = [e for e in d["log"] if e["login"] != login]
        d["log"].append({"login": login, "when": dt.datetime.now(dt.timezone.utc).strftime("%d %b").upper()})
        d["log"] = d["log"][-200:]
        reply = f"Welcome aboard, @{login}. You're in the flight log."
    if reply:
        TOWER.parent.mkdir(exist_ok=True)
        TOWER.write_text(json.dumps(d, indent=1), encoding="utf-8", newline="\n")
        tower()
    return reply


# ---------------------------------------------------------------- hangar cam (live pixel room)
WX = "https://api.open-meteo.com/v1/forecast?latitude=42.886&longitude=-78.878&current=temperature_2m,weather_code,is_day&temperature_unit=fahrenheit&timezone=America%2FNew_York"


def room_data():
    """Live inputs for the room: Buffalo weather, latest PRs, languages. Each part falls back safely."""
    out = {"wx": {"temp": None, "code": 0, "day": 1, "time": ""}, "prs": [], "langs": []}
    try:
        with urllib.request.urlopen(urllib.request.Request(WX, headers={"User-Agent": "profile-render"}), timeout=20) as r:
            cur = json.load(r)["current"]
        out["wx"] = {"temp": round(cur["temperature_2m"]), "code": cur["weather_code"], "day": cur["is_day"], "time": cur["time"]}
    except Exception as e:  # noqa: BLE001 - weather is decoration, never fail the render
        print("weather unavailable:", e)
    try:
        items = api("https://api.github.com/search/issues?per_page=6&sort=created&order=desc&q="
                    + urllib.parse.quote(f"author:{USER} is:pr is:public"))["items"]
        out["prs"] = [("✓" if i.get("pull_request", {}).get("merged_at") else "○",
                       i["repository_url"].rsplit("/", 1)[1], i["title"]) for i in items]
    except Exception as e:  # noqa: BLE001
        print("prs unavailable:", e)
    try:
        q = """query($u:String!){ user(login:$u){ repositoriesContributedTo(first:100, contributionTypes:[COMMIT,PULL_REQUEST]){
               nodes{ primaryLanguage{ name color } } } } }"""
        nodes = api("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})["data"]["user"]["repositoriesContributedTo"]["nodes"]
        cnt = collections.Counter((n["primaryLanguage"]["name"], n["primaryLanguage"]["color"] or "#888")
                                  for n in nodes if n["primaryLanguage"])
        out["langs"] = [k for k, _ in cnt.most_common(9)]
    except Exception as e:  # noqa: BLE001
        print("langs unavailable:", e)
    return out


def wx_kind(code):
    if code in (0, 1):
        return "CLEAR"
    if code in (2, 3):
        return "CLOUDY"
    if code in (45, 48):
        return "FOG"
    if code in (71, 73, 75, 77, 85, 86):
        return "SNOW"
    if code >= 95:
        return "STORM"
    if code >= 51:
        return "RAIN"
    return "CLEAR"


def room(s):
    rd = room_data()
    W, H = 1000, 440
    b = [bezel(W, H, "HANGAR CAM 01  ·  LIVE")]
    P = 'shape-rendering="crispEdges"'
    # wall + floor
    b.append(f'<g {P}><rect x="16" y="16" width="{W-32}" height="{H-32}" fill="#141b2e"/>')
    for yy in range(40, 330, 36):
        b.append(f'<rect x="16" y="{yy}" width="{W-32}" height="2" fill="#18203a"/>')
    b.append(f'<rect x="16" y="330" width="{W-32}" height="94" fill="#232a38"/>'
             f'<rect x="16" y="330" width="{W-32}" height="6" fill="#2f3849"/>')
    for xx in range(16, W - 16, 64):
        b.append(f'<rect x="{xx}" y="336" width="2" height="88" fill="#1c2230"/>')
    # hazard floor marking
    for k in range(0, 260, 20):
        b.append(f'<rect x="{360+k}" y="404" width="10" height="8" fill="{C["amber"]}" opacity=".55"/>')
    b.append('</g>')

    # ---- window with live weather
    wx = rd["wx"]
    kind, day = wx_kind(wx["code"]), wx["day"]
    wx0, wy0, ww, wh = 56, 70, 220, 170
    sky = {"CLEAR": "#5fa8ff", "CLOUDY": "#8396b3", "FOG": "#a5afbf", "RAIN": "#56688a", "SNOW": "#9fb0c8", "STORM": "#3a4560"}[kind]
    if not day:
        sky = "#0b1430" if kind == "CLEAR" else "#1a2238"
    b.append(f'<clipPath id="win"><rect x="{wx0}" y="{wy0}" width="{ww}" height="{wh}"/></clipPath>')
    b.append(f'<g clip-path="url(#win)" {P}><rect x="{wx0}" y="{wy0}" width="{ww}" height="{wh}" fill="{sky}"/>')
    if kind == "CLEAR":
        if day:
            b.append(f'<rect x="{wx0+150}" y="{wy0+26}" width="36" height="36" fill="#ffd34d"/>'
                     f'<rect x="{wx0+144}" y="{wy0+32}" width="48" height="24" fill="#ffd34d"/>')
        else:
            b.append(f'<circle cx="{wx0+168}" cy="{wy0+42}" r="17" fill="#f2f0d8" shape-rendering="auto"/>'
                     f'<circle cx="{wx0+178}" cy="{wy0+35}" r="15" fill="{sky}" shape-rendering="auto"/>')
            for sx, sy in ((20, 30), (60, 18), (100, 50), (40, 80), (120, 22), (190, 90), (80, 100)):
                b.append(f'<rect x="{wx0+sx}" y="{wy0+sy}" width="3" height="3" fill="#fff"><animate attributeName="opacity" '
                         f'values="1;.2;1" dur="{2+sx%3}s" repeatCount="indefinite"/></rect>')
    if kind in ("CLOUDY", "RAIN", "SNOW", "STORM", "FOG"):
        for i, (cx, cy) in enumerate(((10, 30), (120, 55), (60, 12))):
            cc = "#dfe6f0" if day else "#5a6680"
            b.append(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;{40-i*15} 0;0 0" '
                     f'dur="{18+i*6}s" repeatCount="indefinite"/>'
                     f'<rect x="{wx0+cx}" y="{wy0+cy+10}" width="70" height="16" fill="{cc}"/>'
                     f'<rect x="{wx0+cx+14}" y="{wy0+cy}" width="36" height="12" fill="{cc}"/></g>')
    if kind in ("RAIN", "STORM", "SNOW"):
        for i in range(18):
            px, delay = wx0 + 8 + (i * 37) % (ww - 10), (i * 0.37) % 1.6
            if kind == "SNOW":
                el = f'<rect x="{px}" y="{wy0}" width="4" height="4" fill="#fff">'
                d = 3.2
            else:
                el = f'<rect x="{px}" y="{wy0}" width="2" height="10" fill="#9cc3ff">'
                d = 0.9
            b.append(el + f'<animateTransform attributeName="transform" type="translate" values="0 -10;0 {wh+10}" '
                     f'dur="{d}s" begin="-{delay:.2f}s" repeatCount="indefinite"/></rect>')
    if kind == "STORM":
        b.append(f'<rect x="{wx0}" y="{wy0}" width="{ww}" height="{wh}" fill="#fff" opacity="0">'
                 f'<animate attributeName="opacity" values="0;0;.7;0;.5;0;0" keyTimes="0;.8;.82;.84;.86;.88;1" dur="5s" repeatCount="indefinite"/></rect>')
    if kind == "FOG":
        b.append(f'<rect x="{wx0}" y="{wy0}" width="{ww}" height="{wh}" fill="#e5e9ef" opacity=".45"/>')
    # skyline silhouette
    for bx_, bh_ in ((0, 30), (26, 46), (58, 24), (84, 60), (110, 34), (140, 52), (172, 28), (196, 40)):
        b.append(f'<rect x="{wx0+bx_}" y="{wy0+wh-bh_}" width="24" height="{bh_}" fill="#0d1322"/>')
        if not day:
            b.append(f'<rect x="{wx0+bx_+6}" y="{wy0+wh-bh_+8}" width="4" height="4" fill="{C["amber"]}" opacity=".8"/>')
    b.append('</g>')
    b.append(f'<g {P}><rect x="{wx0-8}" y="{wy0-8}" width="{ww+16}" height="{wh+16}" fill="none" stroke="#3a465e" stroke-width="8"/>'
             f'<rect x="{wx0+ww/2-3}" y="{wy0}" width="6" height="{wh}" fill="#3a465e"/>'
             f'<rect x="{wx0}" y="{wy0+wh/2-3}" width="{ww}" height="6" fill="#3a465e"/>'
             f'<rect x="{wx0-14}" y="{wy0+wh+8}" width="{ww+28}" height="8" fill="#4a556d"/></g>')
    temp = "--" if wx["temp"] is None else f"{wx['temp']}°F"
    b.append(f'<rect x="{wx0}" y="{wy0+wh+26}" width="{ww}" height="26" fill="#000" stroke="{C["line"]}"/>')
    b.append(t(wx0 + 10, wy0 + wh + 44, f"KBUF {temp} {kind}{'' if day else ' · NIGHT'}", 13, C["green"], MONO, 700))

    # ---- telescope (astronomy) by the window
    b.append(f'<g {P}><path d="M300 328 L314 280 L328 328 M314 280 L314 330" stroke="#8d93a8" stroke-width="4" fill="none"/>'
             f'<g transform="rotate(-38 314 278)"><rect x="286" y="268" width="70" height="18" rx="3" fill="#d9dce6"/>'
             f'<rect x="352" y="264" width="10" height="26" fill="{C["red"]}"/><rect x="290" y="271" width="10" height="12" fill="#8d93a8"/></g></g>')

    # ---- poster
    b.append(f'<g {P}><rect x="300" y="64" width="64" height="86" fill="#e9e4d2"/><rect x="300" y="64" width="64" height="18" fill="{C["magenta"]}"/></g>')
    b.append(t(332, 77, "A3M", 11, "#fff", MONO, 700, "middle"))
    b.append(t(332, 106, "'27", 20, "#111", MONO, 700, "middle"))
    b.append(t(332, 128, "RELLIS", 9, "#111", MONO, 700, "middle"))
    b.append(t(332, 142, "TX", 9, "#6b6553", MONO, 700, "middle"))

    # ---- desk + monitor scrolling PRs
    b.append(f'<g {P}><rect x="390" y="262" width="330" height="14" fill="#6b4a2b"/><rect x="390" y="276" width="330" height="6" fill="#4d3520"/>'
             f'<rect x="404" y="282" width="12" height="52" fill="#4d3520"/><rect x="694" y="282" width="12" height="52" fill="#4d3520"/></g>')
    mx0, my0, mw, mh = 420, 96, 280, 150
    b.append(f'<g {P}><rect x="{mx0-10}" y="{my0-10}" width="{mw+20}" height="{mh+20}" fill="#2d3548"/>'
             f'<rect x="{mx0+mw/2-14}" y="{my0+mh+10}" width="28" height="16" fill="#2d3548"/>'
             f'<rect x="{mx0+mw/2-40}" y="{my0+mh+24}" width="80" height="6" fill="#2d3548"/></g>')
    b.append(f'<clipPath id="scr"><rect x="{mx0}" y="{my0}" width="{mw}" height="{mh}"/></clipPath>'
             f'<rect x="{mx0}" y="{my0}" width="{mw}" height="{mh}" fill="#000"/>')
    lines = [f"$ gh pr list --author {USER}"] + [f"{m} {r[:14]}: {ti}" for m, r, ti in rd["prs"]]
    lines = [ln if len(ln) <= 34 else ln[:33] + "…" for ln in lines] or ["$ waiting for traffic…"]
    lh = 18
    block = len(lines) * lh + 30
    rows = "".join(t(mx0 + 10, my0 + 22 + i * lh + k * block, ln, 11.5,
                     C["white"] if ln.startswith("$") else (C["green"] if ln.startswith("✓") else C["amber"]), MONO,
                     700 if ln.startswith("$") else 400)
                   for k in (0, 1) for i, ln in enumerate(lines))
    b.append(f'<g clip-path="url(#scr)"><g><animateTransform attributeName="transform" type="translate" '
             f'values="0 0;0 -{block}" dur="{max(8, len(lines)*2.2):.1f}s" repeatCount="indefinite"/>{rows}</g>'
             f'<rect x="{mx0}" y="{my0}" width="{mw}" height="{mh}" fill="url(#scan)"/></g>')
    b.append(f'<rect x="{mx0+mw-14}" y="{my0+mh+2}" width="6" height="4" fill="{C["green"]}" {P}/>')
    # keyboard
    b.append(f'<rect x="470" y="252" width="150" height="10" fill="#3a465e" {P}/>')

    # ---- hovering drone above the desk
    def prop(cx, cy):
        return (f'<g transform="translate({cx},{cy})"><rect x="-12" y="-2" width="24" height="4" fill="#cfd6e3">'
                f'<animateTransform attributeName="transform" type="scale" values="1 1;0.15 1;1 1" dur="0.12s" repeatCount="indefinite"/></rect></g>')
    b.append(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -10;0 0" dur="2.6s" repeatCount="indefinite"/>'
             f'<g {P}><rect x="330" y="214" width="44" height="6" fill="#4a556d"/><rect x="342" y="206" width="20" height="16" fill="{C["amber"]}"/>'
             f'<rect x="326" y="208" width="6" height="8" fill="#2d3548"/><rect x="372" y="208" width="6" height="8" fill="#2d3548"/>'
             f'<rect x="348" y="210" width="4" height="4" fill="{C["green"]}"><animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></rect></g>'
             + prop(329, 205) + prop(375, 205) + '</g>')
    b.append(f'<ellipse cx="352" cy="326" rx="24" ry="4" fill="#000" opacity=".35"><animate attributeName="rx" values="24;18;24" dur="2.6s" repeatCount="indefinite"/></ellipse>')

    # ---- bookshelf: one book per language
    sx0, sy0 = 752, 92
    b.append(f'<g {P}><rect x="{sx0}" y="{sy0+70}" width="200" height="8" fill="#6b4a2b"/>'
             f'<rect x="{sx0+8}" y="{sy0+78}" width="6" height="10" fill="#4d3520"/><rect x="{sx0+186}" y="{sy0+78}" width="6" height="10" fill="#4d3520"/>')
    bx_ = sx0 + 8
    for i, (name, color) in enumerate(rd["langs"]):
        h_ = 46 + (i * 13) % 22
        b.append(f'<rect x="{bx_}" y="{sy0+70-h_}" width="18" height="{h_}" fill="{color}"/>'
                 f'<rect x="{bx_+3}" y="{sy0+76-h_}" width="12" height="3" fill="#000" opacity=".35"/>')
        bx_ += 21
    b.append('</g>')
    langs = ", ".join(n for n, _ in rd["langs"][:5])
    b.append(t(sx0 + 100, sy0 + 104, langs.upper() if langs else "", 9.5, C["dim"], MONO, 700, "middle"))

    # ---- 3D printer printing
    px0, py0 = 790, 214
    b.append(f'<g {P}><rect x="{px0}" y="{py0}" width="120" height="116" fill="none" stroke="#e8633a" stroke-width="8"/>'
             f'<rect x="{px0+10}" y="{py0+92}" width="100" height="8" fill="#3a465e"/>'
             f'<rect x="{px0-6}" y="{py0+112}" width="132" height="10" fill="#2d3548"/>'
             f'<rect x="{px0+10}" y="{py0+22}" width="100" height="5" fill="#7d8aa5"/></g>')
    b.append(f'<rect x="{px0+40}" y="{py0+92}" width="40" height="0" fill="{C["cyan"]}" {P}>'
             f'<animate attributeName="height" values="0;52;52;0" keyTimes="0;.85;.97;1" dur="16s" repeatCount="indefinite"/>'
             f'<animate attributeName="y" values="{py0+92};{py0+40};{py0+40};{py0+92}" keyTimes="0;.85;.97;1" dur="16s" repeatCount="indefinite"/></rect>')
    b.append(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;30 0;0 0" dur="1.1s" repeatCount="indefinite"/>'
             f'<rect x="{px0+36}" y="{py0+18}" width="18" height="16" fill="#cfd6e3" {P}/><rect x="{px0+43}" y="{py0+34}" width="4" height="6" fill="{C["amber"]}" {P}/></g>')

    # ---- camera overlay
    now = wx["time"].replace("T", " ") if wx["time"] else s["synced"]
    b.append(f'<circle cx="44" cy="38" r="6" fill="{C["red"]}" class="blink"/>')
    b.append(t(58, 43, "LIVE  ·  MY DESK", 13, C["white"], MONO, 700))
    b.append(t(W - 40, 43, f"BUFFALO NY  {now}", 13, C["white"], MONO, 700, "end"))
    for cx_, cy_, dx, dy in ((28, 54, 1, 1), (W - 28, 54, -1, 1), (28, H - 30, 1, -1), (W - 28, H - 30, -1, -1)):
        b.append(f'<path d="M{cx_} {cy_+dy*18} V{cy_} H{cx_+dx*18}" fill="none" stroke="{C["white"]}" stroke-width="2" opacity=".6"/>')
    b.append(glass(W, H))
    write("room.svg", doc(W, H, "".join(b), ("mono", "monob"),
                          title=f"Live pixel workshop: Buffalo weather {temp} {kind.lower()}, latest PRs on the monitor, a book per language, drone and 3D printer"))


# ---------------------------------------------------------------- games (played through issue buttons)
GAMES = ROOT / "data" / "games.json"
GW, GH_ = 10, 6  # drone grid size


def _new_map(seed):
    """Random city block: buildings, a start and a landing pad that is always reachable."""
    import random
    rnd = random.Random(seed)
    while True:
        walls = {(rnd.randrange(GW), rnd.randrange(GH_)) for _ in range(13)}
        start = (0, rnd.randrange(GH_))
        pad = (GW - 1 - rnd.randrange(2), rnd.randrange(GH_))
        walls -= {start, pad}
        seen, todo = {start}, [start]
        while todo:  # flood fill: make sure the pad can be reached
            x, y = todo.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if 0 <= n[0] < GW and 0 <= n[1] < GH_ and n not in walls and n not in seen:
                    seen.add(n); todo.append(n)
        if pad in seen and abs(pad[0] - start[0]) + abs(pad[1] - start[1]) >= 8:
            return {"walls": sorted(walls), "pos": list(start), "pad": list(pad), "moves": 0, "crew": []}


def games_data():
    if GAMES.exists():
        return json.loads(GAMES.read_text(encoding="utf-8"))
    return {"drone": {"round": 1, "delivered": 0, "pilots": {}, "last": "", **_new_map(1)},
            "ttt": {"board": [""] * 9, "humans": 0, "bot": 0, "draws": 0, "players": [], "last": ""}}


def save_games(d):
    GAMES.parent.mkdir(exist_ok=True)
    GAMES.write_text(json.dumps(d, indent=1), encoding="utf-8", newline="\n")


def drone_move(d, login, way):
    g = d["drone"]
    dx, dy = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[way]
    x, y = g["pos"][0] + dx, g["pos"][1] + dy
    walls = {tuple(w) for w in g["walls"]}
    if login not in g["crew"]:
        g["crew"].append(login)
    if not (0 <= x < GW and 0 <= y < GH_) or (x, y) in walls:
        g["last"] = f"@{login} tried {way}, but it was blocked."
        return (f"Bonk: there's a building {way} of the drone, so it held position." if (x, y) in walls
                else f"The drone is already at the {way} edge of the map, so it held position.") + " Try another direction."
    g["pos"], g["moves"] = [x, y], g["moves"] + 1
    if [x, y] == g["pad"]:
        g["delivered"] += 1
        for p in g["crew"]:
            g["pilots"][p] = g["pilots"].get(p, 0) + 1
        msg = f"@{login} landed it! Delivery #{g['delivered']} in {g['moves']} moves. New map loaded."
        g["round"] += 1
        g.update(_new_map(g["round"]))
        g["last"] = msg
        return msg + " Everyone who moved the drone this round got a point."
    g["last"] = f"@{login} moved {way}."
    return f"Moved {way}. The drone is now at column {x+1}, row {y+1}."


LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def _winner(b):
    for a, c, e in LINES:
        if b[a] and b[a] == b[c] == b[e]:
            return b[a]
    return "draw" if all(b) else ""


def _bot(b):
    """Autopilot: win if it can, block if it must, else centre, corners, edges. Beatable with a fork."""
    for mark in ("O", "X"):
        for line in LINES:
            vals = [b[i] for i in line]
            if vals.count(mark) == 2 and vals.count("") == 1:
                return line[vals.index("")]
    for i in (4, 0, 2, 6, 8, 1, 3, 5, 7):
        if not b[i]:
            return i


def ttt_move(d, login, cell):
    g = d["ttt"]
    b = g["board"]
    if b[cell]:
        return f"Square {cell+1} is taken. Pick an empty one."
    if login not in g["players"]:
        g["players"].append(login)
    b[cell] = "X"
    res = _winner(b)
    bi = None
    if not res:
        bi = _bot(b)
        b[bi] = "O"
        res = _winner(b)
    if res:
        key = {"X": "humans", "O": "bot", "draw": "draws"}[res]
        g[key] += 1
        g["last"] = {"X": f"@{login} beat the Autopilot!", "O": "Autopilot won that one.", "draw": "Draw."}[res]
        g["final"] = b[:]
        g["board"] = [""] * 9
        return g["last"] + " New board is up."
    g["last"] = f"@{login} took square {cell+1}; Autopilot answered."
    return f"You took square {cell+1}. The Autopilot took square {bi+1}. Your move again."


def drone_game():
    d = games_data()["drone"]
    W, H = 1000, 450
    b = [bezel(W, H)]
    b.append(heading(40, 54, "Drone delivery", 20))
    b.append(t(40, 92, "Everyone flies the same drone. Land it on the pad.", 14, C["dim"], SANS))
    cs, gx, gy = 50, 40, 118
    for yy in range(GH_):
        for xx in range(GW):
            b.append(f'<rect x="{gx+xx*cs}" y="{gy+yy*cs}" width="{cs-3}" height="{cs-3}" rx="5" fill="{C["panel"]}"/>')
    for wx_, wy_ in d["walls"]:
        x, y = gx + wx_ * cs, gy + wy_ * cs
        h = 18 + (wx_ * 7 + wy_ * 3) % 22
        b.append(f'<rect x="{x+6}" y="{y+cs-6-h}" width="{cs-15}" height="{h}" fill="#2d3555"/>'
                 f'<rect x="{x+12}" y="{y+cs-h}" width="5" height="5" fill="{C["amber"]}" opacity=".7"/>'
                 f'<rect x="{x+24}" y="{y+cs-h+8}" width="5" height="5" fill="{C["amber"]}" opacity=".5"/>')
    px, py = gx + d["pad"][0] * cs + (cs - 3) / 2, gy + d["pad"][1] * cs + (cs - 3) / 2
    b.append(f'<circle cx="{px}" cy="{py}" r="18" fill="none" stroke="{C["green"]}" stroke-width="3"/>'
             + t(px, py + 6, "H", 17, C["green"], SANS, 800, "middle"))
    dx_, dy_ = gx + d["pos"][0] * cs + (cs - 3) / 2, gy + d["pos"][1] * cs + (cs - 3) / 2
    prop = lambda ox, oy: (f'<circle cx="{ox}" cy="{oy}" r="7" fill="none" stroke="{C["dim"]}"/>'
                           f'<path d="M{ox-6} {oy}H{ox+6}" stroke="{C["white"]}" stroke-width="2">'
                           f'<animateTransform attributeName="transform" type="rotate" from="0 {ox} {oy}" to="360 {ox} {oy}" dur=".3s" repeatCount="indefinite"/></path>')
    b.append(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -3;0 0" dur="1.6s" repeatCount="indefinite"/>'
             f'<path d="M{dx_-10} {dy_-10}L{dx_+10} {dy_+10}M{dx_+10} {dy_-10}L{dx_-10} {dy_+10}" stroke="{C["white"]}" stroke-width="3"/>'
             + prop(dx_ - 10, dy_ - 10) + prop(dx_ + 10, dy_ - 10) + prop(dx_ - 10, dy_ + 10) + prop(dx_ + 10, dy_ + 10)
             + f'<rect x="{dx_-6}" y="{dy_-6}" width="12" height="12" rx="2" fill="{C["red2"]}"/></g>')
    # side panel
    sx = 590
    b.append(t(sx, 140, f"{d['delivered']}", 44, C["red2"], SANS, 800))
    b.append(t(sx + 12 + len(str(d['delivered'])) * 30, 140, "deliveries", 15, C["dim"], SANS, 600))
    b.append(t(sx, 172, f"Round {d['round']}  ·  {d['moves']} moves so far", 13, C["dim"], MONO, 700))
    if d.get("last"):
        b.append(t(sx, 204, d["last"][:46], 13, C["white"], SANS))
    b.append(t(sx, 248, "TOP PILOTS", 11, C["dim"], MONO, 700, extra='letter-spacing="1.5"'))
    top = sorted(d["pilots"].items(), key=lambda kv: -kv[1])[:5]
    if not top:
        b.append(t(sx, 274, "No deliveries yet.", 14, C["dim"], SANS))
    for i, (p, n) in enumerate(top):
        b.append(t(sx, 274 + i * 22, f"@{p[:22]}", 14, C["white"], MONO, 700))
        b.append(t(W - 40, 274 + i * 22, n, 14, C["red2"], MONO, 700, "end"))
    write("drone.svg", doc(W, H, "".join(b), ("mono", "sans"),
                           title=f"Shared drone delivery game: {d['delivered']} deliveries so far"))


def ttt_game():
    g = games_data()["ttt"]
    W, H = 1000, 330
    b = [bezel(W, H)]
    b.append(heading(40, 54, "Tic-tac-toe vs Autopilot", 20))
    b.append(t(40, 92, "You are X. Click a square number below; the Autopilot answers right away.", 14, C["dim"], SANS))
    board = g["board"]
    cs, bx, by = 66, 40, 112
    for i in range(9):
        x, y = bx + (i % 3) * cs, by + (i // 3) * cs
        b.append(f'<rect x="{x}" y="{y}" width="{cs-6}" height="{cs-6}" rx="8" fill="{C["panel"]}" stroke="{C["line"]}"/>')
        m = board[i]
        cx, cy = x + (cs - 6) / 2, y + (cs - 6) / 2
        if m == "X":
            b.append(f'<path d="M{cx-14} {cy-14}L{cx+14} {cy+14}M{cx+14} {cy-14}L{cx-14} {cy+14}" stroke="{C["white"]}" stroke-width="5" stroke-linecap="round"/>')
        elif m == "O":
            b.append(f'<circle cx="{cx}" cy="{cy}" r="15" fill="none" stroke="{C["red2"]}" stroke-width="5"/>')
        else:
            b.append(t(cx, cy + 7, i + 1, 20, C["dim"], MONO, 700, "middle", 'opacity=".5"'))
    sx = 330
    for i, (lab, key, col) in enumerate((("Humans", "humans", C["white"]), ("Autopilot", "bot", C["red2"]), ("Draws", "draws", C["dim"]))):
        x = sx + i * 160
        b.append(t(x, 160, g[key], 44, col, SANS, 800))
        b.append(t(x, 184, lab.upper(), 11, C["dim"], MONO, 700, extra='letter-spacing="1.5"'))
    if g.get("last"):
        b.append(t(sx, 232, g["last"][:60], 14, C["white"], SANS))
    b.append(t(sx, 262, f"{len(g['players'])} people have played", 12, C["dim"], MONO, 700))
    write("ttt.svg", doc(W, H, "".join(b), ("mono", "sans"),
                         title=f"Tic-tac-toe vs Autopilot: humans {g['humans']}, autopilot {g['bot']}, draws {g['draws']}"))


def game_event(title, login):
    """Apply one game issue. Only fixed keywords are accepted. Returns a reply, or None."""
    import re
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", login or ""):
        return None
    tt = (title or "").strip().lower()
    d = games_data()
    reply = None
    m = re.fullmatch(r"drone:\s*(up|down|left|right)", tt)
    if m:
        reply = drone_move(d, login, m.group(1))
    m = re.fullmatch(r"ttt:\s*([1-9])", tt)
    if m:
        reply = ttt_move(d, login, int(m.group(1)) - 1)
    if reply:
        save_games(d)
        drone_game(); ttt_game()
    return reply


# ---------------------------------------------------------------- footer
def footer(s):
    W, H = 1000, 96
    b = [bezel(W, H)]
    b.append(t(40, 56, "Sujal Dharne  ·  Aerospace + Mechanical Engineering, University at Buffalo", 14, C["dim"], MONO))
    b.append(t(W - 40, 56, "updated " + dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y").lstrip("0"), 13, C["dim"], MONO, 400, "end"))
    b.append(glass(W, H))
    write("footer.svg", doc(W, H, "".join(b), ("mono", "monob"), title="Sujal Dharne, University at Buffalo"))


if __name__ == "__main__":
    s = stats()
    header(s); room(s); neofetch(s); episodes(); strike(s); tower(); drone_game(); ttt_game(); footer(s)
    print(json.dumps({k: v for k, v in s.items() if k not in ("by_repo", "calendar")}))
