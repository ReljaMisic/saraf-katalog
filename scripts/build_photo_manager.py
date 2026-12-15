#!/usr/bin/env python3
"""
TR. Šaraf Bijeljina — Photo Manager Payload & Candidate Builder
Fast, subagent-free candidate fetcher + thumbnail bundler for `saraf_foto_menadzer.html`.
- Matches 25 priority split-groups across Sajle, Alat, Okov, and Potrošni materijal.
- Fetches 2-4 clean candidate photos per split-group via Wikimedia Commons & Openverse APIs
  (strictly excluding competitor fastener sites and watermarked stock domains).
- Encodes all 93+ existing `assets/prod-*.webp` files and candidate thumbnails as lightweight
  base64 WebP data URLs into `scratch/photo_manager_payload.json`.
- Saves full-resolution candidate URLs to `scripts/candidate_pool.json` for `apply_user_photos.py`.
- With `--inject <artifact.html>`, injects the JSON payload directly into the HTML artifact
  (avoiding huge LLM context writes).
"""
import argparse
import base64
import hashlib
import json
import os
import re
import socket
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO

import requests
from PIL import Image, ImageOps

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPTS_DIR, ".."))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
CATALOG_PATH = os.path.join(ROOT_DIR, "data", "catalog.json")
MANIFEST_PATH = os.path.join(SCRIPTS_DIR, "asset_manifest.json")
OVERRIDES_PATH = os.path.join(SCRIPTS_DIR, "user_image_overrides.json")
CANDIDATE_POOL_PATH = os.path.join(SCRIPTS_DIR, "candidate_pool.json")
SCRATCH_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e9ed8755-5731-4ce2-a844-1021712f24e6/scratch"
PAYLOAD_PATH = os.path.join(SCRATCH_DIR, "photo_manager_payload.json")
CACHE_DIR = os.environ.get("SARAF_MGR_CACHE", "/tmp/saraf_mgr_cand_cache")

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from produce_studio_assets import BLOCKED_DOMAINS, BROWSER_UA, WM_UA  # noqa: E402

# Prefer IPv4 to avoid IPv6 connect stalls
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_getaddrinfo(*args, **kwargs):
    res = [r for r in _orig_getaddrinfo(*args, **kwargs) if r[0] == socket.AF_INET]
    return res or _orig_getaddrinfo(*args, **kwargs)


socket.getaddrinfo = _ipv4_getaddrinfo

SPLIT_GROUPS = [
    # --- SAJLE, LANCI I TERETNI PRIBOR ---
    {
        "imgKey": "prod-zabica-sajla",
        "title": "Žabica i srce za sajlu",
        "catId": "sajle-lanci",
        "pattern": r"žabic|zabic|\bsrce\b",
        "queries": ["wire rope clip", "wire rope thimble", "Seilklemme"],
        "why": "Trenutno deli sliku D-škopca (`prod-skopac-kuka`).",
    },
    {
        "imgKey": "prod-spaner-zatezac",
        "title": "Španer / zatezač za sajlu i ogradu (DIN 1480)",
        "catId": "sajle-lanci",
        "pattern": r"španer|spaner|zateza",
        "excludePattern": r"traka",
        "queries": ["turnbuckle rigging", "Spannschloss", "wire rope turnbuckle"],
        "why": "Trenutno koristi sliku karabinjera — španer ima telo sa dva navoja.",
    },
    {
        "imgKey": "prod-okasti-vijak",
        "title": "Okasti vijak i matica (DIN 580 / DIN 582)",
        "catId": "sajle-lanci",
        "pattern": r"okast|din\s*58[02]",
        "queries": ["eye bolt metal", "lifting eye nut", "Ringschraube"],
        "why": "Trenutno koristi sliku škopca umesto okastog vijka/matice sa prstenom.",
    },
    {
        "imgKey": "prod-kuka-luster",
        "title": "Kuke sa navojem, luster i ljulja kuke",
        "catId": "sajle-lanci",
        "pattern": r"\bkuk|luster|ljulj",
        "queries": ["screw hook hardware", "cup hook metal", "Schraubhaken"],
        "why": "Trenutno deli sliku D-škopca.",
    },
    {
        "imgKey": "prod-lanac-cekic",
        "title": "Užad za terete, lanci i ručni čekrk",
        "catId": "sajle-lanci",
        "pattern": r"lanac|u[žz]e|čekrk|cekrk",
        "excludePattern": r"sajl",
        "queries": ["hand crank winch", "galvanized steel chain", "Kettenzug"],
        "why": "Trenutno koristi sliku INOX sajle.",
    },
    # --- ALAT I OPREMA ---
    {
        "imgKey": "prod-skalper",
        "title": "Skalperi i rezervni nožići",
        "catId": "alat-oprema",
        "pattern": r"skalper|no[žz]i",
        "queries": ["utility knife cutter", "retractable box cutter", "Cuttermesser"],
        "why": "Trenutno koristi sliku kombinovanih kliješta.",
    },
    {
        "imgKey": "prod-stega",
        "title": "Stege (stolarske F-stege i automatske)",
        "catId": "alat-oprema",
        "pattern": r"\bsteg[aeu]?\b",
        "queries": ["woodworking bar clamp", "F-clamp tool", "Schraubzwinge"],
        "why": "Trenutno koristi sliku kliješta umesto stolarske/automatske stege.",
    },
    {
        "imgKey": "prod-dlijeto-sds",
        "title": "Dlijeta, majzla i izbijači (SDS / bravarska)",
        "catId": "alat-oprema",
        "pattern": r"dlijet|majzl|izbija[čc]",
        "queries": ["cold chisel metal", "masonry chisel", "Flachmeißel"],
        "why": "Trenutno koristi sliku čekića umesto dlijeta/sekača.",
    },
    {
        "imgKey": "prod-libela",
        "title": "Vaservage (libele) i stolarski ugaonici",
        "catId": "alat-oprema",
        "pattern": r"vaservag|libel|ugaonik",
        "queries": ["spirit level tool", "carpenter try square", "Wasserwaage"],
        "why": "Trenutno deli sliku mernog metra umesto libele.",
    },
    {
        "imgKey": "prod-subler",
        "title": "Šubler (pomično merilo — analogni i digitalni)",
        "catId": "alat-oprema",
        "pattern": r"subler|šubler",
        "queries": ["vernier caliper steel", "digital caliper", "Messschieber"],
        "why": "Trenutno deli sliku mernog metra umesto šublera.",
    },
    {
        "imgKey": "prod-bonsek-testera",
        "title": "Bonsek testere i listovi ubodne testere",
        "catId": "alat-oprema",
        "pattern": r"bonsek|ubod|ru[čc]n.*tester|luk\s*tester",
        "queries": ["hacksaw metal frame", "jigsaw blades metal", "Metallsäge"],
        "why": "Trenutno koristi sliku okrugle cirkular testere.",
    },
    {
        "imgKey": "prod-futer",
        "title": "Stezne glave (futeri) i ključevi za futer",
        "catId": "alat-oprema",
        "pattern": r"\bfuter\b|ključ\s+za\s+futer",
        "queries": ["drill chuck keyless", "jacobs drill chuck", "Bohrfutter"],
        "why": "Trenutno koristi sliku HSS burgija umesto futera za bušilicu.",
    },
    {
        "imgKey": "prod-klamerica",
        "title": "Klamerice, heftalice i kliješta za pop nitne",
        "catId": "alat-oprema",
        "pattern": r"klameri|heftali|kliješta\s+za\s+pop|pop[\s-]*klij|kljesta\s+za\s+pop",
        "queries": ["hand riveter pop rivet gun", "staple gun hardware", "Blindnietzange"],
        "why": "Trenutno koristi sliku običnih kombinovanih kliješta.",
    },
    {
        "imgKey": "prod-makaze-lim",
        "title": "Makaze za lim, armaturu i sečice",
        "catId": "alat-oprema",
        "pattern": r"makaz|sje[čc]i|se[čc]ic|cvikcang",
        "queries": ["aviation tin snips", "bolt cutters", "Blechschere"],
        "why": "Trenutno koristi sliku kombinovanih kliješta.",
    },
    {
        "imgKey": "prod-brusilica-biax",
        "title": "Bijaks glodala (biax), brusne glave i pribor",
        "catId": "alat-oprema",
        "pattern": r"biax|bijaks|brusilica",
        "queries": ["tungsten carbide rotary burr", "die grinder burr", "Frässtift"],
        "why": "Trenutno koristi sliku obične rezne ploče.",
    },
    {
        "imgKey": "prod-kljuc-t",
        "title": "T-ključevi, cevasti i specijalni ključevi",
        "catId": "alat-oprema",
        "pattern": r"t[\s-]*klju[čc]|cevast|krstasti\s+klju",
        "queries": ["T-handle socket wrench", "cross lug wrench", "T-Griff Steckschlüssel"],
        "why": "Trenutno deli sliku ravnog viljuškastog ključa.",
    },
    {
        "imgKey": "prod-ispitivac-napona",
        "title": "Ispitivači napona (briferi / fazomeri)",
        "catId": "alat-oprema",
        "pattern": r"ispitiva[čc]|brifer",
        "queries": ["voltage tester screwdriver", "Spannungsprüfer", "neon circuit tester"],
        "why": "Trenutno deli sliku običnog krstastog odvijača.",
    },
    {
        "imgKey": "prod-turpija-glodalo",
        "title": "Turpije, rašpe i glodala",
        "catId": "alat-oprema",
        "pattern": r"turpij|ra[šs]p|glodalo",
        "queries": ["steel metal file handle", "woodworking router bit", "Metallfeile"],
        "why": "Trenutno deli sliku burgije ili kliješta.",
    },
    # --- OKOV I GALANTERIJA ---
    {
        "imgKey": "prod-brava-kutija",
        "title": "Usadne brave za drvena, metalna i ALU vrata",
        "catId": "okov-galanterija",
        "pattern": r"\bbrav[ae]\b",
        "excludePattern": r"cilindar|ulo[žz]ak|katanac",
        "queries": ["mortise door lock body", "Einsteckschloss", "door latch lock"],
        "why": "Trenutno koristi sliku cilindra umesto tela usadne brave.",
    },
    {
        "imgKey": "prod-reza-rajber",
        "title": "Reze, rajberi, zasuni i odbojnici za vrata",
        "catId": "okov-galanterija",
        "pattern": r"rez[ae]|rajber|zasun|odbojnik",
        "queries": ["metal barrel bolt latch", "door stopper floor", "Türriegel"],
        "why": "Trenutno koristi sliku kvake za vrata.",
    },
    # --- POTROŠNI MATERIJAL I OPREMA ---
    {
        "imgKey": "prod-pistolj-izduvavanje",
        "title": "Pneumatski pištolji za izduvavanje i mlaznice",
        "catId": "potrosni-materijal",
        "pattern": r"mlaznic|pneumatsk",
        "excludePattern": r"crijev|spojnic|klij|popklij",
        "queries": ["air blow gun nozzle", "Ausblaspistole", "compressed air duster gun"],
        "why": "Trenutno koristi sliku pištolja sa manometrom za gume.",
    },
    {
        "imgKey": "prod-filter-vazduha",
        "title": "Filteri vlage za kompresor / vazduh",
        "catId": "potrosni-materijal",
        "pattern": r"filter.*vazd|vl\.vazd",
        "queries": ["compressed air filter water trap", "airline filter regulator", "Druckluft Wasserabscheider"],
        "why": "Trenutno koristi sliku pištolja za gume.",
    },
    {
        "imgKey": "prod-ceona-lampa",
        "title": "Čeone i mehaničarske radioničke LED lampe",
        "catId": "potrosni-materijal",
        "pattern": r"ceon|čeon|mehani[čc]arsk",
        "queries": ["LED headlamp torch", "mechanic LED work light", "Stirnlampe LED"],
        "why": "Trenutno deli sliku obične ručne lampe.",
    },
    {
        "imgKey": "prod-krep-traka",
        "title": "Krep, papirne i armirane (duct) trake",
        "catId": "potrosni-materijal",
        "pattern": r"krep|papirn|armiran|obostran",
        "queries": ["masking tape roll", "silver duct tape roll", "Kreppband"],
        "why": "Trenutno deli sliku crne izolir trake.",
    },
    {
        "imgKey": "prod-pumpa-mazalica",
        "title": "Pumpe, mazalice (nipl), pojilice i kuhala",
        "catId": "potrosni-materijal",
        "pattern": r"pump|mazalic|pojil|kuhal",
        "queries": ["manual grease gun", "hand transfer fuel pump", "Fettpresse"],
        "why": "Trenutno koristi sliku mesinganog kuglastog ventila (`prod-domacinstvo`).",
    },
]


def is_allowed_url(url: str) -> bool:
    if not url:
        return False
    low = url.lower()
    if not (low.startswith("http://") or low.startswith("https://")):
        return False
    return not any(b in low for b in BLOCKED_DOMAINS)


def make_thumb_data_url(raw_bytes: bytes, w: int = 140, h: int = 105, quality: int = 68) -> str:
    with Image.open(BytesIO(raw_bytes)) as src:
        im = ImageOps.exif_transpose(src)
        if im.mode in ("RGBA", "LA") or ("transparency" in im.info):
            rgba = im.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            bg.alpha_composite(rgba)
            rgb = bg.convert("RGB")
        else:
            rgb = im.convert("RGB")
        cw, ch = rgb.size
        scale = min(w / max(1, cw), h / max(1, ch))
        nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
        resized = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (w, h), (255, 255, 255))
        canvas.paste(resized, ((w - nw) // 2, (h - nh) // 2))
        buf = BytesIO()
        canvas.save(buf, format="WEBP", quality=quality, method=5)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/webp;base64,{b64}"


def search_wikimedia(query: str, limit: int = 6) -> list[dict]:
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": 6,
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 640,
            "format": "json",
        }
    )
    out = []
    try:
        r = requests.get(url, headers={"User-Agent": WM_UA}, timeout=8)
        if r.status_code != 200:
            return out
        data = r.json()
        for page in (data.get("query", {}).get("pages") or {}).values():
            title = page.get("title", "")
            ii = (page.get("imageinfo") or [{}])[0]
            mime = (ii.get("mime") or "").lower()
            if "svg" in mime or "pdf" in mime or "tiff" in mime:
                continue
            w = int(ii.get("width") or 0)
            h = int(ii.get("height") or 0)
            if w < 180 or h < 140:
                continue
            ratio = max(w, h) / max(1, min(w, h))
            if ratio > 3.2:
                continue
            thumb = ii.get("thumburl") or ii.get("url")
            full = ii.get("url") or thumb
            if not (thumb and is_allowed_url(full)):
                continue
            lic = (
                ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value")
                or "Wikimedia Commons"
            )
            out.append(
                {
                    "title": title.replace("File:", ""),
                    "url": full,
                    "thumb_url": thumb,
                    "license": lic,
                    "source": "wikimedia",
                }
            )
    except Exception:
        pass
    return out


def search_openverse(query: str, limit: int = 6) -> list[dict]:
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {
            "q": query,
            "page_size": limit,
            "license_type": "commercial",
        }
    )
    out = []
    try:
        r = requests.get(url, headers={"User-Agent": BROWSER_UA}, timeout=8)
        if r.status_code != 200:
            return out
        data = r.json()
        for item in data.get("results", []):
            img_u = item.get("url")
            th_u = item.get("thumbnail") or img_u
            w = int(item.get("width") or 0)
            h = int(item.get("height") or 0)
            if not img_u or not is_allowed_url(img_u):
                continue
            if w and h and (w < 180 or h < 140):
                continue
            out.append(
                {
                    "title": (item.get("title") or query)[:60],
                    "url": img_u,
                    "thumb_url": th_u,
                    "license": f"Openverse ({item.get('license', 'CC')})",
                    "source": "openverse",
                }
            )
    except Exception:
        pass
    return out


import time

JUNK_TITLE_RE = re.compile(
    r"(illustrated|catalogue|18\d\d|19[012]\d|x-ray|medieval|archaeol|museum|findid|roman|bronze)",
    re.IGNORECASE,
)


def fetch_candidate_thumb(cand: dict) -> tuple[dict, str | None]:
    os.makedirs(CACHE_DIR, exist_ok=True)
    fetch_url = cand.get("thumb_url") or cand.get("url")
    key = hashlib.sha1(fetch_url.encode("utf-8")).hexdigest()[:16]
    cache_path = os.path.join(CACHE_DIR, f"{key}.txt")
    if os.path.isfile(cache_path):
        txt = open(cache_path, "r", encoding="utf-8").read().strip()
        if txt.startswith("data:image/"):
            return cand, txt

    ua = WM_UA if "wikimedia.org" in fetch_url or "wikipedia.org" in fetch_url else BROWSER_UA
    for attempt in range(2):
        try:
            r = requests.get(fetch_url, headers={"User-Agent": ua}, timeout=10)
            if r.status_code == 429 and attempt == 0:
                time.sleep(1.0)
                continue
            if r.status_code != 200 or len(r.content) < 400:
                return cand, None
            data_url = make_thumb_data_url(r.content, w=140, h=105, quality=66)
            with open(cache_path, "w", encoding="utf-8") as cf:
                cf.write(data_url)
            return cand, data_url
        except Exception:
            if attempt == 0:
                time.sleep(0.4)
    return cand, None


def gather_candidates_for_group(group: dict) -> list[dict]:
    """Query Wikimedia + Openverse across group queries (German hardware terms prioritized) and keep up to 3 crisp thumbs."""
    seen_urls = set()
    raw_hits = []
    # Prioritize last (German DIN/tool) query + English queries
    ordered_qs = list(dict.fromkeys([group["queries"][-1]] + group["queries"][:-1]))
    for q in ordered_qs:
        for hit in search_wikimedia(q, limit=5):
            if JUNK_TITLE_RE.search(hit["title"]):
                continue
            if hit["url"] not in seen_urls:
                seen_urls.add(hit["url"])
                raw_hits.append(hit)
        time.sleep(0.05)
        if len(raw_hits) >= 6:
            break
    if len(raw_hits) < 3:
        for hit in search_openverse(group["queries"][0], limit=4):
            if hit["url"] not in seen_urls:
                seen_urls.add(hit["url"])
                raw_hits.append(hit)

    if not raw_hits:
        return []

    kept = []
    for hit in raw_hits[:8]:
        _, data_url = fetch_candidate_thumb(hit)
        if data_url:
            cid = "cand_" + hashlib.sha1((group["imgKey"] + "|" + hit["url"]).encode("utf-8")).hexdigest()[:10]
            kept.append(
                {
                    "id": cid,
                    "title": hit["title"],
                    "url": hit["url"],
                    "thumb_url": hit["thumb_url"],
                    "license": hit["license"],
                    "thumbDataUrl": data_url,
                }
            )
            if len(kept) >= 3:
                break
    return kept


def build_payload():
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        catalog = json.load(f)
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    overrides = {"byProductId": {}, "byGroupRules": []}
    if os.path.exists(OVERRIDES_PATH):
        overrides = json.load(open(OVERRIDES_PATH, "r", encoding="utf-8"))

    products = catalog["products"]
    categories = [
        {"id": c["id"], "name": c["name"], "subcategories": [s["name"] for s in c.get("subcategories", [])]}
        for c in catalog["categories"]
    ]

    # 1. Encode all existing asset_manifest prod-* assets into 160x120 base64 thumbnails
    print("Kodiram postojeće studijske fotografije (160x120 WebP)...")
    assets_data = {}
    prod_counts = {}
    prod_samples = {}
    for p in products:
        k = p["imgKey"]
        prod_counts[k] = prod_counts.get(k, 0) + 1
        prod_samples.setdefault(k, []).append({"id": p["id"], "name": p["name"], "subcat": p["subcat"]})

    for key, meta in sorted(manifest.items()):
        fp = os.path.join(ROOT_DIR, meta["path"])
        if not os.path.isfile(fp):
            continue
        raw = open(fp, "rb").read()
        thumb_url = make_thumb_data_url(raw, w=160, h=120, quality=70)
        cats = sorted({p["catId"] for p in products if p["imgKey"] == key})
        assets_data[key] = {
            "imgKey": key,
            "label": meta.get("label") or key,
            "thumbDataUrl": thumb_url,
            "productCount": prod_counts.get(key, 0),
            "catIds": cats,
            "sampleProducts": prod_samples.get(key, [])[:24],
        }

    # 2. Match Priority Split-Groups against live catalog
    matched_groups = []
    for grp in SPLIT_GROUPS:
        pat = re.compile(grp["pattern"], re.IGNORECASE)
        ex = re.compile(grp["excludePattern"], re.IGNORECASE) if grp.get("excludePattern") else None
        hits = []
        for p in products:
            if p["catId"] != grp["catId"]:
                continue
            if pat.search(p["name"]) and not (ex and ex.search(p["name"])):
                hits.append(p)
        if hits:
            cur_keys = sorted({h["imgKey"] for h in hits})
            matched_groups.append(
                {
                    **grp,
                    "productIds": [h["id"] for h in hits],
                    "productNames": [h["name"] for h in hits],
                    "currentImgKey": cur_keys[0],
                    "alreadyApplied": (cur_keys == [grp["imgKey"]]),
                }
            )

    print(f"Pronađeno {len(matched_groups)} aktivnih prioritetnih grupa za razdvajanje. Preuzimam kandidate...")

    candidate_pool = {}
    if os.path.exists(CANDIDATE_POOL_PATH):
        candidate_pool = json.load(open(CANDIDATE_POOL_PATH, "r", encoding="utf-8"))

    # Fetch candidate thumbnails politely (2 workers to avoid Wikimedia 429 rate limits)
    with ThreadPoolExecutor(max_workers=2) as pool:
        future_map = {pool.submit(gather_candidates_for_group, grp): grp for grp in matched_groups}
        for fut in as_completed(future_map):
            grp = future_map[fut]
            try:
                cands = fut.result()
            except Exception:
                cands = []
            grp_cands_ui = []
            for c in cands:
                candidate_pool[c["id"]] = {
                    "imgKey": grp["imgKey"],
                    "title": c["title"],
                    "url": c["url"],
                    "thumb_url": c["thumb_url"],
                    "license": c["license"],
                }
                grp_cands_ui.append(
                    {
                        "id": c["id"],
                        "title": c["title"],
                        "license": c["license"],
                        "thumbDataUrl": c["thumbDataUrl"],
                    }
                )
            grp["candidates"] = grp_cands_ui
            print(f"  {grp['imgKey']:25s} | prods={len(grp['productIds']):2d} | kandidata={len(grp_cands_ui)}")

    with open(CANDIDATE_POOL_PATH, "w", encoding="utf-8") as cf:
        json.dump(candidate_pool, cf, ensure_ascii=False, indent=2)

    compact_products = [
        {
            "id": p["id"],
            "name": p["name"],
            "catId": p["catId"],
            "subcat": p["subcat"],
            "imgKey": p["imgKey"],
            "varCount": len(p.get("variations", [])),
        }
        for p in products
    ]

    payload = {
        "generatedAt": catalog.get("generatedAt", ""),
        "storeName": "TR. Šaraf Bijeljina",
        "totalProducts": len(products),
        "totalAssets": len(assets_data),
        "categories": categories,
        "splitGroups": matched_groups,
        "assets": assets_data,
        "products": compact_products,
        "existingOverrides": overrides.get("byProductId", {}),
    }

    with open(PAYLOAD_PATH, "w", encoding="utf-8") as pf:
        json.dump(payload, pf, ensure_ascii=False, separators=(",", ":"))

    kb = os.path.getsize(PAYLOAD_PATH) / 1024.0
    print(f"\nPAYLOD SPREMAN: {PAYLOAD_PATH} ({kb:.1f} KB)")
    return PAYLOAD_PATH


def inject_into_artifact(html_path: str):
    payload_str = open(PAYLOAD_PATH, "r", encoding="utf-8").read()
    # Prevent closing </script> inside inline JSON script assignment
    safe_json = payload_str.replace("</", "<\\/")
    html = open(html_path, "r", encoding="utf-8").read()
    marker = "/*__EMBEDDED_DATA__*/null"
    if marker not in html:
        raise RuntimeError(f"Marker {marker!r} nije pronađen u {html_path}")
    out_html = html.replace(marker, safe_json, 1)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(out_html)
    print(f"USPEŠNO UBAČENO u {html_path} ({os.path.getsize(html_path) / 1024.0:.1f} KB)")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inject", help="Ubacuje payload direktno u zadati HTML artifakt")
    args = parser.parse_args()

    if args.inject:
        inject_into_artifact(os.path.abspath(args.inject))
        return 0

    build_payload()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
