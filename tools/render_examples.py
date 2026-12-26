#!/usr/bin/env python3
"""Render the page's example screens: 400x300 in the panel's three inks.

Illustrations and backgrounds are drawn in continuous tone and dithered the
way the firmware does it (serpentine Floyd-Steinberg to the nearest ink);
text and rules go on top in exact inks, without anti-aliasing, as the panel
shows them. The images are illustrations for the page, not captures.

usage: render_examples.py OUT_DIR PHOTO_DIR FONT_DIR
PHOTO_DIR holds the public-domain sources named in PHOTOS; FONT_DIR the Noto
CJK TC fonts named in FONTS.
"""
import math
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 400, 300
INKS = np.array([[0, 0, 0], [255, 255, 255], [255, 0, 0]], float)
BLACK, WHITE, RED = 0, 1, 2
# How the inks look on the page: paper white, not screen white.
SHOW = [18, 18, 20, 244, 243, 238, 200, 32, 42]

PHOTOS = {
    # Public domain: Cassiopeia sweet, Wikimedia Commons.
    "puyuma": "TRA_TEMU2000_Puyuma_Sandiaoling_20160623-2.jpg",
    "earthrise": "NASA-Apollo8-Dec24-Earthrise.jpg",
}
EARTH = (0.57, 0.52)   # where the Earth is in the photo
FONTS = {
    "serif": "NotoSerifCJKtc-Black.otf",
    "black": "NotoSansCJKtc-Black.otf",
    "bold": "NotoSansCJKtc-Bold.otf",
    "regular": "NotoSansCJKtc-Regular.otf",
}


def dither(img):
    """RGB image -> ink codes, serpentine Floyd-Steinberg (main/epaper_status.c)."""
    a = np.asarray(img.convert("RGB"), float).copy()
    h, w = a.shape[:2]
    out = np.zeros((h, w), np.uint8)
    for y in range(h):
        rtl = y % 2 == 1
        d = -1 if rtl else 1
        for x in (range(w - 1, -1, -1) if rtl else range(w)):
            old = np.clip(a[y, x], 0, 255)
            i = int(((INKS - old) ** 2).sum(1).argmin())
            out[y, x] = i
            e = old - INKS[i]
            if 0 <= x + d < w:
                a[y, x + d] += e * 7 / 16
            if y + 1 < h:
                if 0 <= x - d < w:
                    a[y + 1, x - d] += e * 3 / 16
                a[y + 1, x] += e * 5 / 16
                if 0 <= x + d < w:
                    a[y + 1, x + d] += e * 1 / 16
    return out


def fit(img, w, h, focus=(0.5, 0.5), zoom=1.0):
    """Cover-crop img to w x h around a focus point."""
    img = img.convert("RGB")
    s = max(w / img.width, h / img.height) * zoom
    img = img.resize((max(w, round(img.width * s)), max(h, round(img.height * s))), Image.Resampling.LANCZOS)
    cx, cy = img.width * focus[0], img.height * focus[1]
    l = int(min(max(cx - w / 2, 0), img.width - w))
    t = int(min(max(cy - h / 2, 0), img.height - h))
    return img.crop((l, t, l + w, t + h))


class Card:
    """A screen: ink codes in a palette image, drawn on without anti-aliasing."""

    def __init__(self, fill=WHITE):
        self.im = Image.new("P", (W, H), fill)
        self.im.putpalette(SHOW)
        self.d = ImageDraw.Draw(self.im)
        self.d.fontmode = "1"

    def paste(self, rgb, xy=(0, 0)):
        codes = Image.fromarray(dither(rgb), "P")
        self.im.paste(codes, xy)

    def text(self, xy, s, font, size, fill=BLACK, anchor="la"):
        self.d.text(xy, s, font=ImageFont.truetype(FONT_DIR + "/" + FONTS[font], size), fill=fill, anchor=anchor)

    def save(self, name):
        self.im.save(f"{OUT}/{name}.png", optimize=True)


def vgrad(w, h, stops):
    """Vertical gradient through (position, rgb) stops."""
    ys = np.linspace(0, 1, h)
    pos = [p for p, _ in stops]
    chans = [np.interp(ys, pos, [c[k] for _, c in stops]) for k in range(3)]
    col = np.stack(chans, 1)
    return Image.fromarray(np.repeat(col[:, None, :], w, 1).astype(np.uint8))


def radial_glow(img, cx, cy, r, rgb, strength=1.0):
    """Blend a soft round glow into img."""
    a = np.asarray(img, float)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    t = np.clip(1 - np.hypot(xx - cx, yy - cy) / r, 0, 1) ** 1.6 * strength
    a = a * (1 - t[..., None]) + np.array(rgb, float) * t[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def cloud(draw, x, y, s, fill):
    for dx, dy, r in [(0, 0, 1.0), (0.9, -0.35, 1.2), (1.9, 0, 0.95), (0.95, 0.25, 1.0)]:
        cx, cy, rr = x + dx * s, y + dy * s, r * s
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=fill)


def flat(w, h, bg, paint):
    """A flat illustration: paint(d, k) draws at k times the size, then it is shrunk.

    Areas in a ink colour come out as solid ink.
    """
    k = 4
    img = bg.resize((w * k, h * k)) if isinstance(bg, Image.Image) else Image.new("RGB", (w * k, h * k), bg)
    paint(ImageDraw.Draw(img), k)
    return img.resize((w, h), Image.Resampling.LANCZOS)


def snow_hills(d, k):
    """Snowy hills with firs, on a scene 400 wide and 300 high."""
    for pts, grey in (([(0, 170), (90, 110), (170, 160), (270, 90), (400, 165)], 205), ([(0, 215), (130, 180), (260, 220), (400, 185)], 240)):
        d.polygon([(x * k, y * k) for x, y in [*pts, (400, 300), (0, 300)]], fill=(grey,) * 3)
    for x, y, s in ((36, 238, 40), (78, 262, 58), (330, 232, 44), (366, 270, 66), (290, 256, 34)):
        for i in range(3):
            top, half = y - s + i * s * 0.26, s * (0.18 + i * 0.09)
            d.polygon([(x * k, top * k), ((x - half) * k, (top + s * 0.42) * k), ((x + half) * k, (top + s * 0.42) * k)], fill=(20, 20, 24))


def snow_peak(d, k):
    """A news thumbnail, 104x68: fresh snow on a peak, a red sun behind it."""
    d.ellipse([70 * k, 8 * k, 92 * k, 30 * k], fill=(255, 0, 0))
    d.polygon([(x * k, y * k) for x, y in [(0, 68), (52, 12), (104, 68)]], fill=(70, 70, 76))
    d.polygon([(x * k, y * k) for x, y in [(52, 12), (76, 38), (66, 35), (59, 44), (50, 35), (42, 45), (36, 36), (28, 38)]], fill=(255, 255, 255))
    d.polygon([(x * k, y * k) for x, y in [(0, 68), (0, 58), (34, 52), (70, 60), (104, 52), (104, 68)]], fill=(255, 255, 255))


def rough_sea(d, k):
    """A news thumbnail, 104x68: a swell and a red-hulled boat."""
    d.polygon([(x * k, y * k) for x, y in [(34, 32), (74, 28), (68, 42), (42, 44)]], fill=(255, 0, 0))
    d.polygon([(x * k, y * k) for x, y in [(46, 30), (45, 18), (58, 16), (60, 28)]], fill=(255, 255, 255))
    for row, grey in enumerate((150, 80, 0)):
        crest = [(x, 42 + row * 9 + 4 * math.sin(x / 9 + row * 2)) for x in range(0, 105)]
        d.polygon([(x * k, y * k) for x, y in [*crest, (104, 68), (0, 68)]], fill=(grey,) * 3)
        d.line([(x * k, y * k) for x, y in crest], fill=(255, 255, 255), width=2 * k)


def cold_snap(w, h):
    """A cold front: grey sky, a big snowflake and a thermometer reading low."""
    img = vgrad(w, h, [(0, (150, 150, 158)), (1, (250, 250, 250))])
    d = ImageDraw.Draw(img)
    # Cold air streaming in from the top left.
    for k, y in enumerate((22, 44, 66)):
        d.arc([-40, y - 10, w * 0.7, y + 40], 200, 330, fill=(90, 90, 96), width=3)
    cx, cy, r = 62, 64, 40
    for k in range(6):
        a = math.pi / 3 * k
        ex, ey = cx + r * math.cos(a), cy + r * math.sin(a)
        d.line([cx, cy, ex, ey], fill=(255, 255, 255), width=7)
        d.line([cx, cy, ex, ey], fill=(20, 20, 24), width=3)
        for f in (0.55, 0.8):
            bx, by = cx + r * f * math.cos(a), cy + r * f * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.pi / 4
                d.line([bx, by, bx + 12 * math.cos(b), by + 12 * math.sin(b)], fill=(20, 20, 24), width=3)
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(230, 20, 20))
    # Thermometer.
    tx = 128
    d.rounded_rectangle([tx - 9, 12, tx + 9, 96], 9, fill=(255, 255, 255), outline=(20, 20, 24), width=3)
    d.ellipse([tx - 15, 88, tx + 15, 118], fill=(230, 20, 20), outline=(20, 20, 24), width=3)
    d.rectangle([tx - 4, 72, tx + 4, 96], fill=(230, 20, 20))
    for k in range(5):
        d.line([tx + 9, 24 + k * 14, tx + 15, 24 + k * 14], fill=(20, 20, 24), width=2)
    rnd = random.Random(2)
    for _ in range(18):
        x, y = rnd.uniform(4, w - 40), rnd.uniform(90, h - 4)
        d.ellipse([x - 2.5, y - 2.5, x + 2.5, y + 2.5], fill=(255, 255, 255))
    return img


def headline(photos):
    c = Card()
    c.paste(cold_snap(160, 122), (240, 54))
    c.d.rectangle([0, 0, W, 53], fill=RED)
    c.text((16, 26), "今日頭條", "serif", 30, WHITE, "lm")
    c.text((384, 27), "12/19 週六", "bold", 18, WHITE, "rm")
    c.text((16, 60), "冷氣團今晚到", "serif", 36)
    c.text((16, 112), "週日晚至週二清晨最冷", "black", 18, RED)
    c.text((16, 140), "北部平地低溫約 9 度", "regular", 14)
    c.d.rectangle([16, 176, 384, 179], fill=BLACK)
    rows = [("天氣", "明早 9°C，午後轉晴"), ("台股", "收盤上漲 ▲0.8%，量縮整理"), ("行程", "14:00 看牙醫")]
    for i, (tag, s) in enumerate(rows):
        y = 190 + i * 36
        c.d.rectangle([16, y, 86, y + 28], fill=BLACK)
        c.text((51, y + 14), tag, "black", 16, WHITE, "mm")
        if "▲" in s:
            head, tail = s.split("▲")
            c.text((98, y + 14), head, "bold", 16, BLACK, "lm")
            x = 98 + c.d.textlength(head, font=ImageFont.truetype(FONT_DIR + "/" + FONTS["bold"], 16))
            c.text((x, y + 14), "▲" + tail.split("，")[0], "bold", 16, RED, "lm")
            x += c.d.textlength("▲" + tail.split("，")[0], font=ImageFont.truetype(FONT_DIR + "/" + FONTS["bold"], 16))
            c.text((x, y + 14), "，" + tail.split("，")[1], "bold", 16, BLACK, "lm")
        else:
            c.text((98, y + 14), s, "bold", 16, BLACK, "lm")
    c.save("headline")


def weather(photos):
    c = Card()
    sky = vgrad(W, 200, [(0, (215, 215, 220)), (1, (255, 255, 255))])
    sky = radial_glow(sky, 318, 78, 120, (255, 90, 70), 0.85)
    d = ImageDraw.Draw(sky)
    d.ellipse([318 - 42, 78 - 42, 318 + 42, 78 + 42], fill=(225, 25, 25))
    cloud(d, 236, 128, 22, (250, 250, 250))
    cloud(d, 236, 136, 22, (205, 205, 205))
    cloud(d, 244, 132, 20, (255, 255, 255))
    cloud(d, 40, 160, 16, (230, 230, 230))
    c.paste(sky.filter(ImageFilter.GaussianBlur(1.2)))
    c.text((18, 14), "台北 · 週間天氣", "black", 20)
    c.text((16, 40), "16°", "black", 74)
    c.text((20, 138), "多雲時晴 · 降雨 20%", "bold", 15)
    c.d.rectangle([0, 200, W, H], fill=WHITE)
    c.d.rectangle([0, 200, W, 202], fill=BLACK)
    days = [("日", "sun", "18/11"), ("一", "cloud", "14/9"), ("二", "rain", "12/8"), ("三", "cloud", "15/10"), ("四", "sun", "19/12")]
    for i, (day, icon, t) in enumerate(days):
        x = 40 + i * 80
        c.text((x, 214), day, "bold", 14, BLACK, "mm")
        if icon == "sun":
            c.d.ellipse([x - 11, 236, x + 11, 258], fill=RED)
        else:
            cloud(c.d, x - 13, 249, 8, BLACK)
            if icon == "rain":
                for k in range(3):
                    c.d.line([x - 8 + k * 7, 262, x - 11 + k * 7, 268], fill=BLACK, width=2)
        c.text((x, 284), t, "bold", 14, RED if icon == "rain" else BLACK, "mm")
    c.save("weather")


def stocks(photos):
    c = Card()
    rnd = random.Random(11)
    xs = np.linspace(16, 384, 40)
    ys = 150 - np.cumsum([rnd.uniform(-5, 7) for _ in xs])
    ys = ys - ys.min() + 92
    fill = vgrad(W, 150, [(0, (255, 255, 255)), (1, (255, 255, 255))])
    a = np.asarray(fill, float).copy()
    for xi in range(W):
        top = np.interp(xi, xs, ys) - 54
        for yi in range(int(max(top, 0)), 150):
            t = 1 - (yi - top) / (150 - top + 1e-6)
            a[yi, xi] = (255, 255 * (1 - 0.75 * t), 255 * (1 - 0.75 * t)) if 16 <= xi <= 384 else (255, 255, 255)
    c.paste(Image.fromarray(a.astype(np.uint8)), (0, 54))
    c.d.rectangle([0, 0, W, 50], fill=BLACK)
    c.text((16, 25), "自選股 · 收盤", "black", 20, WHITE, "lm")
    c.text((384, 25), "13:35", "bold", 16, WHITE, "rm")
    c.d.line(list(zip(xs, ys)), fill=RED, width=3, joint="curve")
    c.text((16, 60), "加權指數", "black", 16)
    c.text((16, 80), "▲ 0.82%", "black", 22, RED)
    c.d.line([16, 204, 384, 204], fill=BLACK, width=2)
    for i, (name, ch, up) in enumerate([("股票 A", "▲ 1.6%", True), ("股票 B", "▼ 0.4%", False), ("ETF C", "▲ 0.9%", True)]):
        y = 222 + i * 28
        c.text((16, y), name, "bold", 16, BLACK, "lm")
        pts = [(170 + k * 12, y + 6 - (k * (1.2 if up else -1.0)) - rnd.uniform(-4, 4)) for k in range(10)]
        c.d.line(pts, fill=RED if up else BLACK, width=2)
        c.text((384, y), ch, "bold", 16, RED if up else BLACK, "rm")
    c.save("stocks")


def news(photos):
    c = Card()
    c.text((16, 12), "晚間新聞", "black", 26)
    c.d.rectangle([138, 18, 186, 42], fill=RED)
    c.text((162, 30), "三則", "bold", 14, WHITE, "mm")
    c.d.rectangle([16, 54, 384, 56], fill=BLACK)
    items = [
        (flat(104, 68, (190, 190, 196), snow_peak), "合歡山迎來今冬初雪", "清晨山頂一片雪白"),
        (flat(104, 68, (170, 170, 178), rough_sea), "東北季風增強 沿海浪大", "北部海邊注意長浪"),
        (fit(photos["earthrise"], 104, 68, EARTH, 2.6), "新一代月球任務公布時程", "預計明年秋季發射"),
    ]
    for i, (thumb, title, sub) in enumerate(items):
        y = 66 + i * 78
        c.paste(ImageEnhance.Color(thumb).enhance(1.3), (16, y))
        c.d.rectangle([15, y - 1, 120, y + 68], outline=BLACK)
        c.text((134, y + 4), title, "black", 18)
        c.text((134, y + 36), sub, "regular", 14)
    c.save("news")


def morning(photos):
    c = Card()
    sky = vgrad(150, H, [(0, (200, 200, 205)), (0.45, (255, 235, 225)), (0.72, (255, 120, 100)), (1, (255, 60, 50))])
    sky = radial_glow(sky, 75, 205, 90, (255, 40, 30), 0.7)
    d = ImageDraw.Draw(sky)
    d.ellipse([75 - 34, 205 - 34, 75 + 34, 205 + 34], fill=(230, 20, 20))
    d.polygon([(0, 300), (0, 228), (40, 214), (90, 236), (150, 220), (150, 300)], fill=(30, 30, 30))
    d.polygon([(0, 300), (0, 256), (70, 246), (150, 262), (150, 300)], fill=(0, 0, 0))
    for k in range(5):
        x = 30 + k * 22
        d.arc([x, 60 + (k % 2) * 10, x + 12, 70 + (k % 2) * 10], 200, 340, fill=(40, 40, 40), width=2)
    c.paste(sky.filter(ImageFilter.GaussianBlur(0.8)))
    c.text((166, 8), "07:00", "black", 56)
    c.text((168, 80), "早安 · 12/19 週六", "bold", 16, RED)
    c.d.line([166, 112, 384, 112], fill=BLACK, width=2)
    todos = [("倒垃圾（資源回收）", False, BLACK), ("繳電費", True, BLACK), ("14:00 看牙醫", False, RED)]
    for i, (s, done, col) in enumerate(todos):
        y = 132 + i * 36
        if done:
            c.d.rectangle([168, y, 184, y + 16], fill=BLACK)
            c.d.line([171, y + 8, 175, y + 12, 182, y + 4], fill=WHITE, width=2)
        else:
            c.d.rectangle([168, y, 184, y + 16], outline=col, width=2)
        c.text((194, y + 8), s, "bold", 16, col, "lm")
        if done:
            w = c.d.textlength(s, font=ImageFont.truetype(FONT_DIR + "/" + FONTS["bold"], 16))
            c.d.line([194, y + 9, 194 + w, y + 9], fill=BLACK, width=2)
    c.save("morning")


def countdown(photos):
    c = Card()
    rnd = random.Random(5)
    bg = Image.new("RGB", (W, H), (10, 10, 12))
    for (cx, cy, r, col) in [(80, 80, 70, (255, 60, 50)), (330, 70, 60, (255, 255, 255)), (300, 230, 50, (255, 80, 60)), (60, 240, 40, (230, 230, 230))]:
        bg = radial_glow(bg, cx, cy, r * 1.3, tuple(v * 0.55 for v in col), 0.9)
        d = ImageDraw.Draw(bg)
        for k in range(28):
            a = 2 * math.pi * k / 28 + rnd.uniform(-0.05, 0.05)
            r0, r1 = r * 0.25, r * rnd.uniform(0.8, 1.0)
            d.line([cx + r0 * math.cos(a), cy + r0 * math.sin(a), cx + r1 * math.cos(a), cy + r1 * math.sin(a)], fill=col, width=2)
            d.ellipse([cx + r1 * math.cos(a) - 2, cy + r1 * math.sin(a) - 2, cx + r1 * math.cos(a) + 2, cy + r1 * math.sin(a) + 2], fill=col)
    c.paste(bg.filter(ImageFilter.GaussianBlur(0.5)))
    c.d.rounded_rectangle([96, 70, 304, 252], 16, fill=WHITE)
    c.text((200, 98), "距離跨年還有", "black", 20, BLACK, "mm")
    c.text((200, 168), "12", "black", 100, RED, "mm")
    c.text((200, 230), "天", "black", 20, BLACK, "mm")
    c.save("countdown")


def calendar(photos):
    """A month view over a faded snow scene: sparse dots behind the grid."""
    art = flat(W, H, vgrad(W, H, [(0, (255, 255, 255)), (1, (255, 255, 255))]), snow_hills).convert("L")
    a = 255 - (255 - np.asarray(art, float)) * 0.3   # fade toward paper white
    c = Card()
    c.paste(Image.fromarray(a.astype(np.uint8)).convert("RGB"))
    c.d.rectangle([0, 0, W, 44], fill=RED)
    c.text((16, 22), "十二月", "serif", 24, WHITE, "lm")
    c.text((384, 22), "2026", "bold", 18, WHITE, "rm")
    x0, y0, cw, ch = 16, 52, 52.6, 38
    for i, day in enumerate("日一二三四五六"):
        c.text((x0 + cw * i + cw / 2, y0 + 8), day, "black", 14, RED if i in (0, 6) else BLACK, "mm")
    events = {19: "牙醫", 24: "聚餐", 31: "跨年"}
    first = 2   # 2026-12-01 is a Tuesday
    for n in range(1, 32):
        k = n - 1 + first
        cx, cy = x0 + cw * (k % 7), y0 + 20 + ch * (k // 7)
        today = n == 19
        if today:
            c.d.rectangle([cx + 2, cy + 1, cx + cw - 2, cy + ch - 2], fill=BLACK)
        col = WHITE if today else (RED if k % 7 in (0, 6) else BLACK)
        c.text((cx + 6, cy + 1), str(n), "black", 15, col)
        if n in events:
            if not today:
                c.d.rectangle([cx + 4, cy + ch - 18, cx + 34, cy + ch - 3], fill=WHITE)
            c.text((cx + 6, cy + ch - 4), events[n], "bold", 12, WHITE if today else RED, "ld")
    c.save("calendar")


def train(photos):
    """A Puyuma express leaving a tunnel: a photo that is already black, white and red."""
    a = np.asarray(fit(photos["puyuma"], W, H, (0.64, 0.51), 1.2), float)
    light = a.mean(2, keepdims=True)
    # The livery's red is lighter than the ink: take red areas to it, the rest to grey.
    red = np.clip((a[..., :1] - a[..., 1:].max(2, keepdims=True) - 25) / 45, 0, 1)
    grey = np.clip((light - 58) * 1.85, 0, 255)
    ink = np.array([255.0, 0, 0]) * np.clip(light / 80, 0.45, 1)
    c = Card()
    c.paste(Image.fromarray((grey * (1 - red) + ink * red).clip(0, 255).astype(np.uint8)))
    c.d.rectangle([0, 268, W, H], fill=BLACK)
    c.text((14, 284), "普悠瑪號", "black", 20, WHITE, "lm")
    c.text((386, 284), "宜蘭線 · 三貂嶺", "bold", 16, WHITE, "rm")
    c.save("train")


def earthrise(photos):
    c = Card()
    c.paste(ImageEnhance.Contrast(fit(photos["earthrise"], W, H, (0.54, 0.68), 1.6)).enhance(1.15))
    c.save("earthrise")


if __name__ == "__main__":
    OUT, PHOTO_DIR, FONT_DIR = sys.argv[1:4]
    photos = {k: Image.open(f"{PHOTO_DIR}/{v}") for k, v in PHOTOS.items()}
    for make in (headline, weather, stocks, news, morning, countdown, calendar, train, earthrise):
        make(photos)
