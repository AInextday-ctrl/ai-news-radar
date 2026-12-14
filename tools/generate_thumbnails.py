"""
AI News Radar - Local Image Thumbnail & Size Optimizer
Automatically compresses oversized source images in public/images/ (preserving filenames/paths)
and converts full-resolution source images into ultra-lightweight WebP thumbnails (480x270, ~8-12 KB).
Achieves >90% bandwidth reduction for desktop & mobile news cards and modal hero images.
"""
from __future__ import annotations

import io
import os
import sys
import time
from typing import Tuple
from PIL import Image, ImageOps

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES_DIR = os.path.join(BASE_DIR, "public", "images")
THUMBNAILS_DIR = os.path.join(IMAGES_DIR, "thumbnails")


def optimize_oversized_images(
    max_width: int = 1080,
    quality: int = 82,
    min_bytes: int = 220 * 1024,
) -> Tuple[int, int]:
    """
    In-place lossless/lossy optimization for oversized images in public/images/ (> min_bytes),
    strictly preserving file names and valid image container formats so all URLs stay valid.
    Returns (optimized_count, bytes_saved).
    """
    if not os.path.exists(IMAGES_DIR):
        return (0, 0)

    valid_exts = ('.jpg', '.jpeg', '.png', '.webp')
    optimized = 0
    bytes_saved = 0

    for f in os.listdir(IMAGES_DIR):
        lower = f.lower()
        if not lower.endswith(valid_exts):
            continue
        # Never alter brand logos / static favicons / default OG cards
        if lower.startswith(('og-default', 'favicon', 'apple-touch', 'logo')):
            continue
        src_path = os.path.join(IMAGES_DIR, f)
        if os.path.isdir(src_path):
            continue
        try:
            old_size = os.path.getsize(src_path)
            if old_size <= min_bytes:
                continue

            with Image.open(src_path) as raw:
                im = ImageOps.exif_transpose(raw)
                width, height = im.size
                ext = os.path.splitext(lower)[1]

                # Skip already-small-dimension indexed PNGs (<900px and <360KB) to avoid repeat re-work
                if ext == '.png' and width <= 900 and im.mode == 'P' and old_size <= 360 * 1024:
                    continue
                if ext in ('.jpg', '.jpeg') and raw.format == 'JPEG' and width <= max_width and old_size <= 300 * 1024:
                    continue

                im.thumbnail((max_width, max_width * 2), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                if ext in ('.jpg', '.jpeg'):
                    if im.mode in ('RGBA', 'LA', 'P'):
                        bg = Image.new('RGB', im.size, (255, 255, 255))
                        rgba = im.convert('RGBA')
                        bg.paste(rgba, mask=rgba.split()[3])
                        im_rgb = bg
                    else:
                        im_rgb = im.convert('RGB')
                    im_rgb.save(buf, 'JPEG', quality=quality, optimize=True, progressive=True)
                elif ext == '.webp':
                    im_out = im.convert('RGBA') if 'A' in im.getbands() else im.convert('RGB')
                    im_out.save(buf, 'WEBP', quality=quality, method=4)
                else:  # .png
                    if 'A' in im.getbands():
                        im_q = im.convert('RGBA').quantize(colors=256, method=Image.Quantize.FASTOCTREE)
                    else:
                        im_q = im.convert('RGB').quantize(colors=256, method=Image.Quantize.FASTOCTREE)
                    im_q.save(buf, 'PNG', optimize=True)
                    # If quantized PNG still exceeds 360 KB (high-detail photo), downscale slightly more
                    if len(buf.getvalue()) > 360 * 1024 and im.size[0] > 840:
                        im_small = im.copy()
                        im_small.thumbnail((840, 1680), Image.Resampling.LANCZOS)
                        buf = io.BytesIO()
                        if 'A' in im_small.getbands():
                            im_small.convert('RGBA').quantize(colors=256, method=Image.Quantize.FASTOCTREE).save(buf, 'PNG', optimize=True)
                        else:
                            im_small.convert('RGB').quantize(colors=256, method=Image.Quantize.FASTOCTREE).save(buf, 'PNG', optimize=True)

            data = buf.getvalue()
            if data and len(data) < old_size * 0.85:
                tmp_path = src_path + '.opt.tmp'
                with open(tmp_path, 'wb') as out_f:
                    out_f.write(data)
                os.replace(tmp_path, src_path)
                optimized += 1
                bytes_saved += old_size - len(data)
        except Exception:
            continue

    return (optimized, bytes_saved)


def ensure_thumbnails(max_size: Tuple[int, int] = (480, 270), quality: int = 80) -> int:
    """
    First optimizes oversized source images in public/images/, then
    incrementally generates WebP thumbnails for all images in public/images/.
    Returns the count of newly generated/updated thumbnails.
    """
    opt_cnt, saved = optimize_oversized_images()
    if opt_cnt:
        print(f"🗜️ [Image Optimizer] Compressed {opt_cnt} oversized images, saved {saved / (1024 * 1024):.2f} MB.")

    if not os.path.exists(IMAGES_DIR):
        return 0
    os.makedirs(THUMBNAILS_DIR, exist_ok=True)

    valid_exts = ('.jpg', '.jpeg', '.png', '.webp')
    files = [
        f for f in os.listdir(IMAGES_DIR)
        if f.lower().endswith(valid_exts) and not os.path.isdir(os.path.join(IMAGES_DIR, f))
    ]

    converted = 0
    for f in files:
        src_path = os.path.join(IMAGES_DIR, f)
        base_name = os.path.splitext(f)[0]
        dst_path = os.path.join(THUMBNAILS_DIR, f"{base_name}.webp")

        needs_build = not os.path.exists(dst_path) or (os.path.getmtime(src_path) > os.path.getmtime(dst_path))
        if not needs_build:
            continue

        try:
            with Image.open(src_path) as im:
                im = im.convert('RGB')
                im.thumbnail(max_size, Image.Resampling.LANCZOS)
                im.save(dst_path, 'WEBP', quality=quality, method=4)
                converted += 1
        except Exception as e:
            # Skip unreadable or corrupted files gracefully
            continue

    return converted


if __name__ == "__main__":
    t0 = time.time()
    count = ensure_thumbnails()
    dt = time.time() - t0
    print(f"✅ [Thumbnail Generator] Generated/updated {count} thumbnails in {dt:.2f}s.")
