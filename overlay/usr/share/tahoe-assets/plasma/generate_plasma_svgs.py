#!/usr/bin/env python3
"""Generate 100% QtSvg / KDE Plasma 6 KSvg-native optical Liquid Glass panel-background SVGs.

Uses direct inline <path> / <rect> / <line> primitives and <linearGradient>/<radialGradient>
with ZERO <use>, ZERO <clipPath>, and ZERO <filter> elements so KSvg renders crisp seams,
exact 22px capsule corners, dual-lobe Fresnel specular rims, subtle prism dispersion,
soft multi-stop drop shadows, and exact KWin blur-behind masks on every Qt6/Plasma6 build.
"""
from __future__ import annotations

from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent


def build_dock_and_bar_svg(dark: bool = False) -> str:
    if not dark:
        core_fill = "#F4FAFF"
        core_op = "0.12"
        core_bot = "#BFE8FF"
        core_bot_op = "0.09"
        rim_tl = "#FFFFFF"
        rim_tl_op = "0.90"
        rim_tr = "#E2F4FF"
        rim_tr_op = "0.52"
        rim_br = "#B8ECFF"
        rim_br_op = "0.72"
        rim_mid_op = "0.24"
        prism_c1 = "#7DD3FC"
        prism_c2 = "#C4B5FD"
        prism_op = "0.28"
        top_fill = "#FFFFFF"
        top_op = "0.02"
        top_rim = "#FFFFFF"
        top_rim_op = "0.0"
        shad_c = "#041638"
        shad_ops = ("0.05", "0.09", "0.14")
    else:
        core_fill = "#0D1A30"
        core_op = "0.24"
        core_bot = "#1B5FC7"
        core_bot_op = "0.12"
        rim_tl = "#E8F6FF"
        rim_tl_op = "0.62"
        rim_tr = "#9AD5FC"
        rim_tr_op = "0.36"
        rim_br = "#63C5FF"
        rim_br_op = "0.46"
        rim_mid_op = "0.14"
        prism_c1 = "#38BDF8"
        prism_c2 = "#818CF8"
        prism_op = "0.24"
        top_fill = "#09152B"
        top_op = "0.02"
        top_rim = "#D8EEFF"
        top_rim_op = "0.0"
        shad_c = "#000512"
        shad_ops = ("0.08", "0.15", "0.22")

    # Main capsule grid at (20, 20): corner c=22, edge m=44
    x0, y0 = 20, 20
    c, m = 22, 44
    # Derived slice coords
    x1, x2, x3 = x0 + c, x0 + c + m, x0 + 2 * c + m
    y1, y2, y3 = y0 + c, y0 + c + m, y0 + 2 * c + m

    # Shadow frame at (132, 20): soft 6px concentric halo rings (no SVG filter required)
    sx0, sy0 = 132, 20
    sc = 28
    sx1, sx2 = sx0 + sc, sx0 + sc + m
    sy1, sy2 = sy0 + sc, sy0 + sc + m

    # Mask frame at (256, 20): exact black rounded-22px KWin blur-behind mask
    mx0, my0 = 256, 20
    mx1, mx2, mx3 = mx0 + c, mx0 + c + m, mx0 + 2 * c + m
    my1, my2, my3 = my0 + c, my0 + c + m, my0 + 2 * c + m

    # North (top bar) ultra-clear edge-to-edge frame at (20, 138)
    nx0, ny0 = 20, 138
    nc, nw, nh = 4, 44, 20

    # Corner outer/inner arc radius with 0.75px inset stroke alignment
    ro = c - 0.75
    ri = c - 2.6

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="380" height="210" viewBox="0 0 380 210">
  <defs>
    <linearGradient id="coreV" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{core_fill}" stop-opacity="{core_op}"/>
      <stop offset="100%" stop-color="{core_bot}" stop-opacity="{core_bot_op}"/>
    </linearGradient>
    <linearGradient id="topSheen" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{rim_tl}" stop-opacity="{float(rim_tl_op)*0.44:.3f}"/>
      <stop offset="30%" stop-color="{rim_tl}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{rim_tl}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="botCaustic" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="{rim_br}" stop-opacity="{float(rim_br_op)*0.34:.3f}"/>
      <stop offset="32%" stop-color="{rim_br}" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="{rim_br}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="northGlass" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{top_fill}" stop-opacity="{top_op}"/>
      <stop offset="100%" stop-color="{top_fill}" stop-opacity="{float(top_op)*0.72:.3f}"/>
    </linearGradient>
    <linearGradient id="shadTop" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[1]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="shadBot" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[2]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="shadLeft" x1="100%" y1="0%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[0]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="shadRight" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[0]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="shadTL" cx="100%" cy="100%" r="100%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[1]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shadTR" cx="0%" cy="100%" r="100%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[1]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shadBL" cx="100%" cy="0%" r="100%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[2]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shadBR" cx="0%" cy="0%" r="100%">
      <stop offset="0%" stop-color="{shad_c}" stop-opacity="{shad_ops[2]}"/>
      <stop offset="100%" stop-color="{shad_c}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Hints read by KDE Plasma 6 FrameSvg -->
  <rect id="hint-tile-center" x="0" y="0" width="2" height="2" fill="#00FF00" opacity="0.01"/>
  <rect id="hint-stretch-borders" x="4" y="0" width="2" height="2" fill="#00FF00" opacity="0.01"/>
  <rect id="hint-top-margin" x="2" y="10" width="2" height="6" fill="#FF00FF" opacity="0.01"/>
  <rect id="hint-bottom-margin" x="6" y="10" width="2" height="6" fill="#FF00FF" opacity="0.01"/>
  <rect id="hint-left-margin" x="10" y="10" width="8" height="2" fill="#FF00FF" opacity="0.01"/>
  <rect id="hint-right-margin" x="20" y="10" width="8" height="2" fill="#FF00FF" opacity="0.01"/>

  <rect id="shadow-hint-top-margin" x="140" y="10" width="2" height="6" fill="#FF00FF" opacity="0.01"/>
  <rect id="shadow-hint-bottom-margin" x="146" y="10" width="2" height="6" fill="#FF00FF" opacity="0.01"/>
  <rect id="shadow-hint-left-margin" x="152" y="10" width="6" height="2" fill="#FF00FF" opacity="0.01"/>
  <rect id="shadow-hint-right-margin" x="162" y="10" width="6" height="2" fill="#FF00FF" opacity="0.01"/>

  <rect id="north-hint-top-margin" x="20" y="128" width="2" height="1" fill="#FF00FF" opacity="0.01"/>
  <rect id="north-hint-bottom-margin" x="26" y="128" width="2" height="1" fill="#FF00FF" opacity="0.01"/>
  <rect id="north-hint-left-margin" x="32" y="128" width="8" height="2" fill="#FF00FF" opacity="0.01"/>
  <rect id="north-hint-right-margin" x="44" y="128" width="8" height="2" fill="#FF00FF" opacity="0.01"/>

  <!-- Primary 9-slice Liquid Glass floating Dock capsule (inline QtSvg-native geometry) -->
  <g id="topleft">
    <path d="M{x1} {y0} A{c} {c} 0 0 0 {x0} {y1} L{x1} {y1} Z" fill="{core_fill}" fill-opacity="{core_op}"/>
    <path d="M{x1} {y0} A{c} {c} 0 0 0 {x0} {y1} L{x1} {y1} Z" fill="url(#topSheen)"/>
    <path d="M{x1} {y0+2.6} A{ri} {ri} 0 0 0 {x0+2.6} {y1}" fill="none" stroke="{prism_c1}" stroke-opacity="{prism_op}" stroke-width="1.6"/>
    <path d="M{x1} {y0+0.75} A{ro} {ro} 0 0 0 {x0+0.75} {y1}" fill="none" stroke="{rim_tl}" stroke-opacity="{rim_tl_op}" stroke-width="1.4"/>
  </g>
  <g id="top">
    <rect x="{x1}" y="{y0}" width="{m}" height="{c}" fill="{core_fill}" fill-opacity="{core_op}"/>
    <rect x="{x1}" y="{y0}" width="{m}" height="{c}" fill="url(#topSheen)"/>
    <line x1="{x1}" y1="{y0+2.6}" x2="{x2}" y2="{y0+2.6}" stroke="{prism_c1}" stroke-opacity="{float(prism_op)*0.65:.3f}" stroke-width="1.2"/>
    <line x1="{x1}" y1="{y0+0.75}" x2="{x2}" y2="{y0+0.75}" stroke="{rim_tl}" stroke-opacity="{rim_tl_op}" stroke-width="1.4"/>
  </g>
  <g id="topright">
    <path d="M{x2} {y0} A{c} {c} 0 0 1 {x3} {y1} L{x2} {y1} Z" fill="{core_fill}" fill-opacity="{core_op}"/>
    <path d="M{x2} {y0} A{c} {c} 0 0 1 {x3} {y1} L{x2} {y1} Z" fill="url(#topSheen)"/>
    <path d="M{x2} {y0+2.6} A{ri} {ri} 0 0 1 {x3-2.6} {y1}" fill="none" stroke="{prism_c2}" stroke-opacity="{prism_op}" stroke-width="1.4"/>
    <path d="M{x2} {y0+0.75} A{ro} {ro} 0 0 1 {x3-0.75} {y1}" fill="none" stroke="{rim_tr}" stroke-opacity="{rim_tr_op}" stroke-width="1.3"/>
  </g>
  <g id="left">
    <rect x="{x0}" y="{y1}" width="{c}" height="{m}" fill="url(#coreV)"/>
    <line x1="{x0+0.75}" y1="{y1}" x2="{x0+0.75}" y2="{y2}" stroke="{rim_tl}" stroke-opacity="{rim_mid_op}" stroke-width="1.2"/>
  </g>
  <g id="center">
    <rect x="{x1}" y="{y1}" width="{m}" height="{m}" fill="url(#coreV)"/>
  </g>
  <g id="right">
    <rect x="{x2}" y="{y1}" width="{c}" height="{m}" fill="url(#coreV)"/>
    <line x1="{x3-0.75}" y1="{y1}" x2="{x3-0.75}" y2="{y2}" stroke="{rim_br}" stroke-opacity="{rim_mid_op}" stroke-width="1.2"/>
  </g>
  <g id="bottomleft">
    <path d="M{x0} {y2} A{c} {c} 0 0 0 {x1} {y3} L{x1} {y2} Z" fill="{core_bot}" fill-opacity="{core_bot_op}"/>
    <path d="M{x0} {y2} A{c} {c} 0 0 0 {x1} {y3} L{x1} {y2} Z" fill="url(#botCaustic)"/>
    <path d="M{x0+2.6} {y2} A{ri} {ri} 0 0 0 {x1} {y3-2.6}" fill="none" stroke="{prism_c1}" stroke-opacity="{float(prism_op)*0.8:.3f}" stroke-width="1.4"/>
    <path d="M{x0+0.75} {y2} A{ro} {ro} 0 0 0 {x1} {y3-0.75}" fill="none" stroke="{rim_br}" stroke-opacity="{float(rim_br_op)*0.72:.3f}" stroke-width="1.3"/>
  </g>
  <g id="bottom">
    <rect x="{x1}" y="{y2}" width="{m}" height="{c}" fill="{core_bot}" fill-opacity="{core_bot_op}"/>
    <rect x="{x1}" y="{y2}" width="{m}" height="{c}" fill="url(#botCaustic)"/>
    <line x1="{x1}" y1="{y3-2.6}" x2="{x2}" y2="{y3-2.6}" stroke="{prism_c2}" stroke-opacity="{float(prism_op)*0.6:.3f}" stroke-width="1.2"/>
    <line x1="{x1}" y1="{y3-0.75}" x2="{x2}" y2="{y3-0.75}" stroke="{rim_br}" stroke-opacity="{rim_br_op}" stroke-width="1.3"/>
  </g>
  <g id="bottomright">
    <path d="M{x3} {y2} A{c} {c} 0 0 1 {x2} {y3} L{x2} {y2} Z" fill="{core_bot}" fill-opacity="{core_bot_op}"/>
    <path d="M{x3} {y2} A{c} {c} 0 0 1 {x2} {y3} L{x2} {y2} Z" fill="url(#botCaustic)"/>
    <path d="M{x3-2.6} {y2} A{ri} {ri} 0 0 1 {x2} {y3-2.6}" fill="none" stroke="{prism_c2}" stroke-opacity="{prism_op}" stroke-width="1.5"/>
    <path d="M{x3-0.75} {y2} A{ro} {ro} 0 0 1 {x2} {y3-0.75}" fill="none" stroke="{rim_tl}" stroke-opacity="{rim_br_op}" stroke-width="1.4"/>
  </g>

  <!-- Soft physical drop shadow (radial/linear gradients, zero filter dependency) -->
  <g id="shadow-topleft"><rect x="{sx0}" y="{sy0}" width="{sc}" height="{sc}" fill="url(#shadTL)"/></g>
  <g id="shadow-top"><rect x="{sx1}" y="{sy0}" width="{m}" height="{sc}" fill="url(#shadTop)"/></g>
  <g id="shadow-topright"><rect x="{sx2}" y="{sy0}" width="{sc}" height="{sc}" fill="url(#shadTR)"/></g>
  <g id="shadow-left"><rect x="{sx0}" y="{sy1}" width="{sc}" height="{m}" fill="url(#shadLeft)"/></g>
  <g id="shadow-right"><rect x="{sx2}" y="{sy1}" width="{sc}" height="{m}" fill="url(#shadRight)"/></g>
  <g id="shadow-bottomleft"><rect x="{sx0}" y="{sy2}" width="{sc}" height="{sc}" fill="url(#shadBL)"/></g>
  <g id="shadow-bottom"><rect x="{sx1}" y="{sy2}" width="{m}" height="{sc}" fill="url(#shadBot)"/></g>
  <g id="shadow-bottomright"><rect x="{sx2}" y="{sy2}" width="{sc}" height="{sc}" fill="url(#shadBR)"/></g>

  <!-- Exact KWin blur-behind mask -->
  <g id="mask-topleft"><path d="M{mx1} {my0} A{c} {c} 0 0 0 {mx0} {my1} L{mx1} {my1} Z" fill="#000000"/></g>
  <g id="mask-top"><rect x="{mx1}" y="{my0}" width="{m}" height="{c}" fill="#000000"/></g>
  <g id="mask-topright"><path d="M{mx2} {my0} A{c} {c} 0 0 1 {mx3} {my1} L{mx2} {my1} Z" fill="#000000"/></g>
  <g id="mask-left"><rect x="{mx0}" y="{my1}" width="{c}" height="{m}" fill="#000000"/></g>
  <g id="mask-center"><rect x="{mx1}" y="{my1}" width="{m}" height="{m}" fill="#000000"/></g>
  <g id="mask-right"><rect x="{mx2}" y="{my1}" width="{c}" height="{m}" fill="#000000"/></g>
  <g id="mask-bottomleft"><path d="M{mx0} {my2} A{c} {c} 0 0 0 {mx1} {my3} L{mx1} {my2} Z" fill="#000000"/></g>
  <g id="mask-bottom"><rect x="{mx1}" y="{my2}" width="{m}" height="{c}" fill="#000000"/></g>
  <g id="mask-bottomright"><path d="M{mx3} {my2} A{c} {c} 0 0 1 {mx2} {my3} L{mx2} {my2} Z" fill="#000000"/></g>

  <!-- north-* 0%-style crystal-transparent top menu bar (zero bottom hairline, matches real macOS Tahoe 26) -->
  <g id="north-topleft"><rect x="{nx0}" y="{ny0}" width="{nc}" height="{nc}" fill="url(#northGlass)"/></g>
  <g id="north-top"><rect x="{nx0+nc}" y="{ny0}" width="{nw}" height="{nc}" fill="url(#northGlass)"/></g>
  <g id="north-topright"><rect x="{nx0+nc+nw}" y="{ny0}" width="{nc}" height="{nc}" fill="url(#northGlass)"/></g>
  <g id="north-left"><rect x="{nx0}" y="{ny0+nc}" width="{nc}" height="{nh}" fill="url(#northGlass)"/></g>
  <g id="north-center"><rect x="{nx0+nc}" y="{ny0+nc}" width="{nw}" height="{nh}" fill="url(#northGlass)"/></g>
  <g id="north-right"><rect x="{nx0+nc+nw}" y="{ny0+nc}" width="{nc}" height="{nh}" fill="url(#northGlass)"/></g>
  <g id="north-bottomleft"><rect x="{nx0}" y="{ny0+nc+nh}" width="{nc}" height="{nc}" fill="url(#northGlass)"/></g>
  <g id="north-bottom"><rect x="{nx0+nc}" y="{ny0+nc+nh}" width="{nw}" height="{nc}" fill="url(#northGlass)"/></g>
  <g id="north-bottomright"><rect x="{nx0+nc+nw}" y="{ny0+nc+nh}" width="{nc}" height="{nc}" fill="url(#northGlass)"/></g>
</svg>
"""


def build_top_bar_standalone_svg(dark: bool = False) -> str:
    fill = "#FFFFFF" if not dark else "#09152B"
    fill_op = "0.02"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="28" viewBox="0 0 128 28">
  <rect x="0" y="0" width="128" height="28" fill="{fill}" fill-opacity="{fill_op}"/>
</svg>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "panel-dock-liquid.svg").write_text(build_dock_and_bar_svg(dark=False), encoding="utf-8", newline="\n")
    (OUT_DIR / "panel-dock-liquid-dark.svg").write_text(build_dock_and_bar_svg(dark=True), encoding="utf-8", newline="\n")
    (OUT_DIR / "panel-top-clear.svg").write_text(build_top_bar_standalone_svg(dark=False), encoding="utf-8", newline="\n")
    (OUT_DIR / "panel-top-clear-dark.svg").write_text(build_top_bar_standalone_svg(dark=True), encoding="utf-8", newline="\n")
    print("Generated 4 QtSvg-native Plasma 6 Liquid Glass SVGs in", OUT_DIR)


if __name__ == "__main__":
    main()
