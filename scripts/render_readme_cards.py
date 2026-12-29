"""Gera os cards SVG animados do README do perfil.

Uso:
    python scripts/render_readme_cards.py            # dados reais (precisa GITHUB_TOKEN)
    python scripts/render_readme_cards.py --demo     # dados de exemplo, sem internet
    STATIC=1 python scripts/render_readme_cards.py   # sem animação (quadro final, p/ print)
"""
import base64
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cards"
FONTS = ROOT / "fonts"
STATIC = os.environ.get("STATIC") == "1"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

# Paleta (azul)
BG, PANEL, LINE = "#0b1220", "#111a2e", "#1e2a44"
TEXT, MUTED = "#e6edf7", "#8b9bb8"
ACCENT, ACCENT2 = "#3b82f6", "#60a5fa"
HEAT = ["#162036", "#1e3a6e", "#2563eb", "#3b82f6", "#93c5fd"]


# ---------------------------------------------------------------- dados
def fetch_data(user):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("Defina GITHUB_TOKEN (ou rode com --demo).")
    query = """
    query($login:String!){ user(login:$login){
      repositories(ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, first:100){
        totalCount
        nodes{ stargazerCount
          languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } } }
      contributionsCollection{ contributionCalendar{ totalContributions
        weeks{ contributionDays{ date contributionCount } } } } } }"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        sys.exit(f"Erro da API: {payload['errors']}")
    u = payload["data"]["user"]
    repos = u["repositories"]
    langs = {}
    for repo in repos["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            langs.setdefault(n, [0, e["node"]["color"] or ACCENT])
            langs[n][0] += e["size"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    return {
        "repos": repos["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos["nodes"]),
        "total": cal["totalContributions"],
        "days": days,
        "langs": langs,
    }


def demo_data():
    import random
    random.seed(7)
    today = dt.date.today()
    days = [((today - dt.timedelta(days=i)).isoformat(), random.choice([0, 0, 1, 2, 3, 5, 8]))
            for i in range(364, -1, -1)]
    return {
        "repos": 18, "stars": 24, "total": sum(c for _, c in days), "days": days,
        "langs": {"C#": [52000, "#178600"], "Python": [41000, "#3572A5"], "TypeScript": [30000, "#3178c6"],
                  "JavaScript": [18000, "#f1e05a"], "SQL": [9000, "#e38c00"], "HTML": [6000, "#e34c26"]},
    }


def streak(days):
    counts = [c for _, c in days]
    if counts and counts[-1] == 0:  # hoje ainda sem commit não quebra a sequência
        counts = counts[:-1]
    s = 0
    for c in reversed(counts):
        if c == 0:
            break
        s += 1
    return s


# ---------------------------------------------------------------- SVG base
def font_css():
    """Embute fontes de fonts/*.woff2 (opcional). Sem arquivos, usa fontes do sistema."""
    rules = []
    for fam, file in (("Display", "display.woff2"), ("Body", "body.woff2")):
        p = FONTS / file
        if p.exists():
            b64 = base64.b64encode(p.read_bytes()).decode()
            rules.append(f"@font-face{{font-family:'{fam}';src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
    return "".join(rules)


def svg(w, h, body, extra_css=""):
    anim = "" if STATIC else """
      @keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
      @keyframes blink{50%{opacity:0}}
      .r{opacity:0;animation:rise .7s cubic-bezier(.2,.7,.2,1) forwards}
      .cur{animation:blink 1s steps(1) infinite}
      @media (prefers-reduced-motion:reduce){.r{animation:none;opacity:1}.cur{animation:none}}"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<style>{font_css()}
  .d{{font-family:'Display','Segoe UI',system-ui,sans-serif}}
  .b{{font-family:'Body','Segoe UI',system-ui,sans-serif}}
  .m{{font-family:'JetBrains Mono',Consolas,monospace}}{anim}{extra_css}
</style>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="{BG}" stroke="{LINE}"/>
{body}
</svg>"""


def delay(s):
    return "" if STATIC else f' style="animation-delay:{s:.2f}s"'


def count_up(x, y, value, start, cls, size, fill, anchor="start", frames=18, dur=1.2):
    """CSS não muda texto: troca 18 <text> visíveis em sequência via SMIL <set>."""
    attrs = f'x="{x}" y="{y}" class="{cls}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="700"'
    if STATIC:
        return f'<text {attrs}>{value:,}</text>'.replace(",", ".")
    step = dur / frames
    out = []
    for i in range(frames):
        t = (i + 1) / frames
        v = round(value * (1 - (1 - t) ** 3))  # ease-out
        begin = start + i * step
        last = i == frames - 1
        sets = f'<set attributeName="visibility" to="visible" begin="{begin:.3f}s"' + (
            ' fill="freeze"/>' if last else f' dur="{step:.3f}s"/>')
        out.append(f'<text {attrs} visibility="hidden">{f"{v:,}".replace(",", ".")}{sets}</text>')
    return "\n".join(out)


# ---------------------------------------------------------------- cards
def header_card():
    w, h = 860, 200
    name, role = escape(CFG["name"]), escape(CFG["role"])
    tag, loc = escape(CFG["tagline"]), escape(CFG["location"])
    type_w = 9.6 * len(CFG["tagline"]) + 4
    typing = "" if STATIC else (
        f'<animate attributeName="width" from="0" to="{type_w:.0f}" begin="1.1s" dur="1.6s" '
        f'fill="freeze" calcMode="discrete" values="{";".join(str(round(type_w*i/len(CFG["tagline"]))) for i in range(len(CFG["tagline"])+1))}"/>')
    clip_w = type_w if STATIC else 0
    cursor_x = 48 + type_w
    body = f"""
<defs>
  <linearGradient id="g" x1="0" x2="1">
    <stop offset="0" stop-color="{ACCENT}"/><stop offset=".5" stop-color="#a5c8ff"/><stop offset="1" stop-color="{ACCENT}"/>
    {"" if STATIC else '<animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0" dur="6s" repeatCount="indefinite"/>'}
  </linearGradient>
  <linearGradient id="g2" gradientUnits="userSpaceOnUse" x1="0" x2="{w}" spreadMethod="reflect">
    <stop offset="0" stop-color="{ACCENT}"/><stop offset="1" stop-color="#a5c8ff"/>
  </linearGradient>
  <clipPath id="type"><rect x="46" y="128" height="30" width="{clip_w:.0f}">{typing}</rect></clipPath>
</defs>
<g class="r"{delay(0)}><text x="48" y="58" class="m" font-size="14" fill="{MUTED}">~/{escape(CFG['github_user'])} $ whoami</text></g>
<g class="r"{delay(.25)}><text x="46" y="108" class="d" font-size="46" font-weight="700" fill="url(#g)">{name}</text></g>
<g class="r"{delay(.55)}><text x="{w-48}" y="58" class="b" font-size="14" fill="{MUTED}" text-anchor="end">{loc}</text></g>
<g class="r"{delay(.7)}><text x="{w-48}" y="108" class="b" font-size="18" fill="{TEXT}" text-anchor="end">{role}</text></g>
<text x="48" y="150" class="m" font-size="16" fill="{ACCENT2}" clip-path="url(#type)">{tag}</text>
<rect class="cur" x="{cursor_x:.0f}" y="135" width="9" height="19" fill="{ACCENT2}" opacity=".8"/>
<rect x="48" y="172" width="{w-96}" height="2" rx="1" fill="url(#g2)" opacity=".35">
  {"" if STATIC else f'<animate attributeName="width" from="0" to="{w-96}" begin=".4s" dur="1.4s" fill="freeze"/>'}
</rect>"""
    return svg(w, h, body)


def stats_card(d):
    w, h = 860, 140
    tiles = [("contribuições em 1 ano", d["total"]), ("repositórios públicos", d["repos"]),
             ("dias seguidos", streak(d["days"])), ("estrelas", d["stars"])]
    tw = (w - 48 * 2 - 16 * 3) / 4
    body = []
    for i, (label, val) in enumerate(tiles):
        x = 48 + i * (tw + 16)
        t0 = 0.2 + i * 0.18
        body.append(f'<g class="r"{delay(t0)}><rect x="{x:.0f}" y="24" width="{tw:.0f}" height="92" rx="10" fill="{PANEL}" stroke="{LINE}"/>'
                    f'<text x="{x+18:.0f}" y="98" class="b" font-size="13" fill="{MUTED}">{label}</text></g>')
        body.append(count_up(round(x + 18), 72, val, t0 + 0.3, "d", 34, TEXT))
    return svg(w, h, "\n".join(body))


def languages_card(d):
    w, h = 420, 260
    langs = sorted(d["langs"].items(), key=lambda kv: -kv[1][0])[:6]
    total = sum(v[0] for _, v in langs) or 1
    body = [f'<g class="r"{delay(0)}><text x="28" y="40" class="d" font-size="18" font-weight="700" fill="{TEXT}">Linguagens</text></g>']
    maxw = w - 28 - 150 - 60
    top = max(v[0] for _, v in langs) if langs else 1
    for i, (name, (size, color)) in enumerate(langs):
        y = 72 + i * 30
        bw = max(4, maxw * size / top)
        pct = 100 * size / total
        t = 0.3 + i * 0.12
        anim = "" if STATIC else f'<animate attributeName="width" from="0" to="{bw:.0f}" begin="{t:.2f}s" dur=".9s" fill="freeze" calcMode="spline" keySplines=".2 .7 .2 1" keyTimes="0;1"/>'
        body.append(
            f'<g class="r"{delay(t)}><text x="28" y="{y+12}" class="b" font-size="13" fill="{TEXT}">{escape(name)}</text>'
            f'<text x="{w-28}" y="{y+12}" class="m" font-size="12" fill="{MUTED}" text-anchor="end">{pct:.1f}%</text></g>'
            f'<rect x="130" y="{y+1}" height="14" rx="4" fill="{LINE}" width="{maxw:.0f}"/>'
            f'<rect x="130" y="{y+1}" height="14" rx="4" fill="{color}" width="{bw if STATIC else 0:.0f}">{anim}</rect>')
    return svg(w, h, "\n".join(body))


def activity_card(d):
    w, h = 420, 260
    days = d["days"][-7 * 22:]
    cols = [days[i:i + 7] for i in range(0, len(days), 7)]
    peak = max((c for _, c in days), default=1) or 1
    cell, gap, x0, y0 = 13, 4, 28, 62
    body = [f'<g class="r"{delay(0)}><text x="28" y="40" class="d" font-size="18" font-weight="700" fill="{TEXT}">Atividade</text>'
            f'<text x="{w-28}" y="40" class="b" font-size="12" fill="{MUTED}" text-anchor="end">últimas 22 semanas</text></g>']
    for ci, col in enumerate(cols):
        for ri, (_, c) in enumerate(col):
            lvl = 0 if c == 0 else min(4, 1 + int(3 * c / peak))
            body.append(f'<rect class="r"{delay(0.2 + ci * 0.05)} x="{x0 + ci*(cell+gap)}" y="{y0 + ri*(cell+gap)}" '
                        f'width="{cell}" height="{cell}" rx="3" fill="{HEAT[lvl]}"/>')
    ly = y0 + 7 * (cell + gap) + 20
    body.append(f'<g class="r"{delay(1.4)}><text x="28" y="{ly+10}" class="b" font-size="11" fill="{MUTED}">menos</text>'
                + "".join(f'<rect x="{70+i*16}" y="{ly}" width="12" height="12" rx="3" fill="{c}"/>' for i, c in enumerate(HEAT))
                + f'<text x="{70+5*16+4}" y="{ly+10}" class="b" font-size="11" fill="{MUTED}">mais</text></g>')
    return svg(w, h, "\n".join(body))


def link_card(title, sub, icon, i):
    w, h = 280, 96
    body = f"""<g class="r"{delay(0.1 + i*0.15)}>
<circle cx="44" cy="48" r="20" fill="{PANEL}" stroke="{LINE}"/>
<text x="44" y="54" class="m" font-size="16" fill="{ACCENT2}" text-anchor="middle">{icon}</text>
<text x="78" y="44" class="d" font-size="17" font-weight="700" fill="{TEXT}">{title}</text>
<text x="78" y="64" class="b" font-size="12" fill="{MUTED}">{sub}</text>
<text x="{w-24}" y="53" class="b" font-size="18" fill="{ACCENT}" text-anchor="end">→</text></g>"""
    return svg(w, h, body)


def main():
    d = demo_data() if "--demo" in sys.argv else fetch_data(CFG["github_user"])
    OUT.mkdir(exist_ok=True)
    files = {
        "header.svg": header_card(),
        "stats.svg": stats_card(d),
        "languages.svg": languages_card(d),
        "activity.svg": activity_card(d),
        "link-projetos.svg": link_card("Projetos", "repositórios no GitHub", "&lt;/&gt;", 0),
        "link-linkedin.svg": link_card("https://www.linkedin.com/in/arthur-lemmermeier-porcher-8692112b8/", "experiência e contato", "in", 1),
        "link-contato.svg": link_card("E-mail", "manda uma mensagem", "byarthurp@gmail.com", 2),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
    print(f"{len(files)} cards gerados em {OUT}")


if __name__ == "__main__":
    main()
