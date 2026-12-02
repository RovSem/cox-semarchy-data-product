#!/usr/bin/env python3
"""Build the Contact360 image library: text-only brand marks (logo, avatar, cover, favicon - no Cox logo is
drawn) and one consistent icon family (white glyphs on Cox-blue rounded badges, 48x48 SVG, flat fills only -
SVG gradients render black in the platform; no '&' in SVG text).

Referenced from the model as images://Contact360/<name>-v1.svg. Bump V (and the generator's V) on any image
change, re-run, then re-import Contact360.zip on the platform.
"""
import os, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = "Contact360"
OUT = os.path.join(HERE, LIB)
V = "v1"
W = 'fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"'
WF = 'fill="#ffffff"'

# Cox Automotive palette + status colours
BLUE, NAVY, LIGHT = "#0072CE", "#0B2341", "#00AEEF"
GREEN, AMBER, RED, GREY = "#2E7D32", "#E08A00", "#C62828", "#78909C"
FONT = "Inter, Segoe UI, Helvetica, Arial, sans-serif"

def badge(color, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">\n'
            f'  <rect width="48" height="48" rx="11" fill="{color}"/>\n{body}\n</svg>\n')

PERSON = f'<circle cx="24" cy="17" r="6.5" {W}/><path d="M11 38c1.5-7 6.5-11 13-11s11.5 4 13 11" {W}/>'
PEOPLE = (f'<circle cx="18" cy="18" r="5.5" {W}/><path d="M7 37c1.2-6 5.5-9.5 11-9.5s9.8 3.5 11 9.5" {W}/>'
          f'<circle cx="32" cy="16" r="4.5" {W}/><path d="M30 26c4.5 0 8.6 3 9.8 8.5" {W}/>')
DOC = (f'<path d="M14 9h14l7 7v23H14Z" {W}/><path d="M28 9v7h7" {W}/>'
       f'<path d="M19 24h11M19 30h7" {W}/>')
PEN = f'<path d="M18 36l-6 2 2-6 16-16 4 4Z" {W}/><path d="M27 19l4 4" {W}/><path d="M24 38h14" {W}/>'
C360 = (f'<text x="24" y="30" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="800" '
        f'fill="#ffffff">C360</text>')

ICONS = {
    # ---- brand (text only) ----
    "avatar":   (BLUE, C360),
    "favicon":  (BLUE, C360),
    # ---- entities and status variants ----
    "ent-contact":          (BLUE, PERSON),
    "ent-contact-inactive": (GREY, PERSON),
    "ent-contract":         (NAVY, DOC),
    "ent-contract-ok":      (GREEN, DOC),
    "ent-contract-amber":   (AMBER, DOC),
    "ent-contract-red":     (RED, DOC),
    # ---- navigation ----
    "nav-contacts":  (BLUE, PEOPLE),
    "nav-signer":    (RED, PEN),
    "nav-quality":   (LIGHT, f'<path d="M24 8 37 13v10c0 8-5.6 14-13 17-7.4-3-13-9-13-17V13Z" {W}/>'
                             f'<path d="M18 24l4.5 4.5L31 20" {W}/>'),
    "nav-steward":   (AMBER, f'<rect x="13" y="11" width="22" height="27" rx="3" {W}/>'
                             f'<path d="M19 11h10v5H19Z" {W}/><path d="M18 26l4 4 8-8" {W}/>'),
    "nav-matching":  (AMBER, f'<circle cx="17" cy="20" r="7" {W}/><circle cx="31" cy="20" r="7" {W}/>'
                             f'<path d="M14 34h20M24 30v8" {W}/>'),
    "nav-errors":    (RED, f'<path d="M24 10 40 38H8Z" {W}/><path d="M24 20v8" {W} stroke-width="3.4"/>'
                           f'<circle cx="24" cy="33" r="1.9" {WF}/>'),
    "nav-admin":     (NAVY, f'<circle cx="24" cy="24" r="7" {W}/><circle cx="24" cy="24" r="2.4" {WF}/>'
                            f'<path d="M24 9v5M24 34v5M9 24h5M34 24h5M13.4 13.4l3.5 3.5M31.1 31.1l3.5 3.5M13.4 34.6l3.5-3.5M31.1 16.9l3.5-3.5" {W}/>'),
    "nav-import":    (NAVY, f'<path d="M24 10v16M18 20l6 6 6-6" {W}/><path d="M11 30v6a2 2 0 0 0 2 2h22a2 2 0 0 0 2-2v-6" {W}/>'),
    "nav-search":    (BLUE, f'<circle cx="21" cy="21" r="9.5" {W}/><path d="M28.5 28.5 38 38" {W} stroke-width="4.4"/>'),
    "nav-tasks":     (BLUE, f'<path d="M10 26h9l2 4h6l2-4h9" {W}/><path d="M10 26v8a2 2 0 0 0 2 2h24a2 2 0 0 0 2-2v-8" {W}/>'
                            f'<path d="M14 26l3-14h14l3 14" {W}/>'),
    # ---- filtered views ----
    "view-atrisk":    (RED, f'<path d="M24 10 40 38H8Z" {W}/><path d="M24 20v8" {W} stroke-width="3.4"/>'
                            f'<circle cx="24" cy="33" r="1.9" {WF}/>'),
    "view-inactive":  (GREY, PERSON + f'<path d="M9 9l30 30" {W}/>'),
    "view-duplicate": (AMBER, f'<circle cx="19" cy="18" r="5.5" {W}/><path d="M9 36c1-5.5 5-9 10-9" {W}/>'
                              f'<circle cx="30" cy="22" r="5.5" {W}/><path d="M20 40c1-5.5 5-9 10-9s9 3.5 10 9" {W}/>'),
    "view-pending":   (AMBER, f'<circle cx="24" cy="24" r="13" {W}/><path d="M24 16v8l6 4" {W}/>'),
    "view-nosfdc":    (LIGHT, f'<path d="M14 32a8 8 0 0 1 1-16 10 10 0 0 1 19 2 7 7 0 0 1 0 14Z" {W}/>'
                              f'<path d="M20 22l8 8M28 22l-8 8" {W}/>'),
    "view-noemail":   (LIGHT, f'<rect x="9" y="14" width="30" height="20" rx="3" {W}/><path d="M9 16l15 10 15-10" {W}/>'
                              f'<path d="M8 40 40 8" {W}/>'),
}

LOGO = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 64" width="420" height="64">
  <text x="4" y="42" font-family="{FONT}" font-size="26" font-weight="700" fill="{NAVY}">Cox Automotive</text>
  <rect x="210" y="16" width="2" height="32" fill="{LIGHT}"/>
  <text x="226" y="42" font-family="{FONT}" font-size="26" font-weight="700" fill="{BLUE}">Contact360</text>
</svg>
'''

COVER = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 400" width="1200" height="400">
  <rect width="1200" height="400" fill="{NAVY}"/>
  <rect y="372" width="1200" height="28" fill="{BLUE}"/>
  <rect y="364" width="1200" height="8" fill="{LIGHT}"/>
  <circle cx="1040" cy="170" r="190" fill="{BLUE}" opacity="0.35"/>
  <circle cx="1100" cy="120" r="110" fill="{LIGHT}" opacity="0.25"/>
  <text x="80" y="170" font-family="{FONT}" font-size="34" font-weight="600" fill="#BFD9F2">Cox Automotive</text>
  <text x="80" y="250" font-family="{FONT}" font-size="86" font-weight="800" fill="#ffffff">Contact<tspan fill="{LIGHT}">360</tspan></text>
  <text x="80" y="305" font-family="{FONT}" font-size="26" fill="#BFD9F2">One golden dealer contact across CPQ, Salesforce and Data 360</text>
</svg>
'''

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        os.remove(os.path.join(OUT, fn))
    for name, (color, body) in ICONS.items():
        with open(os.path.join(OUT, f"{name}-{V}.svg"), "w") as f:
            f.write(badge(color, body))
    for name, body in (("logo", LOGO), ("cover", COVER)):
        with open(os.path.join(OUT, f"{name}-{V}.svg"), "w") as f:
            f.write(body)
    with zipfile.ZipFile(os.path.join(HERE, f"{LIB}.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(OUT)):
            z.write(os.path.join(OUT, fn), f"{LIB}/{fn}")
    print(f"wrote {len(ICONS) + 2} images to {OUT} and {LIB}.zip")
