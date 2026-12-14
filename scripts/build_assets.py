#!/usr/bin/env python3
"""
TR. Šaraf (Bijeljina) — Single-Subject Product Asset Builder & QA Contact Sheet
Produces 32 clean single-subject product images (20 WebP + 12 studio-shaded SVG)
and updates /home/antigravity/saraf-katalog/data/catalog.json.
"""
import glob
import json
import os
from PIL import Image, ImageChops, ImageDraw

ART_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e9ed8755-5731-4ce2-a844-1021712f24e6"
ASSETS_DIR = "/home/antigravity/saraf-katalog/assets"
CATALOG_JSON = "/home/antigravity/saraf-katalog/data/catalog.json"
QA_SHEET = "/home/antigravity/saraf-katalog/scripts/_qa_assets_sheet.png"

CANVAS_W, CANVAS_H = 440, 330


def find_art(prefix: str) -> str:
    matches = sorted(glob.glob(os.path.join(ART_DIR, f"{prefix}_*.jpg")))
    if not matches:
        raise FileNotFoundError(f"Missing generated image matching {prefix}_*.jpg")
    return matches[-1]


def center_on_white(im: Image.Image, target_w=CANVAS_W, target_h=CANVAS_H, pad=24) -> Image.Image:
    bg = Image.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg).convert("L")
    mask = diff.point(lambda p: 255 if p > 12 else 0)
    bbox = mask.getbbox()
    if bbox:
        im = im.crop(bbox)
    w, h = im.size
    avail_w = target_w - 2 * pad
    avail_h = target_h - 2 * pad
    scale = min(avail_w / max(1, w), avail_h / max(1, h))
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (target_w, target_h), (255, 255, 255))
    canvas.paste(resized, ((target_w - new_w) // 2, (target_h - new_h) // 2))
    return canvas


def isolate_polygon(src_path: str, polygon_pts: list, out_name: str, quality=82):
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        mask = Image.new("L", im.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.polygon(polygon_pts, fill=255)
        white = Image.new("RGB", im.size, (255, 255, 255))
        isolated = Image.composite(im, white, mask)
        final = center_on_white(isolated, pad=26)
        out_path = os.path.join(ASSETS_DIR, out_name)
        final.save(out_path, "WEBP", quality=quality, method=6)
        return out_path


def isolate_ellipse(src_path: str, bbox: list, out_name: str, quality=82):
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        mask = Image.new("L", im.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse(bbox, fill=255)
        white = Image.new("RGB", im.size, (255, 255, 255))
        isolated = Image.composite(im, white, mask)
        final = center_on_white(isolated, pad=26)
        out_path = os.path.join(ASSETS_DIR, out_name)
        final.save(out_path, "WEBP", quality=quality, method=6)
        return out_path


def save_direct_single(src_path: str, out_name: str, quality=82):
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        final = center_on_white(im, pad=24)
        out_path = os.path.join(ASSETS_DIR, out_name)
        final.save(out_path, "WEBP", quality=quality, method=6)
        return out_path


STUDIO_SVGS = {
    "prod-imbus-vijak.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b1f30" stop-opacity="0.2"/><stop offset="100%" stop-color="#0b1f30" stop-opacity="0"/></radialGradient>
    <linearGradient id="blkHead" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#5d6975"/><stop offset="45%" stop-color="#2c3640"/><stop offset="100%" stop-color="#141b22"/></linearGradient>
    <linearGradient id="blkShaft" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4c5864"/><stop offset="50%" stop-color="#232c35"/><stop offset="100%" stop-color="#11171d"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="225" cy="242" rx="145" ry="22" fill="url(#sh)"/>
  <g transform="translate(222,162) rotate(-18)">
    <!-- Cylindrical DIN 912 head -->
    <rect x="-132" y="-44" width="54" height="88" rx="5" fill="url(#blkHead)" stroke="#111820" stroke-width="2"/>
    <line x1="-124" y1="-44" x2="-124" y2="44" stroke="#6b7784" stroke-width="1.4" stroke-dasharray="3 4"/>
    <line x1="-114" y1="-44" x2="-114" y2="44" stroke="#6b7784" stroke-width="1.4" stroke-dasharray="3 4"/>
    <line x1="-104" y1="-44" x2="-104" y2="44" stroke="#6b7784" stroke-width="1.4" stroke-dasharray="3 4"/>
    <ellipse cx="-132" cy="0" rx="11" ry="44" fill="#3a4551" stroke="#111820" stroke-width="2"/>
    <polygon points="-132,-18 -124,-10 -124,10 -132,18 -139,10 -139,-10" fill="#0d131a"/>
    <!-- Smooth shank + threads -->
    <rect x="-78" y="-23" width="66" height="46" fill="url(#blkShaft)" stroke="#111820" stroke-width="2"/>
    <rect x="-12" y="-23" width="146" height="46" rx="3" fill="url(#blkShaft)" stroke="#111820" stroke-width="2"/>
    <g stroke="#5b6774" stroke-width="2.2">
      <line x1="-2" y1="-23" x2="-10" y2="23"/><line x1="12" y1="-23" x2="4" y2="23"/><line x1="26" y1="-23" x2="18" y2="23"/>
      <line x1="40" y1="-23" x2="32" y2="23"/><line x1="54" y1="-23" x2="46" y2="23"/><line x1="68" y1="-23" x2="60" y2="23"/>
      <line x1="82" y1="-23" x2="74" y2="23"/><line x1="96" y1="-23" x2="88" y2="23"/><line x1="110" y1="-23" x2="102" y2="23"/>
      <line x1="124" y1="-23" x2="116" y2="23"/>
    </g>
    <path d="M 134 -20 L 143 -13 L 143 13 L 134 20 Z" fill="#2c3640" stroke="#111820" stroke-width="1.8"/>
  </g>
</svg>""",

    "prod-sajla-lanac.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.18"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="wireG" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#dbe4ec"/><stop offset="50%" stop-color="#8c9fae"/><stop offset="100%" stop-color="#536677"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="272" rx="135" ry="20" fill="url(#sh)"/>
  <g fill="none">
    <ellipse cx="220" cy="162" rx="112" ry="96" stroke="#617486" stroke-width="28"/>
    <ellipse cx="220" cy="162" rx="112" ry="96" stroke="url(#wireG)" stroke-width="22"/>
    <ellipse cx="220" cy="162" rx="95" ry="80" stroke="#475b6d" stroke-width="10"/>
    <ellipse cx="220" cy="162" rx="95" ry="80" stroke="#c8d5e2" stroke-width="5" stroke-dasharray="10 6"/>
    <ellipse cx="220" cy="162" rx="112" ry="96" stroke="#eff4f8" stroke-width="4" stroke-dasharray="14 8"/>
    <ellipse cx="220" cy="162" rx="126" ry="109" stroke="#8599ab" stroke-width="4" stroke-dasharray="8 8"/>
  </g>
  <!-- Steel binding ties -->
  <rect x="215" y="48" width="10" height="34" rx="3" fill="#125488"/>
  <rect x="215" y="242" width="10" height="34" rx="3" fill="#125488"/>
</svg>""",

    "prod-skopac-kuka.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.18"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="shk" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#eef4fa"/><stop offset="50%" stop-color="#aec0d2"/><stop offset="100%" stop-color="#697f94"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="272" rx="115" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,162)">
    <!-- Bow shackle body -->
    <path d="M -44 58 L -44 8 C -44 -2 -62 -20 -62 -46 C -62 -86 -34 -110 0 -110 C 34 -110 62 -86 62 -46 C 62 -20 44 -2 44 8 L 44 58" fill="none" stroke="#4c6278" stroke-width="32" stroke-linecap="round"/>
    <path d="M -44 58 L -44 8 C -44 -2 -62 -20 -62 -46 C -62 -86 -34 -110 0 -110 C 34 -110 62 -86 62 -46 C 62 -20 44 -2 44 8 L 44 58" fill="none" stroke="url(#shk)" stroke-width="26" stroke-linecap="round"/>
    <!-- Ears -->
    <circle cx="-44" cy="58" r="24" fill="url(#shk)" stroke="#4c6278" stroke-width="2.2"/>
    <circle cx="44" cy="58" r="24" fill="url(#shk)" stroke="#4c6278" stroke-width="2.2"/>
    <!-- Screw pin -->
    <rect x="-86" y="45" width="174" height="26" rx="4" fill="url(#shk)" stroke="#4c6278" stroke-width="2.2"/>
    <rect x="74" y="34" width="24" height="48" rx="6" fill="#d9e4ee" stroke="#4c6278" stroke-width="2.2"/>
    <circle cx="86" cy="58" r="6" fill="#4c6278"/>
  </g>
</svg>""",

    "prod-torban-hangar.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="znDome" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f2f6fa"/><stop offset="45%" stop-color="#c4d3e0"/><stop offset="100%" stop-color="#7c91a6"/></linearGradient>
    <linearGradient id="znShaft" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#dde7f0"/><stop offset="50%" stop-color="#a6bacb"/><stop offset="100%" stop-color="#768b9f"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="225" cy="238" rx="145" ry="22" fill="url(#sh)"/>
  <g transform="translate(220,165) rotate(-18)">
    <path d="M -112 -52 C -144 -48 -144 48 -112 52 L -102 52 L -102 -52 Z" fill="url(#znDome)" stroke="#4c6278" stroke-width="2"/>
    <rect x="-102" y="-23" width="22" height="46" rx="2" fill="url(#znShaft)" stroke="#4c6278" stroke-width="2"/>
    <line x1="-102" y1="-10" x2="-80" y2="-10" stroke="#5f768c" stroke-width="1.4"/>
    <line x1="-102" y1="10" x2="-80" y2="10" stroke="#5f768c" stroke-width="1.4"/>
    <rect x="-80" y="-17" width="76" height="34" fill="url(#znShaft)" stroke="#4c6278" stroke-width="2"/>
    <rect x="-4" y="-17" width="136" height="34" rx="3" fill="url(#znShaft)" stroke="#4c6278" stroke-width="2"/>
    <g stroke="#4f667d" stroke-width="2.1">
      <line x1="6" y1="-17" x2="-2" y2="17"/><line x1="18" y1="-17" x2="10" y2="17"/><line x1="30" y1="-17" x2="22" y2="17"/>
      <line x1="42" y1="-17" x2="34" y2="17"/><line x1="54" y1="-17" x2="46" y2="17"/><line x1="66" y1="-17" x2="58" y2="17"/>
      <line x1="78" y1="-17" x2="70" y2="17"/><line x1="90" y1="-17" x2="82" y2="17"/><line x1="102" y1="-17" x2="94" y2="17"/>
      <line x1="114" y1="-17" x2="106" y2="17"/><line x1="126" y1="-17" x2="118" y2="17"/>
    </g>
    <path d="M 132 -15 L 140 -10 L 140 10 L 132 15 Z" fill="#9eb3c7" stroke="#4c6278" stroke-width="1.8"/>
  </g>
</svg>""",

    "prod-navojna-sipka.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="rodG" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#eef4f9"/><stop offset="45%" stop-color="#b4c6d8"/><stop offset="100%" stop-color="#6b8197"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="225" cy="245" rx="150" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,165) rotate(-22)">
    <rect x="-158" y="-17" width="316" height="34" rx="4" fill="url(#rodG)" stroke="#4c6278" stroke-width="2"/>
    <g stroke="#4b6279" stroke-width="2">
      <line x1="-148" y1="-17" x2="-155" y2="17"/><line x1="-136" y1="-17" x2="-143" y2="17"/><line x1="-124" y1="-17" x2="-131" y2="17"/>
      <line x1="-112" y1="-17" x2="-119" y2="17"/><line x1="-100" y1="-17" x2="-107" y2="17"/><line x1="-88" y1="-17" x2="-95" y2="17"/>
      <line x1="-76" y1="-17" x2="-83" y2="17"/><line x1="-64" y1="-17" x2="-71" y2="17"/><line x1="-52" y1="-17" x2="-59" y2="17"/>
      <line x1="-40" y1="-17" x2="-47" y2="17"/><line x1="-28" y1="-17" x2="-35" y2="17"/><line x1="-16" y1="-17" x2="-23" y2="17"/>
      <line x1="-4" y1="-17" x2="-11" y2="17"/><line x1="8" y1="-17" x2="1" y2="17"/><line x1="20" y1="-17" x2="13" y2="17"/>
      <line x1="32" y1="-17" x2="25" y2="17"/><line x1="44" y1="-17" x2="37" y2="17"/><line x1="56" y1="-17" x2="49" y2="17"/>
      <line x1="68" y1="-17" x2="61" y2="17"/><line x1="80" y1="-17" x2="73" y2="17"/><line x1="92" y1="-17" x2="85" y2="17"/>
      <line x1="104" y1="-17" x2="97" y2="17"/><line x1="116" y1="-17" x2="109" y2="17"/><line x1="128" y1="-17" x2="121" y2="17"/>
      <line x1="140" y1="-17" x2="133" y2="17"/><line x1="152" y1="-17" x2="145" y2="17"/>
    </g>
    <ellipse cx="158" cy="0" rx="6" ry="17" fill="#c6d5e3" stroke="#4c6278" stroke-width="2"/>
  </g>
</svg>""",

    "prod-kruna-testera.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="bladeG" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f0f4f8"/><stop offset="55%" stop-color="#c3cfd9"/><stop offset="100%" stop-color="#8b9cab"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="272" rx="115" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,160)">
    <circle r="102" fill="url(#bladeG)" stroke="#4c5d6d" stroke-width="2.5"/>
    <g fill="#5b6d7f" stroke="#2f3f4e" stroke-width="1.2">
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(0)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(20)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(40)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(60)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(80)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(100)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(120)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(140)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(160)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(180)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(200)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(220)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(240)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(260)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(280)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(300)"/>
      <polygon points="-6,-102 6,-116 14,-100" transform="rotate(320)"/><polygon points="-6,-102 6,-116 14,-100" transform="rotate(340)"/>
    </g>
    <circle r="76" fill="none" stroke="#125488" stroke-width="2" stroke-dasharray="14 6"/>
    <circle r="32" fill="#e5edf5" stroke="#4c5d6d" stroke-width="2"/>
    <circle r="16" fill="#ffffff" stroke="#4c5d6d" stroke-width="2.5"/>
  </g>
</svg>""",

    "prod-klijesta-odvijac.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="steel" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#eef3f8"/><stop offset="100%" stop-color="#8799ab"/></linearGradient>
    <linearGradient id="grip" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#1969a8"/><stop offset="100%" stop-color="#0b3d5c"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="264" rx="135" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,164) rotate(-32)">
    <path d="M -36 -18 L -112 -11 L -112 -2 L -40 -2 Z" fill="url(#steel)" stroke="#3e5163" stroke-width="2"/>
    <path d="M -36 18 L -112 11 L -112 2 L -40 2 Z" fill="url(#steel)" stroke="#3e5163" stroke-width="2"/>
    <circle cx="-36" cy="0" r="22" fill="url(#steel)" stroke="#3e5163" stroke-width="2.2"/>
    <circle cx="-36" cy="0" r="7" fill="#5e7285"/>
    <path d="M -18 -14 C 30 -32 95 -36 135 -24 C 145 -20 144 -6 130 -6 C 85 -12 34 -12 -14 -4 Z" fill="url(#grip)" stroke="#082a42" stroke-width="2"/>
    <path d="M -18 14 C 30 32 95 36 135 24 C 145 20 144 6 130 6 C 85 12 34 12 -14 4 Z" fill="url(#grip)" stroke="#082a42" stroke-width="2"/>
    <rect x="-18" y="-18" width="12" height="36" rx="4" fill="#d97706"/>
  </g>
</svg>""",

    "prod-cekic.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="wood" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#dfad72"/><stop offset="50%" stop-color="#c48746"/><stop offset="100%" stop-color="#9c642c"/></linearGradient>
    <linearGradient id="head" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#5c6c7c"/><stop offset="60%" stop-color="#293847"/><stop offset="100%" stop-color="#17222c"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="272" rx="125" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,165) rotate(-36)">
    <rect x="-15" y="-20" width="30" height="190" rx="10" fill="url(#wood)" stroke="#6d4319" stroke-width="2"/>
    <rect x="-16" y="95" width="32" height="75" rx="9" fill="#125488" stroke="#082d4a" stroke-width="2"/>
    <path d="M -72 -82 L 42 -82 L 78 -62 L 78 -44 L 42 -26 L -72 -26 Z" fill="url(#head)" stroke="#111a24" stroke-width="2.2"/>
    <rect x="-78" y="-82" width="14" height="56" rx="2" fill="#d9e3ec" stroke="#455566" stroke-width="1.8"/>
    <rect x="68" y="-63" width="12" height="20" rx="2" fill="#d9e3ec" stroke="#455566" stroke-width="1.6"/>
  </g>
</svg>""",

    "prod-bitovi-ureznica.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.15"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="crv" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#eef3f8"/><stop offset="50%" stop-color="#aebfcf"/><stop offset="100%" stop-color="#6e8294"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="252" rx="130" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,122) rotate(-14)">
    <rect x="-95" y="-19" width="125" height="38" rx="4" fill="url(#crv)" stroke="#485d70" stroke-width="2"/>
    <rect x="-45" y="-19" width="18" height="38" fill="#125488"/>
    <polygon points="30,-19 88,-9 88,9 30,19" fill="#9eb1c4" stroke="#485d70" stroke-width="2"/>
    <line x1="88" y1="-3" x2="54" y2="-3" stroke="#304354" stroke-width="3"/>
    <line x1="88" y1="3" x2="54" y2="3" stroke="#304354" stroke-width="3"/>
  </g>
  <g transform="translate(220,204) rotate(-14)">
    <rect x="-110" y="-13" width="115" height="26" rx="2" fill="url(#crv)" stroke="#485d70" stroke-width="2"/>
    <rect x="-126" y="-10" width="16" height="20" rx="2" fill="#8296a8" stroke="#485d70" stroke-width="2"/>
    <path d="M 5 -16 L 105 -16 L 122 0 L 105 16 L 5 16 Z" fill="#cfdce8" stroke="#485d70" stroke-width="2"/>
    <line x1="16" y1="-16" x2="10" y2="16" stroke="#53687b" stroke-width="2"/>
    <line x1="32" y1="-16" x2="26" y2="16" stroke="#53687b" stroke-width="2"/>
    <line x1="48" y1="-16" x2="42" y2="16" stroke="#53687b" stroke-width="2"/>
    <line x1="64" y1="-16" x2="58" y2="16" stroke="#53687b" stroke-width="2"/>
    <line x1="80" y1="-16" x2="74" y2="16" stroke="#53687b" stroke-width="2"/>
    <line x1="96" y1="-16" x2="90" y2="16" stroke="#53687b" stroke-width="2"/>
  </g>
</svg>""",

    "prod-farbanje-pneumatika.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="brass" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f7d678"/><stop offset="50%" stop-color="#d49e2a"/><stop offset="100%" stop-color="#9e6d11"/></linearGradient>
    <linearGradient id="blueHose" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#3e92cc"/><stop offset="100%" stop-color="#125488"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="252" rx="135" ry="18" fill="url(#sh)"/>
  <g fill="none" stroke="url(#blueHose)" stroke-width="14" stroke-linecap="round">
    <ellipse cx="148" cy="166" rx="44" ry="72"/>
    <ellipse cx="176" cy="166" rx="44" ry="72"/>
    <ellipse cx="204" cy="166" rx="44" ry="72"/>
  </g>
  <g transform="translate(292,166)">
    <rect x="-48" y="-26" width="54" height="52" rx="6" fill="url(#brass)" stroke="#755008" stroke-width="2"/>
    <rect x="6" y="-22" width="26" height="44" rx="4" fill="#d7e2ec" stroke="#4d6073" stroke-width="2"/>
    <rect x="-72" y="-16" width="24" height="32" rx="3" fill="url(#brass)" stroke="#755008" stroke-width="2"/>
    <rect x="32" y="-14" width="32" height="28" rx="4" fill="#d7e2ec" stroke="#4d6073" stroke-width="2"/>
  </g>
</svg>""",

    "prod-baterija-lampa.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="alu" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4e6274"/><stop offset="45%" stop-color="#253646"/><stop offset="100%" stop-color="#0e1a24"/></linearGradient>
    <radialGradient id="lens" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#ffffff"/><stop offset="60%" stop-color="#bfe2fa"/><stop offset="100%" stop-color="#60a9de"/></radialGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="245" rx="140" ry="18" fill="url(#sh)"/>
  <g transform="translate(215,165) rotate(-18)">
    <rect x="-126" y="-24" width="166" height="48" rx="6" fill="url(#alu)" stroke="#08131d" stroke-width="2"/>
    <rect x="-92" y="-24" width="84" height="48" fill="none" stroke="#62788c" stroke-width="1.5" stroke-dasharray="5 5"/>
    <rect x="-18" y="-30" width="22" height="8" rx="3" fill="#d97706"/>
    <path d="M 40 -26 L 82 -42 L 118 -42 L 118 42 L 82 42 L 40 26 Z" fill="url(#alu)" stroke="#08131d" stroke-width="2"/>
    <rect x="74" y="-42" width="12" height="84" fill="#125488"/>
    <ellipse cx="118" cy="0" rx="11" ry="40" fill="url(#lens)" stroke="#3c5266" stroke-width="2"/>
  </g>
</svg>""",

    "prod-spaner-karabinjer.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330">
  <defs>
    <radialGradient id="sh" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="#0b3d5c" stop-opacity="0.16"/><stop offset="100%" stop-color="#0b3d5c" stop-opacity="0"/></radialGradient>
    <linearGradient id="inox" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f2f6fa"/><stop offset="50%" stop-color="#aec0d2"/><stop offset="100%" stop-color="#7c90a4"/></linearGradient>
  </defs>
  <rect width="440" height="330" fill="#ffffff"/>
  <ellipse cx="220" cy="245" rx="150" ry="18" fill="url(#sh)"/>
  <g transform="translate(220,164) rotate(-18)">
    <circle cx="-126" cy="0" r="24" fill="none" stroke="url(#inox)" stroke-width="11"/>
    <circle cx="-126" cy="0" r="24" fill="none" stroke="#4b6175" stroke-width="1.8"/>
    <rect x="-102" y="-7" width="38" height="14" fill="url(#inox)" stroke="#4b6175" stroke-width="1.8"/>
    <rect x="-66" y="-22" width="132" height="44" rx="8" fill="url(#inox)" stroke="#4b6175" stroke-width="2.2"/>
    <rect x="-46" y="-9" width="92" height="18" rx="6" fill="#ffffff" stroke="#4b6175" stroke-width="1.8"/>
    <rect x="66" y="-7" width="34" height="14" fill="url(#inox)" stroke="#4b6175" stroke-width="1.8"/>
    <path d="M 100 0 L 128 0 C 146 0 152 24 134 30 C 118 35 108 22 110 14" fill="none" stroke="#8ea2b5" stroke-width="11" stroke-linecap="round"/>
    <path d="M 100 0 L 128 0 C 146 0 152 24 134 30 C 118 35 108 22 110 14" fill="none" stroke="#4b6175" stroke-width="1.8" stroke-linecap="round"/>
  </g>
</svg>""",
}


def main():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    # Remove any old prod-* files superseded by refined SVGs/WebPs
    for stale in ["prod-imbus-vijak.webp", "prod-sajla-lanac.webp", "prod-skopac-kuka.webp"]:
        sp = os.path.join(ASSETS_DIR, stale)
        if os.path.exists(sp):
            os.remove(sp)

    image_map = {
        "hero": "assets/hero-fasteners.webp",
        "cat-vijcana": "assets/cat-vijcana.webp",
        "cat-ankeri": "assets/cat-ankeri.webp",
        "cat-alat": "assets/cat-alat.webp",
        "cat-okov": "assets/cat-okov.webp",
        "cat-potrosni": "assets/cat-potrosni.webp",
        "cat-sajle": "assets/cat-sajle.webp",
    }

    direct_singles = {
        "prod-masinski-vijak": ("prod_masinski_vijak", "prod-masinski-vijak.webp"),
        "prod-imbus-upusteni": ("prod_imbus_upusteni", "prod-imbus-upusteni.webp"),
        "prod-vijak-lim": ("prod_vijak_lim", "prod-vijak_lim.webp" if False else "prod-vijak-lim.webp"),
        "prod-vijak-drvo": ("prod_vijak_drvo", "prod-vijak-drvo.webp"),
        "prod-matica": ("prod_matica", "prod-matica.webp"),
    }
    for key, (prefix, out_name) in direct_singles.items():
        save_direct_single(find_art(prefix), out_name)
        image_map[key] = f"assets/{out_name}"

    cat_okov = find_art("cat_okov_galanterija")
    cat_alat = find_art("cat_alat_oprema")
    cat_potrosni = find_art("cat_potrosni_materijal")
    cat_ankeri = find_art("cat_ankeri_tiple")
    cat_vijcana = find_art("cat_vijcana_roba")

    crops = [
        ("prod-brava-katanac", cat_okov, [(200, 100), (540, 100), (540, 440), (200, 440)], "prod-brava-katanac.webp"),
        ("prod-sarka-vezni", cat_okov, [(180, 445), (545, 445), (545, 815), (180, 815)], "prod-sarka-vezni.webp"),
        ("prod-tockic", cat_okov, [(570, 420), (985, 420), (985, 820), (570, 820)], "prod-tockic.webp"),

        ("prod-kljuc-gedora", cat_alat, [(440, 622), (1095, 622), (1095, 815), (440, 815)], "prod-kljuc-gedora.webp"),
        ("prod-burgija-metal", cat_alat, [(50, 150), (690, 150), (690, 265), (345, 640), (50, 640)], "prod-burgija-metal.webp"),
        ("prod-burgija-beton", cat_alat, [(315, 680), (770, 125), (822, 165), (670, 365), (515, 575), (430, 660), (375, 725)], "prod-burgija-beton.webp"),

        ("prod-elektroda", cat_potrosni, [(90, 395), (540, 100), (615, 195), (165, 505)], "prod-elektroda.webp"),
        ("prod-silikon-lepak", cat_potrosni, [(190, 565), (338, 426), (445, 346), (554, 269), (628, 228), (705, 315), (610, 395), (495, 495), (275, 670)], "prod-silikon-lepak.webp"),
        ("prod-htz-rukavice", cat_potrosni, [(475, 515), (535, 440), (615, 395), (682, 355), (765, 305), (935, 415), (620, 680)], "prod-htz-rukavice.webp"),
        ("prod-trake-vezice", cat_potrosni, [(690, 680), (985, 415), (1085, 500), (735, 835)], "prod-trake-vezice.webp"),

        ("prod-anker", cat_ankeri, [(85, 340), (470, 85), (735, 240), (195, 655)], "prod-anker.webp"),
        ("prod-tipl", cat_ankeri, [(310, 585), (397, 505), (501, 419), (614, 341), (668, 300), (745, 225), (775, 310), (725, 435), (600, 550), (420, 705)], "prod-tipl.webp"),
        ("prod-pop-nitna", cat_ankeri, [(480, 685), (568, 595), (618, 555), (721, 476), (771, 435), (870, 351), (1065, 545), (675, 825)], "prod-pop-nitna.webp"),

        ("prod-podloska", cat_vijcana, [(535, 655), (825, 460), (915, 585), (625, 780)], "prod-podloska.webp"),
    ]
    for key, src, poly, out_name in crops:
        isolate_polygon(src, poly, out_name)
        image_map[key] = f"assets/{out_name}"

    # Pure circle ellipse isolate for cutting disc!
    isolate_ellipse(cat_alat, [692, 234, 1086, 628], "prod-rezna-ploca.webp")
    image_map["prod-rezna-ploca"] = "assets/prod-rezna-ploca.webp"

    for fname, svg_text in STUDIO_SVGS.items():
        key = fname.replace(".svg", "")
        with open(os.path.join(ASSETS_DIR, fname), "w", encoding="utf-8") as sf:
            sf.write(svg_text)
        image_map[key] = f"assets/{fname}"

    with open(CATALOG_JSON, "r", encoding="utf-8") as jf:
        cat_data = json.load(jf)
    cat_data["imageMap"] = image_map
    for p in cat_data["products"]:
        assert p["imgKey"] in image_map, f"Missing imageMap entry for {p['imgKey']}"
    for c in cat_data["categories"]:
        assert c["imgKey"] in image_map
        for sc in c["subcategories"]:
            assert sc["imgKey"] in image_map
    for key, rel in image_map.items():
        full = os.path.join("/home/antigravity/saraf-katalog", rel)
        assert os.path.exists(full) and os.path.getsize(full) > 200, f"Broken asset: {full}"

    with open(CATALOG_JSON, "w", encoding="utf-8") as jf:
        json.dump(cat_data, jf, ensure_ascii=False, separators=(",", ":"))

    webp_keys = sorted(k for k, v in image_map.items() if k.startswith("prod-") and v.endswith(".webp"))
    cols, cell_w, cell_h = 5, 240, 200
    rows = (len(webp_keys) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (242, 245, 248))
    draw = ImageDraw.Draw(sheet)
    for i, k in enumerate(webp_keys):
        r, c = divmod(i, cols)
        x0, y0 = c * cell_w, r * cell_h
        p_img = Image.open(os.path.join("/home/antigravity/saraf-katalog", image_map[k])).resize((220, 165))
        sheet.paste(p_img, (x0 + 10, y0 + 8))
        draw.rectangle([x0 + 10, y0 + 8, x0 + 230, y0 + 173], outline=(200, 212, 224), width=1)
        draw.text((x0 + 12, y0 + 178), k, fill=(10, 46, 71))
    sheet.save(QA_SHEET)
    print(f"Rebuilt {len(image_map)} verified assets ({len(webp_keys)} WebP + {len(STUDIO_SVGS)} SVG).")


if __name__ == "__main__":
    main()
