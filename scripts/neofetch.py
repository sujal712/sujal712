"""Render a neofetch-style profile card (dark + light SVG) from live GitHub data.

Run by .github/workflows/neofetch.yml. Needs GITHUB_TOKEN in the environment.
Standard library only.
"""
import datetime as dt
import json
import os
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "sujal712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")


def api(url, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "neofetch-card",
                 "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search_count(q):
    url = "https://api.github.com/search/issues?per_page=1&q=" + urllib.parse.quote(q)
    return api(url)["total_count"]


def stats():
    q = """query($u:String!){ user(login:$u){ createdAt followers{totalCount}
      repositories(ownerAffiliations:OWNER, first:100){ totalCount nodes{ stargazerCount isFork } }
      forks: repositories(ownerAffiliations:OWNER, isFork:true){ totalCount }
      repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST]){ totalCount }
      contributionsCollection{ totalCommitContributions restrictedContributionsCount } } }"""
    u = api("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})["data"]["user"]
    repos = u["repositories"]["nodes"]
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    age = dt.datetime.now(dt.timezone.utc) - created
    years, days = divmod(age.days, 365)
    return {
        "uptime": f"{years} years, {days} days" if years else f"{days} days",
        "repos": u["repositories"]["totalCount"],
        "forks": u["forks"]["totalCount"],
        "contrib": u["repositoriesContributedTo"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos if not r["isFork"]),
        "followers": u["followers"]["totalCount"],
        "commits": u["contributionsCollection"]["totalCommitContributions"]
                   + u["contributionsCollection"]["restrictedContributionsCount"],
        "merged": search_count(f"author:{USER} is:pr is:merged"),
        "open": search_count(f"author:{USER} is:pr is:open"),
    }


# Top-down quadcopter, 40 columns wide.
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

      sujal712 :: UB Aerospace + ME
""".strip("\n").split("\n")


def rows(s):
    W = 56  # dotted key/value width
    def kv(k, v):
        dots = "." * max(2, W - len(k) - len(str(v)) - 2)
        return ("kv", k, dots, str(v))
    def hdr(t):
        return ("hdr", t + " " + "-" * max(0, W - len(t) - 1))
    return [
        ("title", f"sujal@{USER}"),
        hdr("-"),
        kv("OS", "Windows 10, Linux, NuttX (PX4)"),
        kv("Uptime", s["uptime"]),
        kv("Host", "University at Buffalo"),
        kv("Kernel", "B.S. Aerospace + Mechanical Eng, '29"),
        kv("Modules", "Robotics minor"),
        kv("IDE", "VS Code, Fusion 360, KiCad 10"),
        ("blank",),
        kv("Languages.Code", "Python, Rust, C/C++, TypeScript"),
        kv("Languages.Silicon", "ESP32, Arduino, RPi, Pixhawk"),
        kv("Languages.Fab", "SLA, SLS, FDM, laser cut"),
        ("blank",),
        kv("Missions", "A3M eVTOL lead, URC rover science"),
        kv("Swarm", "Crazyflie shape flight + knot tying"),
        kv("Trophies", "Best Hardware Hack '25, StarkHacks '26"),
        ("blank",),
        hdr("- Contact"),
        kv("LinkedIn", "sujal-dharne"),
        kv("Web", "acsu.buffalo.edu/~sujalsan"),
        ("blank",),
        hdr("- GitHub Stats"),
        ("kv2", "Repos", f"{s['repos']}", "Contributed", f"{s['contrib']}"),
        ("kv2", "Merged PRs", f"{s['merged']}", "Open PRs", f"{s['open']}"),
        ("kv2", "Commits (1y)", f"{s['commits']}", "Forks hacked", f"{s['forks']}"),
    ]


PALETTES = {
    "dark": dict(bg="#0d1117", fg="#c9d1d9", key="#ffa657", val="#a5d6ff", dot="#616e7f",
                 title="#7ee787", art="#58a6ff", border="#30363d"),
    "light": dict(bg="#f6f8fa", fg="#24292f", key="#953800", val="#0a3069", dot="#8c959f",
                  title="#116329", art="#0969da", border="#d0d7de"),
}


def svg(s, p):
    lh, x_art, x_txt, y0 = 20, 20, 410, 34
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="985" height="600" '
           f'font-family="ConsolasFallback,Consolas,Menlo,monospace" font-size="15px">',
           f'<style>@font-face{{font-family:ConsolasFallback;src:local("Consolas")}}'
           f'.k{{fill:{p["key"]}}}.v{{fill:{p["val"]}}}.d{{fill:{p["dot"]}}}'
           f'.c{{animation:b 1.1s steps(1) infinite}}@keyframes b{{50%{{opacity:0}}}}</style>',
           f'<rect width="985" height="600" rx="14" fill="{p["bg"]}" stroke="{p["border"]}"/>']
    # window dots
    for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        out.append(f'<circle cx="{22 + i * 18}" cy="16" r="5" fill="{c}"/>')
    out.append(f'<text x="492" y="20" text-anchor="middle" fill="{p["dot"]}" font-size="12px">'
               f'sujal@{USER}: ~ $ neofetch --drone</text>')
    art_y = y0 + 60
    out.append(f'<text x="{x_art}" y="{art_y}" fill="{p["art"]}" xml:space="preserve">')
    for i, line in enumerate(ART):
        out.append(f'<tspan x="{x_art}" y="{art_y + i * lh}">{escape(line)}</tspan>')
    out.append("</text>")
    out.append(f'<text x="{x_txt}" y="{y0}" fill="{p["fg"]}" xml:space="preserve">')
    y = y0
    for r in rows(s):
        y += lh
        kind = r[0]
        if kind == "title":
            out.append(f'<tspan x="{x_txt}" y="{y}" fill="{p["title"]}" font-weight="bold">{escape(r[1])}</tspan>')
        elif kind == "hdr":
            out.append(f'<tspan x="{x_txt}" y="{y}">{escape(r[1])}</tspan>')
        elif kind == "kv":
            _, k, d, v = r
            out.append(f'<tspan x="{x_txt}" y="{y}">. </tspan><tspan class="k">{escape(k)}</tspan>'
                       f'<tspan>:</tspan><tspan class="d"> {d} </tspan><tspan class="v">{escape(v)}</tspan>')
        elif kind == "kv2":
            _, k1, v1, k2, v2 = r
            left = f"{k1}:"
            d1 = "." * max(2, 22 - len(left) - len(v1))
            d2 = "." * max(2, 30 - len(k2) - 1 - len(v2))
            out.append(f'<tspan x="{x_txt}" y="{y}">. </tspan><tspan class="k">{escape(k1)}</tspan><tspan>:</tspan>'
                       f'<tspan class="d"> {d1} </tspan><tspan class="v">{v1}</tspan><tspan> | </tspan>'
                       f'<tspan class="k">{escape(k2)}</tspan><tspan>:</tspan><tspan class="d"> {d2} </tspan>'
                       f'<tspan class="v">{v2}</tspan>')
    y += lh * 1.5
    out.append(f'<tspan x="{x_txt}" y="{y}" fill="{p["title"]}">sujal@{USER}:~$ </tspan>'
               f'<tspan class="c" fill="{p["fg"]}">█</tspan>')
    out.append("</text></svg>")
    return "\n".join(out)


if __name__ == "__main__":
    s = stats()
    for name, pal in PALETTES.items():
        with open(f"neofetch-{name}.svg", "w", encoding="utf-8", newline="\n") as f:
            f.write(svg(s, pal))
    print(json.dumps(s))
