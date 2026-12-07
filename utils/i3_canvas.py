"""
I3 Canvas — deterministic cover, brand plate, and 9:16 story art.

CPU-only. Same title, artist, mood, and energy always paint the same frame.
No external model call. Files land in Studio Vault and can be copied onto
the track as its cover or player background.
"""

from __future__ import annotations

import hashlib
import logging
import os
import random
from typing import Any, Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

VAULT_CANVAS_DIR = os.path.join("static", "vault", "canvas")
os.makedirs(VAULT_CANVAS_DIR, exist_ok=True)

MOOD_PALETTES = {
    "Hype / Club": ((255, 78, 0), (18, 0, 36), (0, 240, 255)),
    "Drive / Peak Time": ((255, 140, 0), (12, 18, 48), (255, 60, 120)),
    "Energetic Groove": ((0, 210, 170), (8, 24, 32), (255, 196, 0)),
    "Bright / Uplifting": ((255, 214, 90), (18, 42, 78), (120, 190, 255)),
    "Chill / Deep": ((70, 110, 180), (6, 10, 22), (160, 120, 255)),
    "Dark / Atmospheric": ((90, 40, 140), (4, 4, 10), (0, 180, 170)),
    "Melodic Flow": ((0, 200, 220), (16, 12, 40), (255, 120, 60)),
}

STYLES = ("release", "brand", "story")


def _palette(mood: Optional[str]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]:
    return MOOD_PALETTES.get(mood or "", MOOD_PALETTES["Melodic Flow"])


def _seed(*parts: Any) -> int:
    raw = "|".join("" if p is None else str(p) for p in parts)
    return int(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8], 16)


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _gradient(width: int, height: int, top: Tuple[int, int, int], bottom: Tuple[int, int, int]) -> Image.Image:
    ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)
    bot_a = np.array(bottom, dtype=np.float32)
    row = top_a * (1.0 - ys) + bot_a * ys
    arr = np.repeat(row, width, axis=1).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list:
    words = (text or "Untitled").split()
    if not words:
        return ["Untitled"]
    lines = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines[:4]


def render_canvas_frame(
    *,
    title: str,
    artist: str,
    genre: str = "",
    mood: str = "",
    bpm: Optional[int] = None,
    energy: Optional[int] = None,
    style: str = "release",
) -> Image.Image:
    """Paint one deterministic frame. release=square cover, brand=wide plate, story=9:16."""
    style = style if style in STYLES else "release"
    if style == "story":
        width, height = 1080, 1920
    elif style == "brand":
        width, height = 1600, 900
    else:
        width, height = 1400, 1400

    accent, deep, highlight = _palette(mood)
    image = _gradient(width, height, accent, deep).convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rng = random.Random(_seed(title, artist, mood, style))
    energy_n = max(0, min(100, int(energy or 50)))

    for i in range(6 + energy_n // 12):
        radius = int(width * (0.12 + rng.random() * 0.55))
        cx = rng.randint(-radius // 2, width)
        cy = rng.randint(0, height)
        color = highlight if i % 2 == 0 else accent
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            outline=(*color, 90),
            width=max(2, width // 280),
        )

    bar_count = 18 if style != "brand" else 28
    bar_w = max(4, width // (bar_count * 3))
    base_y = int(height * (0.78 if style != "story" else 0.72))
    for i in range(bar_count):
        h = int((0.25 + rng.random() * (0.35 + energy_n / 180)) * height * 0.28)
        x = int((i + 0.6) * (width / (bar_count + 1)))
        draw.rectangle((x, base_y - h, x + bar_w, base_y), fill=(*highlight, 170))

    margin = int(width * 0.07)
    title_size = 92 if style == "story" else 78
    title_font = _font(title_size, bold=True)
    meta_font = _font(36 if style == "story" else 32, bold=False)
    small_font = _font(26, bold=True)
    lines = _wrap(draw, (title or "Untitled").upper(), title_font, width - margin * 2)
    y = int(height * (0.16 if style != "brand" else 0.22))
    for line in lines:
        draw.text((margin, y), line, font=title_font, fill=(255, 255, 255, 245))
        y += title_size + 8

    draw.text((margin, y + 12), (artist or "MusicChain").upper(), font=meta_font, fill=(*highlight, 230))

    chips = []
    if genre:
        chips.append(genre.upper())
    if mood:
        chips.append(mood.upper())
    if bpm:
        chips.append(f"{int(bpm)} BPM")
    chips.append(f"{energy_n}% ENERGY")
    chip_y = height - int(height * (0.12 if style != "story" else 0.10))
    chip_x = margin
    for chip in chips:
        tw = draw.textlength(chip, font=small_font)
        pad_x, pad_y = 16, 8
        box = (chip_x, chip_y, chip_x + tw + pad_x * 2, chip_y + 42)
        if box[2] > width - margin:
            break
        draw.rounded_rectangle(box, radius=10, fill=(0, 0, 0, 120), outline=(*highlight, 200), width=2)
        draw.text((chip_x + pad_x, chip_y + pad_y), chip, font=small_font, fill=(255, 255, 255, 230))
        chip_x = int(box[2] + 12)

    draw.text((margin, 28), "I3 CANVAS", font=small_font, fill=(255, 255, 255, 200))
    composed = Image.alpha_composite(image, overlay).convert("RGB")
    return composed


def _track_fields(track) -> Dict[str, Any]:
    return {
        "title": getattr(track, "title", None) or getattr(track, "trackname", None) or "Untitled",
        "artist": getattr(track, "artistname", None) or "Unknown Artist",
        "genre": getattr(track, "genre", None) or "",
        "mood": getattr(track, "mood_tag", None) or "",
        "bpm": getattr(track, "bpm", None),
        "energy": getattr(track, "energy", None),
    }


def generate_track_canvas(track, style: str = "release", upload_folder: Optional[str] = None, apply_cover: bool = False) -> Dict[str, Any]:
    """
    Write a canvas file into Studio Vault.
    apply_cover copies release art onto the track cover when the owner asks,
    and copies story art onto an empty player background.
    """
    fields = _track_fields(track)
    style = style if style in STYLES else "release"
    frame = render_canvas_frame(style=style, **fields)
    track_id = getattr(track, "id", "draft")
    filename = f"track_{track_id}_{style}.png"
    vault_path = os.path.join(VAULT_CANVAS_DIR, filename)
    frame.save(vault_path, format="PNG", optimize=True)

    applied = None
    if apply_cover and upload_folder:
        os.makedirs(upload_folder, exist_ok=True)
        if style == "release":
            cover_name = f"i3canvas_{track_id}_cover.png"
            frame.save(os.path.join(upload_folder, cover_name), format="PNG", optimize=True)
            track.track_image_filename = cover_name
            applied = "cover"
        elif style == "story" and not getattr(track, "background_image_filename", None):
            bg_name = f"i3canvas_{track_id}_story.png"
            frame.save(os.path.join(upload_folder, bg_name), format="PNG", optimize=True)
            track.background_image_filename = bg_name
            applied = "background"
        elif style == "brand" and not getattr(track, "background_image_filename", None):
            bg_name = f"i3canvas_{track_id}_brand.png"
            frame.save(os.path.join(upload_folder, bg_name), format="PNG", optimize=True)
            track.background_image_filename = bg_name
            applied = "background"

    return {
        "success": True,
        "track_id": track_id,
        "style": style,
        "title": fields["title"],
        "artist": fields["artist"],
        "mood": fields["mood"],
        "canvas_url": f"/static/vault/canvas/{filename}",
        "vault_path": vault_path,
        "applied": applied,
        "bytes": os.path.getsize(vault_path) if os.path.isfile(vault_path) else 0,
    }
