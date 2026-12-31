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
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape as esc

ROOT = pathlib.Path(__file__).resolve().parent.parent
USER = os.environ.get("GH_USER", "sujal712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

C = dict(bg="#05080f", panel="#0b1120", bezel="#222a3a", bezel2="#353f54", line="#2b3550",
         white="#eef2f7", dim="#7d8aa5", cyan="#29d8ff", green="#36e27a", magenta="#ff4fd8",
         amber="#ffb020", red="#ff4545", sky="#1d63c4", ground="#7a4b22")
FONTS = {"mono": ("B612 Mono", "B612-Mono-400.woff2", 400), "monob": ("B612 Mono", "B612-Mono-700.woff2", 700),
         "sans": ("B612", "B612-400.woff2", 400), "sansb": ("B612", "B612-700.woff2", 700)}
MONO = "'B612 Mono',Consolas,monospace"
SANS = "B612,'Segoe UI',sans-serif"
CW = 0.62  # B612 Mono advance per em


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
    for k in keys:
        fam, fn, w = FONTS[k]
        b64 = base64.b64encode((ROOT / "fonts" / fn).read_bytes()).decode()
        out.append(f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "".join(out)


def doc(w, h, body, fonts=("mono", "monob", "sansb"), css="", title=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><style>{font_css(*fonts)}'
            f'.blink{{animation:bl 1.2s steps(1) infinite}}@keyframes bl{{50%{{opacity:0}}}}{css}</style>'
            f'<defs><linearGradient id="bz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{C["bezel2"]}"/>'
            f'<stop offset="1" stop-color="{C["bezel"]}"/></linearGradient>'
            f'<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#fff" opacity=".025"/></pattern>'
            f'</defs>{body}</svg>')


def t(x, y, s, size=14, fill=C["white"], fam=MONO, w=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{w}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{esc(str(s))}</text>')


def bezel(w, h, label=""):
    """Instrument housing: bezel frame, four screws, dark glass."""
    b = [f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="url(#bz)" stroke="#000" stroke-width="2"/>',
         f'<rect x="14" y="14" width="{w-28}" height="{h-28}" rx="8" fill="{C["bg"]}" stroke="#000" stroke-width="2"/>']
    for sx, sy in ((7, 7), (w - 7, 7), (7, h - 7), (w - 7, h - 7)):
        b.append(f'<circle cx="{sx}" cy="{sy}" r="3.2" fill="#121722" stroke="#4a556d"/>'
                 f'<path d="M{sx-2} {sy-2}L{sx+2} {sy+2}" stroke="#4a556d" stroke-width="1"/>')
    if label:
        lw = len(label) * (10 * CW + 1) + 18
        b.append(f'<rect x="{w/2-lw/2}" y="{h-13}" width="{lw}" height="12" fill="{C["bezel"]}"/>')
        b.append(t(w / 2, h - 3.5, label, 10, C["dim"], MONO, 700, "middle", 'letter-spacing="1"'))
    return "".join(b)


def glass(w, h):
    return f'<rect x="14" y="14" width="{w-28}" height="{h-28}" rx="8" fill="url(#scan)"/>'


def write(name, svg):
    (ROOT / name).write_text(svg, encoding="utf-8", newline="\n")


def boxed(x, y, s, size, col, pad=7):
    w = len(s) * size * CW + pad * 2
    return (f'<rect x="{x}" y="{y-size-3}" width="{w:.0f}" height="{size+10}" fill="none" stroke="{C["white"]}" stroke-width="1.6"/>'
            + t(x + pad, y + 1, s, size, col, MONO, 700)), w


# ---------------------------------------------------------------- PFD header
def pfd(s):
    W, H = 1000, 420
    b = [bezel(W, H, "PFD 1")]
    x = 42
    b.append(t(x, 62, "CALLSIGN", 13, C["cyan"], MONO, 700, extra='letter-spacing="2"'))
    b.append(t(x, 118, "SUJAL DHARNE", 54, C["white"], SANS, 700))
    b.append(t(x, 146, f"REG SD-712   ·   UPLINK github.com/{USER}", 13, C["dim"], MONO))
    cx = x
    for m in ("AERO ENG", "MECH ENG", "ROBOTICS"):
        s_, w = boxed(cx, 190, m, 16, C["green"])
        b.append(s_)
        cx += w + 12
    b.append(t(x, 238, "FPLN", 13, C["cyan"], MONO, 700))
    b.append(t(x + 52, 238, "KBUF → RELLIS (A3M '27) → AIAA PAPER", 15, C["magenta"], MONO, 700))
    b.append(f'<path d="M{x+52} 250 H{x+412}" stroke="{C["magenta"]}" stroke-width="2" stroke-dasharray="10 6"/>')
    b.append(t(x, 284, "BASE", 13, C["cyan"], MONO, 700))
    b.append(t(x + 52, 284, "University at Buffalo  ·  class of 2029", 15, C["white"], MONO))
    b.append(t(x, 314, "ROLE", 13, C["cyan"], MONO, 700))
    b.append(t(x + 52, 314, "A3M eVTOL team lead  ·  URC rover science lead", 15, C["white"], MONO))
    b.append(f'<rect x="{x}" y="340" width="452" height="30" fill="none" stroke="{C["amber"]}" stroke-width="1.6"/>')
    b.append(t(x + 10, 361, "CAUTION", 14, C["amber"], MONO, 700, extra='class="blink"'))
    b.append(t(x + 92, 361, "MAY ATTEMPT TO FLY ANYTHING", 14, C["amber"], MONO, 700))

    acx, acy, R = 772, 206, 118
    b.append(f'<clipPath id="adi"><circle cx="{acx}" cy="{acy}" r="{R}"/></clipPath>')
    ladder = []
    for p in range(-40, 45, 5):
        if p == 0:
            continue
        yy = acy - p * 2.6
        hw = 34 if p % 10 == 0 else 16
        ladder.append(f'<line x1="{acx-hw}" y1="{yy}" x2="{acx+hw}" y2="{yy}" stroke="#fff" stroke-width="1.6"/>')
        if p % 10 == 0:
            ladder.append(t(acx - hw - 6, yy + 4, abs(p), 11, "#fff", MONO, 700, "end"))
            ladder.append(t(acx + hw + 6, yy + 4, abs(p), 11, "#fff", MONO, 700))
    roll = [-9, 7, -4, 10, -9]
    spl = ";".join(["0.45 0 0.55 1"] * 4)
    b.append(f'<g clip-path="url(#adi)"><g>'
             f'<animateTransform attributeName="transform" type="rotate" values="{";".join(f"{r} {acx} {acy}" for r in roll)}" '
             f'dur="12s" repeatCount="indefinite" calcMode="spline" keySplines="{spl}"/>'
             f'<g><animateTransform attributeName="transform" type="translate" values="0 -6;0 9;0 -3;0 6;0 -6" dur="9s" '
             f'repeatCount="indefinite" calcMode="spline" keySplines="{spl}"/>'
             f'<rect x="{acx-300}" y="{acy-300}" width="600" height="300" fill="{C["sky"]}"/>'
             f'<rect x="{acx-300}" y="{acy}" width="600" height="300" fill="{C["ground"]}"/>'
             f'<line x1="{acx-300}" y1="{acy}" x2="{acx+300}" y2="{acy}" stroke="#fff" stroke-width="2"/>'
             + "".join(ladder) + '</g>'
             f'<path d="M{acx} {acy-R+14} l-9 15 h18 z" fill="{C["white"]}"/></g></g>')
    for a in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60):
        r1, r2 = R - 2, R - (14 if a % 30 == 0 else 8)
        th = math.radians(a - 90)
        b.append(f'<line x1="{acx+r1*math.cos(th):.1f}" y1="{acy+r1*math.sin(th):.1f}" x2="{acx+r2*math.cos(th):.1f}" '
                 f'y2="{acy+r2*math.sin(th):.1f}" stroke="#fff" stroke-width="2"/>')
    b.append(f'<path d="M{acx} {acy-R+2} l-8 -12 h16 z" fill="{C["amber"]}" stroke="#000"/>')
    wing = f'M{acx-78} {acy} h46 l10 12 M{acx+78} {acy} h-46 l-10 12'
    b.append(f'<path d="{wing}" fill="none" stroke="#000" stroke-width="7" stroke-linejoin="round"/>'
             f'<path d="{wing}" fill="none" stroke="{C["amber"]}" stroke-width="4" stroke-linejoin="round"/>'
             f'<rect x="{acx-4}" y="{acy-4}" width="8" height="8" fill="{C["amber"]}" stroke="#000" stroke-width="1.5"/>')
    b.append(f'<circle cx="{acx}" cy="{acy}" r="{R}" fill="none" stroke="#000" stroke-width="5"/>'
             f'<circle cx="{acx}" cy="{acy}" r="{R+3}" fill="none" stroke="{C["bezel2"]}" stroke-width="2"/>')

    def tape(x, val, label, left):
        y0, h, w = acy - 120, 240, 56
        out = [f'<rect x="{x}" y="{y0}" width="{w}" height="{h}" fill="#1a2132" stroke="{C["line"]}"/>']
        for v in range(max(0, val - 30), val + 31):
            yy = acy - (v - val) * 4
            if y0 + 8 < yy < y0 + h - 8 and v % 5 == 0:
                xa, xb = (x + w - 8, x + w) if left else (x, x + 8)
                out.append(f'<line x1="{xa}" y1="{yy}" x2="{xb}" y2="{yy}" stroke="#fff" stroke-width="1.5"/>')
                if v % 10 == 0:
                    out.append(t(x + w - 12 if left else x + 12, yy + 4, v, 12, "#fff", MONO, 400, "end" if left else "start"))
        bw = 60
        if left:
            out.append(f'<path d="M{x-6} {acy-15} h{bw} l8 15 l-8 15 h-{bw} z" fill="#000" stroke="{C["white"]}" stroke-width="1.6"/>')
            out.append(t(x - 6 + bw / 2, acy + 7, val, 18, C["green"], MONO, 700, "middle"))
        else:
            out.append(f'<path d="M{x+2} {acy-15} h{bw} v30 h-{bw} l-8 -15 z" fill="#000" stroke="{C["white"]}" stroke-width="1.6"/>')
            out.append(t(x + 2 + bw / 2, acy + 7, val, 18, C["green"], MONO, 700, "middle"))
        out.append(t(x + w / 2, y0 - 8, label, 12, C["cyan"], MONO, 700, "middle"))
        return "".join(out)

    b.append(tape(588, s["merged"], "MRG PR", True))
    b.append(tape(904, s["commits"], "CMT/1Y", False))
    b.append(t(772, 372, f"{s['contrib']} REPOS CONTRIBUTED  ·  SYNC {s['synced']}", 12, C["dim"], MONO, 400, "middle"))
    b.append(glass(W, H))
    write("pfd.svg", doc(W, H, "".join(b), ("mono", "monob", "sansb"),
                         title="Sujal Dharne: Aerospace + Mechanical Engineering, robotics. University at Buffalo 2029."))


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
    b.append(f'<text font-family="{MONO}" font-size="13.5" fill="{C["cyan"]}" xml:space="preserve">')
    b += [f'<tspan x="{ax}" y="{ay+i*lh}">{esc(line)}</tspan>' for i, line in enumerate(ART)]
    b.append('</text>')
    r = s["by_repo"]
    up = f"RocketPy ×{r.get('rocketpy-team/rocketpy', 0)}, MAVSDK ×{r.get('mavlink/mavsdk-python', 0)}, ROS 2 ×{r.get('ros2/ros2_documentation', 0)}"
    rows = [("OS", "Windows, Linux, NuttX (PX4)"), ("Host", "University at Buffalo"),
            ("Kernel", "BS Aero + Mech Eng '29"), ("Modules", "robotics minor"),
            ("Uptime", s["uptime"].lower() + " on GitHub"), ("Shell", "python, rust, c++, ts"),
            ("Hardware", "ESP32, Pixhawk, Crazyflie"), ("CAD", "Fusion, SolidWorks, KiCad"),
            ("Missions", "A3M eVTOL lead, URC rover"), ("Upstream", up),
            ("PRs", f"{s['merged']} merged, {s['open']} in review"), ("Trophies", "Best HW Hack '25, StarkHacks '26")]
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


# ---------------------------------------------------------------- flight strips (projects)
STRIPS = [
    # callsign, type, (status, colour), route, remarks, edge colour
    ("MED712", "X500 V2", ("BENCH", "amber"), "A3M MEDICAL TRANSPORT",
     "Payload 39/39 checks at FoS ≥ 2; DAA + precision landing", "cyan"),
    ("INS712", "QUAD", ("SIM", "amber"), "A3M '27 TRACK I INSPECTION",
     "Inspection drone: simulator, autonomy stack, letter reader, bench tools", "cyan"),
    ("KNOT4", "CF SWARM", ("IN WORK", "magenta"), "CRAZYSIM → VICON → AIAA",
     "4+ Crazyflies tie a knot with a rope; sim + hardware; paper Feb '27", "magenta"),
    ("AQUA7", "HAAV 7in", ("DESIGN", "amber"), "AIR ⇄ WATER",
     "Flies AND dives: 4S, sealed acrylic hull, +20% buoyancy failsafe", "green"),
    ("DUSTR", "ARDUINO", ("LANDED", "green"), "UB HACKING '25 · BEST HW HACK",
     "Vacuum → autonomous robot in 24 h for under $80 (public repo)", "amber"),
]


def strips():
    W, sh, gap, top = 1000, 66, 10, 80
    H = top + len(STRIPS) * (sh + gap) + 24
    b = [bezel(W, H, "ATC  ·  FLIGHT PROGRESS STRIPS")]
    b.append(t(40, 58, "ACTIVE FLIGHTS", 20, C["white"], MONO, 700))
    b.append(t(W - 40, 58, "repos private while in flight test", 13, C["dim"], MONO, 400, "end"))
    for i, (cs, typ, (st, stc), route, rmk, col) in enumerate(STRIPS):
        y = top + i * (sh + gap)
        x0, x1 = 34, W - 34
        b.append(f'<rect x="{x0}" y="{y}" width="{x1-x0}" height="{sh}" rx="3" fill="#e9e4d2"/>')
        b.append(f'<rect x="{x0}" y="{y}" width="10" height="{sh}" rx="2" fill="{C[col]}"/>')
        for cx in (x0 + 150, x0 + 262, x1 - 124):
            b.append(f'<line x1="{cx}" y1="{y+6}" x2="{cx}" y2="{y+sh-6}" stroke="#9b947c" stroke-width="1.2"/>')
        b.append(t(x0 + 22, y + 30, cs, 22, "#111", MONO, 700))
        b.append(t(x0 + 22, y + 52, f"{i+1:02d}", 12, "#6b6553", MONO, 700))
        b.append(t(x0 + 162, y + 30, typ, 15, "#111", MONO, 700))
        b.append(t(x0 + 162, y + 52, "TYPE", 11, "#6b6553"))
        b.append(t(x0 + 274, y + 27, route, 15, "#7a1f6e", MONO, 700))
        b.append(t(x0 + 274, y + 50, rmk, 12, "#2a2a2a"))
        sw = len(st) * 14 * CW + 18
        b.append(f'<rect x="{x1-62-sw/2}" y="{y+18}" width="{sw}" height="28" rx="3" fill="#000"/>')
        b.append(t(x1 - 62, y + 37, st, 14, C[stc], MONO, 700, "middle"))
    b.append(glass(W, H))
    write("strips.svg", doc(W, H, "".join(b), ("mono", "monob"),
                            title="Projects: MedDrone, A3M inspection, Crazyflie knot-tying, swarm shapes, AeroAqua, URC rover, DUSTR"))


# ---------------------------------------------------------------- contribution strike (game)
def strike(s):
    """A quadcopter sweeps the contribution graph and lasers every square that has contributions."""
    cal = s["calendar"]
    weeks = cal["weeks"]
    cell, gap = 13, 3
    W, H = 1000, 272
    gx = (W - len(weeks) * (cell + gap)) / 2
    gy, dur = 120, 14.0
    b = [bezel(W, H)]
    b.append(t(40, 50, "CONTRIBUTION STRIKE", 16, C["white"], MONO, 700))
    b.append(t(W - 40, 50, f"{cal['totalContributions']} TARGETS · LAST 12 MONTHS", 12, C["dim"], MONO, 700, "end"))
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
    b.append(t(40, H - 30, "fig. 2  every green square is a day I shipped something; the drone takes it out", 12, C["dim"]))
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
    b = [bezel(W, H, "TOWER  ·  CLICK THE BUTTONS BELOW")]
    # votes
    b.append(t(40, 54, "NEXT BUILD  ·  VOTE", 16, C["white"], MONO, 700))
    counts = collections.Counter(d["votes"].values())
    total = sum(counts.values())
    lead = max(counts.values()) if counts else 0
    for i, (cs, what) in enumerate(VOTE_OPTIONS):
        y = 92 + i * 50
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
    b.append(t(40, H - 36, f"{total} VOTE{'S' if total != 1 else ''} · ONE PER PILOT", 11, C["dim"], MONO, 700))
    # flight log
    lx = 560
    b.append(f'<line x1="530" y1="40" x2="530" y2="{H-40}" stroke="{C["line"]}" stroke-width="1.5"/>')
    b.append(t(lx, 54, "FLIGHT LOG  ·  SIGNED BY", 16, C["white"], MONO, 700))
    log = d["log"][-8:][::-1]
    if not log:
        b.append(t(lx, 92, "NO TRAFFIC YET. BE FIRST.", 15, C["amber"], MONO, 700))
    for i, e in enumerate(log):
        y = 92 + i * 26
        b.append(t(lx, y, e["when"], 12, C["dim"]))
        b.append(t(lx + 96, y, "@" + e["login"][:24], 15, C["green"] if i else C["magenta"], MONO, 700))
    b.append(t(lx, H - 36, f"{len(d['log'])} PILOT{'S' if len(d['log']) != 1 else ''} LOGGED", 11, C["dim"], MONO, 700))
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
    b.append(t(58, 43, "REC  HANGAR CAM 01", 13, C["white"], MONO, 700))
    b.append(t(W - 40, 43, f"BUFFALO NY  {now}", 13, C["white"], MONO, 700, "end"))
    for cx_, cy_, dx, dy in ((28, 54, 1, 1), (W - 28, 54, -1, 1), (28, H - 30, 1, -1), (W - 28, H - 30, -1, -1)):
        b.append(f'<path d="M{cx_} {cy_+dy*18} V{cy_} H{cx_+dx*18}" fill="none" stroke="{C["white"]}" stroke-width="2" opacity=".6"/>')
    b.append(glass(W, H))
    write("room.svg", doc(W, H, "".join(b), ("mono", "monob"),
                          title=f"Live pixel workshop: Buffalo weather {temp} {kind.lower()}, latest PRs on the monitor, a book per language, drone and 3D printer"))


# ---------------------------------------------------------------- footer
def footer():
    W, H = 1000, 96
    b = [bezel(W, H)]
    b.append(t(40, 56, "ECAM MEMO", 13, C["cyan"], MONO, 700))
    b.append(t(150, 57, "ENG 1+2 OFF  ·  PARK BRK SET  ·  LOG SAVED", 17, C["green"], MONO, 700))
    b.append(t(W - 40, 57, f"{USER}:~$ exit 0", 14, C["dim"], MONO, 400, "end"))
    b.append(glass(W, H))
    write("footer.svg", doc(W, H, "".join(b), ("mono", "monob"), title="End of flight"))


if __name__ == "__main__":
    s = stats()
    pfd(s); room(s); neofetch(s); strips(); strike(s); tower(); footer()
    print(json.dumps({k: v for k, v in s.items() if k not in ("by_repo", "calendar")}))
