"""Render the profile's SVG panels as glass-cockpit avionics displays.

Colour logic follows avionics convention: green = active/normal, cyan = selected/labels,
magenta = flight path, amber = caution, white = data. Font: B612 / B612 Mono (Airbus cockpit font, OFL),
embedded as base64 so it renders inside GitHub's <img> sandbox.

Outputs (repo root): pfd.svg, mcdu.svg, strips.svg, eicas.svg, footer.svg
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
      contributionsCollection{ totalCommitContributions restrictedContributionsCount } } }"""
    u = api("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})["data"]["user"]
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    years, days = divmod((dt.datetime.now(dt.timezone.utc) - created).days, 365)
    cc = u["contributionsCollection"]
    merged = search(f"author:{USER} is:pr is:merged")
    by_repo = collections.Counter(i["repository_url"].split("/repos/")[1].lower() for i in merged["items"])
    return {"uptime": f"{years}Y {days:03d}D", "contrib": u["repositoriesContributedTo"]["totalCount"],
            "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
            "merged": merged["total_count"], "open": search(f"author:{USER} is:pr is:open", 1)["total_count"],
            "by_repo": dict(by_repo), "synced": dt.datetime.now(dt.timezone.utc).strftime("%d%H%MZ %b %Y").upper()}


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


# ---------------------------------------------------------------- MCDU (about)
MCDU_ROWS = [
    (("OPERATOR", "SUJAL DHARNE"), ("BASE", "KBUF / BUFFALO NY")),
    (("DEGREE", "BS AERO + MECH"), ("MINOR", "ROBOTICS")),
    (("CODE", "PY RUST C++ TS"), ("SILICON", "ESP32 PX4 RPI")),
    (("CAD/CAE", "FUSION SW ANSYS"), ("FAB", "SLA SLS FDM LASER")),
    (("LABS", "DML TECH, DREAM LEAD"), ("PRIOR", "BRAMHASTRA A&D")),
    (("<TROPHIES", "BEST HW HACK '25"), ("CONTACT>", "IN/SUJAL-DHARNE")),
]


def mcdu(s):
    W, H = 1000, 470
    b = [bezel(W, H, "MCDU 1")]
    sx0, sx1, sy0 = 92, W - 92, 34
    b.append(f'<rect x="{sx0}" y="{sy0}" width="{sx1-sx0}" height="{H-78}" fill="#000" stroke="{C["line"]}" stroke-width="2"/>')
    b.append(t(W / 2, sy0 + 34, "ACFT STATUS", 22, C["white"], MONO, 700, "middle"))
    b.append(t(sx1 - 16, sy0 + 34, "1/1", 16, C["white"], MONO, 400, "end"))
    lx, rx = sx0 + 22, sx1 - 22
    for i, (L, R) in enumerate(MCDU_ROWS):
        y = sy0 + 70 + i * 50
        b.append(t(lx, y, L[0], 13, C["cyan"]))
        b.append(t(lx, y + 22, L[1], 20, C["green"], MONO, 700))
        b.append(t(rx, y, R[0], 13, C["cyan"], MONO, 400, "end"))
        b.append(t(rx, y + 22, R[1], 20, C["green"], MONO, 700, "end"))
        for kx in (34, W - 74):
            b.append(f'<rect x="{kx}" y="{y+3}" width="40" height="22" rx="3" fill="#2d3548" stroke="#000" stroke-width="1.5"/>'
                     f'<line x1="{kx+12}" y1="{y+14}" x2="{kx+28}" y2="{y+14}" stroke="{C["dim"]}" stroke-width="2"/>')
    yy = H - 62
    b.append(f'<line x1="{sx0+10}" y1="{yy-26}" x2="{sx1-10}" y2="{yy-26}" stroke="{C["line"]}"/>')
    sp = f"[ ON GITHUB {s['uptime']} ]"
    b.append(t(lx, yy, sp, 18, C["white"], MONO, 700))
    b.append(t(lx + (len(sp) + 1) * 18 * CW, yy, "▮", 18, C["white"], MONO, 700, extra='class="blink"'))
    b.append(t(rx, yy, f"{s['merged']} MERGED UPSTREAM", 18, C["amber"], MONO, 700, "end"))
    b.append(glass(W, H))
    write("mcdu.svg", doc(W, H, "".join(b), ("mono", "monob"), title="About: operator status page"))


# ---------------------------------------------------------------- flight strips (projects)
STRIPS = [
    # callsign, type, (status, colour), route, remarks, edge colour
    ("MED712", "X500 V2", ("BENCH", "amber"), "A3M MEDICAL TRANSPORT",
     "Payload 39/39 checks at FoS ≥ 2; DAA + precision landing", "cyan"),
    ("INS712", "QUAD", ("SIM", "amber"), "A3M '27 TRACK I INSPECTION",
     "Inspection drone: simulator, autonomy stack, letter reader, bench tools", "cyan"),
    ("KNOT4", "CF SWARM", ("IN WORK", "magenta"), "CRAZYSIM → VICON → AIAA",
     "4+ Crazyflies tie a knot with a rope; sim + hardware; paper Feb '27", "magenta"),
    ("SHAPE2", "CF x2", ("READY", "green"), "COORDINATED SHAPE FLIGHT",
     "Two-drone shape planner, safety checks, built-in sim, cflib backend", "magenta"),
    ("AQUA7", "HAAV 7in", ("DESIGN", "amber"), "AIR ⇄ WATER",
     "Flies AND dives: 4S, sealed acrylic hull, +20% buoyancy failsafe", "green"),
    ("URCSCI", "ROVER", ("BUILD", "amber"), "SPACE BULLS · URC SCIENCE",
     "Auger actuator that drills and retrieves subsurface soil samples", "green"),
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


# ---------------------------------------------------------------- EICAS (open source)
UPSTREAM = [  # repo (lowercase owner/name), label, what was fixed
    ("rocketpy-team/rocketpy", "RocketPy", "fin flutter, tank CoM, Monte Carlo convergence"),
    ("mavlink/mavsdk-python", "MAVSDK-Python", "Remote ID plugin, offboard yaw from CSV"),
    ("ublox-rs/ublox", "ublox-rs", "ESF sensor-fusion measurement decoding"),
    ("ros2/ros2_documentation", "ROS 2 docs", "RViz plugin tutorials, resource URLs"),
    ("phylliade/ikpy", "IKPy", "inverse-kinematics convergence warning"),
    ("esp-rs/espflash", "espflash", "Secure Download Mode diagnostics"),
]


def eicas(s):
    W, H = 1000, 456
    b = [bezel(W, H, "EICAS  ·  UPSTREAM")]

    def dial(cx, cy, val, vmax, label, unit, col):
        r, a0, a1 = 62, 210, -30
        pt = lambda a, rr: (cx + rr * math.cos(math.radians(a)), cy - rr * math.sin(math.radians(a)))
        (x0, y0), (x1, y1) = pt(a0, r), pt(a1, r)
        out = [f'<path d="M{x0:.1f} {y0:.1f} A{r} {r} 0 1 1 {x1:.1f} {y1:.1f}" fill="none" stroke="#fff" stroke-width="2"/>']
        xa, ya = pt(a1 + 24, r)
        out.append(f'<path d="M{xa:.1f} {ya:.1f} A{r} {r} 0 0 1 {x1:.1f} {y1:.1f}" fill="none" stroke="{C["amber"]}" stroke-width="5"/>')
        for k in range(11):
            a = a0 - (a0 - a1) * k / 10
            p1, p2 = pt(a, r), pt(a, r - (11 if k % 5 == 0 else 6))
            out.append(f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="#fff" stroke-width="1.6"/>')
        an = a0 - (a0 - a1) * min(1, val / vmax)
        # filled sweep from start to value, like an engine N1 arc
        if val:
            xs, ys = pt(a0, r - 16)
            xe, ye = pt(an, r - 16)
            large = 1 if (a0 - an) > 180 else 0
            out.append(f'<path d="M{cx} {cy} L{xs:.1f} {ys:.1f} A{r-16} {r-16} 0 {large} 1 {xe:.1f} {ye:.1f} Z" fill="{col}" opacity=".18"/>')
        nx, ny = pt(an, r - 4)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="{col}" stroke-width="4" stroke-linecap="round">'
                   f'<animateTransform attributeName="transform" type="rotate" from="{(an-a0):.1f} {cx} {cy}" to="0 {cx} {cy}" '
                   f'dur="1.8s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.3 1"/></line>')
        out.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{col}"/>')
        out.append(f'<rect x="{cx+4}" y="{cy+8}" width="70" height="30" fill="#000" stroke="#fff" stroke-width="1.6"/>')
        out.append(t(cx + 66, cy + 30, val, 20, col, MONO, 700, "end"))
        out.append(t(cx, cy + 64, label, 13, C["cyan"], MONO, 700, "middle"))
        out.append(t(cx, cy + 80, unit, 11, C["dim"], MONO, 400, "middle"))
        return "".join(out)

    dials = [(s["merged"], 150, "MERGED", "goal 150", C["green"]),
             (s["open"], 150, "IN REVIEW", "open PRs", C["white"]),
             (s["contrib"], 150, "REPOS", "contributed to", C["white"]),
             (s["commits"], 500, "COMMITS", "last 12 months", C["white"])]
    for i, d in enumerate(dials):
        b.append(dial(140 + i * 240, 106, *d))
    y = 230
    b.append(f'<line x1="40" y1="{y-14}" x2="{W-40}" y2="{y-14}" stroke="{C["line"]}" stroke-width="1.5"/>')
    b.append(t(40, y + 8, "UPSTREAM LOG", 14, C["white"], MONO, 700))
    b.append(t(W - 40, y + 8, "merged PRs · aero + robotics", 12, C["dim"], MONO, 400, "end"))
    for i, (repo, name, what) in enumerate(UPSTREAM):
        yy = y + 38 + i * 27
        n = s["by_repo"].get(repo, 0)
        b.append(t(40, yy, name, 15, C["green"], MONO, 700))
        b.append(t(40 + (len(name) + 1) * 15 * CW, yy, "." * max(2, 15 - len(name)), 15, C["dim"]))
        b.append(t(40 + 17 * 15 * CW, yy, what, 15, C["white"]))
        if n:
            b.append(t(W - 40, yy, f"×{n}", 15, C["cyan"], MONO, 700, "end"))
    b.append(glass(W, H))
    write("eicas.svg", doc(W, H, "".join(b), ("mono", "monob"),
                           title=f"{s['merged']} merged PRs including RocketPy, MAVSDK-Python, ublox-rs and ROS 2 docs"))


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
    pfd(s); mcdu(s); strips(); eicas(s); footer()
    print(json.dumps({k: v for k, v in s.items() if k != "by_repo"}), s["by_repo"])
