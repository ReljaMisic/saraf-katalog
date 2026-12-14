#!/usr/bin/env python3
"""
TR. Šaraf (Bijeljina) — Real-Photo Product Asset Fetcher & Studio Normalizer
Queries live Wikimedia Commons API and Openverse API for 56 curated real hardware
photographs, normalizes every image onto a 440x330 pure #ffffff WebP canvas,
verifies all 19 kept studio WebP assets, writes scripts/asset_manifest.json,
and renders labeled QA contact sheets (_qa_photos_1..4.png).
"""
import argparse
import hashlib
import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from PIL import Image, ImageChops, ImageDraw, ImageOps

# Prefer IPv4 to avoid IPv6 unreachable connect delays in container environments
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(*args, **kwargs):
    res = [r for r in _orig_getaddrinfo(*args, **kwargs) if r[0] == socket.AF_INET]
    return res or _orig_getaddrinfo(*args, **kwargs)
socket.getaddrinfo = _ipv4_getaddrinfo

ROOT_DIR = "/home/antigravity/saraf-katalog"
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
MANIFEST_PATH = os.path.join(SCRIPTS_DIR, "asset_manifest.json")
CACHE_DIR = os.environ.get("SARAF_PHOTO_CACHE", "/tmp/saraf_photo_cache")

CANVAS_W, CANVAS_H = 440, 330
UA = "SarafCatalogBuilder/1.0 (https://saraf-bijeljina.example; catalog@saraf-bijeljina.example)"

KEPT_ASSETS = {
    "prod-masinski-vijak": {
        "label": "Mašinski vijak (puni navoj DIN 933)",
        "source_url": "local://scripts/build_assets.py#prod_masinski_vijak",
        "license": "Project Studio Asset",
    },
    "prod-imbus-upusteni": {
        "label": "Imbus vijak sa upuštenom glavom (DIN 7991)",
        "source_url": "local://scripts/build_assets.py#prod_imbus_upusteni",
        "license": "Project Studio Asset",
    },
    "prod-vijak-lim": {
        "label": "Samobušeći vijak za lim šestougaona glava (DIN 7504 K)",
        "source_url": "local://scripts/build_assets.py#prod_vijak_lim",
        "license": "Project Studio Asset",
    },
    "prod-vijak-drvo": {
        "label": "Vijak za drvo i ivericu (upuštena glava PZ)",
        "source_url": "local://scripts/build_assets.py#prod_vijak_drvo",
        "license": "Project Studio Asset",
    },
    "prod-matica": {
        "label": "Matica šestostrana (DIN 934)",
        "source_url": "local://scripts/build_assets.py#prod_matica",
        "license": "Project Studio Asset",
    },
    "prod-podloska": {
        "label": "Podloška ravna (DIN 125 / DIN 9021)",
        "source_url": "local://scripts/build_assets.py#prod-podloska",
        "license": "Project Studio Asset",
    },
    "prod-anker": {
        "label": "Ekspanzioni anker vijak za beton",
        "source_url": "local://scripts/build_assets.py#prod-anker",
        "license": "Project Studio Asset",
    },
    "prod-tipl": {
        "label": "Najlonski i udarni tipl",
        "source_url": "local://scripts/build_assets.py#prod-tipl",
        "license": "Project Studio Asset",
    },
    "prod-pop-nitna": {
        "label": "Pop nitna (zakovica DIN 7337)",
        "source_url": "local://scripts/build_assets.py#prod-pop-nitna",
        "license": "Project Studio Asset",
    },
    "prod-burgija-metal": {
        "label": "Burgija za metal HSS / HSS-Co",
        "source_url": "local://scripts/build_assets.py#prod-burgija-metal",
        "license": "Project Studio Asset",
    },
    "prod-burgija-beton": {
        "label": "Burgija za beton SDS Plus / SDS Max",
        "source_url": "local://scripts/build_assets.py#prod-burgija-beton",
        "license": "Project Studio Asset",
    },
    "prod-rezna-ploca": {
        "label": "Rezna i brusna ploča za metal i kamen",
        "source_url": "local://scripts/build_assets.py#prod-rezna-ploca",
        "license": "Project Studio Asset",
    },
    "prod-kljuc-gedora": {
        "label": "Kombinovani viljuškasto-okasti ključ",
        "source_url": "local://scripts/build_assets.py#prod-kljuc-gedora",
        "license": "Project Studio Asset",
    },
    "prod-brava-katanac": {
        "label": "Katanac sigurnosni",
        "source_url": "local://scripts/build_assets.py#prod-brava-katanac",
        "license": "Project Studio Asset",
    },
    "prod-sarka-vezni": {
        "label": "Šarka i baglama za vrata",
        "source_url": "local://scripts/build_assets.py#prod-sarka-vezni",
        "license": "Project Studio Asset",
    },
    "prod-tockic": {
        "label": "Montažni i transportni točkić",
        "source_url": "local://scripts/build_assets.py#prod-tockic",
        "license": "Project Studio Asset",
    },
    "prod-elektroda": {
        "label": "Elektroda za zavarivanje",
        "source_url": "local://scripts/build_assets.py#prod-elektroda",
        "license": "Project Studio Asset",
    },
    "prod-htz-rukavice": {
        "label": "Zaštitne radne HTZ rukavice",
        "source_url": "local://scripts/build_assets.py#prod-htz-rukavice",
        "license": "Project Studio Asset",
    },
    "prod-trake-vezice": {
        "label": "PVC vezice (stezne trake)",
        "source_url": "local://scripts/build_assets.py#prod-trake-vezice",
        "license": "Project Studio Asset",
    },
}

# 56 real-photo assets (1 replacement + 55 new)
PHOTO_SPECS = {
    # --- Vijčana roba (14) ---
    "prod-vijak-din931": {
        "label": "Mašinski vijak sa delimičnim navojem (DIN 931)",
        "source": "wikimedia",
        "title": "File:Din 931 Inoxidable.jpg",
    },
    "prod-imbus-vijak": {
        "label": "Imbus vijak sa cilindričnom glavom (DIN 912)",
        "source": "wikimedia",
        "title": "File:Din 912.jpg",
        "crop_frac": (0.04, 0.12, 0.96, 0.88),
        "bg_mode": "studio_flood",
        "force": True,
        "floor_min": 180,
        "thresh_min": 175,
        "sat_max": 75,
        "dist_max": 75,
    },
    "prod-vijak-upusteni": {
        "label": "Mašinski vijak sa upuštenom glavom krstasti (DIN 965)",
        "source": "wikimedia",
        "title": "File:Countersunk Head Phillips Screw.jpg",
        "bg_mode": "tight_frame",
    },
    "prod-imbus-crv": {
        "label": "Imbus vijak bez glave / crv (DIN 914)",
        "source": "wikimedia",
        "title": "File:Din 914.jpg",
        "crop_frac": (0.05, 0.12, 0.95, 0.88),
        "bg_mode": "studio_flood",
        "force": True,
        "floor_min": 180,
        "thresh_min": 175,
        "sat_max": 75,
        "dist_max": 75,
    },
    "prod-vijak-lim-krstasti": {
        "label": "Vijak za lim i samobušeći krstasti (DIN 7504 N/P / DIN 7981)",
        "source": "wikimedia",
        "title": "File:Phillips screw.jpg",
    },
    "prod-vijak-drvo-571": {
        "label": "Vijak za drvo šestougaoni / tirfon (DIN 571)",
        "source": "wikimedia",
        "title": "File:Lag bolt screw - Din 571 (edited).png",
        "desat_magenta": True,
    },
    "prod-vijak-gips": {
        "label": "Vijak za gips / regips crni",
        "source": "wikimedia",
        "title": "File:Drywall screw.png",
    },
    "prod-torban": {
        "label": "Torban vijak sa oblim vrhom i kvadratnim vratom (DIN 603)",
        "source": "wikimedia",
        "title": "File:Din 603 8.8.jpg",
        "bg_mode": "studio_flood_holes",
        "force": True,
        "pad_preflood": 8,
        "warm_halo": True,
        "warm_halo_xmin": 0.0,
        "floor_min": 170,
        "thresh_min": 165,
        "sat_max": 95,
        "dist_max": 95,
    },
    "prod-hangar": {
        "label": "Hangar vijak sa dvostrukim navojem",
        "source": "wikimedia",
        "title": "File:Hanger bolt.jpg",
        "crop_frac": (0.06, 0.08, 0.94, 0.92),
        "bg_mode": "tight_frame",
    },
    "prod-matica-samokociva": {
        "label": "Samokočiva matica sa najlonskim prstenom (DIN 985)",
        "source": "wikimedia",
        "title": "File:Nylon Lock Nut.png",
        "bg_mode": "tight_frame",
    },
    "prod-matica-slepa": {
        "label": "Slijepa (kapa) matica i produžena navrtka",
        "source": "wikimedia",
        "title": "File:Domed cap nut.jpg",
        "crop_frac": (0.06, 0.06, 0.94, 0.94),
        "bg_mode": "studio_flood",
        "force": True,
        "floor_min": 195,
        "thresh_min": 190,
        "dist_max": 26,
    },
    "prod-podloska-feder": {
        "label": "Opružna (feder) podloška (DIN 127)",
        "source": "wikimedia",
        "title": "File:Гровер2.png",
        "bg_mode": "studio_flood_holes",
    },
    "prod-navojna-sipka": {
        "label": "Navojna šipka (DIN 975)",
        "source": "wikimedia",
        "title": "File:Threaded rods of different sizes.png",
        "bg_mode": "tight_frame",
    },
    "prod-rascjepka-ekser": {
        "label": "Rascjepka, elastični zatik i ekser",
        "source": "wikimedia",
        "title": "File:Clous Carvelle Rivierre.JPG",
    },

    # --- Potrošni materijal i oprema (20) ---
    "prod-zica-co2": {
        "label": "Bakrena CO2 žica za zavarivanje (MIG/MAG)",
        "source": "wikimedia",
        "title": "File:Alambre de cobre.JPG",
        "crop_frac": (0.15, 0.12, 0.85, 0.88),
        "bg_mode": "tight_frame",
    },
    "prod-maska-varenje": {
        "label": "Maska i naočare za zavarivanje",
        "source": "wikimedia",
        "title": "File:Speedglas.jpg",
    },
    "prod-lemilica": {
        "label": "Električna lemilica i pribor",
        "source": "wikimedia",
        "title": "File:Soldering iron (UK Plug).jpg",
    },
    "prod-plinska-boca": {
        "label": "Plinski brener i reduktor pritiska",
        "source": "wikimedia",
        "title": "File:Propane torch with handle and hose in Tuntorp 1.jpg",
        "bg_mode": "studio_flood",
    },
    "prod-silikon-lepak": {
        "label": "Silikon i diht masa u kartuši",
        "source": "openverse",
        "openverse_id": "1f9ba1c4-d2af-484a-a836-44cd09ed3d7a",
        "fallback_q": "silicone sealant cartridge",
    },
    "prod-pistolj-silikon": {
        "label": "Pištolj za silikon",
        "source": "openverse",
        "openverse_id": "4aa70281-38c1-4fe3-93b8-a995ec51bb14",
        "fallback_q": "caulking gun",
    },
    "prod-pistolj-pjena": {
        "label": "Pištolj za pur pjenu",
        "source": "openverse",
        "openverse_id": "0ef256d3-c3ca-448b-a1ad-1c4320eb80b9",
        "fallback_q": "polyurethane foam gun",
        "crop_frac": (0.15, 0.04, 0.88, 0.82),
        "bg_mode": "tight_frame",
    },
    "prod-pur-pjena": {
        "label": "Pur (montažna) pjena",
        "source": "wikimedia",
        "title": "File:Edge-Sealer, in a 14 oz aerosol can (15331832695).jpg",
    },
    "prod-sprej-hemija": {
        "label": "Tehnički sprej (mazivo, cink, čistač)",
        "source": "wikimedia",
        "title": "File:2023 WD-40.jpg",
    },
    "prod-lepak-tuba": {
        "label": "Lepak u tubi i dvokomponentni epoksid",
        "source": "wikimedia",
        "title": "File:2g ACE All-Purpose Super Glue tube.png",
    },
    "prod-pistolj-lakiranje": {
        "label": "Pištolj za lakiranje HVLP sa gornjom posudom",
        "source": "wikimedia",
        "title": "File:پیستوله رنگ حرفه ای سه تنظیم ایتالکو مدل ITALCO TTS.jpg",
    },
    "prod-pneumatika-spojnica": {
        "label": "Pneumatska spojnica (brzi kuplung)",
        "source": "wikimedia",
        "title": "File:Rtc-serie-171.08-gruppe.jpg",
    },
    "prod-crijevo-vazduh": {
        "label": "Spiralno pneumatsko crijevo za vazduh",
        "source": "wikimedia",
        "title": "File:Air line hose types.png",
        "crop_frac": (0.02, 0.03, 0.49, 0.77),
    },
    "prod-manometar-gume": {
        "label": "Pištolj za duvanje guma sa manometrom",
        "source": "wikimedia",
        "title": "File:Porsche Tire Pressure Gauge (9207945919).jpg",
        "bg_mode": "tight_frame",
    },
    "prod-htz-naocare": {
        "label": "Zaštitne HTZ naočare",
        "source": "wikimedia",
        "title": "File:2023 Okulary ochronne (1).jpg",
        "crop_frac": (0.04, 0.08, 0.96, 0.92),
        "bg_mode": "tight_frame",
    },
    "prod-selna": {
        "label": "Šelna (obujmica) za crijevo",
        "source": "wikimedia",
        "title": "File:Abrazadera Asfa “S” Titanio.jpg",
        "bg_mode": "studio_flood_holes",
    },
    "prod-traka-izolir": {
        "label": "Izolir i krep (molerska) traka",
        "source": "wikimedia",
        "title": "File:Electrical-tape black.jpg",
        "bg_mode": "tight_frame",
    },
    "prod-lampa-led": {
        "label": "Ručna i naglavna LED baterijska lampa",
        "source": "wikimedia",
        "title": "File:Flashlight.jpg",
    },
    "prod-reflektor-led": {
        "label": "Prenosni LED reflektor",
        "source": "wikimedia",
        "title": "File:Bauleuchte Akku 2020 by-RaBoe001 DxO.jpg",
        "bg_mode": "tight_frame",
    },
    "prod-domacinstvo": {
        "label": "Vodovodni ventil, fiting i oprema za domaćinstvo",
        "source": "wikimedia",
        "title": "File:Brass-Ball-Valve MF Butterfly 12592-360x480 (4999932531).jpg",
        "bg_mode": "tight_frame",
    },

    # --- Alat i oprema (13) ---
    "prod-burgija-drvo": {
        "label": "Burgija / svrdlo za drvo",
        "source": "wikimedia",
        "title": "File:4 drill bit.png",
    },
    "prod-kruna-testera": {
        "label": "Kruna za bušenje / krunska testera",
        "source": "openverse",
        "openverse_id": "bc32ea99-2095-43e6-a333-a9e833a7bc50",
        "fallback_q": "hole saw drill bit",
        "crop_frac": (0.10, 0.14, 0.88, 0.88),
        "bg_mode": "tight_frame",
    },
    "prod-dijamantska-ploca": {
        "label": "Dijamantska rezna ploča za beton i keramiku",
        "source": "wikimedia",
        "title": "File:Disco Diamante.jpg",
        "crop_frac": (0.10, 0.02, 0.90, 0.83),
        "bg_mode": "dark_flood",
        "max_val": 36,
    },
    "prod-kruzna-pila": {
        "label": "Kružna testera za drvo i metal",
        "source": "wikimedia",
        "title": "File:Einteiliges Kreissäge Blatt.jpg",
        "bg_mode": "studio_flood",
        "force": True,
        "floor_min": 165,
        "thresh_min": 160,
        "sat_max": 28,
        "dist_max": 55,
    },
    "prod-smirgl": {
        "label": "Brusni disk / lamelasti šmirgl",
        "source": "wikimedia",
        "title": "File:Klingspor SMT324 flap disc 1.jpg",
    },
    "prod-gedora-racna": {
        "label": "Račna i set nasadnih ključeva (gedore)",
        "source": "wikimedia",
        "title": "File:Socket wrench and sockets.JPG",
        "crop_frac": (0.02, 0.06, 0.98, 0.94),
        "bg_mode": "tight_frame",
    },
    "prod-kljuc-imbus": {
        "label": "Set imbus / torx L-ključeva",
        "source": "wikimedia",
        "title": "File:Имбусовые Г-образные ключи.jpg",
    },
    "prod-klijesta": {
        "label": "Kombinovana i sjekača kliješta",
        "source": "wikimedia",
        "title": "File:2023 Kombinerki (1).jpg",
    },
    "prod-odvijac": {
        "label": "Odvijači i ispitivač napona",
        "source": "wikimedia",
        "title": "File:Black screwdriver.png",
    },
    "prod-cekic": {
        "label": "Bravarski čekić i dlijeto",
        "source": "wikimedia",
        "title": "File:Claw-hammer.jpg",
    },
    "prod-metar-libela": {
        "label": "Metar, libela (vaservaga) i šubler",
        "source": "wikimedia",
        "title": "File:Measuring-tape.jpg",
    },
    "prod-bitovi-ureznica": {
        "label": "Set bitova, ureznice i nareznice",
        "source": "wikimedia",
        "title": "File:Screwdriver set with great variety of bits and ratchet screwdriver.jpg",
        "crop_frac": (0.04, 0.04, 0.96, 0.96),
        "bg_mode": "tight_frame",
    },
    "prod-cetka-celicna": {
        "label": "Čelična lončasta i ručna četka",
        "source": "wikimedia",
        "title": "File:Staalbostels Roterend.JPG",
        "bg_mode": "tight_frame",
    },

    # --- Okov, Ankeri & Sajle (9) ---
    "prod-brava-cilindar": {
        "label": "Cilindar uložak i brava za vrata",
        "source": "wikimedia",
        "title": "File:DOM Security Lock and Key.JPG",
        "bg_mode": "tight_frame",
    },
    "prod-kvaka-reza": {
        "label": "Kvaka, reza i zasun za vrata",
        "source": "wikimedia",
        "title": "File:A detailed view highlights a brass door handle attached to a white wooden door.jpg",
        "crop_frac": (0.10, 0.08, 0.98, 0.92),
        "bg_mode": "tight_frame",
    },
    "prod-klizac-vodjica": {
        "label": "Klizač za ladice i vođica za kliznu kapiju",
        "source": "wikimedia",
        "title": "File:Telescopic Rail.jpg",
    },
    "prod-ugaonik-lim": {
        "label": "Pocinkovani ugaonik i vezni lim",
        "source": "wikimedia",
        "title": "File:Gray angle bracket - 12.5 cm - A.jpg",
        "crop_frac": (0.10, 0.12, 0.90, 0.88),
        "bg_mode": "tight_frame",
    },
    "prod-hemijski-anker": {
        "label": "Hemijski anker (injekcioni malter)",
        "source": "wikimedia",
        "title": "File:FIS300.JPG",
        "bg_mode": "tight_frame",
    },
    "prod-sajla-lanac": {
        "label": "Čelična / INOX sajla i lanac",
        "source": "wikimedia",
        "title": "File:Steel wire rope.png",
        "bg_mode": "tight_frame",
    },
    "prod-spaner-karabinjer": {
        "label": "Španer (DIN 1480) i karabinjer",
        "source": "wikimedia",
        "title": "File:Cheap carabiners.JPG",
        "bg_mode": "studio_flood_holes",
    },
    "prod-skopac-kuka": {
        "label": "Škopac, žabica za sajlu i okasti vijak",
        "source": "wikimedia",
        "title": "File:Stainless steel shackle.jpg",
        "crop_frac": (0.12, 0.04, 0.88, 0.96),
        "bg_mode": "tight_frame",
    },
    "prod-gurtna": {
        "label": "Španer traka (gurtna) za teret",
        "source": "wikimedia",
        "title": "File:Custom made tie down strap.jpg",
    },
}


def fetch_json_cached(url: str, sleep_s=0.3) -> dict:
    api_cache = os.path.join(CACHE_DIR, "api")
    os.makedirs(api_cache, exist_ok=True)
    cp = os.path.join(api_cache, hashlib.sha256(url.encode("utf-8")).hexdigest()[:24] + ".json")
    if os.path.exists(cp):
        with open(cp, "r", encoding="utf-8") as f:
            return json.load(f)
    for attempt in range(4):
        time.sleep(sleep_s)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read().decode("utf-8")
                data = json.loads(raw)
                with open(cp, "w", encoding="utf-8") as f:
                    f.write(raw)
                return data
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                ra = e.headers.get("Retry-After")
                wait = float(ra) if ra and ra.isdigit() else 2.5 * (attempt + 1)
                time.sleep(wait)
            else:
                raise
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5)
    return {}


def download_cached(url: str, sleep_s=0.12) -> str:
    img_cache = os.path.join(CACHE_DIR, "img")
    os.makedirs(img_cache, exist_ok=True)
    ext = ".img"
    low = url.lower().split("?")[0]
    for e in (".jpg", ".jpeg", ".png", ".webp"):
        if low.endswith(e):
            ext = e
            break
    cp = os.path.join(img_cache, hashlib.sha256(url.encode("utf-8")).hexdigest()[:24] + ext)
    if os.path.exists(cp) and os.path.getsize(cp) > 500:
        return cp
    for attempt in range(4):
        time.sleep(sleep_s)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=18) as r:
                raw = r.read()
                if len(raw) < 500:
                    raise RuntimeError(f"Image too small ({len(raw)} bytes) from {url}")
                with open(cp, "wb") as f:
                    f.write(raw)
                return cp
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(2.5 * (attempt + 1))
            else:
                raise
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.2)
    raise RuntimeError(f"Failed downloading {url}")


def resolve_wikimedia_batch(titles: list[str]) -> dict:
    resolved = {}
    for i in range(0, len(titles), 15):
        chunk = titles[i:i + 15]
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query",
            "titles": "|".join(chunk),
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
            "iiurlwidth": 800,
            "format": "json",
        })
        data = fetch_json_cached(url)
        norm_map = {n["to"]: n["from"] for n in (data.get("query") or {}).get("normalized", [])}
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
            if t in norm_map:
                resolved[norm_map[t]] = info
    return resolved


def resolve_openverse_item(ov_id: str, fallback_q: str) -> dict:
    url = f"https://api.openverse.org/v1/images/{ov_id}/"
    try:
        it = fetch_json_cached(url)
        if it and (it.get("thumbnail") or it.get("url")):
            lic = (it.get("license") or "").upper()
            ver = it.get("license_version") or ""
            lic_str = f"CC {lic} {ver}".strip() if lic not in ("CC0", "PDM") else lic
            return {
                "img_url": it.get("url") or it.get("thumbnail"),
                "thumb_url": it.get("thumbnail"),
                "source_url": it.get("foreign_landing_url") or it.get("url"),
                "license": lic_str,
            }
    except Exception:
        pass
    q_url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({
        "q": fallback_q, "page_size": 5, "license_type": "commercial"
    })
    d = fetch_json_cached(q_url)
    for it in d.get("results", []):
        lic = (it.get("license") or "").upper()
        ver = it.get("license_version") or ""
        return {
            "img_url": it.get("url") or it.get("thumbnail"),
            "thumb_url": it.get("thumbnail"),
            "source_url": it.get("foreign_landing_url") or it.get("url"),
            "license": f"CC {lic} {ver}".strip() if lic not in ("CC0", "PDM") else lic,
        }
    raise RuntimeError(f"Could not resolve Openverse item {ov_id}")


def to_rgb_white_bg(im: Image.Image) -> tuple[Image.Image, bool]:
    im = ImageOps.exif_transpose(im)
    has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    if has_alpha:
        rgba = im.convert("RGBA")
        alpha = rgba.getchannel("A")
        w, h = rgba.size
        edge_alphas = [alpha.getpixel((x, 0)) for x in range(0, w, max(1, w // 24))]
        edge_alphas += [alpha.getpixel((x, h - 1)) for x in range(0, w, max(1, w // 24))]
        was_transparent = (sum(1 for a in edge_alphas if a < 20) / max(1, len(edge_alphas))) > 0.5
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        rgb = Image.alpha_composite(bg, rgba).convert("RGB")
        return rgb, was_transparent
    return im.convert("RGB"), False


def _border_stats(im: Image.Image, floor_min=216):
    w, h = im.size
    m = max(1, min(w, h) // 80)
    px = im.load()
    samples = []
    for x in range(m, w - m, max(1, w // 40)):
        samples.append(px[x, m])
        samples.append(px[x, h - 1 - m])
    for y in range(m, h - m, max(1, h // 40)):
        samples.append(px[m, y])
        samples.append(px[w - 1 - m, y])
    light = [c for c in samples if min(c) >= floor_min and (max(c) - min(c)) <= 24]
    ratio = len(light) / max(1, len(samples))
    src = light if light else samples
    if src:
        rs = sorted(c[0] for c in src)
        gs = sorted(c[1] for c in src)
        bs = sorted(c[2] for c in src)
        mid = len(src) // 2
        bg_rgb = (rs[mid], gs[mid], bs[mid])
    else:
        bg_rgb = (255, 255, 255)
    return ratio, bg_rgb


def clean_edge_connected_bg(
    im: Image.Image,
    thresh_min=None,
    sat_max=18,
    dist_max=None,
    clean_holes=False,
    floor_min=216,
    force=False,
    warm_halo=False,
    warm_halo_xmin=0.0,
    pad_preflood=0,
) -> tuple[Image.Image, bool]:
    im = im.copy()
    ratio, bg_rgb = _border_stats(im, floor_min=floor_min)
    if not force and ratio < 0.70:
        return im, False

    if pad_preflood > 0:
        im = ImageOps.expand(im, border=pad_preflood, fill=(255, 255, 255))

    w, h = im.size
    bg_min = min(bg_rgb)
    if dist_max is None:
        if bg_min >= 250:
            dist_max = 7
        elif bg_min >= 240:
            dist_max = 11
        elif bg_min >= 220:
            dist_max = 16
        else:
            dist_max = 22
    if thresh_min is None:
        thresh_min = max(170, bg_min - dist_max)

    px = im.load()
    m = min(2, max(0, min(w, h) // 100))
    xmin_px = int(warm_halo_xmin * w)

    def is_bg(rgb, x=w):
        r, g, b = rgb
        mn = min(r, g, b)
        mx = max(r, g, b)
        if mn >= 248 and (mx - mn) <= 10:
            return True
        if warm_halo and x >= xmin_px and r >= 175 and g >= 125 and (r - b) >= 24 and (r + g + b) >= 415:
            return True
        if mn >= thresh_min and (mx - mn) <= sat_max:
            d = max(abs(r - bg_rgb[0]), abs(g - bg_rgb[1]), abs(b - bg_rgb[2]))
            return d <= dist_max
        return False

    visited = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, m, h - 1, h - 1 - m):
            idx = y * w + x
            if not visited[idx] and is_bg(px[x, y], x):
                visited[idx] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, m, w - 1, w - 1 - m):
            idx = y * w + x
            if not visited[idx] and is_bg(px[x, y], x):
                visited[idx] = 1
                q.append((x, y))

    while q:
        x, y = q.popleft()
        if x > 0:
            ni = y * w + (x - 1)
            if not visited[ni] and is_bg(px[x - 1, y], x - 1):
                visited[ni] = 1
                q.append((x - 1, y))
        if x + 1 < w:
            ni = y * w + (x + 1)
            if not visited[ni] and is_bg(px[x + 1, y], x + 1):
                visited[ni] = 1
                q.append((x + 1, y))
        if y > 0:
            ni = (y - 1) * w + x
            if not visited[ni] and is_bg(px[x, y - 1], x):
                visited[ni] = 1
                q.append((x, y - 1))
        if y + 1 < h:
            ni = (y + 1) * w + x
            if not visited[ni] and is_bg(px[x, y + 1], x):
                visited[ni] = 1
                q.append((x, y + 1))

    halo = set()
    for y in range(h):
        row = y * w
        for x in range(w):
            if visited[row + x]:
                px[x, y] = (255, 255, 255)
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx]:
                        halo.add((nx, ny))

    for x, y in halo:
        r, g, b = px[x, y]
        mn = min(r, g, b)
        mx = max(r, g, b)
        if mn >= max(175, thresh_min - 8) and (mx - mn) <= sat_max + 4:
            t = min(1.0, max(0.0, (mn - (thresh_min - 8)) / 36.0))
            px[x, y] = (
                int(round(r + (255 - r) * t)),
                int(round(g + (255 - g) * t)),
                int(round(b + (255 - b) * t)),
            )

    if clean_holes and (min(bg_rgb) >= 210 or warm_halo):
        hi_floor = max(195, min(bg_rgb) - 12)
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                mn = min(r, g, b)
                mx = max(r, g, b)
                if warm_halo and x >= xmin_px and r >= 180 and g >= 135 and (r - b) >= 24 and (r + g + b) >= 435:
                    px[x, y] = (255, 255, 255)
                elif mn >= hi_floor and (mx - mn) <= 14:
                    d = max(abs(r - bg_rgb[0]), abs(g - bg_rgb[1]), abs(b - bg_rgb[2]))
                    if d <= 16:
                        px[x, y] = (255, 255, 255)

    return im, True


def clean_dark_connected_bg(im: Image.Image, max_val=40) -> Image.Image:
    im = im.copy()
    w, h = im.size
    px = im.load()

    def is_dark(rgb):
        return max(rgb) <= max_val

    visited = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and is_dark(px[x, y]):
                visited[idx] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and is_dark(px[x, y]):
                visited[idx] = 1
                q.append((x, y))

    while q:
        x, y = q.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                ni = ny * w + nx
                if not visited[ni] and is_dark(px[nx, ny]):
                    visited[ni] = 1
                    q.append((nx, ny))

    for y in range(h):
        row = y * w
        for x in range(w):
            if visited[row + x]:
                px[x, y] = (255, 255, 255)
    return im


def neutral_steel_magenta(im: Image.Image) -> Image.Image:
    im = im.copy()
    w, h = im.size
    px = im.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            if r > g + 14 and b > g - 4:
                lum = int(round(0.30 * r + 0.59 * g + 0.11 * b))
                px[x, y] = (lum, lum, lum)
    return im


def trim_white_bbox(im: Image.Image, diff_thresh=10):
    bg = Image.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg).convert("L")
    mask = diff.point(lambda p: 255 if p > diff_thresh else 0)
    bbox = mask.getbbox()
    return im.crop(bbox) if bbox else im


def normalize_to_webp(src_path: str, out_path: str, spec: dict):
    with Image.open(src_path) as raw:
        im, was_alpha = to_rgb_white_bg(raw)

    crop_frac = spec.get("crop_frac")
    if crop_frac:
        w, h = im.size
        l, t, r, b = crop_frac
        im = im.crop((int(l * w), int(t * h), int(r * w), int(b * h)))

    if max(im.size) > 960:
        im.thumbnail((960, 960), Image.Resampling.LANCZOS)

    if spec.get("desat_magenta"):
        im = neutral_steel_magenta(im)

    bg_mode = spec.get("bg_mode", "auto")
    pad = spec.get("pad", 22)
    ratio, _ = _border_stats(im)
    is_studio_white = was_alpha or ratio >= 0.70

    if bg_mode == "dark_flood":
        im = clean_dark_connected_bg(im, max_val=spec.get("max_val", 38))
        im = trim_white_bbox(im)
        is_studio_white = True
    elif bg_mode in ("studio_flood", "studio_flood_holes"):
        im, did = clean_edge_connected_bg(
            im,
            thresh_min=spec.get("thresh_min"),
            sat_max=spec.get("sat_max", 18),
            dist_max=spec.get("dist_max"),
            clean_holes=(bg_mode == "studio_flood_holes"),
            floor_min=spec.get("floor_min", 216),
            force=spec.get("force", False),
            warm_halo=spec.get("warm_halo", False),
            warm_halo_xmin=spec.get("warm_halo_xmin", 0.0),
            pad_preflood=spec.get("pad_preflood", 0),
        )
        is_studio_white = was_alpha or did
        im = trim_white_bbox(im)
    elif bg_mode == "auto" and is_studio_white:
        if not was_alpha:
            im, _ = clean_edge_connected_bg(im, clean_holes=False)
        im = trim_white_bbox(im)
    else:
        im = trim_white_bbox(im, diff_thresh=8)
        is_studio_white = False
        pad = min(pad, 16)

    w, h = im.size
    avail_w = CANVAS_W - 2 * pad
    avail_h = CANVAS_H - 2 * pad
    scale = min(avail_w / max(1, w), avail_h / max(1, h))
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = im.resize((new_w, new_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), (255, 255, 255))
    ox = (CANVAS_W - new_w) // 2
    oy = (CANVAS_H - new_h) // 2

    if not is_studio_white:
        mask = Image.new("L", (new_w, new_h), 0)
        d = ImageDraw.Draw(mask)
        d.rounded_rectangle([0, 0, new_w - 1, new_h - 1], radius=14, fill=255)
        canvas.paste(resized, (ox, oy), mask)
        cd = ImageDraw.Draw(canvas)
        cd.rounded_rectangle([ox, oy, ox + new_w - 1, oy + new_h - 1], radius=14, outline=(224, 232, 240), width=1)
    else:
        canvas.paste(resized, (ox, oy))

    canvas.save(out_path, "WEBP", quality=84, method=6)


def render_qa_sheets(keys: list[str]) -> list[str]:
    per_sheet = 20
    sheets = []
    for s_idx in range(0, len(keys), per_sheet):
        chunk = keys[s_idx:s_idx + per_sheet]
        cols, cell_w, cell_h = 5, 250, 210
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (235, 240, 246))
        draw = ImageDraw.Draw(sheet)
        for i, k in enumerate(chunk):
            r, c = divmod(i, cols)
            x0, y0 = c * cell_w, r * cell_h
            p = os.path.join(ASSETS_DIR, f"{k}.webp")
            with Image.open(p) as im:
                sheet.paste(im.resize((220, 165), Image.Resampling.LANCZOS), (x0 + 15, y0 + 10))
            draw.rectangle([x0 + 15, y0 + 10, x0 + 235, y0 + 175], outline=(190, 204, 218), width=1)
            prefix = "[K] " if k in KEPT_ASSETS else ""
            draw.text((x0 + 15, y0 + 182), f"{prefix}{k}", fill=(12, 42, 68))
        sp = os.path.join(SCRIPTS_DIR, f"_qa_photos_{s_idx // per_sheet + 1}.png")
        sheet.save(sp)
        sheets.append(sp)
    return sheets


def main():
    parser = argparse.ArgumentParser(description="Fetch and normalize real hardware product photos.")
    parser.add_argument("--keys", nargs="*", help="Only process specific prod-* keys.")
    parser.add_argument("--no-qa", action="store_true", help="Skip rendering QA contact sheets.")
    args = parser.parse_args()

    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)

    # 1. Verify all 19 kept assets
    manifest = {}
    for k, info in KEPT_ASSETS.items():
        rel = f"assets/{k}.webp"
        full = os.path.join(ROOT_DIR, rel)
        if not os.path.exists(full):
            raise FileNotFoundError(f"Expected kept WebP missing: {full}")
        with Image.open(full) as im:
            assert im.size == (CANVAS_W, CANVAS_H), f"Unexpected size for {full}: {im.size}"
        manifest[k] = {
            "path": rel,
            "label": info["label"],
            "source_url": info["source_url"],
            "license": info["license"],
        }

    # 2. Resolve Wikimedia batch metadata
    wc_titles = [sp["title"] for sp in PHOTO_SPECS.values() if sp["source"] == "wikimedia"]
    wc_meta = resolve_wikimedia_batch(wc_titles)

    target_keys = set(args.keys) if args.keys else set(PHOTO_SPECS.keys())
    for idx, (k, sp) in enumerate(PHOTO_SPECS.items(), 1):
        rel = f"assets/{k}.webp"
        full = os.path.join(ROOT_DIR, rel)
        if sp["source"] == "wikimedia":
            meta = wc_meta.get(sp["title"])
            if not meta:
                raise KeyError(f"Wikimedia metadata missing for {sp['title']}")
        else:
            meta = resolve_openverse_item(sp["openverse_id"], sp["fallback_q"])

        manifest[k] = {
            "path": rel,
            "label": sp["label"],
            "source_url": meta["source_url"],
            "license": meta["license"],
        }

        if k not in target_keys:
            continue

        print(f"[{idx}/{len(PHOTO_SPECS)}] Processing {k} <- {meta['source_url']}")
        try:
            src_file = download_cached(meta["img_url"])
        except Exception:
            if meta.get("thumb_url"):
                src_file = download_cached(meta["thumb_url"])
            else:
                raise
        normalize_to_webp(src_file, full, sp)

    with open(MANIFEST_PATH, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)
    print(f"Wrote {MANIFEST_PATH} with {len(manifest)} entries.")

    if not args.no_qa:
        all_keys = list(KEPT_ASSETS.keys()) + list(PHOTO_SPECS.keys())
        sheets = render_qa_sheets(all_keys)
        print("Rendered QA sheets:", ", ".join(sheets))


if __name__ == "__main__":
    main()
