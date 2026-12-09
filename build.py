#!/usr/bin/env python3
"""Build the static site into dist/ from content/*.yaml and templates/*.html.

    python3 build.py            # build
    python3 build.py --serve    # build, then serve dist/ on http://127.0.0.1:8000

Needs Jinja2, PyYAML and Markdown (requirements.txt); Netlify installs them automatically.
"""
import datetime as dt
import html
import json
import math
import re
import shutil
import sys
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
ME = "Chen Jin"


def md_inline(text):
    """Inline Markdown to HTML without the wrapping <p>."""
    out = markdown.markdown(str(text).strip())
    return Markup(re.sub(r"^<p>(.*)</p>$", r"\1", out, flags=re.S))


def ym_to_year(ym):
    """'2025-08' -> 2025.625 (mid-month)."""
    y, m = (int(v) for v in str(ym).split("-")[:2])
    return y + (m - 0.5) / 12


def load():
    site = yaml.safe_load((ROOT / "content/site.yaml").read_text(encoding="utf-8"))
    pubs = yaml.safe_load((ROOT / "content/publications.yaml").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in pubs}
    for p in pubs:
        p["year"] = str(p["date"])[:4]
        p["venue_full"] = p["venue"] + (f" · {p['note']}" if p.get("note") else "")
        p["url"] = p["links"].get("paper") or next(iter(p["links"].values()), None)
    # resolve programme-item links that point at a publication
    for prog in site["programmes"]:
        for item in prog["items"]:
            for link in item.get("links", []):
                if "pub" in link:
                    p = by_id[link["pub"]]
                    link.setdefault("url", p["url"])
                    link.setdefault("venue", p["venue_full"])
    return site, pubs


# ── research map ────────────────────────────────────────────────────────────
# piecewise-linear time axis: recent years get more room
AXIS = [(2015.0, 150), (2019.0, 228), (2022.0, 300), (2024.0, 392), (2025.0, 492), (2026.0, 600), (2027.0, 708)]
TIER_R = {"L": 8.5, "M": 6.0, "S": 4.2}
TIER_ROLE = {"L": "First or lead author", "M": "Second, last or co-first author", "S": "Co-author"}
LANE_GAP, TOP = 54, 34


def x_of(year):
    for (y0, x0), (y1, x1) in zip(AXIS, AXIS[1:]):
        if year <= y1:
            return x0 + (max(year, y0) - y0) / (y1 - y0) * (x1 - x0)
    return AXIS[-1][1]


def smooth_path(pts):
    """S-curves with flat tangents at every point, so the path never overshoots a lane."""
    if len(pts) < 2:
        return ""
    d = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        h = (x1 - x0) / 2
        d.append(f"C{x0 + h:.1f},{y0:.1f} {x1 - h:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
    return " ".join(d)


def build_map(site, pubs):
    progs = site["programmes"]
    lanes = {p["id"]: i for i, p in enumerate(progs)}      # 0 = top lane
    colour = {p["id"]: p["colour"] for p in progs}
    lane_y = {pid: TOP + i * LANE_GAP for pid, i in lanes.items()}
    axis_y = TOP + (len(progs) - 1) * LANE_GAP + 34
    W, H = 720, axis_y + 58

    dots = []
    for p in pubs:
        if p.get("map", True) is False:
            continue
        dots.append(dict(id=p["id"], lane=p["lane"], year=ym_to_year(p["date"]), tier=p["tier"],
                         label=p.get("map_label", p["short"]), label_pos=p.get("map_label_pos", "below"),
                         title=p["title"], venue=p["venue_full"], url=p["url"],
                         href=f"/publications/#{p['id']}"))
    for prog in progs:
        for item in prog["items"]:
            m = item.get("map")
            if m:
                dots.append(dict(id=item["id"], lane=prog["id"], year=float(m["date"]), tier=m["tier"],
                                 label=m["label"], title=item["title"], venue=m.get("venue", ""), url=None,
                                 href=f"#{item['id']}"))
    dots.sort(key=lambda d: d["year"])

    # nudge dots that would overlap a neighbour in the same lane
    last = {}
    for d in dots:
        d["x"], d["y"], d["r"] = x_of(d["year"]), lane_y[d["lane"]], TIER_R[d["tier"]]
        prev = last.get(d["lane"])
        if prev and d["x"] - prev["x"] < prev["r"] + d["r"] + 3:
            d["y"] = prev["y"] + (11 if prev["y"] <= lane_y[d["lane"]] else -11)
        last[d["lane"]] = d

    out = [f'<svg class="journey-svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="journey-title journey-desc" xmlns="http://www.w3.org/2000/svg">',
           '<title id="journey-title">Research journey, 2015 to 2026</title>',
           '<desc id="journey-desc">My papers and projects over time, one lane per research programme: from computer vision '
           'in my PhD and at UCL, to generative and multimodal models, LLM reasoning and inference-time compute, and '
           'self-improving scientific agents at AstraZeneca.</desc>']
    # eras
    for e in site["journey"]["eras"]:
        x0, x1 = x_of(e["from"]), x_of(e["to"])
        out.append(f'<g class="era"><rect x="{x0:.1f}" y="{axis_y + 24}" width="{x1 - x0:.1f}" height="22" rx="4"/>'
                   f'<text x="{(x0 + x1) / 2:.1f}" y="{axis_y + 39}">{html.escape(e["label"])}</text></g>')
    # lanes
    for prog in progs:
        y = lane_y[prog["id"]]
        out.append(f'<g class="lane"><line x1="150" x2="708" y1="{y}" y2="{y}"/>'
                   f'<circle cx="12" cy="{y}" r="4" fill="{prog["colour"]}"/>'
                   f'<text x="22" y="{y + 4}">{html.escape(prog["lane"])}</text></g>')
    # axis
    out.append(f'<g class="axis"><line x1="150" x2="708" y1="{axis_y}" y2="{axis_y}"/>')
    for yr in [2016, 2018, 2020, 2022, 2024, 2025, 2026]:
        x = x_of(yr + 0.5) if yr >= 2024 else x_of(yr)
        lab = str(yr)
        out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{axis_y}" y2="{axis_y + 4}"/><text x="{x:.1f}" y="{axis_y + 16}">{lab}</text>')
    out.append('</g>')
    # trajectory through first-author work
    lead = [(d["x"], d["y"]) for d in dots if d["tier"] == "L"]
    out.append(f'<path class="trajectory" d="{smooth_path(lead)}" pathLength="1"/>')
    # dots
    for i, d in enumerate(dots):
        tip = {"t": d["title"], "v": d["venue"], "r": TIER_ROLE[d["tier"]]}
        if (ROOT / f"static/img/work/{d['id']}.jpg").exists():   # featured figure, shown in the hover card
            tip["i"] = f"/img/work/{d['id']}.jpg"
        tip = json.dumps(tip)
        cls = "dot" + (" dot-lead" if d["tier"] == "L" else "") + (" dot-future" if d["id"] == "dime" else "")
        out.append(f'<a class="{cls}" href="{d["href"]}" data-tip="{html.escape(tip)}" style="--i:{i}">'
                   f'<title>{html.escape(d["label"])}: {html.escape(d["title"])} ({html.escape(d["venue"])})</title>'
                   f'<circle cx="{d["x"]:.1f}" cy="{d["y"]:.1f}" r="{d["r"]}" fill="{colour[d["lane"]]}"/></a>')
    # labels: first-author work gets name + venue; second/last-author work a small name
    for d in dots:
        if d["tier"] == "M":
            above = d.get("label_pos") == "above"
            ly = d["y"] - d["r"] - 6 if above else d["y"] + d["r"] + 12
            out.append(f'<text class="dot-label-m" text-anchor="middle" x="{d['x']:.1f}" y="{ly:.1f}">{html.escape(d['label'])}</text>')
            continue
        if d["tier"] != "L":
            continue
        anchor, lx, ly = "middle", d["x"], d["y"] - d["r"] - 17
        if d["label"].startswith("Learning to"):
            anchor, lx, ly = "start", d["x"] + d["r"] + 6, d["y"] - 2
        if d["x"] > 680:
            anchor, lx = "end", d["x"] + d["r"]
        out.append(f'<text class="dot-label" text-anchor="{anchor}" x="{lx:.1f}" y="{ly:.1f}">{html.escape(d["label"])}'
                   f'<tspan class="dot-venue" x="{lx:.1f}" dy="12">{html.escape(d["venue"])}</tspan></text>')
    out.append("</svg>")
    return Markup("\n".join(out))


# ── pages ───────────────────────────────────────────────────────────────────
def author_html(p):
    eq = set(p.get("equal", []))
    parts = []
    for a in p["authors"]:
        s = html.escape(a) + ("*" if a in eq else "")
        parts.append(f"<strong>{s}</strong>" if a == ME else s)
    return Markup(", ".join(parts))


def main():
    site, pubs = load()
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["md"] = md_inline
    env.filters["authors"] = author_html
    today = dt.date.today()
    common = dict(site=site, profile=site["profile"], seo=site["seo"], year=today.year)

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "static", DIST)

    def write(path, template, **ctx):
        f = DIST / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(env.get_template(template).render(**common, **ctx), encoding="utf-8")

    person = {
        "@context": "https://schema.org", "@type": "Person", "name": site["profile"]["name"],
        "jobTitle": site["profile"]["role"], "url": site["seo"]["url"],
        "worksFor": {"@type": "Organization", "name": site["profile"]["org"]},
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": "Heriot-Watt University"},
                     {"@type": "CollegeOrUniversity", "name": "University College London"}],
        "sameAs": [l["url"] for l in site["profile"]["links"] if l["url"].startswith("http")],
        "knowsAbout": ["self-improving AI agents", "inference-time compute", "LLM reasoning",
                       "diffusion models", "multimodal models", "computer vision", "AI for science"],
    }
    write("index.html", "index.html", journey_svg=build_map(site, pubs),
          person_ld=Markup(json.dumps(person, ensure_ascii=False)), page="home")

    years = []
    for p in sorted(pubs, key=lambda p: str(p["date"]), reverse=True):
        if not years or years[-1][0] != p["year"]:
            years.append((p["year"], []))
        years[-1][1].append(p)
    write("publications/index.html", "publications.html", years=years, count=len(pubs), page="publications")

    for note in sorted((ROOT / "content/notes").glob("*.md")):
        raw = note.read_text(encoding="utf-8")
        _, fm, body = raw.split("---", 2)
        meta = yaml.safe_load(fm)
        write(f"notes/{note.stem}/index.html", "note.html", note=meta,
              body=Markup(markdown.markdown(body, extensions=["extra"])), page="note")

    write("404.html", "404.html", page="404")

    urls = ["/", "/publications/"] + [f"/notes/{n.stem}/" for n in (ROOT / "content/notes").glob("*.md")]
    base = site["seo"]["url"].rstrip("/")
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{base}{u}</loc><lastmod>{today.isoformat()}</lastmod></url>\n" for u in urls)
        + "</urlset>\n", encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    print(f"built {sum(1 for _ in DIST.rglob('*') if _.is_file())} files into {DIST.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
    if "--serve" in sys.argv:
        import functools
        import http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST))
        print("serving http://127.0.0.1:8000")
        http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler).serve_forever()
