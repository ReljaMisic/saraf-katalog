#!/usr/bin/env python3
"""
Refine original TR. Šaraf Cyrillic logo (screw-through-F) onto crisp halo-free
transparent WebP/PNG variants (header dark navy + footer light ice-white) and
normalize user-provided serrated washer reference photo.
"""
import os
from PIL import Image, ImageOps, ImageEnhance

ROOT = "/home/antigravity/saraf-katalog"
ASSETS = os.path.join(ROOT, "assets")
LOGO_SRC = "/home/antigravity/upload/f229b546-7b62-4858-af2a-3ca213493992/logo_saraf.jfif"
WASHER_SRC = "/home/antigravity/upload/f229b546-7b62-4858-af2a-3ca213493992/image_3.png"
SCRATCH = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e9ed8755-5731-4ce2-a844-1021712f24e6/scratch"

os.makedirs(ASSETS, exist_ok=True)
os.makedirs(SCRATCH, exist_ok=True)


def process_logos():
    src = Image.open(LOGO_SRC).convert("RGB")
    w, h = src.size
    px = src.load()

    dark_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    light_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dpx = dark_img.load()
    lpx = light_img.load()

    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            # Blue-on-white logo has huge (255 - r) inside artwork and ~0 on white bg
            diff = max(255 - r, 255 - g, 255 - b)
            if diff <= 14:
                continue
            # Estimate coverage ratio accurately against white background (255)
            # Mid-blue body has diff ~165..245
            a = min(1.0, max(0.0, (diff - 12.0) / 165.0))
            if diff > 140:
                a = min(1.0, (diff - 12.0) / 150.0)
            alpha_u8 = int(round(min(1.0, a) * 255))
            if alpha_u8 < 6:
                continue

            # Un-multiply white fringe for clean dark navy header logo
            if a > 0.05:
                fr = int(max(0, min(255, (r - (1.0 - a) * 255.0) / a)))
                fg = int(max(0, min(255, (g - (1.0 - a) * 255.0) / a)))
                fb = int(max(0, min(255, (b - (1.0 - a) * 255.0) / a)))
            else:
                fr, fg, fb = r, g, b

            # Subtle contrast/richness polish preserving original gradient
            fr = max(4, min(255, int(fr * 0.92)))
            fg = max(16, min(255, int(fg * 0.96)))
            fb = max(32, min(255, int(min(255, fb * 1.06))))
            dpx[x, y] = (fr, fg, fb, alpha_u8)

            # Light footer variant: map original shading darkness into crisp ice-white gradient
            lum = (0.299 * fr + 0.587 * fg + 0.114 * fb) / 255.0
            # Darker original pixels -> pure white highlights; lighter steel pixels -> soft ice-blue
            lr = int(round(255 - lum * 42))
            lg = int(round(255 - lum * 22))
            lb = 255
            lpx[x, y] = (lr, lg, lb, alpha_u8)

    # Tight bbox crop with even 10px transparent margin
    bbox = dark_img.getbbox()
    pad = 10
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(w, bbox[2] + pad)
    y1 = min(h, bbox[3] + pad)
    dark_crop = dark_img.crop((x0, y0, x1, y1))
    light_crop = light_img.crop((x0, y0, x1, y1))

    # Standardize retina output width (~720px) for crisp display in 46px header
    target_w = 720
    target_h = int(round(dark_crop.height * (target_w / dark_crop.width)))
    dark_out = dark_crop.resize((target_w, target_h), Image.Resampling.LANCZOS)
    light_out = light_crop.resize((target_w, target_h), Image.Resampling.LANCZOS)

    dark_out.save(os.path.join(ASSETS, "logo-saraf.webp"), "WEBP", quality=94, method=6)
    dark_out.save(os.path.join(ASSETS, "logo-saraf.png"), "PNG")
    light_out.save(os.path.join(ASSETS, "logo-saraf-light.webp"), "WEBP", quality=94, method=6)

    # Render split light/dark QA preview
    pw, ph = target_w + 80, target_h * 2 + 100
    prev = Image.new("RGB", (pw, ph), (255, 255, 255))
    prev.paste((10, 46, 71), (0, ph // 2, pw, ph))
    prev.paste(dark_out, (40, 28), dark_out)
    prev.paste(light_out, (40, ph // 2 + 28), light_out)
    prev.save(os.path.join(SCRATCH, "logo_preview.png"))
    print(f"Logo refined: {target_w}x{target_h}, saved WebP/PNG + preview")


def process_serrated_washer():
    im = Image.open(WASHER_SRC).convert("RGB")
    w, h = im.size
    px = im.load()
    mask = Image.new("L", (w, h), 0)
    mpx = mask.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            # Threshold near-white off onto clean mask
            if min(r, g, b) < 245:
                mpx[x, y] = 255
    bbox = mask.getbbox()
    if bbox:
        im = im.crop(bbox)

    # Place cleanly centered onto 440x330 pure white #FFFFFF with ~12% padding
    cw, ch = 440, 330
    pad_w = int(cw * 0.76)
    pad_h = int(ch * 0.76)
    im_fit = ImageOps.contain(im, (pad_w, pad_h), Image.Resampling.LANCZOS)
    # Snap near-white background pixels cleanly to pure 255,255,255
    fpx = im_fit.load()
    for y in range(im_fit.height):
        for x in range(im_fit.width):
            r, g, b = fpx[x, y]
            if r >= 246 and g >= 246 and b >= 246:
                fpx[x, y] = (255, 255, 255)
    canvas = Image.new("RGB", (cw, ch), (255, 255, 255))
    canvas.paste(im_fit, ((cw - im_fit.width) // 2, (ch - im_fit.height) // 2))
    out_path = os.path.join(ASSETS, "prod-podloska-nazubljena.webp")
    canvas.save(out_path, "WEBP", quality=92, method=6)
    print(f"Serrated washer normalized -> {out_path}")


if __name__ == "__main__":
    process_logos()
    process_serrated_washer()
