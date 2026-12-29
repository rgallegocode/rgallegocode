#!/usr/bin/env python3
"""
banner.py - render the profile banner as SVG. Needs ImageMagick to read the photo.

    python scripts/banner.py

Reads assets/portrait.png (grey cutout, transparent background) and
assets/banner.json. Writes assets/banner-{dark,light}.<VERSION>.svg.

Dots are ink. On the dark theme ink is light, so it goes where the photo is
BRIGHT; on the light theme ink is dark, so it goes where the photo is DARK.
Using one dot map for both themes makes one of them a photographic negative.

GitHub caches images by URL: bump VERSION (and the README) after a change.
"""

import json
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

VERSION = "v11"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
X, Y, W, H = 36, 125, 416, 412  # portrait area inside the panel
CELL = 2
LEVELS = 6  # ink strengths, including "no ink"
MONO = "ui-monospace,SFMono-Regular,Consolas,monospace"

THEMES = {
    "dark": dict(page="#0A101F", window="#0D1628", panel="#101B30", line="#25344C",
                 accent="#22D3EE", muted="#8291A8", text="#DDE7F5", ink="#E8EEF8",
                 shadow="#02050B"),
    "light": dict(page="#F6F8FA", window="#FFFFFF", panel="#EDF3F7", line="#CBD7E1",
                  accent="#0E7490", muted="#566579", text="#172033", ink="#1E293B",
                  shadow="#AAB7C4"),
}


def load_portrait():
    """Return rows of (luminance, alpha), both 0..1, one entry per cell."""
    cols, rows = W // CELL, H // CELL
    raw = subprocess.run(
        ["magick", str(ASSETS / "portrait.png"), "-resize", f"{cols}x{rows}!",
         "-colorspace", "sRGB", "-depth", "8", "rgba:-"],
        check=True, capture_output=True).stdout
    px = [(raw[i] / 255, raw[i + 3] / 255) for i in range(0, len(raw), 4)]
    return [px[r * cols:(r + 1) * cols] for r in range(rows)]


def ink_amount(lum, theme):
    """How much ink a tone needs. Never 0, so the outline stays readable."""
    if theme == "dark":
        return 0.14 + 0.86 * lum ** 1.35
    return 0.10 + 0.90 * (1 - lum) ** 0.95


def dither(portrait, theme):
    """Serpentine Floyd-Steinberg to LEVELS ink strengths."""
    rows, cols, top = len(portrait), len(portrait[0]), LEVELS - 1
    want = [[ink_amount(lum, theme) if a > 0.5 else 0.0 for lum, a in row]
            for row in portrait]
    out = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        step = 1 if r % 2 == 0 else -1
        for c in range(cols)[::step]:
            if portrait[r][c][1] <= 0.5:
                continue
            level = min(top, max(0, round(want[r][c] * top)))
            out[r][c] = level
            err = want[r][c] - level / top
            for dr, dc, k in ((0, step, 7), (1, -step, 3), (1, 0, 5), (1, step, 1)):
                if r + dr < rows and 0 <= c + dc < cols:
                    want[r + dr][c + dc] += err * k / 16
    return out


def portrait_paths(grid, ink):
    out = []
    for level in range(1, LEVELS):
        d = []
        for r, row in enumerate(grid):
            c = 0
            while c < len(row):
                start = c
                while c < len(row) and row[c] == level:
                    c += 1
                if c > start:
                    d.append(f"M{X + start * CELL} {Y + r * CELL + CELL // 2}h{(c - start) * CELL}")
                c += 1
        out.append(f'<path d="{"".join(d)}" stroke="{ink}" stroke-width="{CELL}" '
                   f'opacity="{level / (LEVELS - 1):.2f}"/>')
    return "".join(out)


def text(x, y, value, fill, size, extra=""):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-family="{MONO}" '
            f'font-size="{size}" {extra}>{escape(value)}</text>')


def render(theme, portrait, rows):
    c = THEMES[theme]
    end, bold = 'text-anchor="end"', 'font-weight="700"'
    s = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="610" '
        'viewBox="0 0 1180 610" role="img" aria-labelledby="t d">'
        '<title id="t">Roberto Gallego, backend engineer and applied AI</title>'
        f'<desc id="d">{escape("; ".join(f"{k}: {v}" for k, v in rows))}</desc>'
        '<defs><filter id="shadow" x="-20%" y="-20%" width="140%" height="150%">'
        f'<feDropShadow dy="12" stdDeviation="16" flood-color="{c["shadow"]}" flood-opacity=".28"/></filter></defs>'
        f'<rect width="1180" height="610" rx="18" fill="{c["page"]}"/>'
        f'<rect x="13" y="13" width="1154" height="584" rx="13" fill="{c["window"]}" '
        f'stroke="{c["line"]}" filter="url(#shadow)"/>'
        f'<path d="M13 62H1167" stroke="{c["line"]}"/>'
        '<circle cx="38" cy="38" r="6" fill="#FF5F57"/><circle cx="59" cy="38" r="6" fill="#FEBC2E"/>'
        '<circle cx="80" cy="38" r="6" fill="#28C840"/>',
        text(590, 43, "profile.sh --live", c["muted"], 13, 'text-anchor="middle"'),
        f'<rect x="35" y="88" width="418" height="472" rx="6" fill="{c["panel"]}" stroke="{c["line"]}"/>'
        f'<path d="M35 124H453" stroke="{c["line"]}"/>',
        text(49, 111, "VISUAL.MAP", c["accent"], 13, bold + ' letter-spacing="1.2"'),
        text(438, 111, f"{W // CELL}×{H // CELL} / {LEVELS} TONES", c["muted"], 11, end),
        f'<g fill="none">{portrait_paths(dither(portrait, theme), c["ink"])}</g>',
        f'<path d="M{X} {Y}h{W}" stroke="{c["accent"]}" stroke-width="2" opacity="0">'
        f'<animateTransform attributeName="transform" type="translate" values="0 0;0 {H};0 {H}" keyTimes="0;.4;1" dur="7s" repeatCount="indefinite"/>'
        '<animate attributeName="opacity" values="0;.8;.8;0;0" keyTimes="0;.03;.37;.4;1" dur="7s" repeatCount="indefinite"/></path>'
        f'<path d="M35 538H453" stroke="{c["line"]}"/>',
        text(49, 553, "FS/SERPENTINE", c["muted"], 10),
        f'<rect x="474" y="88" width="672" height="472" rx="6" fill="{c["panel"]}" stroke="{c["line"]}"/>'
        f'<path d="M474 124H1146" stroke="{c["line"]}"/>',
        text(490, 111, "SYSTEM.INFO", c["accent"], 13, bold + ' letter-spacing="1.2"'),
        f'<rect x="982" y="94" width="146" height="24" rx="12" fill="{c["accent"]}" opacity=".16"/>',
        text(1055, 111, "@rgallegocode", c["accent"], 14, bold + ' text-anchor="middle"'),
    ]
    for i, (key, value) in enumerate(rows):
        y = 152 + i * 25
        # 9.2 is wider than any common monospace advance at 15px
        x1, x2 = 491 + len(key) * 9.2 + 8, 1127 - len(value) * 9.2 - 8
        s.append(text(491, y, key, c["muted"], 15))
        if x2 > x1:
            s.append(f'<path d="M{x1:.0f} {y - 4}H{x2:.0f}" stroke="{c["line"]}" stroke-dasharray="1 4"/>')
        s.append(text(1127, y, value, c["text"], 15, end))
    s.append(f'<path d="M490 530H1130" stroke="{c["line"]}"/><circle cx="494" cy="545" r="3.5" fill="#10B981">'
             '<animate attributeName="opacity" values="1;.35;1" dur="2.4s" repeatCount="indefinite"/></circle>')
    s.append(text(504, 549, "ALL SYSTEMS NOMINAL", "#10B981" if theme == "dark" else "#047857", 11))
    s.append(text(1128, 549, "CET · EUROPE", c["muted"], 11, end))
    return "".join(s) + "</svg>\n"


def main():
    portrait = load_portrait()
    rows = json.loads((ASSETS / "banner.json").read_text(encoding="utf-8"))["rows"]
    for theme in THEMES:
        dest = ASSETS / f"banner-{theme}.{VERSION}.svg"
        dest.write_text(render(theme, portrait, rows), encoding="utf-8")
        print(f"wrote {dest.name}  ({dest.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
