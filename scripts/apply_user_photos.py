#!/usr/bin/env python3
"""
TR. Šaraf Bijeljina — Batch User Photo Applier
Applies exported JSON changes (`saraf_slike_izmene.json`) from saraf_foto_menadzer.html:
- Resolves candidate URLs (`scripts/candidate_pool.json`), direct URLs, pasted/uploaded dataUrls,
  or reassignments to existing catalog keys.
- Strips backgrounds via rembg (unless keepBg=True), tight-crops with ~9.5% margin onto pure #FFFFFF
  440x330 WebP (`assets/<imgKey>.webp`).
- Updates `scripts/asset_manifest.json` and persistent `scripts/user_image_overrides.json`.
- Automatically rebuilds `data/catalog.json` & WooCommerce CSV via `scripts/build_catalog.py`.
"""
import argparse
import base64
import json
import os
import re
import socket
import subprocess
import sys
from io import BytesIO
from urllib.parse import urlparse

import numpy as np
import rembg
import requests
from PIL import Image, ImageOps

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPTS_DIR, ".."))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
MANIFEST_PATH = os.path.join(SCRIPTS_DIR, "asset_manifest.json")
OVERRIDES_PATH = os.path.join(SCRIPTS_DIR, "user_image_overrides.json")
CANDIDATE_POOL_PATH = os.path.join(SCRIPTS_DIR, "candidate_pool.json")
BUILD_CATALOG_PY = os.path.join(SCRIPTS_DIR, "build_catalog.py")

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from produce_studio_assets import (  # noqa: E402
    BLOCKED_DOMAINS,
    BROWSER_UA,
    CANVAS_H,
    CANVAS_W,
    WM_UA,
    check_pure_white_corners,
    clean_alpha_components,
    compose_studio_canvas,
    extract_white_studio_rgba,
)

# Prefer IPv4 to avoid IPv6 stalls
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_getaddrinfo(*args, **kwargs):
    res = [r for r in _orig_getaddrinfo(*args, **kwargs) if r[0] == socket.AF_INET]
    return res or _orig_getaddrinfo(*args, **kwargs)


socket.getaddrinfo = _ipv4_getaddrinfo

SAFE_KEY_RE = re.compile(r"^prod-[a-z0-9]+(?:-[a-z0-9]+)*$")


def slugify_key(raw: str) -> str:
    tr = str.maketrans("čćžšđČĆŽŠĐ", "cczsdcczsd")
    s = raw.strip().translate(tr).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if not s:
        raise ValueError(f"Neispravan imgKey: {raw!r}")
    if not s.startswith("prod-"):
        s = "prod-" + s
    s = s[:64].rstrip("-")
    if not SAFE_KEY_RE.match(s):
        raise ValueError(f"Neispravan format imgKey-a: {s!r}")
    return s


def assert_allowed_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Neispravan URL: {url!r}")
    host_path = (parsed.netloc + parsed.path).lower()
    for bad in BLOCKED_DOMAINS:
        if bad in host_path:
            raise ValueError(f"URL pripada blokiranom konkurentskom ili watermark domenu ({bad}): {url}")
    return url.strip()


def download_image_bytes(url: str) -> bytes:
    clean_url = assert_allowed_url(url)
    ua = WM_UA if "wikimedia.org" in clean_url or "wikipedia.org" in clean_url else BROWSER_UA
    headers = {"User-Agent": ua, "Accept": "image/avif,image/webp,image/png,image/jpeg,image/*,*/*;q=0.8"}
    resp = requests.get(clean_url, headers=headers, timeout=25)
    resp.raise_for_status()
    if len(resp.content) < 200:
        raise RuntimeError(f"Preuzeta slika je suviše mala ({len(resp.content)} B): {clean_url}")
    return resp.content


def decode_data_url(data_url: str) -> bytes:
    m = re.match(r"^data:image/[a-zA-Z0-9+.-]+;base64,(.+)$", data_url.strip(), re.DOTALL)
    if not m:
        raise ValueError("Neispravan base64 dataUrl format slike.")
    return base64.b64decode(m.group(1))


def load_json(path: str, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def process_image_to_studio_webp(raw_bytes: bytes, out_path: str, keep_bg: bool, session_box: list) -> None:
    with Image.open(BytesIO(raw_bytes)) as src:
        im = ImageOps.exif_transpose(src)
        has_alpha = im.mode in ("RGBA", "LA") or ("transparency" in im.info)
        if has_alpha:
            rgba_orig = im.convert("RGBA")
            arr_orig = np.array(rgba_orig)
            if (arr_orig[:, :, 3] < 240).any():
                # Respect existing transparent PNG cutouts unless keep_bg explicitly disables it
                white_bg = Image.new("RGBA", rgba_orig.size, (255, 255, 255, 255))
                white_bg.alpha_composite(rgba_orig)
                rgb = white_bg.convert("RGB")
                if not keep_bg:
                    canvas = compose_studio_canvas(rgba_orig, pad_frac=0.095, polish=True)
                    canvas.save(out_path, format="WEBP", quality=88, method=6)
                    return
            else:
                rgb = rgba_orig.convert("RGB")
        else:
            rgb = im.convert("RGB")

    if keep_bg:
        # Clean containment inside 440x330 pure #FFFFFF canvas with subtle border trim if near-white
        arr = np.array(rgb)
        mask = (arr < 245).any(axis=2)
        ys, xs = np.where(mask)
        if len(xs) > 100:
            x0, x1 = int(xs.min()), int(xs.max()) + 1
            y0, y1 = int(ys.min()), int(ys.max()) + 1
            cropped = rgb.crop((x0, y0, x1, y1))
        else:
            cropped = rgb
        max_w = int(round(CANVAS_W * 0.84))
        max_h = int(round(CANVAS_H * 0.84))
        cw, ch = cropped.size
        scale = min(max_w / max(1, cw), max_h / max(1, ch))
        nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
        resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), (255, 255, 255))
        canvas.paste(resized, ((CANVAS_W - nw) // 2, (CANVAS_H - nh) // 2))
        canvas.save(out_path, format="WEBP", quality=88, method=6)
        return

    # Fast path: if outer 4-side border is already clean studio white (>= 92% near-white, low sat),
    # use extract_white_studio_rgba() so bright silver/white metal details are never nibbled by rembg!
    rgb_arr = np.array(rgb, dtype=np.uint8)
    perim = np.concatenate([
        rgb_arr[:2, :, :].reshape(-1, 3),
        rgb_arr[-2:, :, :].reshape(-1, 3),
        rgb_arr[:, :2, :].reshape(-1, 3),
        rgb_arr[:, -2:, :].reshape(-1, 3),
    ])
    p_min = perim.min(axis=1)
    p_sat = perim.max(axis=1) - p_min
    white_border_ratio = float(((p_min >= 242) & (p_sat <= 18)).mean())

    if white_border_ratio >= 0.92:
        cleaned = extract_white_studio_rgba(rgb, white_thresh=240, sat_max=20, min_comp_ratio=0.015)
        arr_a = np.array(cleaned)[:, :, 3]
        if (arr_a > 24).sum() >= 150:
            canvas = compose_studio_canvas(cleaned, pad_frac=0.095, polish=True)
            canvas.save(out_path, format="WEBP", quality=86, method=6)
            return

    # Complex / non-white background: strip onto pure #FFFFFF using rembg (lazy singleton session)
    if session_box[0] is None:
        print("Inicijalizujem u2net model za skidanje pozadine...")
        session_box[0] = rembg.new_session("u2net")

    out_rgba = rembg.remove(rgb, session=session_box[0], post_process_mask=True)
    if out_rgba.mode != "RGBA":
        out_rgba = out_rgba.convert("RGBA")
    cleaned = clean_alpha_components(out_rgba, min_comp_ratio=0.015)

    # Guard against empty cutout fallback
    arr_a = np.array(cleaned)[:, :, 3]
    if (arr_a > 24).sum() < 150:
        process_image_to_studio_webp(raw_bytes, out_path, keep_bg=True, session_box=session_box)
        return

    canvas = compose_studio_canvas(cleaned, pad_frac=0.095, polish=True)
    canvas.save(out_path, format="WEBP", quality=86, method=6)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply exported Photo Manager changes to TR. Šaraf catalog.")
    parser.add_argument("export_json", help="Putanja do preuzetog saraf_slike_izmene.json fajla")
    parser.add_argument("--no-rebuild", action="store_true", help="Ne pokreći build_catalog.py nakon izmene")
    args = parser.parse_args()

    export_path = os.path.abspath(args.export_json)
    if not os.path.isfile(export_path):
        print(f"GREŠKA: Fajl nije pronađen: {export_path}", file=sys.stderr)
        return 1

    payload = load_json(export_path, {})
    changes = payload.get("changes")
    if not isinstance(changes, list):
        print("GREŠKA: Export JSON nema listu 'changes'.", file=sys.stderr)
        return 1

    manifest = load_json(MANIFEST_PATH, {})
    overrides = load_json(OVERRIDES_PATH, {"byProductId": {}, "byGroupRules": []})
    overrides.setdefault("byProductId", {})
    overrides.setdefault("byGroupRules", [])
    candidate_pool = load_json(CANDIDATE_POOL_PATH, {})

    session_box = [None]
    stats = {"processed_images": 0, "reassigned": 0, "product_overrides": 0, "skipped_notes": 0, "errors": 0}

    for idx, ch in enumerate(changes, start=1):
        target_type = ch.get("targetType", "img_key")
        action = ch.get("action", "")
        pids = [str(p) for p in (ch.get("productIds") or []) if p]
        keep_bg = bool(ch.get("keepBg", False))
        label = str(ch.get("label") or "").strip()

        if not action or action == "keep":
            stats["skipped_notes"] += 1
            continue

        try:
            if action == "reassign":
                rkey = slugify_key(str(ch.get("reassignKey") or ""))
                if rkey not in manifest and not os.path.isfile(os.path.join(ASSETS_DIR, f"{rkey}.webp")):
                    raise ValueError(f"Ciljni ključ ne postoji: {rkey}")
                for pid in pids:
                    overrides["byProductId"][pid] = rkey
                    stats["product_overrides"] += 1
                stats["reassigned"] += 1
                print(f"[{idx}/{len(changes)}] PREUSMERENO {len(pids)} artikal(a) -> {rkey}")
                continue

            raw_key = str(ch.get("imgKey") or "").strip()
            target_key = slugify_key(raw_key)
            out_path = os.path.join(ASSETS_DIR, f"{target_key}.webp")

            if action == "candidate":
                cid = str(ch.get("candidateId") or "")
                cand = candidate_pool.get(cid)
                if not cand:
                    raise ValueError(f"Nepoznat candidateId {cid!r} u candidate_pool.json")
                img_url = cand.get("url") or cand.get("thumb_url")
                src_bytes = download_image_bytes(img_url)
                src_url = cand.get("url") or img_url
                lic = cand.get("license") or "Public Candidate Photo"
            elif action == "upload":
                data_url = str(ch.get("dataUrl") or "")
                src_bytes = decode_data_url(data_url)
                src_url = f"user://clipboard-or-upload/{target_key}"
                lic = "User Supplied Asset"
            elif action == "url":
                url = str(ch.get("url") or "").strip()
                src_bytes = download_image_bytes(url)
                src_url = url
                lic = "User URL Photo"
            else:
                raise ValueError(f"Nepoznata akcija: {action!r}")

            process_image_to_studio_webp(src_bytes, out_path, keep_bg=keep_bg, session_box=session_box)
            pure_ok, corner_avg, corner_min = check_pure_white_corners(out_path)

            manifest[target_key] = {
                "path": f"assets/{target_key}.webp",
                "label": label or (manifest.get(target_key, {}).get("label")) or target_key,
                "source_url": src_url,
                "license": lic,
                "width": CANVAS_W,
                "height": CANVAS_H,
                "pure_white_corners": pure_ok,
            }

            if target_type in ("split_group", "product") and pids:
                for pid in pids:
                    overrides["byProductId"][pid] = target_key
                    stats["product_overrides"] += 1

            stats["processed_images"] += 1
            kb = os.path.getsize(out_path) / 1024.0
            print(
                f"[{idx}/{len(changes)}] SLIKA SAČUVANA {target_key}.webp ({kb:.1f} KB, white_avg={corner_avg:.1f}, min={corner_min})"
                + (f" + {len(pids)} mapiranih artikala" if pids and target_type in ("split_group", "product") else "")
            )

        except Exception as exc:
            stats["errors"] += 1
            print(f"[{idx}/{len(changes)}] GREŠKA za {ch.get('imgKey') or pids}: {exc}", file=sys.stderr)

    save_json(MANIFEST_PATH, manifest)
    save_json(OVERRIDES_PATH, overrides)

    print(
        f"\nREZIME: obrađene slike={stats['processed_images']}, preusmereno={stats['reassigned']}, "
        f"mapirano artikala={stats['product_overrides']}, greške={stats['errors']}"
    )

    if not args.no_rebuild and (stats["processed_images"] > 0 or stats["reassigned"] > 0 or stats["product_overrides"] > 0):
        print("Pokrećem scripts/build_catalog.py za osvežavanje catalog.json i WooCommerce CSV...")
        res = subprocess.run([sys.executable, BUILD_CATALOG_PY], cwd=ROOT_DIR)
        if res.returncode != 0:
            print("GREŠKA: build_catalog.py nije uspeo!", file=sys.stderr)
            return res.returncode

    return 1 if stats["errors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
