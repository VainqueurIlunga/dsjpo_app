"""Génère l'icône et les visuels Play Store PROVISOIRES de DSJPO (à remplacer par le logo officiel).

Usage (depuis mobile_dsjpo/) : python tool/generate_brand_assets.py
Dépendance : Pillow. Police : assets/fonts/Montserrat-800.ttf.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "android/app/src/main/res"
STORE = ROOT / "docs/store"
FONT = ROOT / "assets/fonts/Montserrat-800.ttf"
NAVY, BLUE, ORANGE, WHITE = (10, 31, 68), (18, 64, 160), (247, 147, 30), (255, 255, 255)
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}


def gradient(size):
    w, h = size
    image = Image.new("RGB", size, NAVY)
    pixels = image.load()
    for y in range(h):
        for x in range(w):
            t = (x / w + y / h) / 2
            pixels[x, y] = tuple(int(NAVY[i] + (BLUE[i] - NAVY[i]) * t) for i in range(3))
    return image


def draw_mark(canvas, box):
    """Grand « D » blanc et point orange (le point de la marque), centrés dans `box`."""
    x0, y0, x1, y1 = box
    size = x1 - x0
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(str(FONT), int(size * 0.78))
    left, top, right, bottom = draw.textbbox((0, 0), "D", font=font)
    text_w, text_h = right - left, bottom - top
    dot = size * 0.17
    total_w = text_w + dot * 0.55 + dot
    tx = x0 + (size - total_w) / 2 - left
    ty = y0 + (size - text_h) / 2 - top
    draw.text((tx, ty), "D", font=font, fill=WHITE)
    dx = tx + left + text_w + dot * 0.35
    dy = ty + top + text_h - dot
    draw.ellipse((dx, dy, dx + dot, dy + dot), fill=ORANGE)


def rounded(image, radius):
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *image.size), radius=radius, fill=255)
    out = Image.new("RGBA", image.size, (0, 0, 0, 0))
    out.paste(image, mask=mask)
    return out


def main():
    master = gradient((1024, 1024))
    draw_mark(master, (192, 192, 832, 832))

    for name, scale in DENSITIES.items():
        folder = RES / f"mipmap-{name}"
        folder.mkdir(parents=True, exist_ok=True)
        legacy = int(48 * scale)
        rounded(master.resize((legacy, legacy), Image.LANCZOS), int(legacy * 0.22)).save(folder / "ic_launcher.png")
        # Icône adaptative (Android 8+) : 108 dp, motif dans la zone sûre centrale (66 %).
        fg_size = int(108 * scale)
        foreground = Image.new("RGBA", (4 * fg_size, 4 * fg_size), (0, 0, 0, 0))
        margin = int(4 * fg_size * 0.25)
        draw_mark(foreground, (margin, margin, 4 * fg_size - margin, 4 * fg_size - margin))
        foreground.resize((fg_size, fg_size), Image.LANCZOS).save(folder / "ic_launcher_foreground.png")

    STORE.mkdir(parents=True, exist_ok=True)
    master.resize((512, 512), Image.LANCZOS).save(STORE / "icone-play-store-512.png")

    banner = gradient((1024, 500))
    draw = ImageDraw.Draw(banner)
    title = ImageFont.truetype(str(FONT), 120)
    tagline = ImageFont.truetype(str(ROOT / "assets/fonts/Montserrat-500.ttf"), 34)
    draw.text((90, 150), "DSJPO", font=title, fill=WHITE)
    bbox = draw.textbbox((90, 150), "DSJPO", font=title)
    draw.ellipse((bbox[2] + 14, bbox[3] - 34, bbox[2] + 48, bbox[3]), fill=ORANGE)
    draw.rectangle((90, 320, 250, 326), fill=ORANGE)
    draw.text((90, 352), "De rien, je suis partie, j’ai osé.", font=tagline, fill=(220, 228, 245))
    banner.save(STORE / "banniere-play-store-1024x500.png")
    print("Icônes et visuels générés (provisoires).")


if __name__ == "__main__":
    main()
