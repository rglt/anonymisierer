#!/usr/bin/env python3
"""Erzeugt aus store/logo.svg alle App-Symbole (store/Assets), app.ico und die Store-Logos.

Nur nötig, wenn sich das Logo ändert:  pip install cairosvg pillow && python werkzeuge/symbole_bauen.py
"""
import io
from pathlib import Path

import cairosvg
from PIL import Image

STORE = Path(__file__).resolve().parent.parent / "store"
NAVY = (16, 25, 68, 255)


def logo(px):
    return Image.open(io.BytesIO(cairosvg.svg2png(url=str(STORE / "logo.svg"), output_width=px, output_height=px))).convert("RGBA")


def kachel(b, h, anteil, grund=NAVY):
    bild = Image.new("RGBA", (b, h), grund)
    px = round(min(b, h) * anteil)
    zeichen = logo(px)
    bild.alpha_composite(zeichen, ((b - px) // 2, (h - px) // 2))
    return bild


def main():
    ziel = STORE / "Assets"
    ziel.mkdir(exist_ok=True)
    for alt in ziel.glob("*.png"):
        alt.unlink()
    for name, b, h, anteil in (("Square44x44Logo", 44, 44, .82), ("Square71x71Logo", 71, 71, .62), ("Square150x150Logo", 150, 150, .5),
                               ("Square310x310Logo", 310, 310, .5), ("Wide310x150Logo", 310, 150, .62), ("StoreLogo", 50, 50, .8)):
        for skala in (100, 125, 150, 200, 400):
            kachel(round(b * skala / 100), round(h * skala / 100), anteil).save(ziel / f"{name}.scale-{skala}.png")
    for px in (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256):
        frei = kachel(px, px, 1, (0, 0, 0, 0))
        kachel(px, px, .84).save(ziel / f"Square44x44Logo.targetsize-{px}.png")
        for form in ("unplated", "lightunplated"):  # Taskleiste und Startmenü ohne Hintergrundkachel
            frei.save(ziel / f"Square44x44Logo.targetsize-{px}_altform-{form}.png")
    kachel(256, 256, 1, (0, 0, 0, 0)).save(STORE / "app.ico", sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    kachel(300, 300, .7).convert("RGB").save(STORE / "bilder" / "logo_300.png")
    kachel(1080, 1080, .6).convert("RGB").save(STORE / "bilder" / "logo_1080.png")


if __name__ == "__main__":
    main()
