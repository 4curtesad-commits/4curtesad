#!/usr/bin/env python3
"""Channel avatars: the КЕВАЛ mark, redrawn as a vector, in the «Матвей строит» style. Renders SVG with Chromium."""
import base64
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.join(HERE, "..", "projects", "2026-12-19-matvey-s01e01", "assets")
# traced from the user's logo, in the pixel coordinates of the source picture
MARK = ("M338 317H347V485L459 419L491 437L390 497L513 568L541 541V430L463 351H376V317H477L573 415V553L535 592H488"
        "L347 512V568L315 551V388L273 430V541L351 617H507L475 651H339L240 553V415Z")
CX, CY = 406.5, 484
YEL, INK, RED = "#FFC81E", "#16161A", "#C1121F"


OCT = "M338 317H477L573 415V553L475 651H339L240 553V415Z"


def mark(x, y, s, pad=0, edge=0, bg="#fff", fill=RED, outline=INK):
    """The mark; pad > 0 puts it on a solid octagon badge with an outline."""
    p = lambda d, f, sw: f'<path d="{d}" fill="{f}" stroke="{f}" stroke-width="{sw}" stroke-linejoin="round"/>'
    back = p(OCT, outline, (pad + edge) * 2) + p(OCT, bg, pad * 2) if pad else ""
    return f'<g transform="translate({x} {y}) scale({s}) translate({-CX} {-CY})">{back}{p(MARK, fill, 0)}</g>'


def helmet(x, y, s, rot):
    """Matvey's orange hard hat, front view, brim at y=0."""
    return f'''<g transform="translate({x} {y}) rotate({rot}) scale({s})" stroke="{INK}" stroke-width="16" stroke-linejoin="round">
<path d="M-190 0C-190-140-110-215 0-215S190-140 190 0Z" fill="#F47B20"/>
<path d="M-150-20C-148-110-105-165-62-180C-84-130-92-80-92-20Z" fill="#FFA24D" stroke="none"/>
<path d="M-38-6V-212Q0-246 38-212V-6Z" fill="#FF8F33"/>
<path d="M-250 22Q-240-22-190-22H190Q240-22 250 22Q255 44 225 40Q0 6-225 40Q-255 44-250 22Z" fill="#E8650F"/></g>'''


def ring(r, w, n=36):
    """Hazard tape bent into a circle: n slanted black stripes."""
    def pt(rad, deg):
        return f"{540 + rad * math.cos(math.radians(deg)):.1f} {540 + rad * math.sin(math.radians(deg)):.1f}"
    k, ri, ro, sl = 360 / n, r - w / 2, r + w / 2, 5
    st = "".join(f'<path d="M{pt(ri, i * k)}L{pt(ro, i * k + sl)}L{pt(ro, i * k + sl + k / 2)}L{pt(ri, i * k + k / 2)}Z"/>'
                 for i in range(n))
    return (f'<circle cx="540" cy="540" r="{r}" fill="none" stroke="{YEL}" stroke-width="{w}"/><g fill="{INK}">{st}</g>'
            f'<circle cx="540" cy="540" r="{ri}" fill="none" stroke="{INK}" stroke-width="12"/>')


def img(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()


def variants():
    base = f'<rect width="1080" height="1080" fill="{INK}"/>' + ring(503, 62)
    yield "avatar_1_yellow", (base + f'<circle cx="540" cy="540" r="466" fill="{YEL}"/>' +
                              mark(540, 622, 1.7, pad=16, edge=11) + helmet(540, 322, 0.92, -5))
    yield "avatar_2_dark", base + mark(540, 540, 1.98, pad=18, edge=0)
    yield "avatar_3_matvey", (f'<rect width="1080" height="1080" fill="{YEL}"/>' +
                              f'<image href="{img(os.path.join(HERE, "src", "matvey_cut.png"))}" x="-250" y="70" '
                              'width="1320"/>' + mark(775, 775, 0.92, pad=22, edge=14))


def render(name, body):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080" width="1080" height="1080">{body}</svg>'
    if "data:image" not in svg:
        open(os.path.join(HERE, name + ".svg"), "w").write(svg)
    js = ("const{chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
          "const p=await b.newPage({viewport:{width:1080,height:1080}});"
          "await p.setContent('<style>body{margin:0}svg{display:block}</style>'+require('fs').readFileSync(0,'utf8'));"
          f"await p.screenshot({{path:'{HERE}/{name}.png'}});await b.close()}})()")
    subprocess.run(["node", "-e", js], input=svg.encode(), check=True)


if __name__ == "__main__":
    for n, b in variants():
        if len(sys.argv) < 2 or sys.argv[1] in n:
            render(n, b)
