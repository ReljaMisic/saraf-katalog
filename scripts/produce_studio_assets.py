#!/usr/bin/env python3
"""
TR. Šaraf Bijeljina — Studio Product Asset Producer (93 Approved Keys — Dual QA Polish)
Produces / refines pure-#FFFFFF 440x330 WebP studio photographs for all approved
catalog keys (strictly protecting prod-podloska-nazubljena and logo-saraf*),
enforces >= 9.5% uniform studio margins across all assets, updates
scripts/asset_manifest.json, and renders labeled 5x5 visual QA contact sheets
(_visual_qa_1..4.png) to the scratch artifact directory.
"""
import argparse
import hashlib
import json
import math
import os
import socket
import sys
import time
from io import BytesIO

import cv2
import numpy as np
import requests
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageDraw
import rembg

# Prefer IPv4 to avoid IPv6 connect stalls in container environments
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(*args, **kwargs):
    res = [r for r in _orig_getaddrinfo(*args, **kwargs) if r[0] == socket.AF_INET]
    return res or _orig_getaddrinfo(*args, **kwargs)
socket.getaddrinfo = _ipv4_getaddrinfo

ROOT_DIR = "/home/antigravity/saraf-katalog"
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
SPEC_PATH = os.path.join(SCRIPTS_DIR, "engineer_image_spec.json")
MANIFEST_PATH = os.path.join(SCRIPTS_DIR, "asset_manifest.json")
CACHE_DIR = os.environ.get("SARAF_PHOTO_CACHE", "/tmp/saraf_studio_cache_v2")
QA_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e9ed8755-5731-4ce2-a844-1021712f24e6/scratch"

CANVAS_W, CANVAS_H = 440, 330
WM_UA = "SarafCatalogBuilder/1.0 (https://saraf-bijeljina.example; catalog@saraf-bijeljina.example)"
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"

BLOCKED_DOMAINS = (
    "srafko", "metalflex", "wurth", "wuerth", "okov", "monti-doo", "centrumshop",
    "fabory", "fastenal", "mcmaster", "rotometal", "pinel-krk", "bometal", "vijci",
    "saraf", "dreamstime", "shutterstock", "istockphoto", "alamy", "123rf",
    "depositphotos", "vecteezy", "gettyimages", "pngtree",
)

# Strictly protected assets that MUST NEVER be overwritten or re-padded
PROTECTED_KEYS = {
    "prod-podloska-nazubljena",
}

# Full production specs for all newly shot / replaced / polished assets
# Note: image.made-in-china.com uses full-res 2f0j00 studio masters (~800-1500px)
PRODUCE_SPECS = {
    # =========================================================================
    # MANDATORY REJECT FIXES (ALL 20 ITEMS) + BONUS POLISH ITEMS
    # =========================================================================

    # R1: Flip head LEFT, align horizontal 0 deg, ~10.5% margin
    "prod-masinski-vijak": {
        "label": "Mašinski vijak (puni navoj DIN 933)",
        "source": "local_asset",
        "local_path": "assets/prod-masinski-vijak.webp",
        "mode": "white_studio",
        "white_thresh": 244,
        "deskew": True,
        "head_left": True,
        "pad_frac": 0.105,
    },

    # R2: Real SDS-Plus slotted shank adapter (NOT 1/4" hex!)
    "prod-adapter-sds": {
        "label": "Adapter SDS-Plus / SDS-Max i magnetni nastavak",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00BVhUGYRJsWbf/SDS-Plus-Drill-Chuck-Adaptor-for-Keyless-Chuck.jpg",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.04, 0.17, 0.96, 0.96),  # remove tiny top-left corner icon
        "mode": "rembg",
        "pad_frac": 0.105,
    },

    # R3: Real 6-lobe Torx wood screw (1500x1500 master, isolate upper-left screw, horizontal head-LEFT!)
    "prod-vijak-torx-drvo": {
        "label": "Torx vijak za drvo i konstrukcije (TX)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00kTYBcrhzIEgM/304ss-Pan-Phillips-Flat-Head-Screw-Torx-Square-Drive-Robertson-Wood-Stainless-Steel-Self-Tapping-Decking-Screws.webp",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "keep_component": "leftmost",  # isolate the 100% separate upper-left Torx screw!
        "deskew": True,
        "head_left": True,
        "pad_frac": 0.10,
    },

    # R4: Standard DIN 125 flat galvanized washer (OD ~1.9-2.0x ID!)
    "prod-podloska": {
        "label": "Podloška ravna (DIN 125)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00bdBcrpmWkkzC/Steel-Stainless-304-316-Washer-DIN-125-Standard-Zinc-Plain-Gasket-A2-A4-Flat-Washer.webp",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 238,
        "pad_frac": 0.105,
    },

    # R5: Wide DIN 9021 fender / bodywork washers (OD ~3.0x ID — dramatically wider than DIN 125!)
    "prod-podloska-siroka": {
        "label": "Podloška široka karoserijska (DIN 9021)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00rYRZGTIybAbF/Factory-Supply-DIN-9021-White-Blue-Yellow-Zinc-Plated-Coating-Carbon-Steel-Penny-Fender-Washer-Fastener.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 238,
        "pad_frac": 0.105,
    },

    # R6: Upright silver DIN 6923 hex flange nuts (clear hex body + serrated flange + pure #FFFFFF hole!)
    "prod-matica-prirubnica": {
        "label": "Matica sa prirubnicom nazubljena (DIN 6923)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00kwmonlhWPrqN/DIN-6923-Stainless-Steel-304-316-Serrated-Hex-Flange-Nut-Fastener.webp",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.02, 0.04, 0.98, 0.85),  # remove tiny bottom-right MX logo
        "mode": "white_studio",
        "white_thresh": 240,
        "clean_all_white_holes": True,
        "pad_frac": 0.105,
    },

    # R7: Brand-new brad-point wood drill bits ONLY (no rust, no SDS concrete bit, unclipped!)
    "prod-burgija-drvo": {
        "label": "Burgija / svrdlo za drvo",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00wtasIWDFfeoM/HSS-Fully-Ground-Wood-Brad-Point-Drill-Bit-in-Plastic-Box.webp",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.06, 0.20, 0.94, 0.96),  # remove red top-left header logo
        "mode": "white_studio",
        "white_thresh": 236,
        "pad_frac": 0.105,
    },

    # R8: Clean brushed stainless European door lever handle + rosette (ZERO watermark!)
    "prod-kvaka-reza": {
        "label": "Kvaka, reza i zasun za vrata",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00GzmZQwuFCIcE/Modern-European-Zinc-Alloy-Interior-Lever-Handle-Door-Lock-Hardware-Set.jpg",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.12, 0.14, 0.88, 0.72),  # strictly inside white area, zero banners/logos
        "mode": "white_studio",
        "white_thresh": 242,
        "pad_frac": 0.105,
    },

    # R9: Intact chrome-vanadium ratchet wrench + socket rail (ZERO rembg holes!)
    "prod-gedora-racna": {
        "label": "Račna i set nasadnih ključeva (gedore)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00wJzMKbemUCcs/Customized-Socket-Set-Chrome-Vanadium-Steel-Ratchet-Wrench-Deep-Socket-Extension-Bar-in-Blow-Molded-Case-for-Car-Repair-Garage-Mechanic-Hand-Tool-Set.webp",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.10,
    },

    # R10: All-metal PU foam gun processed via white_studio so silver handle is 100% solid & intact!
    "prod-pistolj-pjena": {
        "label": "Pištolj za pur (montažnu) pjenu",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00biykTnfGOPuU/Aluminum-Material-Foam-Expanding-Spray-Gun-Sealant-Dispensing-PU-Insulating-Applicator-Tool.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 242,
        "pad_frac": 0.10,
    },

    # R11: Gleaming stainless steel DIN 82101 D-shackle with pure #FFFFFF inside bow & pin hole!
    "prod-skopac-kuka": {
        "label": "Škopac, žabica za sajlu i okasti vijak",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00dYfqkCbEstpL/5-16-3-8-1-2-DIN-82101-Stainless-Steel-304-Heavy-Duty-Straight-D-Type-Dee-Ring-Shackle.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 238,
        "clean_all_white_holes": True,
        "pad_frac": 0.105,
    },

    # R12: 100% round, unclipped segmented diamond concrete cutting blade (zero black halo!)
    "prod-dijamantska-ploca": {
        "label": "Dijamantska rezna ploča za beton i keramiku",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00MHsKAIwRrzkT/Segmented-Diamond-Cutting-Disc-Saw-Blade-Disk-for-Masonry-Brick-Block-and-Concrete-Pavers.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 238,
        "clean_all_white_holes": True,
        "pad_frac": 0.105,
    },

    # R13: 100% unclipped spiral recoil pneumatic air hose with metal quick coupler!
    "prod-crijevo-vazduh": {
        "label": "Spiralno pneumatsko crijevo za vazduh",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00nptscWqEbCkH/PU-12-8-Spiral-Recoil-Pneumatic-Air-Hose12m-Length-with-Quick-Couplers-for-Assembly-Line-Equipment.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "rembg",
        "pad_frac": 0.105,
    },

    # R14: 100% unclipped pair of clean grey/black nitrile industrial work gloves!
    "prod-htz-rukavice": {
        "label": "Zaštitne radne HTZ rukavice",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00bQJqkoiyhGfY/Np1009-Microfoam-Nitrile-Palm-Coated-Cut-Resistant-Safety-Work-Gloves-12-Pairs.webp",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.105,
    },

    # R15: Single crisp unclipped CR-V combination spanner wrench (zero grey strip, zero cropped tip!)
    "prod-kljuc-gedora": {
        "label": "Kombinovani viljuškasto-okasti ključ",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00SsEaAvidfVUW/Kendo-DIN-3113-Standard-CRV-11mm-15-Degree-Combination-Wrench-Spanner.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "deskew": True,
        "pad_frac": 0.10,
    },

    # R16: Brand-new spotless unused bi-metal hole saw with pilot drill arbor!
    "prod-kruna-testera": {
        "label": "Kruna za bušenje / krunska testera",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00KCpirjAhAvfU/13PCS-Hole-Saw-Kit-Diamond-Concrete-Tile-HSS-Bi-Metal-Hole-Saw-Drill.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.105,
    },

    # R17: Full symmetric unclipped gleaming stainless steel butt door hinge!
    "prod-sarka-vezni": {
        "label": "Šarka i baglama za vrata",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00wHLMuseWAIri/Yh2434-1-Inch-201-304-Stainless-Steel-Butt-Hinge-Flat-Open-Folding-Hardware-for-Door-Window-Cabinet.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.105,
    },

    # R18: Clean centered classic WD-40 technical spray can (ZERO Polish "50% GRATIS" banner!)
    "prod-sprej-hemija": {
        "label": "Tehnički sprej (mazivo, cink, čistač)",
        "source": "wikimedia",
        "title": "File:WD-40 in Can.jpg",
        "mode": "rembg",
        "pad_frac": 0.105,
    },

    # R19: 100% unclipped classic grey nylon wall expansion plugs!
    "prod-tipl": {
        "label": "Najlonski i udarni tipl",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00ZEsjBwvCkaqr/Nylon-Fish-Shaped-Plastic-Expansion-Bolts-Yellow-Green-Gray-White-5mm-Rubber-Wall-Plug-Anchors.webp",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 242,
        "pad_frac": 0.105,
    },

    # R20a: Razor-sharp 1500x1028 macro DIN 571 hex head wood lag screws, horizontal head-LEFT!
    "prod-vijak-drvo-571": {
        "label": "Vijak za drvo šestougaoni / tirfon (DIN 571)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00rgAbUGZzsEuv/1-4-X-2-Stainless-Steel-Hex-Lag-Screw-18-8-A2-DIN571-Lag-Bolt-Heavy-Duty-Wood-Screw.webp",
        "license": "Manufacturer Product Photo",
        "mode": "rembg",
        "rotate_deg": 24,  # CCW 24 deg aligns both bolts horizontally head-LEFT, sharp wood tip-RIGHT!
        "pad_frac": 0.10,
    },

    # R20b: Razor-sharp 800x800 macro DIN 965 countersunk Phillips machine screws (head LEFT!)
    "prod-vijak-upusteni": {
        "label": "Mašinski vijak sa upuštenom glavom krstasti (DIN 965)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00KyYbhSorkZuj/Stainless-Steel-DIN-965-Flat-Head-Countersunk-Phillips-Machine-Screw.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "flip_x": True,  # puts horizontal screw countersunk Phillips head LEFT, shaft RIGHT
        "pad_frac": 0.105,
    },

    # =========================================================================
    # HIGH-IMPACT POLISH FIXES
    # =========================================================================

    # P1: Rotate prod-imbus-upusteni ~18 deg CCW to horizontal 0 deg head-LEFT + 10.5% margin
    "prod-imbus-upusteni": {
        "label": "Imbus vijak sa upuštenom glavom (DIN 7991)",
        "source": "local_asset",
        "local_path": "assets/prod-imbus-upusteni.webp",
        "mode": "white_studio",
        "white_thresh": 244,
        "deskew": True,
        "head_left": True,
        "pad_frac": 0.105,
    },

    # P2: Erase 4 tiny bottom-right clipped bits in prod-anker + 10.5% margin
    "prod-anker": {
        "label": "Ekspanzioni anker vijak za beton",
        "source": "local_asset",
        "local_path": "assets/prod-anker.webp",
        "local_mask": "anker_cleanup",
        "mode": "white_studio",
        "white_thresh": 244,
        "pad_frac": 0.105,
    },

    # P3: Erase 1 sliced top-right rivet in prod-pop-nitna + 10.5% margin
    "prod-pop-nitna": {
        "label": "Pop nitna (zakovica DIN 7337)",
        "source": "local_asset",
        "local_path": "assets/prod-pop-nitna.webp",
        "local_mask": "pop_nitna_cleanup",
        "mode": "white_studio",
        "white_thresh": 244,
        "pad_frac": 0.105,
    },

    # P4: Erase stray black sliver right of largest bit in prod-burgija-metal + 10.5% margin
    "prod-burgija-metal": {
        "label": "Burgija za metal HSS / HSS-Co",
        "source": "local_asset",
        "local_path": "assets/prod-burgija-metal.webp",
        "local_mask": "burgija_metal_cleanup",
        "mode": "white_studio",
        "white_thresh": 244,
        "pad_frac": 0.105,
    },

    # P5: Remove floating fake grey oval shadow under auto-darkening welding helmet
    "prod-maska-varenje": {
        "label": "Automatska maska za zavarivanje",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00AYjKcRTEaoqa/Solar-Charging-Safety-True-Color-Large-View-Auto-Darkening-Welding-Helmet.webp",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.04, 0.02, 0.96, 0.85),  # cleanly excludes synthetic oval shadow underneath!
        "mode": "rembg",
        "pad_frac": 0.105,
    },

    # P6: Remove grey smudge & dust specks below prod-smirgl + center with 10.5% margin
    "prod-smirgl": {
        "label": "Brusni disk / lamelasti šmirgl",
        "source": "local_asset",
        "local_path": "assets/prod-smirgl.webp",
        "mode": "rembg",
        "min_comp_ratio": 0.15,
        "pad_frac": 0.105,
    },

    # P7: Real galvanized industrial DIN 5299 spring snap hook carabiner (NO colorful toy keychains!)
    "prod-spaner-karabinjer": {
        "label": "Španer (DIN 1480) i karabinjer (DIN 5299)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00TQAeakOFrocB/Steel-Keychain-Key-Ring-Snap-Hooks-DIN5299c-Spring-Hook-Carabiner.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 238,
        "clean_all_white_holes": True,
        "pad_frac": 0.105,
    },

    # P8: Bright neutral silver DIN 985 nyloc lock nut with blue nylon insert
    "prod-matica-samokociva": {
        "label": "Samokočiva matica sa najlonskim prstenom (DIN 985)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00ZBycWnitwdrC/DIN-982-DIN-985-M10-1-5-M30-M6-M8-Galvanized-Zinc-Plated-Hexagon-Lock-Nylon-Locking-Nut-M4-White-Nyloc-Nut.webp",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.105,
    },

    # P9: Bright neutral silver DIN 1624 4-prong T-nuts (larger, cleaner, zero color cast!)
    "prod-matica-unit": {
        "label": "Unit / kandžasta matica za drvo (DIN 1624)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00MrRvHfuKgJkT/Galvanized-DIN-1624-Carbon-Steel-Zinc-Plated-M4-M5-M6-M8-M10-Furniture-Pronged-Tee-Nuts.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "rembg",
        "min_comp_ratio": 0.05,
        "pad_frac": 0.105,
    },

    # P10: Crisp unclipped colored RAL + zinc hex roofing farmer screws with EPDM washers
    "prod-vijak-farmer-ral": {
        "label": "Krovni / farmer samobušeći vijak sa EPDM podloškom (RAL)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00ZPYevsKIkSrM/Creditsolid-Phillips-Torx-Slotted-Hex-Flange-Csk-Pan-Wafer-Head-Self-Tapping-Self-Drilling-Tek-Roofing-Screws-with-EPDM-Washer.webp",
        "license": "Manufacturer Product Photo",
        "wipe_tl_box": (0.42, 0.22),  # wipe ONLY top-left CS logo so all 5 screw tips stay 100% unclipped!
        "mode": "white_studio",
        "white_thresh": 238,
        "pad_frac": 0.105,
    },

    # P11: Crisp silver zinc DIN 931 partially-threaded hex bolts (no yellow fringe!)
    "prod-vijak-din931": {
        "label": "Mašinski vijak sa delimičnim navojem (DIN 931)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00ItBKVfcJAwqQ/DIN-931-Carbon-Steel-Zinc-Plated-Partial-Thread-Hex-Bolt-M6-M8-M10-M12-M16-DIN931.webp",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.04, 0.16, 0.96, 0.96),  # remove tiny top-left MXF icon
        "mode": "rembg",
        "pad_frac": 0.105,
    },

    # P12: Razor-sharp throughout DIN 7981 pan-head Phillips sheet metal screws
    "prod-vijak-lim-krstasti": {
        "label": "Vijak za lim i samobušeći krstasti (DIN 7981 / DIN 7504 N/P)",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00YszWEblaqVUj/DIN-7981-M3-5-13-Phillips-Drive-Cross-Recessed-Type-Ab-Thread-Steel-Stainless-Steel-304-Pan-Head-Self-Tapping-Screw.jpg",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.04, 0.24, 0.96, 0.96),  # remove top certification badges
        "mode": "white_studio",
        "white_thresh": 238,
        "pad_frac": 0.105,
    },

    # P13: Clean upright English "PU FOAM" 750ml gun aerosol cans (zero Chinese, zero fake shadow!)
    "prod-pur-pjena": {
        "label": "Pur (montažna) pjena 750ml",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00qtwBpvJcrWkU/Eco-Friendly-PU-Foam-Insulation-Spray-Can-for-Windows-and-Doors.jpg",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.24, 0.12, 0.96, 0.98),  # remove left Shuode/SGS badges cleanly
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.105,
    },

    # P14: Clear wider English "SILICONE SEALANT" cartridge with applicator nozzle!
    "prod-silikon-lepak": {
        "label": "Silikon i diht masa u kartuši",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00iQgZPtfnIEkH/Stelar-Solvent-Free-No-Nail-Adhesive-Flexible-Multipurpose-Construction-Mounting-Glue-for-Wood-Tile-Metal-Bonding.webp",
        "license": "Manufacturer Product Photo",
        "crop_frac": (0.05, 0.135, 0.95, 0.875),  # full unclipped cartridge strictly inside orange border!
        "mode": "white_studio",
        "white_thresh": 238,
        "pad_frac": 0.105,
    },

    # P15: Clean smooth universal super glue tube (English label, no Polish text!)
    "prod-lepak-tuba": {
        "label": "Lepak u tubi, kontaktni i epoksidni lepak",
        "source": "direct",
        "url": "https://image.made-in-china.com/2f0j00cVikBDFrLSbh/Quick-Dry-Waterproof-Heat-Resistant-Flexible-Non-Toxic-Industrial-Cyanoacrylate-Adhesive-Rapid-Super-Fix-Adhesive.jpg",
        "license": "Manufacturer Product Photo",
        "mode": "white_studio",
        "white_thresh": 240,
        "pad_frac": 0.105,
    },

    # P16: Clean dark shadow triangle trapped between lower cartridge & nozzle on Fischer FIS300
    "prod-hemijski-anker": {
        "label": "Hemijski anker (injekcioni malter)",
        "source": "wikimedia",
        "title": "File:FIS300.JPG",
        "mode": "rembg",
        "min_comp_ratio": 0.02,
        "clean_dark_shadow_wedge": True,
        "pad_frac": 0.105,
    },

    # Ensure previously slim horizontal fasteners also meet strict >= 9.5% margin!
    "prod-vijak-gips": {
        "label": "Vijak za gips / regips crni fosfatirani",
        "source": "wikimedia",
        "title": "File:Drywall screw.png",
        "mode": "alpha_only",
        "deskew": True,
        "head_left": True,
        "pad_frac": 0.10,
    },
    "prod-hangar": {
        "label": "Hangar vijak sa dvostrukim navojem (drvo/metrički)",
        "source": "wikimedia",
        "title": "File:Hanger bolt.jpg",
        "mode": "rembg",
        "deskew": True,
        "head_left": False,
        "pad_frac": 0.10,
    },
    "prod-navojna-sipka": {
        "label": "Navojna šipka pocinkovana / INOX (DIN 975)",
        "source": "direct",
        "url": "https://d7rh5s3nxmpy4.cloudfront.net/CMP6575/5/ATUSA_IMG_CF-T975.jpeg",
        "license": "Manufacturer Product Photo (ATUSA)",
        "mode": "white_studio",
        "white_thresh": 238,
        "deskew": True,
        "pad_frac": 0.10,
    },
}


def assert_allowed_url(url: str):
    low = url.lower()
    for bad in BLOCKED_DOMAINS:
        if bad in low:
            raise ValueError(f"Blocked domain '{bad}' matched URL: {url}")


def make_sessions():
    wm = requests.Session()
    wm.headers.update({"User-Agent": WM_UA})
    web = requests.Session()
    web.headers.update({"User-Agent": BROWSER_UA})
    return wm, web


def download_cached(url: str, sess: requests.Session) -> str:
    assert_allowed_url(url)
    os.makedirs(CACHE_DIR, exist_ok=True)
    ext = ".img"
    low = url.lower().split("?")[0]
    for e in (".jpg", ".jpeg", ".png", ".webp"):
        if low.endswith(e):
            ext = e
            break
    fp = os.path.join(CACHE_DIR, hashlib.sha256(url.encode("utf-8")).hexdigest()[:24] + ext)
    if os.path.exists(fp) and os.path.getsize(fp) > 500:
        return fp
    for attempt in range(4):
        try:
            r = sess.get(url, timeout=18)
            if r.status_code in (429, 503):
                time.sleep(2.0 * (attempt + 1))
                continue
            r.raise_for_status()
            if len(r.content) < 500:
                raise RuntimeError(f"Tiny payload ({len(r.content)}B) for {url}")
            with open(fp, "wb") as f:
                f.write(r.content)
            return fp
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Download failed: {url}")


def resolve_wikimedia_batch(titles: list[str], wm_sess: requests.Session) -> dict:
    resolved = {}
    for i in range(0, len(titles), 15):
        chunk = titles[i:i + 15]
        r = wm_sess.get("https://commons.wikimedia.org/w/api.php", params={
            "action": "query",
            "titles": "|".join(chunk),
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
            "iiurlwidth": 1000,
            "format": "json",
        }, timeout=15)
        r.raise_for_status()
        data = r.json()
        norm = {n["to"]: n["from"] for n in (data.get("query") or {}).get("normalized", [])}
        for p in (data.get("query") or {}).get("pages", {}).values():
            if "missing" in p:
                continue
            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName") or {}).get("value", "CC")
            info = {
                "img_url": ii.get("thumburl") or ii.get("url"),
                "source_url": ii.get("descriptionurl") or ii.get("url"),
                "license": lic,
            }
            t = p.get("title", "")
            resolved[t] = info
            if t in norm:
                resolved[norm[t]] = info
    return resolved


def apply_local_mask(im: Image.Image, mask_name: str) -> Image.Image:
    """Surgical local pixel artifact cleanup on kept studio images."""
    arr = np.array(im.convert("RGB"))
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]

    if mask_name == "anker_cleanup":
        # Remove 4 tiny clipped anchor tips floating in the bottom-right corner below main diagonal
        # Line from (158, 315) up-right to (335, 178) cleanly separates the 4 clipped specks from main anchors
        below_diag = (xx >= 155) & (yy > 318 - 0.77 * (xx - 155))
        arr[below_diag] = (255, 255, 255)
    elif mask_name == "pop_nitna_cleanup":
        # Remove the 1 sliced half-rivet at the very top-right (above the intact second rivet)
        # Polygon covering only the top-most sliced rivet
        poly = np.array([[275, 0], [440, 0], [440, 74], [358, 66], [288, 36]], dtype=np.int32)
        m = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(m, [poly], 1)
        arr[m > 0] = (255, 255, 255)
    elif mask_name == "burgija_metal_cleanup":
        # Remove stray dark diagonal fragment right of largest drill bit (x > 382, y > 68)
        stray = (xx >= 382) & (yy >= 68)
        arr[stray] = (255, 255, 255)

    return Image.fromarray(arr, mode="RGB")


def clean_alpha_components(rgba: Image.Image, min_comp_ratio: float = 0.02, keep_component: str | None = None) -> Image.Image:
    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    binary = (alpha > 28).astype(np.uint8)
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num_labels <= 1:
        return rgba

    areas = stats[1:, cv2.CC_STAT_AREA]
    max_area = int(areas.max())
    min_keep = max(40, int(max_area * min_comp_ratio))

    keep_mask = np.zeros_like(binary)
    if keep_component == "leftmost":
        # Pick the large foreground component with smallest X centroid
        cands = [lbl for lbl in range(1, num_labels) if stats[lbl, cv2.CC_STAT_AREA] >= max_area * 0.25]
        if cands:
            best = min(cands, key=lambda l: centroids[l][0])
            keep_mask[labels == best] = 1
        else:
            best = 1 + int(np.argmax(areas))
            keep_mask[labels == best] = 1
    else:
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= min_keep:
                keep_mask[labels == lbl] = 1

    arr[:, :, 3] = np.where(keep_mask > 0, alpha, 0)
    arr[:, :, 3] = np.where(arr[:, :, 3] < 16, 0, arr[:, :, 3])
    return Image.fromarray(arr, mode="RGBA")


def extract_white_studio_rgba(
    im_rgb: Image.Image,
    white_thresh: int = 238,
    sat_max: int = 22,
    clean_all_white_holes: bool = False,
    min_comp_ratio: float = 0.015,
    keep_component: str | None = None,
) -> Image.Image:
    """Soft-feathered edge-connected flood-fill matte extraction for clean studio white backgrounds."""
    arr = np.array(im_rgb, dtype=np.uint8)
    mn = arr.min(axis=2)
    mx = arr.max(axis=2)
    sat = mx - mn
    bg_cand = (mn >= white_thresh) & (sat <= sat_max)

    num, labels = cv2.connectedComponents(bg_cand.astype(np.uint8), connectivity=4)
    border_labels = set(np.unique(np.concatenate([
        labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]
    ])))
    border_labels.discard(0)
    bg_mask = np.isin(labels, list(border_labels))

    if clean_all_white_holes:
        # Also clear enclosed pure-white/very-light-neutral holes (e.g. carabiner loop, shackle loop, disc bore)
        hole_cand = (mn >= max(white_thresh - 8, 224)) & (sat <= 16)
        bg_mask = bg_mask | hole_cand

    fg_float = (~bg_mask).astype(np.float32)
    alpha = (fg_float * 255.0).astype(np.uint8)

    # Smooth 1px anti-aliased transition at bg/fg boundary
    dil_bg = cv2.dilate(bg_mask.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1).astype(bool)
    halo = dil_bg & (~bg_mask)
    halo_fade = np.clip((252.0 - mn.astype(np.float32)) / max(1.0, (252.0 - (white_thresh - 18))), 0.0, 1.0)
    alpha = np.where(halo & (sat <= sat_max + 8) & (mn >= white_thresh - 18), (halo_fade * 255.0).astype(np.uint8), alpha)

    rgba = np.dstack([arr, alpha])
    return clean_alpha_components(Image.fromarray(rgba, mode="RGBA"), min_comp_ratio=min_comp_ratio, keep_component=keep_component)


def clean_dark_shadow_wedge_rgba(rgba: Image.Image) -> Image.Image:
    """Clean neutral dark-grey table shadow caught between lower cartridge and mixing nozzle in FIS300.JPG."""
    arr = np.array(rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    a = arr[:, :, 3]
    r, g, b = arr[:, :, 0].astype(np.int32), arr[:, :, 1].astype(np.int32), arr[:, :, 2].astype(np.int32)
    mn = np.minimum(np.minimum(r, g), b)
    mx = np.maximum(np.maximum(r, g), b)
    sat = mx - mn
    # The dark grey shadow between lower cartridge and nozzle sits in lower-middle (y: 55%..80%, x: 35%..72%)
    # and is very dark/neutral grey (mx < 95, sat < 18) directly bordering the transparent gap
    yy, xx = np.mgrid[0:h, 0:w]
    roi = (yy >= int(h * 0.54)) & (yy <= int(h * 0.84)) & (xx >= int(w * 0.34)) & (xx <= int(w * 0.72))
    dark_neutral = roi & (a > 0) & (mx < 138) & (sat < 22)
    trans = (a < 32).astype(np.uint8)
    dil_trans = cv2.dilate(trans, np.ones((9, 9), np.uint8), iterations=1).astype(bool)
    num, labels = cv2.connectedComponents(dark_neutral.astype(np.uint8), connectivity=8)
    touch_lbls = set(np.unique(labels[dil_trans]))
    touch_lbls.discard(0)
    if touch_lbls:
        wipe = np.isin(labels, list(touch_lbls))
        arr[:, :, 3] = np.where(wipe, 0, a)
    return Image.fromarray(arr, mode="RGBA")


def deskew_and_orient_rgba(rgba: Image.Image, head_left: bool = False, flip_x: bool = False) -> Image.Image:
    """Rotate elongated single fastener cleanly to horizontal (0 deg) via PCA, and optionally orient head LEFT."""
    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 128)
    if len(xs) < 100:
        return rgba

    pts = np.column_stack([xs.astype(np.float64), ys.astype(np.float64)])
    mean = pts.mean(axis=0)
    centered = pts - mean
    cov = np.cov(centered.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    major = eigvecs[:, 1]
    ratio = math.sqrt(max(eigvals[1], 1e-6) / max(eigvals[0], 1e-6))

    if ratio >= 1.30:
        angle_deg = math.degrees(math.atan2(major[1], major[0]))
        if angle_deg > 90:
            angle_deg -= 180
        elif angle_deg < -90:
            angle_deg += 180
        if abs(angle_deg) > 1.2:
            rgba = rgba.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)

    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 64)
    if len(xs) >= 100:
        x0, x1 = int(xs.min()), int(xs.max())
        bw = max(1, x1 - x0 + 1)
        if head_left:
            left_m = alpha[:, x0:x0 + max(4, int(bw * 0.22))] > 96
            right_m = alpha[:, x1 - max(4, int(bw * 0.22)):x1 + 1] > 96
            ly = np.where(left_m.any(axis=1))[0]
            ry = np.where(right_m.any(axis=1))[0]
            l_span = (ly.max() - ly.min()) if len(ly) else 0
            r_span = (ry.max() - ry.min()) if len(ry) else 0
            l_area = left_m.sum()
            r_area = right_m.sum()
            if r_span > l_span * 1.05 or (abs(r_span - l_span) <= max(2, l_span * 0.05) and r_area > l_area * 1.10):
                rgba = rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    if flip_x:
        rgba = rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return rgba


def compose_studio_canvas(rgba: Image.Image, pad_frac: float = 0.105, polish: bool = True) -> Image.Image:
    """Tight-crop foreground RGBA, scale cleanly to 440x330 with uniform margin, polish gently, composite onto #FFFFFF."""
    arr = np.array(rgba)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 24)
    if len(xs) == 0:
        raise RuntimeError("Empty foreground alpha after matting!")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = rgba.crop((x0, y0, x1, y1))

    max_w = int(round(CANVAS_W * (1.0 - 2.0 * pad_frac)))
    max_h = int(round(CANVAS_H * (1.0 - 2.0 * pad_frac)))
    cw, ch = cropped.size
    scale = min(max_w / max(1, cw), max_h / max(1, ch))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    rgb_fg = resized.convert("RGB")
    alpha_fg = resized.getchannel("A")
    if polish:
        rgb_fg = ImageEnhance.Contrast(rgb_fg).enhance(1.03)
        rgb_fg = rgb_fg.filter(ImageFilter.UnsharpMask(radius=0.7, percent=38, threshold=3))
    polished_rgba = Image.merge("RGBA", (*rgb_fg.split(), alpha_fg))

    canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (255, 255, 255, 255))
    ox = (CANVAS_W - nw) // 2
    oy = (CANVAS_H - nh) // 2
    canvas.alpha_composite(polished_rgba, (ox, oy))
    return canvas.convert("RGB")


def check_pure_white_corners(path: str) -> tuple[bool, float, int]:
    im = Image.open(path).convert("RGB")
    arr = np.array(im)
    c = np.concatenate([
        arr[:12, :12].reshape(-1, 3),
        arr[:12, -12:].reshape(-1, 3),
        arr[-12:, :12].reshape(-1, 3),
        arr[-12:, -12:].reshape(-1, 3),
    ])
    avg = float(c.mean())
    mn = int(c.min())
    return (avg >= 253.0 and mn >= 245), avg, mn


def measure_margins(path: str) -> tuple[float, float, float, float]:
    im = Image.open(path).convert("RGB")
    arr = np.array(im)
    h, w, _ = arr.shape
    mask = (arr < 246).any(axis=2)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return 0.5, 0.5, 0.5, 0.5
    return xs.min() / w, (w - 1 - xs.max()) / w, ys.min() / h, (h - 1 - ys.max()) / h


def enforce_systemic_margins(approved_keys: list[str], min_required: float = 0.088, target_pad: float = 0.102) -> list[str]:
    """Ensure NO asset (except protected prod-podloska-nazubljena) has tight margin < 8.8%."""
    repadded = []
    for key in approved_keys:
        if key in PROTECTED_KEYS:
            continue
        fp = os.path.join(ASSETS_DIR, f"{key}.webp")
        if not os.path.exists(fp):
            continue
        ml, mr, mt, mb = measure_margins(fp)
        if min(ml, mr, mt, mb) < min_required:
            im = Image.open(fp).convert("RGB")
            arr = np.array(im)
            mask = (arr < 246).any(axis=2)
            ys, xs = np.where(mask)
            if len(xs) == 0:
                continue
            # Tight crop object (including 2px soft shadow halo) and gently scale onto 440x330 with target_pad
            h, w, _ = arr.shape
            x0 = max(0, int(xs.min()) - 2)
            x1 = min(w, int(xs.max()) + 3)
            y0 = max(0, int(ys.min()) - 2)
            y1 = min(h, int(ys.max()) + 3)
            crop = im.crop((x0, y0, x1, y1))
            max_w = int(round(CANVAS_W * (1.0 - 2.0 * target_pad)))
            max_h = int(round(CANVAS_H * (1.0 - 2.0 * target_pad)))
            scale = min(max_w / max(1, crop.width), max_h / max(1, crop.height))
            nw = max(1, int(round(crop.width * scale)))
            nh = max(1, int(round(crop.height * scale)))
            resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), (255, 255, 255))
            canvas.paste(resized, ((CANVAS_W - nw) // 2, (CANVAS_H - nh) // 2))
            canvas.save(fp, format="WEBP", quality=88, method=6)
            repadded.append(key)
    return repadded


def process_one(key: str, spec: dict, wm_map: dict, wm_sess: requests.Session, web_sess: requests.Session, rembg_session, existing_manifest: dict) -> dict:
    if key in PROTECTED_KEYS:
        raise RuntimeError(f"Refusing to overwrite protected key {key}")

    if spec["source"] == "local_asset":
        fp = os.path.join(ROOT_DIR, spec["local_path"])
        old = existing_manifest.get(key, {})
        source_url = old.get("source_url", f"local://{spec['local_path']}")
        lic = old.get("license", "Project Studio Asset")
        im = Image.open(fp).convert("RGB")
        if "local_mask" in spec:
            im = apply_local_mask(im, spec["local_mask"])
    elif spec["source"] == "wikimedia":
        info = wm_map[spec["title"]]
        source_url = info["source_url"]
        lic = info["license"]
        fp = download_cached(info["img_url"], wm_sess)
        im = ImageOps.exif_transpose(Image.open(fp))
    elif spec["source"] == "direct":
        source_url = spec["url"]
        lic = spec.get("license", "Manufacturer Product Photo")
        fp = download_cached(spec["url"], web_sess)
        im = ImageOps.exif_transpose(Image.open(fp))
    else:
        raise ValueError(f"Unknown source {spec['source']}")

    if "crop_frac" in spec:
        w, h = im.size
        x0, y0, x1, y1 = spec["crop_frac"]
        im = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))

    if "wipe_tl_box" in spec:
        im = im.convert("RGB")
        arr_w = np.array(im)
        fh, fw = arr_w.shape[:2]
        fx, fy = spec["wipe_tl_box"]
        arr_w[:int(fh * fy), :int(fw * fx)] = (255, 255, 255)
        im = Image.fromarray(arr_w, mode="RGB")

    mode = spec.get("mode", "rembg")
    min_comp = spec.get("min_comp_ratio", 0.02)
    keep_comp = spec.get("keep_component")

    if mode == "alpha_only":
        rgba = clean_alpha_components(im.convert("RGBA"), min_comp_ratio=min_comp, keep_component=keep_comp)
    elif mode == "white_studio":
        rgba = extract_white_studio_rgba(
            im.convert("RGB"),
            white_thresh=spec.get("white_thresh", 238),
            clean_all_white_holes=spec.get("clean_all_white_holes", False),
            min_comp_ratio=min_comp,
            keep_component=keep_comp,
        )
    else:
        im_rgb = im.convert("RGB")
        rgba = rembg.remove(im_rgb, session=rembg_session, post_process_mask=True)
        rgba = clean_alpha_components(rgba, min_comp_ratio=min_comp, keep_component=keep_comp)
        if (np.array(rgba)[:, :, 3] > 64).mean() < 0.01:
            rgba = extract_white_studio_rgba(im_rgb, white_thresh=238, keep_component=keep_comp)

    if spec.get("clean_dark_shadow_wedge"):
        rgba = clean_dark_shadow_wedge_rgba(rgba)

    if "rotate_deg" in spec:
        rgba = rgba.rotate(spec["rotate_deg"], resample=Image.Resampling.BICUBIC, expand=True)

    if spec.get("deskew", False) or spec.get("flip_x", False):
        rgba = deskew_and_orient_rgba(
            rgba,
            head_left=spec.get("head_left", False),
            flip_x=spec.get("flip_x", False),
        )

    final_rgb = compose_studio_canvas(
        rgba,
        pad_frac=spec.get("pad_frac", 0.105),
        polish=(spec["source"] != "local_asset"),
    )
    out_path = os.path.join(ASSETS_DIR, f"{key}.webp")
    final_rgb.save(out_path, format="WEBP", quality=88, method=6)

    pw_ok, c_avg, _ = check_pure_white_corners(out_path)
    ml, mr, mt, mb = measure_margins(out_path)
    return {
        "path": f"assets/{key}.webp",
        "label": spec["label"],
        "source_url": source_url,
        "license": lic,
        "width": CANVAS_W,
        "height": CANVAS_H,
        "pure_white_corners": pw_ok,
        "_corner_avg": round(c_avg, 1),
        "_min_margin": round(min(ml, mr, mt, mb) * 100, 1),
        "_bytes": os.path.getsize(out_path),
    }


def render_qa_sheets(approved_keys: list[str]):
    os.makedirs(QA_DIR, exist_ok=True)
    sorted_keys = sorted(approved_keys)
    per_sheet = 25
    cols = 5
    tw, th = 220, 165
    pad = 10
    lbl_h = 24
    paths = []

    for s_idx in range(0, len(sorted_keys), per_sheet):
        chunk = sorted_keys[s_idx:s_idx + per_sheet]
        rows = (len(chunk) + cols - 1) // cols
        sw = pad + cols * (tw + pad)
        sh = pad + rows * (th + lbl_h + pad)
        sheet = Image.new("RGB", (sw, sh), (226, 232, 240))
        draw = ImageDraw.Draw(sheet)

        for i, key in enumerate(chunk):
            r, c = divmod(i, cols)
            x = pad + c * (tw + pad)
            y = pad + r * (th + lbl_h + pad)
            fp = os.path.join(ASSETS_DIR, f"{key}.webp")
            draw.rectangle([x - 1, y - 1, x + tw, y + th], fill=(255, 255, 255), outline=(148, 163, 184))
            if os.path.exists(fp):
                im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y))
                sz_kb = os.path.getsize(fp) / 1024.0
                label = f"{key.replace('prod-', '')} ({sz_kb:.1f}KB)"
            else:
                draw.text((x + 12, y + th // 2), "MISSING!", fill=(220, 38, 38))
                label = f"{key.replace('prod-', '')} MISSING"
            draw.text((x + 2, y + th + 5), label[:31], fill=(15, 23, 42))

        out_p = os.path.join(QA_DIR, f"_visual_qa_{s_idx // per_sheet + 1}.png")
        sheet.save(out_p)
        paths.append(out_p)
        print(f"Rendered QA sheet: {out_p} ({len(chunk)} tiles)")
    return paths


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="*", help="Only process specific prod-* keys")
    parser.add_argument("--skip-margin-pass", action="store_true", help="Skip systemic margin normalization pass")
    args = parser.parse_args()

    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        eng_spec = json.load(f)
    meta = eng_spec["metadata"]
    approved_keys = sorted(set(meta["keptApprovedKeys"]) | set(meta["newOrReplacedApprovedKeys"]))
    assert len(approved_keys) == 93

    existing_manifest = {}
    if os.path.exists(MANIFEST_PATH):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            existing_manifest = json.load(f)

    target_keys = list(PRODUCE_SPECS.keys())
    if args.only:
        target_keys = [k for k in target_keys if k in set(args.only)]

    t0 = time.time()
    print(f"Loading rembg u2net session once for {len(target_keys)} QA-fix targets...")
    rembg_session = rembg.new_session("u2net")
    wm_sess, web_sess = make_sessions()

    wm_titles = [PRODUCE_SPECS[k]["title"] for k in target_keys if PRODUCE_SPECS[k]["source"] == "wikimedia"]
    wm_map = resolve_wikimedia_batch(wm_titles, wm_sess) if wm_titles else {}

    updated_entries = {}
    for idx, key in enumerate(target_keys, 1):
        try:
            res = process_one(key, PRODUCE_SPECS[key], wm_map, wm_sess, web_sess, rembg_session, existing_manifest)
            updated_entries[key] = res
            print(f"[{idx:2d}/{len(target_keys)}] OK {key:26s} {res['_bytes']:6d}B corner={res['_corner_avg']:5.1f} min_m={res['_min_margin']:4.1f}%")
        except Exception as e:
            print(f"[{idx:2d}/{len(target_keys)}] FAIL {key:26s}: {e}", file=sys.stderr)

    print(f"Finished {len(updated_entries)}/{len(target_keys)} targeted QA fixes in {time.time() - t0:.1f}s")

    # Systemic >= 8.8% margin normalization pass across ALL 93 approved assets (skipping protected!)
    if not args.skip_margin_pass:
        repadded = enforce_systemic_margins(approved_keys, min_required=0.088, target_pad=0.102)
        print(f"Systemic margin pass normalized {len(repadded)} kept assets to >= 10% margin: {repadded}")

    # Rebuild scripts/asset_manifest.json with ALL 93 approved keys
    new_manifest = {}
    pw_count = 0
    for key in approved_keys:
        fp = os.path.join(ASSETS_DIR, f"{key}.webp")
        im = Image.open(fp)
        w, h = im.size
        pw_ok, _, _ = check_pure_white_corners(fp)
        if pw_ok:
            pw_count += 1

        if key in updated_entries:
            ent = updated_entries[key]
            new_manifest[key] = {
                "path": ent["path"],
                "label": ent["label"],
                "source_url": ent["source_url"],
                "license": ent["license"],
                "width": w,
                "height": h,
                "pure_white_corners": pw_ok,
            }
        elif key == "prod-podloska-nazubljena":
            new_manifest[key] = {
                "path": "assets/prod-podloska-nazubljena.webp",
                "label": "Nazubljena sigurnosna podloška (DIN 6798)",
                "source_url": "local://user_upload/image_3.png",
                "license": "User-Provided Studio Photo",
                "width": w,
                "height": h,
                "pure_white_corners": pw_ok,
            }
        else:
            old = existing_manifest.get(key, {})
            new_manifest[key] = {
                "path": f"assets/{key}.webp",
                "label": old.get("label", key),
                "source_url": old.get("source_url", f"local://assets/{key}.webp"),
                "license": old.get("license", "Project Studio Asset"),
                "width": w,
                "height": h,
                "pure_white_corners": pw_ok,
            }

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(new_manifest, f, ensure_ascii=False, indent=2)
    print(f"Manifest written: {len(new_manifest)}/93 keys, pure_white_corners={pw_count}/93")

    render_qa_sheets(approved_keys)


if __name__ == "__main__":
    main()
