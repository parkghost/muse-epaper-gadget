#!/usr/bin/env python3
"""Render the 7.3-inch page's example screens: 800x480 in the six Spectra 6 inks.

As render_examples.py, whose drawing helpers it uses, but with the firmware's
six-ink dithering. The images are illustrations for the page, not captures.

usage: render_examples_epd73.py OUT_DIR PHOTO_DIR FONT_DIR
FONT_DIR is as for render_examples.py; PHOTO_DIR holds the sources in PHOTOS.
"""
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import render_examples as base

W, H = 800, 480
SMALL = (430, 258)   # about the width of a card on the page
BLACK, WHITE, YELLOW, RED, BLUE, GREEN = range(6)
# s_ink_targets in the firmware's main/epaper_status.c.
TARGETS = [(17, 16, 14), (250, 250, 250), (245, 225, 35), (225, 55, 70), (0, 138, 225), (45, 160, 60)]
# The colours that come out as solid ink: greys dither against full black and white.
SOLID = [(0, 0, 0), (255, 255, 255), *TARGETS[2:]]
# How the inks look on the page: muted, on paper white.
SHOW = [18, 18, 20, 244, 243, 238, 232, 204, 52, 188, 44, 50, 42, 98, 168, 62, 128, 76]

PHOTOS = {
    # CC0: Van Gogh, The Metropolitan Museum of Art, object 436535.
    "wheat": "met-436535-wheat-field-with-cypresses.jpg",
    # NASA, ESA, CSA, STScI: images.nasa.gov, carina_nebula.
    "nebula": "nasa-carina_nebula.jpg",
}


def dither(img):
    """RGB image -> ink codes, as dither_color() in main/epaper_status.c."""
    img = img.convert("RGB")
    w, h = img.size
    px = img.load()
    out = bytearray(w * h)
    cur = [[0, 0, 0] for _ in range(w + 2)]
    for y in range(h):
        nxt = [[0, 0, 0] for _ in range(w + 2)]
        d = -1 if y % 2 else 1
        for x in (range(w - 1, -1, -1) if y % 2 else range(w)):
            p = px[x, y]
            neutral = max(p) - min(p) <= 12
            c = [min(510, max(-255, p[k] + cur[x + 1][k])) for k in range(3)]
            if neutral:
                ink = int(77 * c[0] + 150 * c[1] + 29 * c[2] >= 128 * 256)
                target = (255,) * 3 if ink else (0,) * 3
            else:
                ink = min(range(6), key=lambda i: sum((c[k] - TARGETS[i][k]) ** 2 for k in range(3)))
                target = TARGETS[ink]
            out[y * w + x] = ink
            for k in range(3):
                e = c[k] - target[k]
                cur[x + 1 + d][k] += e * 7 / 16
                nxt[x + 1 - d][k] += e * 3 / 16
                nxt[x + 1][k] += e * 5 / 16
                nxt[x + 1 + d][k] += e / 16
        cur = nxt
    return np.frombuffer(bytes(out), np.uint8).reshape(h, w)


def save(c, name):
    """The screen, and a small copy for 1x displays.

    Browsers skip dots when they shrink a dithered image, so the copy mixes them
    in linear light, as the eye does with the panel.
    """
    c.save(name)
    light = (np.asarray(c.im.convert("RGB"), np.float32) / 255) ** 2.2
    planes = [Image.fromarray(light[..., k]).resize(SMALL, Image.Resampling.LANCZOS) for k in range(3)]
    mixed = np.stack([np.asarray(p) for p in planes], 2).clip(0, 1) ** (1 / 2.2)
    Image.fromarray((mixed * 255).round().astype(np.uint8)).save(f"{base.OUT}/{name}-small.webp", quality=88, method=6)


def text_width(c, s, font, size):
    return c.d.textlength(s, font=ImageFont.truetype(f"{base.FONT_DIR}/{base.FONTS[font]}", size))


def icon(d, kind, x, y, s):
    """A flat weather icon in exact inks, about 2*s wide, centred on (x, y)."""
    if kind in ("sun", "partly"):
        cx, cy, r = (x, y, s * 0.55) if kind == "sun" else (x + s * 0.35, y - s * 0.3, s * 0.45)
        for k in range(8):
            a = math.pi / 4 * k
            d.line([cx + r * 1.3 * math.cos(a), cy + r * 1.3 * math.sin(a),
                    cx + r * 1.75 * math.cos(a), cy + r * 1.75 * math.sin(a)], fill=BLACK, width=max(2, round(s / 9)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=YELLOW, outline=BLACK, width=max(2, round(s / 12)))
    if kind != "sun":
        k = s * 0.42
        for grow, ink in ((max(2, s / 12), BLACK), (0, BLUE if kind == "rain" else WHITE)):
            for dx, dy, r in [(-0.95, 0.1, 0.8), (0, -0.4, 1.05), (1.0, 0.1, 0.8), (0, 0.25, 0.65)]:
                cx, cy, rr = x + dx * k, y + s * 0.15 + dy * k, r * k + grow
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=ink)
    if kind == "rain":
        for k in (-1, 0, 1):
            d.line([x + k * s * 0.4 + 3, y + s * 0.72, x + k * s * 0.4 - 3, y + s * 1.0], fill=BLUE, width=max(3, round(s / 9)))


def weather(photos):
    """The sky now, and the week as a pair of temperature curves."""
    c = base.Card()
    sky = base.vgrad(W, 250, [(0, (40, 135, 220)), (0.75, (170, 215, 245)), (1, (250, 250, 250))])
    sky = base.radial_glow(sky, 600, 112, 190, (255, 240, 150), 0.9)
    d = ImageDraw.Draw(sky)
    d.ellipse([600 - 64, 112 - 64, 600 + 64, 112 + 64], fill=(250, 210, 30))
    base.cloud(d, 640, 176, 38, (255, 255, 255))
    base.cloud(d, 452, 196, 24, (255, 255, 255))
    d.polygon([(0, 250), (0, 226), (150, 204), (330, 232), (520, 210), (800, 234), (800, 250)], fill=(70, 160, 70))
    c.paste(sky.filter(ImageFilter.GaussianBlur(1.2)))
    c.d.rounded_rectangle([24, 22, 372, 202], 16, fill=WHITE)
    c.text((44, 34), "台北 · 週間天氣", "black", 26)
    c.text((42, 62), "16°", "black", 84)
    c.text((198, 98), "多雲時晴", "black", 28)
    c.text((198, 138), "降雨 20%", "bold", 24, BLUE)
    c.d.rectangle([0, 250, W, H], fill=WHITE)
    c.d.rectangle([0, 250, W, 252], fill=BLACK)
    days = [("今天", "partly", 18, 11), ("週二", "cloud", 14, 9), ("週三", "rain", 12, 8), ("週四", "rain", 13, 9),
            ("週五", "cloud", 15, 10), ("週六", "partly", 18, 11), ("週日", "sun", 20, 12)]
    xs = [62 + i * 112.7 for i in range(7)]
    for x, (day, kind, _, _) in zip(xs, days):
        c.text((x, 272), day, "black", 22, RED if day in ("週六", "週日") else BLACK, "mm")
        icon(c.d, kind, x, 318, 23)
    for k, ink in ((2, RED), (3, BLUE)):
        pts = [(x, 444 - (day[k] - 8) * 5.6) for x, day in zip(xs, days)]
        c.d.line(pts, fill=ink, width=5, joint="curve")
        for (x, y), day in zip(pts, days):
            c.d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=ink)
            c.text((x, y - 20 if k == 2 else y + 19), f"{day[k]}°", "black", 20, ink, "mm")
    save(c, "epd73-weather")


def family(photos):
    """The morning page for the whole household."""
    c = base.Card()
    sky = base.vgrad(300, H, [(0, (40, 110, 200)), (0.35, (150, 190, 230)), (0.62, (255, 215, 130)), (0.8, (245, 140, 80)), (1, (225, 70, 60))])
    sky = base.radial_glow(sky, 206, 330, 150, (255, 240, 120), 0.9)
    d = ImageDraw.Draw(sky)
    d.ellipse([206 - 46, 330 - 46, 206 + 46, 330 + 46], fill=(250, 220, 30))
    d.polygon([(0, 480), (0, 372), (70, 336), (130, 376), (210, 350), (300, 392), (300, 480)], fill=(30, 100, 150))
    d.polygon([(0, 480), (0, 420), (90, 398), (180, 424), (300, 408), (300, 480)], fill=(45, 140, 65))
    c.paste(sky.filter(ImageFilter.GaussianBlur(1)))
    # Skyline on the near hill.
    for x, w, h in [(20, 26, 44), (50, 20, 64), (74, 30, 36), (222, 24, 50), (250, 32, 34)]:
        c.d.rectangle([x, 480 - 34 - h, x + w, 480], fill=BLACK)
        for wy in range(480 - 26 - h, 470, 14):
            for wx in range(x + 5, x + w - 5, 9):
                c.d.rectangle([wx, wy, wx + 3, wy + 5], fill=YELLOW)
    c.d.polygon([(142, 480), (147, 372), (153, 340), (159, 372), (164, 480)], fill=BLACK)
    c.d.rounded_rectangle([20, 20, 280, 196], 14, fill=WHITE)
    c.text((38, 30), "12 月 21 日", "black", 28, RED)
    c.text((264, 32), "週一", "black", 26, BLACK, "ra")
    c.text((36, 66), "16°", "black", 70)
    icon(c.d, "partly", 216, 110, 36)
    c.text((38, 156), "早晚涼，帶件外套", "bold", 24, BLUE)

    def heading(y, s, ink):
        c.d.rectangle([324, y, 332, y + 28], fill=ink)
        c.text((342, y + 14), s, "black", 26, BLACK, "lm")

    heading(22, "今天", RED)
    people = [("爸", BLUE, "09:30", "客戶會議"), ("媽", RED, "14:00", "牙醫回診"),
              ("姊", GREEN, "16:30", "鋼琴課，帶樂譜"), ("弟", YELLOW, "全天", "校外教學，帶便當")]
    for i, (who, ink, when, what) in enumerate(people):
        y = 82 + i * 48
        c.d.ellipse([324, y - 20, 364, y + 20], fill=ink)
        c.text((344, y), who, "black", 24, BLACK if ink == YELLOW else WHITE, "mm")
        c.text((378, y), when, "black", 24, BLACK, "lm")
        c.text((462, y), what, "bold", 26, BLACK, "lm")
    c.d.rectangle([324, 262, 780, 264], fill=BLACK)
    heading(280, "晚餐", GREEN)
    c.text((416, 294), "番茄牛肉麵、燙青菜", "bold", 26, BLACK, "lm")
    c.d.rectangle([324, 326, 780, 328], fill=BLACK)
    heading(344, "別忘了", BLUE)
    c.d.rounded_rectangle([324, 386, 544, 462], 12, fill=YELLOW)
    c.text((340, 408), "倒垃圾", "black", 26, BLACK, "lm")
    c.text((340, 440), "今晚 19:20", "bold", 22, BLACK, "lm")
    c.d.rounded_rectangle([560, 386, 780, 462], 12, fill=RED)
    c.text((576, 408), "電費", "black", 26, WHITE, "lm")
    c.text((576, 440), "週三前繳", "bold", 22, WHITE, "lm")
    save(c, "epd73-family")


def timetable(photos):
    c = base.Card()
    c.d.rectangle([0, 0, W, 60], fill=BLUE)
    c.text((24, 30), "三年二班 課表", "black", 32, WHITE, "lm")
    c.d.rounded_rectangle([538, 12, 780, 48], 10, fill=YELLOW)
    c.text((659, 30), "明天記得帶水彩", "black", 24, BLACK, "mm")
    ink = {"國語": RED, "數學": BLUE, "英語": GREEN, "自然": GREEN, "社會": BLACK,
           "美勞": YELLOW, "體育": YELLOW, "音樂": RED, "閱讀": WHITE, "社團": WHITE}
    week = ["國語 數學 英語 體育 自然 自然".split(), "數學 國語 美勞 美勞 社會 閱讀".split(),
            "國語 英語 數學 音樂".split(), "自然 數學 國語 體育 社會 英語".split(), "國語 國語 數學 閱讀 社團 社團".split()]
    x0, cw = 92, 139
    ys = [104, 162, 220, 278, 358, 416]
    today = 0
    c.d.rectangle([x0 + today * cw, 64, x0 + (today + 1) * cw - 5, 476], outline=RED, width=4)
    for i, day in enumerate("一二三四五"):
        c.text((x0 + i * cw + (cw - 5) / 2, 84), f"週{day}", "black", 24, RED if i == today else BLACK, "mm")
    for n, (y, t) in enumerate(zip(ys, ["8:40", "9:30", "10:30", "11:20", "13:30", "14:20"])):
        c.text((44, y + 16), str(n + 1), "black", 24, BLACK, "mm")
        c.text((44, y + 40), t, "bold", 18, BLACK, "mm")
    c.d.rectangle([12, 341, 780, 343], fill=BLACK)
    for i, lessons in enumerate(week):
        for y, name in zip(ys, lessons):
            box = [x0 + i * cw + 8, y, x0 + (i + 1) * cw - 13, y + 52]
            fill = ink[name]
            c.d.rounded_rectangle(box, 9, fill=fill, outline=BLACK if fill == WHITE else fill, width=2)
            c.text(((box[0] + box[2]) / 2, y + 26), name, "black", 27, BLACK if fill in (YELLOW, WHITE) else WHITE, "mm")
    c.text((x0 + 2 * cw + (cw - 5) / 2, 412), "放學", "bold", 26, BLACK, "mm")
    save(c, "epd73-timetable")


def hot_soup(d, k):
    """A steaming bowl at a window with snow outside."""
    black, white, yellow, red, blue, green = SOLID

    def ell(cx, cy, rx, ry, fill):
        d.ellipse([(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k], fill=fill)

    rnd = random.Random(4)
    for _ in range(70):
        x, y, rad = rnd.uniform(0, 520), rnd.uniform(0, 350), rnd.choice((2.5, 3.5, 5))
        ell(x, y, rad, rad, white)
    d.rectangle([0, 372 * k, 520 * k, 480 * k], fill=yellow)
    d.rectangle([0, 364 * k, 520 * k, 372 * k], fill=black)
    for x in (190, 260, 330):   # steam
        pts = [((x + 13 * math.sin(t / 60 * math.pi * 2)) * k, (190 - t) * k) for t in range(0, 121)]
        for px, py in pts:
            d.ellipse([px - 6 * k, py - 6 * k, px + 6 * k, py + 6 * k], fill=white)
    d.pieslice([110 * k, 84 * k, 410 * k, 404 * k], 0, 180, fill=red)
    d.rectangle([205 * k, 396 * k, 315 * k, 418 * k], fill=red)
    for i in range(5):   # a band of dots on the bowl
        ell(172 + i * 44, 306, 9, 9, white)
    ell(260, 244, 150, 34, white)
    ell(260, 246, 136, 27, (235, 150, 50))
    ell(212, 240, 27, 14, white)
    ell(212, 240, 13, 8, yellow)
    for x, y in ((275, 256), (292, 236), (322, 252)):
        ell(x, y, 15, 8, green)
        ell(x, y, 7, 4, white)
    ell(250, 262, 13, 6, red)
    for dx in (0, 24):   # chopsticks
        d.line([(318 + dx) * k, 238 * k, (438 + dx) * k, 116 * k], fill=black, width=8 * k)


def solar_term(photos):
    c = base.Card()
    c.paste(base.flat(520, H, base.vgrad(520, H, [(0, (0, 95, 190)), (0.55, TARGETS[BLUE]), (1, (90, 185, 240))]), hot_soup))
    c.text((544, 26), "二十四節氣", "bold", 24, BLUE)
    c.text((540, 56), "小寒", "black", 112)
    c.d.rounded_rectangle([544, 218, 688, 258], 10, fill=RED)
    c.text((616, 238), "1/5 週二", "black", 26, WHITE, "mm")
    for i, line in enumerate(("一年最冷的日子", "快到了，今晚", "煮鍋熱湯吧")):
        c.text((544, 286 + i * 42), line, "bold", 28)
    c.d.rectangle([544, 424, 776, 426], fill=BLACK)
    c.text((544, 450), "下一個：大寒 1/20", "bold", 22, BLUE, "lm")
    save(c, "epd73-solar-term")


def tokyo(d, k):
    """Tokyo Tower on a snowy night."""
    black, white, yellow, red, blue, _ = SOLID

    def poly(pts, fill):
        d.polygon([(x * k, y * k) for x, y in pts], fill=fill)

    def box(x0, y0, x1, y1, fill):
        d.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], fill=fill)

    d.ellipse([38 * k, 42 * k, 106 * k, 110 * k], fill=yellow)
    for x, w, h, ink in ((0, 52, 150, blue), (46, 40, 200, black), (240, 44, 180, black), (280, 50, 230, blue), (84, 38, 110, blue), (212, 34, 120, blue)):
        box(x, 430 - h, x + w, 430, ink)
        for wy in range(430 - h + 12, 420, 20):
            for wx in range(x + 8, x + w - 8, 13):
                if (wx * 7 + wy * 3) % 5 < 3:
                    box(wx, wy, wx + 5, wy + 8, yellow)
        box(x, 430 - h - 5, x + w, 430 - h, white)
    # Tower: half widths at each height, red with white bands.
    prof = [(96, 2), (150, 5), (190, 11), (250, 18), (320, 32), (380, 52), (434, 80)]
    ys, hw = [p[0] for p in prof], [p[1] for p in prof]
    at = lambda y: float(np.interp(y, ys, hw))
    poly([(165 - at(y), y) for y in ys] + [(165 + at(y), y) for y in reversed(ys)], red)
    for y0, y1 in ((112, 128), (150, 164), (208, 224)):
        poly([(165 - at(y0), y0), (165 + at(y0), y0), (165 + at(y1), y1), (165 - at(y1), y1)], white)
    for y0, y1 in ((262, 306), (326, 372)):   # lattice openings
        for m in (-1, 1):
            poly([(165 + m * 3, y0 + 4), (165 + m * (at(y0) - 6), y0 + 4), (165 + m * 3, y1 - 6)], (12, 40, 90))
            poly([(165 + m * (at(y0 + 10) - 5), y0 + 12), (165 + m * (at(y1) - 6), y1), (165 + m * 8, y1)], (12, 40, 90))
    d.pieslice([(165 - 48) * k, 386 * k, (165 + 48) * k, 482 * k], 180, 360, fill=(12, 40, 90))
    box(165 - 17, 186, 165 + 17, 198, white)
    box(165 - 36, 306, 165 + 36, 326, white)
    for i in range(5):
        box(165 - 30 + i * 13, 311, 165 - 22 + i * 13, 320, yellow)
    d.ellipse([-120 * k, 420 * k, 230 * k, 600 * k], fill=white)
    d.ellipse([120 * k, 428 * k, 460 * k, 600 * k], fill=white)
    rnd = random.Random(9)
    for _ in range(80):
        x, y, rad = rnd.uniform(0, 330), rnd.uniform(0, 430), rnd.choice((2, 3, 4))
        d.ellipse([(x - rad) * k, (y - rad) * k, (x + rad) * k, (y + rad) * k], fill=white)


def trip(photos):
    c = base.Card()
    c.paste(base.flat(330, H, base.vgrad(330, H, [(0, (10, 25, 70)), (0.6, (0, 85, 170)), (1, (60, 160, 230))]), tokyo))
    c.text((364, 24), "東京賞雪", "black", 48)
    c.text((366, 92), "1/22（五）– 1/26（二）", "bold", 24, BLUE)
    c.text((364, 210), "還有", "black", 30, BLACK, "lm")
    c.text((440, 204), "32", "black", 136, RED, "lm")
    c.text((444 + text_width(c, "32", "black", 136) + 8, 210), "天", "black", 40, BLACK, "lm")
    c.d.rectangle([364, 292, 776, 294], fill=BLACK)
    rows = [("機票、住宿", "已訂", GREEN), ("換日幣", "本週", RED), ("雪靴、暖暖包", "待買", BLUE)]
    for i, (what, state, ink) in enumerate(rows):
        y = 328 + i * 52
        c.d.rounded_rectangle([364, y - 20, 440, y + 20], 8, fill=ink)
        c.text((402, y), state, "black", 24, WHITE, "mm")
        c.text((458, y), what, "bold", 28, BLACK, "lm")
    save(c, "epd73-trip")


def painting(photos):
    """Full bleed, with a museum label."""
    c = base.Card()
    art = photos["wheat"].convert("RGB")
    w, h = art.size
    art = art.crop((round(w * 0.045), round(h * 0.05), round(w * 0.955), round(h * 0.95)))
    c.paste(ImageEnhance.Color(base.fit(art, W, H, (0.5, 0.55))).enhance(1.3))
    c.d.rectangle([20, 392, 272, 460], fill=WHITE)
    c.text((34, 400), "麥田與絲柏", "serif", 26)
    c.text((34, 434), "梵谷，1889", "bold", 18)
    save(c, "epd73-painting")


def space(photos):
    c = base.Card()
    c.paste(ImageEnhance.Color(base.fit(photos["nebula"], W, H, (0.4, 0.45))).enhance(1.25))
    c.d.rectangle([0, 436, W, H], fill=BLACK)
    c.text((20, 458), "船底座星雲", "black", 26, WHITE, "lm")
    c.text((780, 458), "韋伯太空望遠鏡 · 距離約 7,600 光年", "bold", 20, YELLOW, "rm")
    save(c, "epd73-space")


def shapes(d, k):
    """Geometric tiles: circles, quarters and stripes, 130x120 each."""
    black, white, yellow, red, blue, green = SOLID

    def box(x, y, w, h, fill):
        d.rectangle([x * k, y * k, (x + w) * k - 1, (y + h) * k - 1], fill=fill)

    def pie(cx, cy, rad, a0, a1, fill):
        d.pieslice([(cx - rad) * k, (cy - rad) * k, (cx + rad) * k, (cy + rad) * k], a0, a1, fill=fill)

    box(0, 0, 130, 120, blue)
    pie(0, 120, 120, 270, 360, yellow)
    pie(0, 120, 62, 270, 360, red)
    box(130, 0, 130, 120, white)
    pie(195, 60, 48, 0, 360, red)
    pie(195, 60, 48, 90, 270, black)
    box(0, 120, 130, 120, white)
    for i in range(5):
        box(0, 120 + i * 24, 130, 12, black)
    box(130, 120, 130, 120, green)
    pie(195, 120, 60, 0, 180, white)
    pie(195, 240, 60, 180, 360, yellow)
    box(0, 240, 130, 120, red)
    d.polygon([(0, 360 * k), (130 * k, 240 * k), (130 * k, 360 * k)], fill=blue)
    pie(38, 278, 20, 0, 360, white)
    box(130, 240, 130, 120, yellow)
    for i in range(3):
        for j in range(3):
            pie(159 + i * 36, 266 + j * 34, 10, 0, 360, black)
    box(0, 360, 130, 120, yellow)
    pie(130, 480, 120, 180, 270, green)
    pie(130, 480, 62, 180, 270, white)
    box(130, 360, 130, 120, blue)
    pie(195, 420, 50, 0, 360, white)
    pie(195, 420, 28, 0, 360, red)


def calendar(photos):
    c = base.Card()
    c.paste(base.flat(260, H, SOLID[WHITE], shapes))
    c.d.rectangle([260, 0, 263, H], fill=BLACK)
    c.text((286, 40), "12 月", "black", 44, RED, "lm")
    c.text((776, 42), "2026", "bold", 28, BLACK, "rm")
    x0, y0, cw, ch = 284, 82, 71, 64
    for i, day in enumerate("日一二三四五六"):
        c.text((x0 + cw * i + cw / 2, y0 + 8), day, "black", 20, RED if i in (0, 6) else BLACK, "mm")
    c.d.rectangle([284, 106, 780, 108], fill=BLACK)
    events = {8: ("週會", BLUE), 15: ("週會", BLUE), 21: ("牙醫", RED), 22: ("週會", BLUE), 24: ("聚餐", GREEN), 31: ("跨年", RED)}
    first = 2   # 2026-12-01 is a Tuesday
    for n in range(1, 32):
        k = n - 1 + first
        cx, cy = x0 + cw * (k % 7), y0 + 32 + ch * (k // 7)
        if n == 21:
            c.d.rounded_rectangle([cx + 2, cy, cx + cw - 3, cy + ch - 4], 8, fill=YELLOW)
        c.text((cx + 8, cy + 2), str(n), "black", 22, RED if k % 7 in (0, 6) else BLACK)
        if n in events:
            name, ink = events[n]
            c.d.rounded_rectangle([cx + 6, cy + 32, cx + 60, cy + 56], 5, fill=ink)
            c.text((cx + 33, cy + 44), name, "bold", 18, WHITE, "mm")
    save(c, "epd73-calendar")


MAKERS = (family, weather, calendar, timetable, solar_term, trip, painting, space)


def run(make, dirs):
    base.W, base.H, base.SHOW, base.dither = W, H, SHOW, dither
    base.OUT, photo_dir, base.FONT_DIR = dirs
    make({k: Image.open(f"{photo_dir}/{name}") for k, name in PHOTOS.items()})


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        for job in [pool.submit(run, make, sys.argv[1:4]) for make in MAKERS]:
            job.result()
