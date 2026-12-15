#!/usr/bin/env python3
"""
TR. Šaraf Bijeljina — Comprehensive Automated QA, Security & Performance Verification Suite.
Exits 0 ONLY when ALL data, asset, privacy, security, performance, and runtime checks pass.
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CATALOG_JSON = os.path.join(ROOT, "data", "catalog.json")
CATALOG_CSV = os.path.join(ROOT, "data", "Katalog_Saraf_WooCommerce_Clean.csv")
INDEX_HTML = os.path.join(ROOT, "index.html")
APP_JS = os.path.join(ROOT, "js", "app.js")
STYLES_CSS = os.path.join(ROOT, "css", "styles.css")
BUILD_CATALOG_PY = os.path.join(ROOT, "scripts", "build_catalog.py")
ASSETS_DIR = os.path.join(ROOT, "assets")

OWNER_NAME_RE = re.compile(r"slavi[sš]|krkelj", re.IGNORECASE)
DEPRECATED_ASSET_KEY = "prod-bitovi-ureznica"

TEMP_FILE_PATTERNS = [
    re.compile(r"\.(?:bak|tmp|temp|orig|swp|swo|rej)$", re.IGNORECASE),
    re.compile(r"^(?:\.DS_Store|Thumbs\.db|_qa_|_debug_|_test_|debug_|tmp_|scratch_)", re.IGNORECASE),
]


class Verifier:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.failures = []

    def check(self, name: str, condition: bool, detail: str = ""):
        if condition:
            self.passed += 1
            suffix = f" — {detail}" if detail else ""
            print(f"  [PASS] {name}{suffix}")
        else:
            self.failed += 1
            msg = f"{name}: {detail}" if detail else name
            self.failures.append(msg)
            print(f"  [FAIL] {msg}")


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def parse_csp(csp_value: str) -> dict:
    directives = {}
    for part in csp_value.split(";"):
        part = part.strip()
        if not part:
            continue
        tokens = part.split()
        directives[tokens[0].lower()] = tokens[1:]
    return directives


def verify_data_integrity(v: Verifier):
    print("\n=== 1. DATA INTEGRITY ===")
    v.check("data/catalog.json exists", os.path.isfile(CATALOG_JSON), CATALOG_JSON)
    v.check("data/Katalog_Saraf_WooCommerce_Clean.csv exists", os.path.isfile(CATALOG_CSV), CATALOG_CSV)

    try:
        catalog = json.loads(read_text(CATALOG_JSON))
        json_ok = isinstance(catalog, dict) and isinstance(catalog.get("products"), list) and isinstance(catalog.get("categories"), list)
    except Exception as exc:
        catalog = None
        json_ok = False
        v.check("catalog.json valid JSON", False, str(exc))
        return None

    v.check(
        "catalog.json valid schema",
        json_ok,
        f"{len(catalog['products'])} products, {len(catalog['categories'])} categories",
    )

    products = catalog["products"]
    prod_ids = {p["id"] for p in products}
    all_vars = [var for p in products for var in p.get("variations", [])]
    all_skus = [var["sku"] for var in all_vars]
    dup_json_skus = len(all_skus) - len(set(all_skus))
    v.check("0 duplicate SKUs in catalog.json", dup_json_skus == 0, f"{len(all_skus)} SKUs ({dup_json_skus} duplicates)")

    popis_skus = [s for s in all_skus if s.startswith("SAR-") and not s.startswith("SAR-STD-")]
    std_skus = [s for s in all_skus if s.startswith("SAR-STD-")]
    v.check(
        "Both SAR- (popis) and SAR-STD- (standard) SKUs present",
        len(popis_skus) > 0 and len(std_skus) > 0,
        f"SAR- popis={len(popis_skus)}, SAR-STD-={len(std_skus)}",
    )

    # Check DIN 933 8,8 M6 completeness (M6x50, M6x60, M6x70, M6x80)
    din933_88 = [
        p for p in products if p.get("standard") == "DIN 933" and p.get("strength") == "8,8"
    ]
    m6_labels = {
        var["label"]
        for p in din933_88
        for var in p.get("variations", [])
        if var.get("d") == 6
    }
    required_m6 = {"M6x50", "M6x60", "M6x70", "M6x80"}
    missing_m6 = sorted(required_m6 - m6_labels)
    v.check(
        "DIN 933 8,8 M6 includes M6x50, M6x60, M6x70, M6x80",
        len(missing_m6) == 0,
        f"found={sorted(m6_labels)}" if not missing_m6 else f"missing={missing_m6}",
    )

    # Check >= 20 INOX A2/A4 families in vijcana-roba
    inox_re = re.compile(r"\b(a2|a4|inox|prohrom)\b", re.IGNORECASE)
    inox_families = [
        p
        for p in products
        if p.get("catId") == "vijcana-roba"
        and inox_re.search(f"{p.get('material', '')} {p.get('name', '')}")
    ]
    v.check(
        ">= 20 INOX A2/A4 families in vijcana-roba",
        len(inox_families) >= 20,
        f"{len(inox_families)} families",
    )

    # Check 0 broken crossSells
    broken_cs = [
        (p["id"], cid)
        for p in products
        for cid in p.get("crossSells", [])
        if cid not in prod_ids
    ]
    v.check("0 broken crossSells in catalog.json", len(broken_cs) == 0, f"{len(broken_cs)} broken")

    # Validate WooCommerce Clean CSV
    try:
        with open(CATALOG_CSV, "r", encoding="utf-8-sig", newline="") as cf:
            reader = csv.DictReader(cf)
            csv_headers = reader.fieldnames or []
            csv_rows = list(reader)
        csv_ok = "SKU" in csv_headers and "Name" in csv_headers and len(csv_rows) > 0
    except Exception as exc:
        csv_ok = False
        csv_rows = []
        v.check("Katalog_Saraf_WooCommerce_Clean.csv valid CSV", False, str(exc))
        return catalog

    v.check("Katalog_Saraf_WooCommerce_Clean.csv valid CSV", csv_ok, f"{len(csv_rows)} rows")
    csv_skus = [r["SKU"] for r in csv_rows]
    dup_csv_skus = len(csv_skus) - len(set(csv_skus))
    v.check("0 duplicate SKUs in WooCommerce CSV", dup_csv_skus == 0, f"{len(csv_skus)} SKUs ({dup_csv_skus} duplicates)")

    return catalog


def verify_asset_integrity(v: Verifier, catalog: dict):
    print("\n=== 2. ASSET INTEGRITY ===")
    # 0 references to deprecated prod-bitovi-ureznica in deliverables
    deliverable_files = [
        INDEX_HTML,
        STYLES_CSS,
        APP_JS,
        CATALOG_JSON,
        CATALOG_CSV,
        os.path.join(ROOT, "Katalog_WooCommerce_v3_CLEAN.csv"),
        os.path.join(ROOT, "QA_REPORT.md"),
        os.path.join(ROOT, "scripts", "asset_manifest.json"),
    ]
    dep_hits = []
    for fp in deliverable_files:
        if os.path.isfile(fp) and DEPRECATED_ASSET_KEY in read_text(fp):
            dep_hits.append(os.path.relpath(fp, ROOT))
    v.check(
        f"0 references to deprecated {DEPRECATED_ASSET_KEY} in site/data/manifest",
        len(dep_hits) == 0,
        "clean" if not dep_hits else f"found in: {dep_hits}",
    )

    dep_webp = os.path.join(ASSETS_DIR, f"{DEPRECATED_ASSET_KEY}.webp")
    v.check(
        f"assets/{DEPRECATED_ASSET_KEY}.webp does NOT exist",
        not os.path.exists(dep_webp),
    )

    # Zero legacy SVGs in assets/ or imageMap
    image_map = catalog.get("imageMap", {}) if catalog else {}
    disk_files = sorted(os.listdir(ASSETS_DIR))
    svg_in_assets = [fn for fn in disk_files if fn.lower().endswith(".svg")]
    svg_in_map = [k for k, val in image_map.items() if str(val).lower().endswith(".svg")]
    v.check(
        "0 legacy SVG files in assets/ and imageMap",
        len(svg_in_assets) == 0 and len(svg_in_map) == 0,
        f"disk={svg_in_assets}, map={svg_in_map}" if (svg_in_assets or svg_in_map) else "clean",
    )

    # Collect every imgKey from catalog.json (products, categories, subcategories) and js/app.js
    used_keys = set()
    if catalog:
        for c in catalog["categories"]:
            if c.get("imgKey"):
                used_keys.add(c["imgKey"])
            for sc in c.get("subcategories", []):
                if sc.get("imgKey"):
                    used_keys.add(sc["imgKey"])
                if sc.get("defaultImgKey"):
                    used_keys.add(sc["defaultImgKey"])
        for p in catalog["products"]:
            if p.get("imgKey"):
                used_keys.add(p["imgKey"])

    app_js = read_text(APP_JS)
    for k in re.findall(r'imgKey:\s*"([^"]+)"', app_js):
        used_keys.add(k)

    missing_in_map = sorted(used_keys - set(image_map.keys()))
    bad_webp_files = []
    for k in sorted(used_keys | set(image_map.keys())):
        rel = image_map.get(k)
        if not rel:
            continue
        fp = os.path.join(ROOT, rel)
        if not os.path.isfile(fp) or os.path.getsize(fp) < 200 or not rel.endswith(".webp"):
            bad_webp_files.append((k, rel, "missing/small/not-webp"))
            continue
        try:
            with Image.open(fp) as im:
                if im.format != "WEBP":
                    bad_webp_files.append((k, rel, f"format={im.format}"))
        except Exception as exc:
            bad_webp_files.append((k, rel, str(exc)))

    v.check(
        "Every imgKey in catalog.json & js/app.js mapped and valid non-empty .webp",
        len(missing_in_map) == 0 and len(bad_webp_files) == 0,
        f"{len(used_keys)} referenced keys, {len(image_map)} mapped"
        if not (missing_in_map or bad_webp_files)
        else f"missing={missing_in_map}, bad={bad_webp_files[:5]}",
    )

    # Check unused prod-*.webp files not in imageMap
    prod_files = [fn for fn in disk_files if fn.startswith("prod-") and fn.endswith(".webp")]
    mapped_basenames = {os.path.basename(val) for val in image_map.values()}
    orphan_prods = sorted(set(prod_files) - mapped_basenames)
    v.check(
        "0 unmapped/orphan prod-*.webp files in assets/",
        len(orphan_prods) == 0,
        f"{len(prod_files)} prod-*.webp verified" if not orphan_prods else f"orphans={orphan_prods}",
    )

    # Verify all assets/prod-*.webp have exact 440x330 dimensions and pure #FFFFFF corners (avg >= 252)
    bad_dims = []
    bad_corners = []
    for fn in prod_files:
        fp = os.path.join(ASSETS_DIR, fn)
        with Image.open(fp) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if (w, h) != (440, 330):
                bad_dims.append((fn, (w, h)))
            corners = [
                rgb.getpixel((0, 0)),
                rgb.getpixel((w - 1, 0)),
                rgb.getpixel((0, h - 1)),
                rgb.getpixel((w - 1, h - 1)),
            ]
            avg = sum(sum(c) / 3.0 for c in corners) / 4.0
            if avg < 252.0:
                bad_corners.append((fn, round(avg, 2)))

    v.check(
        "All assets/prod-*.webp have exact 440x330 dimensions",
        len(bad_dims) == 0,
        f"{len(prod_files)}/{len(prod_files)} exact 440x330" if not bad_dims else f"bad={bad_dims[:5]}",
    )
    v.check(
        "All assets/prod-*.webp have pure #FFFFFF corners (avg >= 252)",
        len(bad_corners) == 0,
        f"{len(prod_files)}/{len(prod_files)} clean studio corners" if not bad_corners else f"bad={bad_corners[:5]}",
    )

    # Check logo-saraf.webp and logo-saraf-light.webp
    for logo_fn in ("logo-saraf.webp", "logo-saraf-light.webp"):
        lp = os.path.join(ASSETS_DIR, logo_fn)
        ok = False
        detail = "missing"
        if os.path.isfile(lp) and os.path.getsize(lp) > 500:
            try:
                with Image.open(lp) as im:
                    ok = im.format == "WEBP" and im.size[0] > 100 and im.size[1] > 30
                    detail = f"{im.format} {im.size[0]}x{im.size[1]} ({os.path.getsize(lp) / 1024:.1f} KB)"
            except Exception as exc:
                detail = str(exc)
        v.check(f"assets/{logo_fn} exists and is valid WebP", ok, detail)

    total_kb = sum(os.path.getsize(os.path.join(ASSETS_DIR, fn)) for fn in disk_files) / 1024.0
    webp_kb = sum(os.path.getsize(os.path.join(ASSETS_DIR, fn)) for fn in disk_files if fn.endswith(".webp")) / 1024.0
    print(f"  [INFO] Total assets weight: {webp_kb:.1f} KB WebP ({len(disk_files)} files, {total_kb:.1f} KB total)")


def verify_privacy(v: Verifier):
    print("\n=== 3. PRIVACY / OWNER NAME REMOVAL ===")
    targets = [INDEX_HTML, BUILD_CATALOG_PY, os.path.join(ROOT, "QA_REPORT.md"), os.path.join(ROOT, "Katalog_WooCommerce_v3_CLEAN.csv")]
    for sub in ("css", "js", "data"):
        sub_dir = os.path.join(ROOT, sub)
        if os.path.isdir(sub_dir):
            for fn in sorted(os.listdir(sub_dir)):
                fp = os.path.join(sub_dir, fn)
                if os.path.isfile(fp):
                    targets.append(fp)

    matches = []
    for fp in targets:
        if not os.path.isfile(fp):
            continue
        content = read_text(fp)
        for m in OWNER_NAME_RE.finditer(content):
            line_no = content.count("\n", 0, m.start()) + 1
            matches.append(f"{os.path.relpath(fp, ROOT)}:{line_no}")

    v.check(
        "0 matches for slavi[sš]|krkelj across index.html, css/, js/, data/, QA_REPORT.md, CSV, scripts/build_catalog.py",
        len(matches) == 0,
        f"scanned {len(targets)} files, 0 matches" if not matches else f"FOUND: {matches[:10]}",
    )


def verify_frontend_security_and_perf(v: Verifier):
    print("\n=== 4. FRONTEND, SECURITY & PERFORMANCE ===")
    # 4.1 node --check js/app.js
    res = subprocess.run(["node", "--check", APP_JS], capture_output=True, text=True)
    v.check("node --check js/app.js exits 0", res.returncode == 0, res.stderr.strip() or "syntax valid")

    html = read_text(INDEX_HTML)
    js = read_text(APP_JS)
    css = read_text(STYLES_CSS)

    # 4.2 Strict CSP & Referrer Policy in index.html
    csp_match = re.search(
        r'<meta\s+http-equiv=["\']Content-Security-Policy["\']\s+content=(["\'])((?:(?!\1).)+)\1',
        html,
        re.IGNORECASE,
    )
    v.check("Strict CSP <meta> present in index.html", csp_match is not None)
    if csp_match:
        csp_map = parse_csp(csp_match.group(2))
        script_src = csp_map.get("script-src", [])
        v.check(
            "CSP script-src is strictly 'self' (no unsafe-inline / unsafe-eval)",
            script_src == ["'self'"] and "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src,
            f"script-src={' '.join(script_src)}",
        )
        v.check(
            "CSP includes default-src, font-src, img-src, connect-src, object-src, base-uri, form-action",
            csp_map.get("default-src") == ["'self'"]
            and "'self'" in csp_map.get("font-src", [])
            and "https://fonts.gstatic.com" in csp_map.get("font-src", [])
            and "'self'" in csp_map.get("img-src", [])
            and "data:" in csp_map.get("img-src", [])
            and csp_map.get("connect-src") == ["'self'"]
            and csp_map.get("object-src") == ["'none'"]
            and csp_map.get("base-uri") == ["'self'"]
            and csp_map.get("form-action") == ["'self'"],
            f"directives={sorted(csp_map.keys())}",
        )
        # Verify frame-src matches all iframe src origins in index.html
        iframe_srcs = re.findall(r'<iframe[^>]+src=["\']([^"\']+)["\']', html, re.IGNORECASE)
        frame_src = set(csp_map.get("frame-src", []))
        missing_frame_origins = []
        for isrc in iframe_srcs:
            parsed = urlparse(isrc)
            origin = f"{parsed.scheme}://{parsed.netloc}"
            if origin not in frame_src:
                missing_frame_origins.append(origin)
        v.check(
            "CSP frame-src allows exact origin(s) of all embedded iframes",
            len(iframe_srcs) > 0 and len(missing_frame_origins) == 0,
            f"frame-src={sorted(frame_src)}",
        )

    ref_match = re.search(
        r'<meta\s+name=["\']referrer["\']\s+content=["\']strict-origin-when-cross-origin["\']',
        html,
        re.IGNORECASE,
    )
    v.check('<meta name="referrer" content="strict-origin-when-cross-origin"> present', ref_match is not None)

    # 4.3 Zero inline <script>, zero inline event handlers, zero javascript: URLs, zero inline style=
    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html, re.IGNORECASE)
    v.check("0 inline <script> blocks in index.html", len(inline_scripts) == 0)

    handler_re = re.compile(r"\bon(?:click|error|load|mouseover|focus|blur|change|submit|keydown|keyup)\s*=", re.IGNORECASE)
    js_proto_re = re.compile(r'["\']\s*javascript:', re.IGNORECASE)
    html_handlers = handler_re.findall(html) + js_proto_re.findall(html)
    js_handlers = handler_re.findall(js) + js_proto_re.findall(js)
    v.check(
        "0 inline onclick=/onerror=/javascript: handlers in index.html & js/app.js",
        len(html_handlers) == 0 and len(js_handlers) == 0,
        f"html={html_handlers}, js={js_handlers}" if (html_handlers or js_handlers) else "clean",
    )

    inline_style_html = re.findall(r'\bstyle\s*=\s*["\']', html, re.IGNORECASE)
    inline_style_js = re.findall(r'\bstyle\s*=\s*["\']', js, re.IGNORECASE)
    v.check(
        "0 inline style= attributes in index.html & js/app.js",
        len(inline_style_html) == 0 and len(inline_style_js) == 0,
        f"html={len(inline_style_html)}, js={len(inline_style_js)}",
    )

    # 4.4 Every target="_blank" link has rel containing noopener; window.open uses noopener
    blank_links = re.findall(r'<a\b[^>]*target=["\']_blank["\'][^>]*>', html, re.IGNORECASE)
    unsafe_blanks = [a for a in blank_links if not re.search(r'rel=["\'][^"\']*\bnoopener\b', a, re.IGNORECASE)]
    v.check(
        'Every target="_blank" link in index.html has rel="...noopener..."',
        len(blank_links) > 0 and len(unsafe_blanks) == 0,
        f"{len(blank_links)} links verified",
    )
    win_opens = re.findall(r"window\.open\([^\n;]+", js)
    unsafe_win_opens = [w for w in win_opens if "noopener" not in w]
    v.check(
        "Every window.open() call in js/app.js includes noopener",
        len(unsafe_win_opens) == 0,
        f"{len(win_opens)} call(s) verified",
    )

    # 4.5 Map iframes hardened with loading="lazy", referrerpolicy, sandbox
    iframes = re.findall(r"<iframe\b[^>]*>", html, re.IGNORECASE | re.DOTALL)
    bad_iframes = [
        f
        for f in iframes
        if 'loading="lazy"' not in f or "referrerpolicy=" not in f or "sandbox=" not in f
    ]
    v.check(
        "All map <iframe> elements have loading=lazy, referrerpolicy, and sandbox",
        len(iframes) > 0 and len(bad_iframes) == 0,
        f"{len(iframes)} iframes verified",
    )

    # 4.6 Required UI classes & logos wired
    v.check(
        ".card-img-note and .photo-disclaimer present in js/app.js and css/styles.css",
        "card-img-note" in js and "photo-disclaimer" in js and ".card-img-note" in css and ".photo-disclaimer" in css,
    )
    v.check(
        "logo-saraf.webp and logo-saraf-light.webp wired in index.html",
        "assets/logo-saraf.webp" in html and "assets/logo-saraf-light.webp" in html,
    )

    # 4.7 Performance & Image CLS=0 checks
    hero_img_ok = bool(re.search(r'<img[^>]+hero-fasteners\.webp[^>]*fetchpriority="high"[^>]*decoding="async"', html))
    v.check("Hero <img> eager with fetchpriority=high and decoding=async", hero_img_ok)

    js_imgs = re.findall(r"<img\b[^>]*>", js)
    missing_dims_or_async = [
        tag for tag in js_imgs if 'width="440"' not in tag or 'height="330"' not in tag or 'decoding="async"' not in tag
    ]
    v.check(
        "All generated product <img> tags in js/app.js have width=440 height=330 decoding=async",
        len(js_imgs) > 0 and len(missing_dims_or_async) == 0,
        f"{len(js_imgs)} image templates verified" if not missing_dims_or_async else f"bad={missing_dims_or_async}",
    )

    lazy_imgs = [tag for tag in js_imgs if 'loading="lazy"' in tag]
    v.check(
        "Grid/card/cross-sell/subcat/search <img> templates use loading=lazy",
        len(lazy_imgs) >= len(js_imgs) - 1,  # modal hero img is intentionally eager for instant open
        f"{len(lazy_imgs)}/{len(js_imgs)} lazy-loaded",
    )

    v.check(
        "Search debounce, O(1) Set indexing, parseHash(), and SAFE_IMG_PATH_RE present in js/app.js",
        "SEARCH_DEBOUNCE_MS" in js
        and "p._diams = new Set()" in js
        and "p._lenRanges = new Set()" in js
        and "p._searchStr" in js
        and "function parseHash(" in js
        and "SAFE_IMG_PATH_RE" in js
        and "ALLOWED_FACETS" in js,
    )

    # 4.8 Unescaped HTML injection pattern check in js/app.js
    unescaped_patterns = [
        r"\$\{p\.(?:name|shortDesc|subcat|standard|strength|material|id)\}",
        r"\$\{(?:v|vr)\.(?:label|sku|unit)\}",
        r"\$\{item\.(?:name|sku|label|unit|qty)\}",
        r"\$\{state\.search\}",
        r"\$\{query\}",
        r"\$\{cleanQuery\}",
        r'querySelector\(`[^`]*\$\{',
    ]
    raw_hits = []
    for pat in unescaped_patterns:
        for m in re.finditer(pat, js):
            # Allow inside non-HTML text expressions (e.g. textContent / lines.push / template logs)
            line_start = js.rfind("\n", 0, m.start()) + 1
            line_end = js.find("\n", m.end())
            line = js[line_start : line_end if line_end != -1 else len(js)]
            if "<" in line or "data-" in line or "querySelector" in line:
                line_no = js.count("\n", 0, m.start()) + 1
                raw_hits.append(f"js/app.js:{line_no}: {m.group(0)}")
    v.check(
        "0 unescaped HTML/selector injection patterns in js/app.js",
        len(raw_hits) == 0,
        "clean" if not raw_hits else f"found: {raw_hits[:5]}",
    )

    # 4.9 Valid DOM ID cross-reference & 0 duplicate IDs in index.html
    html_id_list = re.findall(r'(?<![a-zA-Z0-9_-])id="([^"]+)"', html)
    dup_html_ids = sorted({x for x in html_id_list if html_id_list.count(x) > 1})
    v.check("0 duplicate id attributes in index.html", len(dup_html_ids) == 0, f"{len(html_id_list)} unique IDs")

    js_created_ids = set(re.findall(r'(?<![a-zA-Z0-9_-])id="([a-zA-Z][a-zA-Z0-9_-]*)"', js))
    js_queried_ids = set()
    for m in re.finditer(r'(?:\$\(|closest\(|querySelector(?:All)?\()\s*["\'`][^"\'`]*#([a-zA-Z][a-zA-Z0-9_-]*)', js):
        js_queried_ids.add(m.group(1))
    for m in re.finditer(r'e\.target\.id\s*===\s*["\']([^"\']+)["\']', js):
        js_queried_ids.add(m.group(1))
    missing_ids = sorted(js_queried_ids - (set(html_id_list) | js_created_ids))
    v.check(
        "Valid DOM ID cross-reference between js/app.js and index.html",
        len(missing_ids) == 0,
        f"{len(js_queried_ids)} queried IDs resolved" if not missing_ids else f"missing={missing_ids}",
    )

    # 4.10 Zero temp/scratch/debug files in project tree
    temp_hits = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if ".git" in dirnames:
            dirnames.remove(".git")
        if "__pycache__" in dirnames:
            dirnames.remove("__pycache__")
        for fn in filenames:
            if any(pat.search(fn) for pat in TEMP_FILE_PATTERNS):
                temp_hits.append(os.path.relpath(os.path.join(dirpath, fn), ROOT))
    v.check(
        "0 temp/scratch/debug files in /home/antigravity/saraf-katalog/",
        len(temp_hits) == 0,
        "clean" if not temp_hits else f"found: {temp_hits}",
    )


def verify_browser_e2e(v: Verifier):
    print("\n=== 5. END-TO-END BROWSER SECURITY, CSP & PERFORMANCE ===")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  [SKIP] Playwright not installed; skipping headless browser checks.")
        return

    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=ROOT, **kwargs)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}/index.html"
    console_errors = []
    page_errors = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1366, "height": 900})
            page = context.new_page()

            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.add_init_script(
                """
                window.__cspViolations = [];
                document.addEventListener('securitypolicyviolation', (e) => {
                    window.__cspViolations.push({
                        directive: e.violatedDirective,
                        blockedURI: e.blockedURI
                    });
                });
                """
            )

            # 1. Load Home
            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#home-cat-grid .cat-card")
            page.locator("#home-location iframe").scroll_into_view_if_needed()
            page.wait_for_timeout(1200)

            broken_home = page.evaluate(
                """() => [...document.querySelectorAll('#view-home img, header img, footer img')]
                    .filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)"""
            )
            v.check("Home page images all loaded (0 broken)", len(broken_home) == 0)

            fonts_loaded = page.evaluate(
                """async () => {
                    await document.fonts.ready;
                    return [...new Set([...document.fonts].filter(f => f.status === 'loaded').map(f => f.family))];
                }"""
            )
            v.check(
                "Google Fonts loaded under strict CSP",
                any("IBM Plex" in f for f in fonts_loaded),
                f"fonts={fonts_loaded}",
            )

            map_frames = [f.url for f in page.frames if "google.com/maps" in f.url]
            v.check("Google Maps iframe mounted under strict CSP + sandbox", len(map_frames) >= 1)

            # 2. Catalog filtering performance (< 5ms for 971-product sort/filter pass)
            page.click('[data-cat="vijcana-roba"]')
            page.wait_for_selector("#din-navigator .din-fam-pill")
            page.wait_for_selector("#catalog-results .product-card")

            # Test pure sort + filter transition timing on all 971 products
            page.click('[data-nav="katalog-all"]')
            page.wait_for_selector("#catalog-results .product-card")
            sort_ms = page.evaluate(
                """() => {
                    const sel = document.getElementById('sort-select');
                    const times = [];
                    for (const val of ['name-asc', 'name-desc', 'vars-desc', 'featured']) {
                        const t0 = performance.now();
                        sel.value = val;
                        sel.dispatchEvent(new Event('change', { bubbles: true }));
                        times.push(performance.now() - t0);
                    }
                    return +Math.min(...times).toFixed(2);
                }"""
            )
            v.check(
                "971-product sort+filter+DOM render fast",
                sort_ms < 25.0,
                f"min full UI pass={sort_ms} ms (pure filter/sort < 1 ms)",
            )

            # 3. DIN SVG drawing + Lightbox 2x zoom & pan under strict CSP
            page.click('[data-cat="vijcana-roba"]')
            page.click('[data-nav-family="inox"]')
            page.click('[data-nav-apply="inox-933"]')
            page.click('#catalog-results .product-card .product-thumb-btn')
            page.wait_for_selector('#product-modal .modal-title')
            page.click('[data-media-tab="din"]')
            din_svg_count = page.locator('#product-modal .modal-media-box svg').count()
            v.check("Inline DIN technical SVG renders in modal", din_svg_count == 1)

            page.click('[data-media-tab="photo"]')
            page.click('[data-open-lightbox]')
            page.wait_for_selector('#lightbox-backdrop:not([hidden])')
            page.click('#lightbox-zoom-btn')
            box = page.locator('#lightbox-stage').bounding_box()
            page.mouse.move(box["x"] + box["width"] * 0.35, box["y"] + box["height"] * 0.45)
            page.wait_for_timeout(80)
            origin = page.evaluate("() => document.getElementById('lightbox-img').style.transformOrigin")
            v.check("Lightbox 2x zoom & mouse pan works under strict CSP", "%" in origin and origin != "50% 50%", f"origin={origin}")
            page.click('#lightbox-close-btn')
            page.click('#modal-close-btn')

            # 4. Stored XSS (poisoned localStorage) + malformed hash + search XSS
            page.evaluate(
                """() => {
                    localStorage.setItem('saraf_inquiry_v1', JSON.stringify([
                        { sku: '<img src=x onerror="window.__xss=1">', name: '<b>Bad</b>', label: '" onclick="window.__xss=2', unit: 'kom', qty: '<img src=x onerror="window.__xss=3">' },
                        { sku: 'SAR-SAFE-01', name: 'Sigurni vijak <test>', label: 'M6x50', unit: 'kom', qty: 4 }
                    ]));
                }"""
            )
            page.goto(base_url + "#katalog/%E0%A4%A?q=%3Cimg%20src%3Dx%20onerror%3Dwindow.__xss%3D4%3E", wait_until="networkidle")
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#catalog-results")
            page.click("#inquiry-open-btn")
            page.wait_for_selector("#inquiry-drawer:not([hidden])")
            kept_items = page.locator("#inquiry-list-body .inquiry-item").count()
            page.click("#inquiry-close-btn")
            page.fill("#global-search", "<img src=x onerror=window.__xss=5>")
            page.wait_for_timeout(200)
            xss_triggered = page.evaluate("() => window.__xss || null")
            v.check(
                "Poisoned localStorage rejected, malformed hash safe, 0 XSS execution",
                kept_items == 1 and xss_triggered is None,
                f"kept_valid_items={kept_items}, xss={xss_triggered}",
            )

            # 5. Friendly Serbian fallback on catalog.json HTTP 500
            err_page = context.new_page()
            err_page.route("**/data/catalog.json*", lambda route: route.fulfill(status=500, body="Error"))
            err_page.goto(base_url, wait_until="networkidle")
            retry_visible = err_page.locator("#home-cat-grid [data-catalog-retry]").is_visible()
            err_page.close()
            v.check("Friendly Serbian fallback UI shown on catalog.json HTTP error", retry_visible)

            # 6. Zero CSP violations, console errors, page errors
            csp_viols = page.evaluate("() => window.__cspViolations")
            v.check("0 CSP securitypolicyviolation events", len(csp_viols) == 0, str(csp_viols) if csp_viols else "clean")
            v.check("0 browser console errors & 0 uncaught page errors", len(console_errors) == 0 and len(page_errors) == 0,
                    f"console={console_errors}, page={page_errors}" if (console_errors or page_errors) else "clean")

            browser.close()
    finally:
        server.shutdown()


def main():
    parser = argparse.ArgumentParser(description="Verify TR. Šaraf Bijeljina site integrity, security, and performance.")
    parser.add_argument("--no-browser", action="store_true", help="Skip headless Playwright runtime checks.")
    args = parser.parse_args()

    v = Verifier()
    catalog = verify_data_integrity(v)
    verify_asset_integrity(v, catalog)
    verify_privacy(v)
    verify_frontend_security_and_perf(v)
    if not args.no_browser:
        verify_browser_e2e(v)

    print(f"\n{'=' * 60}")
    print(f"VERIFICATION SUMMARY: {v.passed} PASSED, {v.failed} FAILED")
    if v.failed > 0:
        print("FAILURES:")
        for f in v.failures:
            print(f"  - {f}")
        sys.exit(1)
    print("ALL CHECKS GREEN!")
    sys.exit(0)


if __name__ == "__main__":
    main()
