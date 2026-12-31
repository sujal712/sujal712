"""Render the profile's SVG panels in an engineering-notebook style.

Paper + graph grid, 2px ink borders, hard offset shadows, flat sticker colours,
Jersey 10 pixel headings, Space Mono body, Caveat handwritten notes.
Fonts are embedded as base64 so they render inside GitHub's <img> sandbox.

Outputs (repo root): header.svg, neofetch.svg, hangar.svg, telemetry.svg, footer.svg
Run by .github/workflows/render.yml every 6 h. Needs GITHUB_TOKEN for live stats.
Edit facts HERE, never in the generated SVGs.
"""
import base64
import datetime as dt
import json
import os
import pathlib
import textwrap
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape as esc

ROOT = pathlib.Path(__file__).resolve().parent.parent
USER = os.environ.get("GH_USER", "sujal712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

C = dict(paper="#f7f7f5", rule="#e9eae9", ink="#171512", yellow="#f3c545", blue="#2850d2",
         pink="#ff5a92", green="#1fb573", mint="#a9dcc5", orange="#e8633a", red="#ef4b45",
         muted="#55524d", white="#ffffff")

FONTS = {"mono": ("Space Mono", "SpaceMono-Regular.woff2", 400),
         "monob": ("Space Mono", "SpaceMono-Bold.woff2", 700),
         "pixel": ("Jersey 10", "Jersey10.woff2", 400),
         "hand": ("Caveat", "Caveat-SemiBold.woff2", 600)}
MONO = "'Space Mono',ui-monospace,Consolas,monospace"
PIXEL = "'Jersey 10','Space Mono',monospace"
HAND = "Caveat,'Comic Sans MS',cursive"


# ---------------------------------------------------------------- data
def api(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-render",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search_count(q):
    return api("https://api.github.com/search/issues?per_page=1&q=" + urllib.parse.quote(q))["total_count"]


def stats():
    q = """query($u:String!){ user(login:$u){ createdAt
      repositories(ownerAffiliations:OWNER){ totalCount }
      forks: repositories(ownerAffiliations:OWNER, isFork:true){ totalCount }
      repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST]){ totalCount }
      contributionsCollection{ totalCommitContributions restrictedContributionsCount } } }"""
    u = api("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})["data"]["user"]
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    years, days = divmod((dt.datetime.now(dt.timezone.utc) - created).days, 365)
    cc = u["contributionsCollection"]
    return {"uptime": f"{years}y {days}d" if years else f"{days}d",
            "repos": u["repositories"]["totalCount"], "forks": u["forks"]["totalCount"],
            "contrib": u["repositoriesContributedTo"]["totalCount"],
            "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
            "merged": search_count(f"author:{USER} is:pr is:merged"),
            "open": search_count(f"author:{USER} is:pr is:open"),
            "synced": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}


# ---------------------------------------------------------------- svg helpers
def font_css(*keys):
    out = []
    for k in keys:
        fam, fn, w = FONTS[k]
        b64 = base64.b64encode((ROOT / "fonts" / fn).read_bytes()).decode()
        out.append(f"@font-face{{font-family:'{fam}';font-weight:{w};"
                   f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "".join(out)


def doc(w, h, body, fonts=("mono", "monob", "pixel", "hand"), extra_css="", title=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
            f'<style>{font_css(*fonts)}{extra_css}</style>'
            '<defs>'
            f'<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">'
            f'<path d="M40 0H0V40" fill="none" stroke="{C["rule"]}" stroke-width="1.2"/></pattern>'
            f'<pattern id="haz" width="26" height="26" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="26" height="26" fill="{C["yellow"]}"/><rect width="12" height="26" fill="{C["ink"]}"/></pattern>'
            '</defs>' + body + '</svg>')


def paper(w, h, r=18):
    return (f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="{r}" fill="{C["paper"]}"/>'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="{r}" fill="url(#grid)" '
            f'stroke="{C["ink"]}" stroke-width="2"/>')


def box(x, y, w, h, fill, r=10, shadow=5, sw=2):
    s = f'<rect x="{x+shadow}" y="{y+shadow}" width="{w}" height="{h}" rx="{r}" fill="{C["ink"]}"/>' if shadow else ""
    return s + f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{C["ink"]}" stroke-width="{sw}"/>'


def text(x, y, s, size=14, fam=MONO, fill=C["ink"], weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{esc(str(s))}</text>')


def chip(x, y, label, fill, tfill=C["ink"], size=13, shadow=3):
    w = int(len(label) * size * 0.62 + 22)
    return box(x, y, w, size + 16, fill, r=7, shadow=shadow) + \
        text(x + w / 2, y + size + 6, label, size, MONO, tfill, 700, "middle"), w


def write(name, svg):
    (ROOT / name).write_text(svg, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- header
def header():
    W, H = 1000, 380
    b = [paper(W, H)]
    b.append(text(56, 84, "Hi, my name is", 18, MONO, C["muted"]))
    b.append(f'<rect x="48" y="104" width="548" height="64" fill="{C["yellow"]}" transform="rotate(-1.2 320 136)"/>')
    b.append(text(56, 162, "SUJAL DHARNE", 98, PIXEL, C["ink"], extra='letter-spacing="2"'))
    b.append(text(58, 206, "Aerospace + Mechanical Eng  //  Robotics minor  //  UB '29", 16, MONO, C["ink"]))
    x = 58
    for label, fill, t in (("DRONES", C["yellow"], C["ink"]), ("ROVERS", C["blue"], C["white"]),
                           ("ROBOT ARMS", C["pink"], C["ink"]), ("OPEN SOURCE", C["green"], C["ink"])):
        s, w = chip(x, 234, label, fill, t, 14, 4)
        b.append(s)
        x += w + 16
    b.append(text(70, 316, "builds things that fly. mostly.", 30, HAND, C["blue"],
                  extra='transform="rotate(-3 70 316)"'))
    b.append(f'<path d="M392 300 q26 -12 46 -2" fill="none" stroke="{C["blue"]}" stroke-width="2.5" '
             f'stroke-linecap="round" marker-end="url(#arr)"/>')
    b.append(f'<defs><marker id="arr" markerWidth="10" markerHeight="10" refX="6" refY="5" orient="auto">'
             f'<path d="M0 0L8 5L0 10" fill="none" stroke="{C["blue"]}" stroke-width="2"/></marker></defs>')

    # ---- two-link arm with a commanded-angle readout
    bx, by, L1, L2 = 800, 300, 118, 98
    poses = [(-62, 78), (-112, 42), (-138, 96), (-80, 18)]       # (theta1, theta2) degrees, SVG frame
    # build values: P0 @0, P1 @1, P1 @2, P2 @3, P2 @4, P3 @5, P3 @6, P0 @7, P0 @8  (seconds of 8)
    path = [poses[0], poses[1], poses[1], poses[2], poses[2], poses[3], poses[3], poses[0], poses[0]]
    kts = ";".join(f"{i/8:.3f}" for i in range(9))
    spl = ";".join(["0.45 0 0.25 1"] * 8)
    v1 = ";".join(f"{p[0]} 0 0" for p in path)
    v2 = ";".join(f"{p[1]} 0 0" for p in path)
    anim = lambda v: (f'<animateTransform attributeName="transform" type="rotate" dur="8s" repeatCount="indefinite" '
                      f'values="{v}" keyTimes="{kts}" calcMode="spline" keySplines="{spl}"/>')
    link = lambda L, fill: (f'<rect x="-14" y="-14" width="{L+28}" height="28" rx="14" fill="{fill}" '
                            f'stroke="{C["ink"]}" stroke-width="2.5"/>'
                            f'<line x1="10" y1="0" x2="{L-10}" y2="0" stroke="{C["ink"]}" stroke-width="2" '
                            f'stroke-dasharray="4 5"/>')
    joint = lambda r=11: (f'<circle r="{r}" fill="{C["white"]}" stroke="{C["ink"]}" stroke-width="2.5"/>'
                          f'<circle r="3" fill="{C["ink"]}"/>')
    grip = (f'<g transform="translate({L2},0)"><path d="M0 -16 H18 M0 16 H18 M0 -16 V16" fill="none" '
            f'stroke="{C["ink"]}" stroke-width="4" stroke-linecap="round"/>'
            f'<circle cx="26" cy="0" r="4" fill="{C["pink"]}" stroke="{C["ink"]}" stroke-width="2"/></g>')
    b.append(f'<circle cx="{bx}" cy="{by}" r="{L1+L2+18}" fill="none" stroke="{C["muted"]}" '
             f'stroke-width="1.2" stroke-dasharray="3 7" opacity=".55"/>')
    b.append(f'<g transform="translate({bx},{by})"><g>{anim(v1)}{link(L1, C["yellow"])}'
             f'<g transform="translate({L1},0)"><g>{anim(v2)}{link(L2, C["mint"])}{grip}{joint(10)}</g></g>'
             f'{joint(13)}</g></g>')
    b.append(f'<path d="M{bx-46} {by+40} L{bx-30} {by+8} H{bx+30} L{bx+46} {by+40} Z" fill="url(#haz)" '
             f'stroke="{C["ink"]}" stroke-width="2.5"/>')
    b.append(f'<rect x="{bx-62}" y="{by+40}" width="124" height="10" fill="{C["ink"]}"/>')
    # readout
    rx, ry = 474, 288
    b.append(box(rx, ry, 220, 58, C["ink"], r=8, shadow=0))
    b.append(text(rx + 12, ry + 20, "CMD  // 2-LINK IK", 11, MONO, C["mint"], 700))
    for k in range(4):
        t1, t2 = poses[(k + 1) % 4]
        vis = ";".join("1" if i == k else "0" for i in range(4)) + ";" + ("1" if k == 0 else "0")
        b.append(f'<g opacity="{1 if k == 0 else 0}"><animate attributeName="opacity" dur="8s" '
                 f'repeatCount="indefinite" calcMode="discrete" values="{vis}" keyTimes="0;0.25;0.5;0.75;1"/>'
                 + text(rx + 12, ry + 44, f"θ1 {-t1:6.1f}°  θ2 {-t2:6.1f}°", 15, MONO, C["yellow"], 700,
                        extra='xml:space="preserve"') + '</g>')
    # hazard strip
    b.append(f'<clipPath id="cl"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18"/></clipPath>'
             f'<rect x="0" y="{H-20}" width="{W}" height="20" fill="url(#haz)" clip-path="url(#cl)"/>'
             f'<line x1="0" y1="{H-20}" x2="{W}" y2="{H-20}" stroke="{C["ink"]}" stroke-width="2"/>'
             f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18" fill="none" stroke="{C["ink"]}" stroke-width="2"/>')
    write("header.svg", doc(W, H, "".join(b), title="Sujal Dharne: Aerospace + Mechanical Engineering, robotics"))


# ---------------------------------------------------------------- neofetch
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
    W, H = 1000, 620
    b = [paper(W, H)]
    wx, wy, ww, wh = 26, 26, 940, 560
    b.append(box(wx, wy, ww, wh, C["white"], r=12, shadow=7))
    b.append(f'<path d="M{wx} {wy+12} a12 12 0 0 1 12 -12 H{wx+ww-12} a12 12 0 0 1 12 12 V{wy+38} H{wx} Z" '
             f'fill="{C["ink"]}"/>')
    for i, c in enumerate((C["red"], C["yellow"], C["green"])):
        b.append(f'<circle cx="{wx+22+i*20}" cy="{wy+19}" r="6" fill="{c}"/>')
    b.append(text(wx + ww / 2, wy + 24, f"sujal@{USER}: ~ $ neofetch --drone", 13, MONO, C["paper"], 400, "middle"))
    lh, ax, ay = 20.5, wx + 22, wy + 96
    b.append(f'<text font-family="{MONO}" font-size="14" fill="{C["blue"]}" xml:space="preserve">')
    for i, line in enumerate(ART):
        b.append(f'<tspan x="{ax}" y="{ay+i*lh}">{esc(line)}</tspan>')
    b.append('</text>')
    b.append(text(ax + 60, ay + 16 * lh + 14, "fig. 1  quad, top view (not to scale)", 22, HAND, C["pink"]))
    tx, ty, Wd = wx + 420, wy + 70, 54
    rows = [("t", f"sujal@{USER}"), ("h", ""),
            ("kv", "OS", "Windows 10, Linux, NuttX (PX4)"), ("kv", "Uptime", s["uptime"] + " on GitHub"),
            ("kv", "Host", "University at Buffalo"), ("kv", "Kernel", "BS Aerospace + Mech Eng '29"),
            ("kv", "Modules", "robotics minor, dean's list"), ("kv", "IDE", "VS Code, Fusion 360, KiCad 10"),
            ("b",),
            ("kv", "Lang.Code", "Python, Rust, C/C++, TypeScript"), ("kv", "Lang.Silicon", "ESP32, Arduino, RPi, Pixhawk"),
            ("kv", "Lang.Fab", "SLA, SLS, FDM, laser cut"),
            ("b",),
            ("kv", "Missions", "A3M eVTOL lead, URC rover sci"), ("kv", "Swarm", "Crazyflie shapes + knots"),
            ("kv", "Trophies", "Best HW Hack '25, StarkHacks '26"),
            ("b",), ("h", "GitHub"),
            ("kv2", "Merged PRs", s["merged"], "In review", s["open"]),
            ("kv2", "Commits 1y", s["commits"], "Forks", s["forks"])]
    y = ty
    b.append(f'<text font-family="{MONO}" font-size="14" fill="{C["ink"]}" xml:space="preserve">')
    for r in rows:
        y += lh
        if r[0] == "t":
            b.append(f'<tspan x="{tx}" y="{y}" fill="{C["green"]}" font-weight="700">{esc(r[1])}</tspan>')
        elif r[0] == "h":
            lab = f"- {r[1]} " if r[1] else "-"
            b.append(f'<tspan x="{tx}" y="{y}">{esc(lab + "-" * (Wd - len(lab)))}</tspan>')
        elif r[0] == "kv":
            k, v = r[1], r[2]
            d = "." * max(2, Wd - len(k) - len(v) - 5)
            b.append(f'<tspan x="{tx}" y="{y}">. </tspan><tspan fill="{C["blue"]}" font-weight="700">{esc(k)}</tspan>'
                     f'<tspan>:</tspan><tspan fill="#b3b0aa"> {d} </tspan><tspan>{esc(v)}</tspan>')
        elif r[0] == "kv2":
            k1, v1, k2, v2 = r[1:]
            d1 = "." * max(2, 21 - len(k1) - len(str(v1)))
            d2 = "." * max(2, 24 - len(k2) - len(str(v2)))
            b.append(f'<tspan x="{tx}" y="{y}">. </tspan><tspan fill="{C["blue"]}" font-weight="700">{k1}</tspan>'
                     f'<tspan>:</tspan><tspan fill="#b3b0aa"> {d1} </tspan><tspan font-weight="700">{v1}</tspan>'
                     f'<tspan> | </tspan><tspan fill="{C["blue"]}" font-weight="700">{k2}</tspan><tspan>:</tspan>'
                     f'<tspan fill="#b3b0aa"> {d2} </tspan><tspan font-weight="700">{v2}</tspan>')
    y += lh * 1.6
    b.append(f'<tspan x="{tx}" y="{y}" fill="{C["green"]}" font-weight="700">sujal@{USER}:~$ </tspan>'
             f'<tspan class="cur">█</tspan></text>')
    # palette swatches like neofetch's colour row
    for i, c in enumerate((C["ink"], C["red"], C["orange"], C["yellow"], C["green"], C["mint"], C["blue"], C["pink"])):
        b.append(f'<rect x="{tx+i*30}" y="{y+14}" width="30" height="14" fill="{c}" stroke="{C["ink"]}" stroke-width="1"/>')
    write("neofetch.svg", doc(W, H, "".join(b), fonts=("mono", "monob", "hand"),
                              extra_css=".cur{animation:b 1.1s steps(1) infinite}@keyframes b{50%{opacity:0}}",
                              title="neofetch-style card with live GitHub stats"))


# ---------------------------------------------------------------- hangar (projects)
PROJECTS = [
    ("01", "A3M eVTOL", C["yellow"], C["ink"], "Autonomous ducted-quad for the A3M 2027 inspection track.",
     ["CAD", "Gazebo", "PX4", "fly"], ["Python", "PX4", "Gazebo"]),
    ("02", "MedDrone X500", C["blue"], C["white"], "Medical-transport drone built on a Holybro X500 V2.",
     ["Fusion", "sim", "route", "drop"], ["Fusion 360", "PX4"]),
    ("03", "Crazyflie Swarm", C["pink"], C["ink"], "Multi-drone shape flights, and drones that tie knots.",
     ["plan", "check", "sim", "Vicon"], ["Python", "cflib"]),
    ("04", "AeroAqua", C["mint"], C["ink"], "A 7-inch drone that flies AND dives. Yes, on purpose.",
     ["params", "budget", "sim", "CAD"], ["Python", "CAD API"]),
    ("05", "PrintFarm Cell", C["green"], C["ink"], "xArm 6 robot tending a rack of Prusa 3D printers.",
     ["URDF", "ROS 2", "rack", "tend"], ["ROS 2", "URDF"]),
    ("06", "RipeSense", C["orange"], C["ink"], "Camera + spectral + gas sensor pod that grades fruit.",
     ["sense", "fuse", "ML", "xArm"], ["ESP32", "ML", "DFM"]),
]


def hangar():
    W, H = 1000, 640
    b = [paper(W, H)]
    b.append(text(40, 66, "~/hangar", 54, PIXEL))
    b.append(text(250, 62, "(repos stay private while in flight-test. ask me!)", 26, HAND, C["blue"],
                  extra='transform="rotate(-2 250 62)"'))
    cw, ch, gx, gy, x0, y0 = 290, 240, 26, 30, 40, 96
    for i, (num, name, col, tcol, desc, flow, tech) in enumerate(PROJECTS):
        x = x0 + (i % 3) * (cw + gx)
        y = y0 + (i // 3) * (ch + gy)
        # folder tab + body
        b.append(f'<path d="M{x+6} {y+6} h104 l16 22 H{x+cw+6} V{y+ch+6} H{x+6} Z" fill="{C["ink"]}"/>')
        b.append(f'<path d="M{x} {y+8} a8 8 0 0 1 8 -8 h88 a8 8 0 0 1 7 4 l14 18 H{x+cw-8} a8 8 0 0 1 8 8 '
                 f'V{y+ch-8} a8 8 0 0 1 -8 8 H{x+8} a8 8 0 0 1 -8 -8 Z" fill="{col}" stroke="{C["ink"]}" stroke-width="2"/>')
        b.append(text(x + 14, y + 18, f"{num} //", 12, MONO, tcol, 700))
        b.append(text(x + 16, y + 66, name, 38, PIXEL, tcol))
        for j, line in enumerate(textwrap.wrap(desc, 31)):
            b.append(text(x + 16, y + 94 + j * 19, line, 13, MONO, tcol))
        # flow strip
        fy = y + 150
        b.append(f'<rect x="{x+14}" y="{fy}" width="{cw-28}" height="34" rx="6" fill="{C["white"]}" '
                 f'stroke="{C["ink"]}" stroke-width="2"/>')
        seg = (cw - 28) / len(flow)
        for k, step in enumerate(flow):
            cx = x + 14 + seg * k + seg / 2
            b.append(text(cx, fy + 22, f"{k+1}.{step}", 10.5, MONO, C["ink"], 700, "middle"))
            if k:
                b.append(text(x + 14 + seg * k, fy + 22, "›", 14, MONO, C["muted"], 700, "middle"))
        cx = x + 14
        for t in tech:
            w = int(len(t) * 11 * 0.62 + 16)
            b.append(f'<rect x="{cx}" y="{y+ch-40}" width="{w}" height="24" rx="12" fill="{C["paper"]}" '
                     f'stroke="{C["ink"]}" stroke-width="1.8"/>')
            b.append(text(cx + w / 2, y + ch - 24, t, 11, MONO, C["ink"], 700, "middle"))
            cx += w + 8
    write("hangar.svg", doc(W, H, "".join(b), title="Projects: A3M eVTOL, MedDrone, Crazyflie swarm, AeroAqua, PrintFarm cell, RipeSense"))


# ---------------------------------------------------------------- telemetry
def telemetry(s):
    W, H = 1000, 350
    b = [paper(W, H)]
    b.append(text(40, 62, "$ telemetry --live", 44, PIXEL))
    b.append(text(W - 40, 58, f"last sync {s['synced']}", 13, MONO, C["muted"], 400, "end"))
    tiles = [("MERGED PRs", s["merged"], C["green"]), ("IN REVIEW", s["open"], C["yellow"]),
             ("REPOS TOUCHED", s["contrib"], C["pink"]), ("COMMITS / 1Y", s["commits"], C["blue"])]
    tw, gap = 220, 13
    for i, (lab, val, col) in enumerate(tiles):
        x = 40 + i * (tw + gap)
        tcol = C["white"] if col == C["blue"] else C["ink"]
        b.append(box(x, 88, tw, 118, col, r=10, shadow=5))
        b.append(text(x + 16, 114, lab, 13, MONO, tcol, 700))
        b.append(text(x + 16, 186, val, 76, PIXEL, tcol))
    # mission progress
    goal = 150
    frac = min(1, s["merged"] / goal)
    bx, by, bw, bh = 40, 266, 915, 36
    b.append(text(bx, by - 10, f"MISSION  {s['merged']}/{goal} merged upstream", 14, MONO, C["ink"], 700))
    b.append(text(bx + bw, by - 10, f"{frac*100:4.1f}%", 14, MONO, C["ink"], 700, "end"))
    b.append(box(bx, by, bw, bh, C["white"], r=8, shadow=4))
    b.append(f'<clipPath id="pc"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="8"/></clipPath>')
    b.append(f'<rect x="{bx}" y="{by}" width="{bw*frac:.1f}" height="{bh}" fill="url(#haz)" clip-path="url(#pc)">'
             f'<animate attributeName="width" from="0" to="{bw*frac:.1f}" dur="1.6s" fill="freeze"/></rect>')
    b.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="8" fill="none" stroke="{C["ink"]}" stroke-width="2"/>')
    b.append(text(bx + bw * frac + 18, by + 26, "<- send help (and code review)", 24, HAND, C["blue"]))
    write("telemetry.svg", doc(W, H, "".join(b), fonts=("mono", "monob", "pixel", "hand"),
                               title=f"{s['merged']} merged PRs, {s['open']} in review"))


# ---------------------------------------------------------------- footer
def footer():
    W, H = 1000, 110
    b = [paper(W, H, 14)]
    b.append(f'<clipPath id="fc"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14"/></clipPath>'
             f'<rect x="0" y="0" width="{W}" height="16" fill="url(#haz)" clip-path="url(#fc)"/>'
             f'<line x1="0" y1="16" x2="{W}" y2="16" stroke="{C["ink"]}" stroke-width="2"/>'
             f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="none" stroke="{C["ink"]}" stroke-width="2"/>')
    b.append(text(40, 76, "END OF TRANSMISSION", 46, PIXEL))
    b.append(text(W - 40, 70, f"sujal@{USER}:~$ exit 0  // disarming motors...", 14, MONO, C["muted"], 400, "end"))
    write("footer.svg", doc(W, H, "".join(b), fonts=("mono", "pixel"), title="End of transmission"))


if __name__ == "__main__":
    s = stats()
    header(); neofetch(s); hangar(); telemetry(s); footer()
    print(json.dumps(s))
