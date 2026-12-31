"""Generate synthetic seed media for multimodal annotation practice.

Provenance (honest): every asset here is SYNTHETIC and authored for this
project — PIL vector-style scene illustrations, ffmpeg-synthesised ambient
sounds, and short animated clips made from the illustrations. Nothing is a
photograph, a recording of real people, or scraped media. They exist so the
annotator can practise image/audio/video labelling immediately; real media
can be added through the workbench upload endpoint or a manifest file
(data/media/manifest.json) and will be picked up on startup.

Run with a Python that has Pillow:  python3 data/generate_seed_media.py
Idempotent: existing files are skipped unless --force is passed.
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MEDIA_DIR = Path(__file__).resolve().parent / "media"
W, H = 960, 640

# Portfolio palette
SKY = (255, 243, 220)
SAND = (247, 232, 216)
COCOA = (43, 29, 22)
TERRA = (199, 91, 57)
AMBER = (233, 164, 38)
CREAM = (255, 248, 238)
GREY = (122, 101, 88)
GREEN = (94, 140, 90)
BLUE = (90, 120, 150)


def font(size: int, bold: bool = True):
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def canvas(sky=SKY, ground=(238, 214, 184)):
    img = Image.new("RGB", (W, H), sky)
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 150, W, H], fill=ground)
    d.ellipse([W - 190, 40, W - 70, 160], fill=AMBER)  # sun
    return img, d


def person(d, x, y, scale=1.0, shirt=TERRA, skin=(120, 78, 52)):
    s = scale
    d.ellipse([x - 22 * s, y - 120 * s, x + 22 * s, y - 76 * s], fill=skin)
    d.rounded_rectangle([x - 30 * s, y - 74 * s, x + 30 * s, y + 10 * s], 14, fill=shirt)
    d.line([x - 14 * s, y + 10 * s, x - 18 * s, y + 78 * s], fill=COCOA, width=int(13 * s))
    d.line([x + 14 * s, y + 10 * s, x + 20 * s, y + 78 * s], fill=COCOA, width=int(13 * s))
    d.line([x - 28 * s, y - 58 * s, x - 52 * s, y - 6 * s], fill=skin, width=int(11 * s))
    d.line([x + 28 * s, y - 58 * s, x + 52 * s, y - 6 * s], fill=skin, width=int(11 * s))


def bus(d, x=140, y=300, body=AMBER):
    d.rounded_rectangle([x, y, x + 620, y + 190], 26, fill=body, outline=COCOA, width=5)
    d.rectangle([x, y + 118, x + 620, y + 148], fill=TERRA)
    for i in range(5):
        wx = x + 36 + i * 112
        d.rounded_rectangle([wx, y + 28, wx + 88, y + 96], 10, fill=(190, 215, 225), outline=COCOA, width=4)
    d.rounded_rectangle([x + 560, y + 28, x + 604, y + 96], 10, fill=(190, 215, 225), outline=COCOA, width=4)
    for cx in (x + 120, x + 500):
        d.ellipse([cx - 52, y + 140, cx + 52, y + 244], fill=COCOA)
        d.ellipse([cx - 24, y + 168, cx + 24, y + 216], fill=(210, 200, 190))


def stall(d, x=110, y=250):
    for px in (x, x + 640):
        d.rectangle([px, y, px + 16, y + 280], fill=(120, 84, 55))
    for i in range(8):  # striped canopy
        d.polygon([(x - 30 + i * 90, y + 6), (x + 60 + i * 90, y + 6),
                   (x + 34 + i * 90, y - 74), (x - 4 + i * 90, y - 74)],
                  fill=TERRA if i % 2 else CREAM)
    d.rectangle([x - 10, y + 190, x + 670, y + 224], fill=(150, 105, 66))
    d.rectangle([x + 10, y + 224, x + 650, y + 292], fill=(120, 84, 55))
    goods = [(TERRA, 30), (AMBER, 26), (GREEN, 28), ((200, 60, 60), 24), ((240, 200, 90), 26)]
    for i, (colour, r) in enumerate(goods):
        cx = x + 80 + i * 128
        for dx, dy in ((-r, 0), (0, -r // 2), (r, 0), (-r // 2, -r), (r // 2, -r)):
            d.ellipse([cx + dx - r // 1, y + 168 + dy - r // 1, cx + dx + r // 1, y + 168 + dy + r // 1], fill=colour)


def pot(d, x=300, y=330):
    d.polygon([(x, y), (x + 360, y), (x + 322, y + 190), (x + 38, y + 190)], fill=(70, 66, 70))
    d.ellipse([x - 8, y - 34, x + 368, y + 34], fill=(90, 86, 92))
    d.ellipse([x + 26, y - 22, x + 334, y + 22], fill=(216, 110, 45))  # jollof
    for i in range(26):
        rx, ry = x + 60 + (i * 53) % 250, y - 14 + (i * 29) % 26
        d.line([rx, ry, rx + 16, ry + 4], fill=(245, 190, 110), width=4)
    for i, sx in enumerate((x + 90, x + 180, x + 270)):  # steam
        pts = [(sx + 18 * math.sin(t / 22 + i), y - 60 - t) for t in range(0, 130, 8)]
        d.line(pts, fill=(200, 200, 200), width=7)
    d.rectangle([x + 60, y + 190, x + 300, y + 214], fill=COCOA)
    for i in range(5):
        fx = x + 84 + i * 48
        d.polygon([(fx, y + 214), (fx + 18, y + 160), (fx + 36, y + 214)], fill=AMBER if i % 2 else TERRA)


def scene_danfo():
    img, d = canvas()
    for bx, bh in ((30, 260), (760, 320)):
        d.rectangle([bx, H - 150 - bh, bx + 150, H - 150], fill=(226, 205, 180))
    bus(d)
    person(d, 845, 430, 0.9, shirt=BLUE)
    return img


def scene_market():
    img, d = canvas()
    stall(d)
    person(d, 250, 470, 0.95, shirt=GREEN)
    person(d, 700, 470, 0.95, shirt=BLUE)
    return img


def scene_jollof():
    img, d = canvas(ground=(226, 200, 170))
    d.rectangle([90, 120, 300, 330], fill=(240, 225, 200), outline=GREY, width=4)
    for i in range(3):
        d.line([110, 170 + i * 52, 280, 170 + i * 52], fill=GREY, width=5)
    pot(d)
    return img


def scene_football():
    img, d = canvas(sky=(225, 240, 225), ground=(110, 165, 95))
    d.rectangle([0, H - 150, W, H], fill=(110, 165, 95))
    d.line([W // 2, H - 150, W // 2, H], fill=CREAM, width=6)
    d.ellipse([W // 2 - 90, H - 140, W // 2 + 90, H - 20], outline=CREAM, width=6)
    person(d, 330, 430, 1.05, shirt=GREEN)
    person(d, 640, 430, 1.05, shirt=CREAM)
    d.ellipse([452, 512, 512, 572], fill=CREAM, outline=COCOA, width=4)
    d.polygon([(482, 532), (496, 522), (506, 538), (492, 550), (476, 544)], fill=COCOA)
    return img


def scene_rain():
    img, d = canvas(sky=(196, 205, 215), ground=(150, 160, 165))
    d.ellipse([60, 40, 420, 170], fill=(150, 160, 170))
    d.ellipse([420, 20, 820, 160], fill=(165, 175, 185))
    for i in range(90):
        rx, ry = (i * 97) % W, 150 + (i * 61) % 330
        d.line([rx, ry, rx - 12, ry + 42], fill=(90, 130, 170), width=4)
    for px, pw in ((120, 300), (520, 340)):
        d.ellipse([px, H - 92, px + pw, H - 34], fill=(120, 155, 185))
    person(d, 480, 430, 1.0, shirt=AMBER)
    d.polygon([(480, 268), (330, 356), (630, 356)], fill=TERRA)
    d.line([480, 268, 480, 430], fill=COCOA, width=7)
    return img


def scene_generator():
    img, d = canvas(sky=(250, 235, 205))
    d.rectangle([120, 150, 470, 490], fill=(240, 222, 196), outline=GREY, width=4)
    d.polygon([(100, 150), (295, 60), (490, 150)], fill=TERRA)
    d.rectangle([250, 330, 340, 490], fill=(120, 84, 55))
    d.rectangle([150, 210, 230, 290], fill=AMBER, outline=COCOA, width=4)
    d.rounded_rectangle([560, 350, 850, 500], 18, fill=(200, 70, 55), outline=COCOA, width=5)
    d.rectangle([590, 380, 700, 450], fill=COCOA)
    for i in range(4):
        d.line([600, 392 + i * 15, 690, 392 + i * 15], fill=GREY, width=5)
    d.ellipse([740, 385, 800, 445], outline=CREAM, width=8)
    for i in range(3):
        d.arc([600 + i * 8, 250 - i * 26, 820 - i * 8, 360 - i * 10], 200, 330, fill=GREY, width=6)
    return img


def scene_beach():
    img, d = canvas(sky=(215, 238, 245), ground=(246, 226, 180))
    d.rectangle([0, 300, W, 470], fill=(96, 165, 190))
    for i in range(7):
        wy = 330 + i * 20
        pts = [(x, wy + 7 * math.sin(x / 60 + i)) for x in range(0, W, 24)]
        d.line(pts, fill=CREAM, width=4)
    d.line([180, 490, 235, 300], fill=(120, 84, 55), width=16)
    for ang in range(-70, 80, 28):
        ex = 235 + 150 * math.cos(math.radians(ang - 90))
        ey = 300 + 80 * math.sin(math.radians(ang - 90)) + 26
        d.line([235, 300, ex, ey], fill=GREEN, width=13)
    person(d, 620, 500, 0.95, shirt=TERRA)
    return img


def scene_classroom():
    img, d = canvas(sky=(245, 238, 225), ground=(226, 205, 180))
    d.rectangle([110, 90, 850, 380], fill=(62, 96, 78), outline=(120, 84, 55), width=12)
    f = font(44)
    d.text((150, 130), "2 + 2 = 4", fill=CREAM, font=f)
    d.text((150, 210), "A  B  C  D  E", fill=CREAM, font=f)
    d.line([150, 310, 560, 310], fill=CREAM, width=5)
    d.line([150, 345, 460, 345], fill=CREAM, width=5)
    person(d, 800, 470, 1.0, shirt=BLUE)
    for dx in (200, 400, 600):
        d.rectangle([dx - 70, 500, dx + 70, 528], fill=(150, 105, 66))
    return img


def scene_phoneshop():
    img, d = canvas()
    d.rectangle([180, 130, 780, 520], fill=(240, 228, 205), outline=GREY, width=4)
    for i in range(6):
        d.polygon([(180 + i * 100, 130), (280 + i * 100, 130), (262 + i * 100, 70), (198 + i * 100, 70)],
                  fill=BLUE if i % 2 else CREAM)
    for r in range(2):
        for c in range(4):
            px, py = 240 + c * 130, 200 + r * 150
            d.rounded_rectangle([px, py, px + 62, py + 112], 10, fill=COCOA)
            d.rectangle([px + 7, py + 12, px + 55, py + 86], fill=(170, 205, 220))
    person(d, 480, 540, 0.85, shirt=AMBER)
    return img


def scene_farm():
    img, d = canvas(sky=(230, 242, 220), ground=(150, 120, 80))
    for r in range(4):
        y = 470 + r * 42
        d.line([0, y, W, y - 30], fill=(120, 92, 58), width=10)
    for i in range(14):
        cx, cy = 70 + i * 64, 470 - (i % 3) * 8
        d.line([cx, cy, cx, cy - 110], fill=GREEN, width=8)
        for sgn in (-1, 1):
            d.line([cx, cy - 70, cx + sgn * 34, cy - 104], fill=GREEN, width=8)
        d.ellipse([cx - 13, cy - 128, cx + 13, cy - 84], fill=AMBER)
    person(d, 850, 470, 0.95, shirt=TERRA)
    return img


def scene_church():
    img, d = canvas()
    d.rectangle([300, 260, 660, 520], fill=CREAM, outline=GREY, width=4)
    d.polygon([(280, 260), (480, 160), (680, 260)], fill=TERRA)
    d.rectangle([440, 90, 520, 260], fill=CREAM, outline=GREY, width=4)
    d.polygon([(430, 90), (480, 30), (530, 90)], fill=TERRA)
    d.rectangle([472, 44, 488, 86], fill=AMBER)
    d.rectangle([458, 56, 502, 70], fill=AMBER)
    d.rectangle([445, 400, 515, 520], fill=(120, 84, 55))
    for wx in (350, 560):
        d.rounded_rectangle([wx, 320, wx + 52, 420], 24, fill=(170, 205, 220), outline=GREY, width=4)
    person(d, 240, 500, 0.9, shirt=BLUE)
    person(d, 720, 500, 0.9, shirt=GREEN)
    return img


def scene_hair():
    img, d = canvas(sky=(252, 240, 228))
    d.ellipse([330, 110, 630, 430], fill=(120, 78, 52))
    for i in range(9):  # braids
        bx = 350 + i * 32
        pts = [(bx + 14 * math.sin(t / 40 + i), 150 + t) for t in range(0, 330, 14)]
        d.line(pts, fill=COCOA, width=13)
    d.ellipse([415, 250, 445, 280], fill=COCOA)
    d.ellipse([515, 250, 545, 280], fill=COCOA)
    d.arc([440, 300, 520, 370], 15, 165, fill=COCOA, width=7)
    d.rounded_rectangle([360, 430, 600, 580], 30, fill=TERRA)
    d.ellipse([700, 180, 790, 270], outline=AMBER, width=10)
    d.line([765, 245, 850, 360], fill=AMBER, width=12)
    return img


SCENES = {
    "img-01.png": scene_danfo, "img-02.png": scene_market,
    "img-03.png": scene_jollof, "img-04.png": scene_football,
    "img-05.png": scene_rain, "img-06.png": scene_generator,
    "img-07.png": scene_beach, "img-08.png": scene_classroom,
    "img-09.png": scene_phoneshop, "img-10.png": scene_farm,
    "img-11.png": scene_church, "img-12.png": scene_hair,
}

# Synthetic ambient sounds: (ffmpeg lavfi source, filter, seconds)
AUDIO = {
    "aud-01.wav": ("anoisesrc=color=pink:amplitude=0.5", "lowpass=f=1200,volume=0.7", 6),          # rain
    "aud-02.wav": ("anoisesrc=color=brown:amplitude=0.7", "lowpass=f=300,volume=0.9", 6),           # traffic hum
    "aud-03.wav": ("aevalsrc=exprs='0.6*sin(2*PI*100*t)+0.3*sin(2*PI*200*t)+0.15*sin(2*PI*300*t)':sample_rate=22050", "lowpass=f=500,volume=0.5,tremolo=f=12:d=0.5", 6),  # generator buzz
    "aud-04.wav": ("anoisesrc=color=pink:amplitude=0.6", "bandpass=f=900:width_type=o:w=1.2,tremolo=f=7:d=0.8,volume=0.8", 6),  # market chatter-like
    "aud-05.wav": ("sine=frequency=660", "afade=t=out:st=0.2:d=2.6,volume=0.6", 3),                 # bell-like
    "aud-06.wav": ("anoisesrc=color=white:amplitude=0.4", "bandpass=f=1200:width_type=o:w=1.5,afade=t=in:d=1.5,afade=t=out:st=4.5:d=1.5", 6),  # crowd swell
    "aud-07.wav": ("aevalsrc=exprs='0.5*sin(2*PI*392*t)+0.5*sin(2*PI*494*t)':sample_rate=22050", "lowpass=f=1600,volume=0.4,afade=t=out:st=1.4:d=0.3", 2),  # horn-like two-tone
    "aud-08.wav": ("anoisesrc=color=white:amplitude=0.35", "highpass=f=3500,volume=0.6", 6),        # cooking sizzle
}

# Videos: (source scene image, ambient audio, seconds, zoom direction)
VIDEOS = {
    "vid-01.mp4": ("img-01.png", "aud-02.wav", 6, "in"),
    "vid-02.mp4": ("img-02.png", "aud-04.wav", 6, "in"),
    "vid-03.mp4": ("img-03.png", "aud-08.wav", 6, "in"),
    "vid-04.mp4": ("img-04.png", "aud-06.wav", 6, "out"),
    "vid-05.mp4": ("img-05.png", "aud-01.wav", 6, "in"),
    "vid-06.mp4": ("img-06.png", "aud-03.wav", 6, "out"),
}


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def main() -> None:
    force = "--force" in sys.argv
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    made = []
    for name, fn in SCENES.items():
        path = MEDIA_DIR / name
        if force or not path.exists():
            fn().save(path)
            made.append(name)
    for name, (src, filt, secs) in AUDIO.items():
        path = MEDIA_DIR / name
        if force or not path.exists():
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"{src}:duration={secs}",
                 "-af", filt, "-ar", "22050", "-ac", "1", str(path)])
            made.append(name)
    for name, (img, aud, secs, direction) in VIDEOS.items():
        path = MEDIA_DIR / name
        if force or not path.exists():
            frames = secs * 25
            zoom = (f"zoompan=z='min(zoom+0.0012,1.35)':d={frames}:s=960x640:fps=25"
                    if direction == "in" else
                    f"zoompan=z='if(eq(on,1),1.35,max(zoom-0.0012,1.0))':d={frames}:s=960x640:fps=25")
            run(["ffmpeg", "-y", "-loop", "1", "-i", str(MEDIA_DIR / img),
                 "-i", str(MEDIA_DIR / aud),
                 "-vf", zoom, "-t", str(secs), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-shortest", str(path)])
            made.append(name)
    print(f"seed media ready in {MEDIA_DIR} ({len(made)} generated, "
          f"{len(SCENES) + len(AUDIO) + len(VIDEOS) - len(made)} already present)")


if __name__ == "__main__":
    main()
