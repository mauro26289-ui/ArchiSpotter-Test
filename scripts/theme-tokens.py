#!/usr/bin/env python3
"""Dark mode: turns the fixed colours of the app's stylesheets into theme variables and writes their light and dark
values to preview/assets/css/theme.css.

Each colour is mapped by the job it does, not by its value alone:
  bg  (backgrounds)  light surfaces become dark surfaces; a card stays lighter than the page, as in light mode.
  fg  (text, icons)  dark text becomes light text; accents are lightened to stay readable on dark surfaces.
  ln  (borders)      light lines become dark lines; accent lines are lightened.
Colours that already work on dark (light text, dark or accent backgrounds) keep their value and stay literal, so text
on photos, filled buttons and the dark welcome screens look the same in both themes. Rules for the welcome screens
are never touched. Shadows use --shadow-rgb, translucent cream uses --cream-rgb.

Run it once after adding colours to a stylesheet: it is idempotent (variables already in place are left alone) and
rewrites theme.css from every token in use. Hand-tuned values in TUNED win over the computed ones.
Usage: python3 scripts/theme-tokens.py [--check]   (--check: exit 1 if a stylesheet still has an unconverted colour)
"""
import math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / 'preview'
SHEETS = ['app.css', 'map.css', 'gallery.css', 'saved.css', 'food-guide.css', 'routes.css', 'splendor.css', 'dev-city.css']
SKIP_SELECTOR = re.compile(r'#splash|#auth\b|#backdrop|\.veil|\.scene|\.field|\.auth|\.brand|^\s*:root\s*$')
ROLE = [(re.compile(r'^(background|background-color|--paper|--field-bg)$'), 'bg'),
        (re.compile(r'^(color|--ink|--muted|caret-color|fill|stroke|accent-color|text-decoration-color|--accent-contrast)$'), 'fg'),
        (re.compile(r'^(border|border-[a-z-]+|outline|outline-color|--field-border)$'), 'ln'),
        (re.compile(r'^--accent$'), 'bg')]
HEX = re.compile(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b')

# Final say for the colours that carry the app; checked against WCAG contrast by scripts/contrast-preview.mjs.
TUNED = {
    ('bg', 'f5ebdd'): '#16120f',  # page
    ('bg', 'fff8ef'): '#241e19',  # cards and panels
    ('bg', 'fffaf3'): '#241e19', ('bg', 'fffdf9'): '#241e19', ('bg', 'fffdf8'): '#241e19', ('bg', 'fffaf2'): '#241e19',
    ('bg', 'fff'): '#241e19', ('bg', 'ffffff'): '#241e19',
    ('fg', '543b2b'): '#f1e6d8',  # main text
    ('fg', '75634f'): '#c9b8a4',  # secondary text
    ('fg', '626c43'): '#bcc78f',  # olive accent as text
    ('fg', 'a84e30'): '#ec9a78',  # terracotta accent as text
    ('ln', 'e5d5c2'): '#3b3029', ('ln', 'd9c8b2'): '#4a3d33', ('ln', 'c8b79f'): '#5b4c3f', ('ln', 'dfd0bd'): '#3b3029',
    ('ln', '626c43'): '#9aa56f', ('ln', 'a84e30'): '#d9825f',
}
# Colours set from index.html or JavaScript (no stylesheet rule lists them).
EXTRA = [('fg', '86621e'), ('fg', '543b2b'), ('fg', '626c43'), ('fg', 'a84e30'), ('bg', 'eee7dc'), ('bg', 'fff8ef'), ('ln', 'd9c8b2')]
LIGHT_ONLY_FG = 0.72   # text at least this light already reads on dark: keep it
DARK_ONLY_BG = 0.60    # backgrounds at most this light already carry light text: keep them


def hex6(h):
    h = h.lower()
    return ''.join(c * 2 for c in h) if len(h) == 3 else h


def to_oklch(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    r, g, b = lin(r), lin(g), lin(b)
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    L = .2104542553 * l + .7936177850 * m - .0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s
    bb = .0259040371 * l + .7827717662 * m - .8086757660 * s
    return L, math.hypot(a, bb), math.atan2(bb, a)


def from_oklch(L, C, H):
    a, b = C * math.cos(H), C * math.sin(H)
    l = (L + .3963377774 * a + .2158037573 * b) ** 3
    m = (L - .1055613458 * a - .0638541728 * b) ** 3
    s = (L - .0894841775 * a - 1.2914855480 * b) ** 3
    rgb = (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
           -.0041960863 * l - .7034186147 * m + 1.7076147010 * s)
    gam = lambda c: 12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055
    return '#' + ''.join(f'{round(min(1, max(0, gam(c))) * 255):02x}' for c in rgb)


def dark(role, h):
    """The dark value of a colour in a role, or None when the light value already works on dark."""
    if (role, h) in TUNED: return TUNED[(role, h)]
    L, C, H = to_oklch(h)
    if role == 'bg':
        if L <= DARK_ONLY_BG: return None
        if L >= .85: return from_oklch(.14 + (L - .85) * .55, min(C, .02), H)      # surfaces keep their order
        return from_oklch(.28 + (L - .6) * .5, min(C * .7, .06), H)               # bars, chips, placeholders
    if role == 'fg':
        if L >= LIGHT_ONLY_FG: return None
        return from_oklch(min(.93, 1.02 - L * .5), C * (.75 if C < .05 else .9), H)
    if role == 'ln':
        if L >= .7: return from_oklch(.2 + (1 - L) * .9, min(C, .03), H)
        if L <= .3: return None
        return from_oklch(min(.85, L + .22), C, H)
    return None


def role_of(prop):
    for rx, role in ROLE:
        if rx.match(prop): return role
    return None


def convert(css, tokens):
    def block(m):
        sel, body = m.group(1), m.group(2)
        if SKIP_SELECTOR.search(sel.split('{')[-1]): return m.group(0)
        def decl(d):
            prop, colon, value = d.group(1), d.group(2), d.group(3)
            p = prop.strip().lower()
            if p == 'box-shadow' or p == 'text-shadow':
                return prop + colon + re.sub(r'rgba\(\s*84\s*,\s*59\s*,\s*43\s*,', 'rgba(var(--shadow-rgb),', value)
            role = role_of(p)
            if not role: return d.group(0)
            value = re.sub(r'rgba\(\s*255\s*,\s*248\s*,\s*239\s*,', 'rgba(var(--cream-rgb),', value) if role == 'bg' else value
            def col(c):
                h = hex6(c.group(1))
                dv = dark(role, h)
                if dv is None or dv == '#' + h: return c.group(0)
                name = f'--{role}-{c.group(1).lower()}'
                tokens[name] = ('#' + c.group(1).lower(), dv)
                return f'var({name})'
            return prop + colon + HEX.sub(col, value)
        return sel + '{' + re.sub(r'([a-zA-Z-]+\s*)(:)([^;{}]*)', decl, body) + '}'
    return re.sub(r'([^{}]*)\{([^{}]*)\}', block, css)


def collect_existing(css, tokens):
    for m in re.finditer(r'var\(--(bg|fg|ln)-([0-9a-f]{3,6})\)', css):
        role, h = m.group(1), m.group(2)
        tokens[f'--{role}-{h}'] = ('#' + h, dark(role, hex6(h)))


def main():
    check = '--check' in sys.argv
    tokens, changed = {}, []
    for name in SHEETS:
        p = ROOT / 'assets/css' / name
        css = p.read_text()
        out = convert(css, tokens)
        collect_existing(out, tokens)
        if out != css:
            changed.append(name)
            if not check: p.write_text(out)
    for role, h in EXTRA: tokens[f'--{role}-{h}'] = ('#' + h, dark(role, h))
    if check:
        if changed: sys.exit('Unconverted colours in: ' + ', '.join(changed) + ' (run python3 scripts/theme-tokens.py)')
        print('PASS: every stylesheet colour has a dark value'); return
    light = '\n'.join(f'  {k}: {v[0]};' for k, v in sorted(tokens.items()))
    darkv = '\n'.join(f'  {k}: {v[1]};' for k, v in sorted(tokens.items()))
    (ROOT / 'assets/css/theme.css').write_text(
        '/* Theme colours, generated by scripts/theme-tokens.py: edit TUNED there, not here.\n'
        '   html[data-theme="dark"] is set before the first paint by the inline script in index.html. */\n'
        f':root {{\n  --shadow-rgb: 84,59,43;\n  --cream-rgb: 255,248,239;\n{light}\n}}\n'
        'html[data-theme="dark"] {\n  color-scheme: dark;\n  --shadow-rgb: 0,0,0;\n  --cream-rgb: 36,30,25;\n'
        f'{darkv}\n}}\n'
        '/* Maps: dark tiles from the same cached light tiles, so offline maps keep working. */\n'
        'html[data-theme="dark"] .leaflet-tile-pane { filter: invert(1) hue-rotate(180deg) brightness(.92) contrast(.86) saturate(.55); }\n'
        'html[data-theme="dark"] .leaflet-container { background: #1c2022; }\n')
    print(f'{len(tokens)} theme colours; converted: {", ".join(changed) or "nothing new"}')


main()
