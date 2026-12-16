"""Draws every Lejja brand picture from one place.

Run from the lejja_backend folder (needs Pillow: pip install pillow):

    python tools/make_brand.py

It writes:
  static/img: favicon mark, PWA and Apple touch icons, and the link share cards
  ../lejja_app/assets/images/logo.png
  ../lejja_app/android/app/src/main/res: launcher icons (classic and adaptive) and splash pictures
  ../lejja_app/ios/Runner/Assets.xcassets: app icons and the launch picture

The mark is the same drawing as the {% logo %} tag and the app's LejjaLogo widget.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.normpath(os.path.join(HERE, "..", "lejja_app"))
STATIC = os.path.join(HERE, "static", "img")
FONTS = os.path.join(APP, "assets", "fonts")

NAVY = (11, 22, 48)
PAPER = (244, 242, 238)
NIGHT = (6, 11, 24)
WHITE = (255, 255, 255)
RED = (200, 16, 46)
INK = (20, 26, 38)
MUTED = (100, 107, 122)
SS = 4  # supersampling for smooth edges


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONTS, f"PlusJakartaSans-{weight}.ttf"), size)


def _line(d, pts, width, fill):
    """A stroke with round caps and joins."""
    d.line(pts, fill=fill, width=int(round(width)), joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def draw_mark(d, ox, oy, size, box=NAVY, mark=WHITE, with_box=True, tag=True):
    """The Lejja mark on a 24 unit grid, drawn at (ox, oy) with the given size."""
    k = size / 24
    if with_box:
        d.rounded_rectangle((ox, oy, ox + size, oy + size), radius=7 * k, fill=box)
    _line(d, [(ox + 8 * k, oy + 6.2 * k), (ox + 8 * k, oy + 16.8 * k), (ox + 16.6 * k, oy + 16.8 * k)], 2.3 * k, mark)
    faint = tuple(int(m * .5 + b * .5) for m, b in zip(mark, box)) if with_box else mark
    _line(d, [(ox + 11.6 * k, oy + 10.4 * k), (ox + 15.8 * k, oy + 10.4 * k)], 1.6 * k, faint)
    _line(d, [(ox + 11.6 * k, oy + 13.6 * k), (ox + 14.8 * k, oy + 13.6 * k)], 1.6 * k, faint)
    if tag:
        cx, cy = ox + 17.4 * k, oy + 6.6 * k
        a = math.radians(-14)
        w, h = 4.8 * k / 2, 3 * k / 2
        corners = [(-w, -h), (w, -h), (w, h), (-w, h)]
        pts = [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in corners]
        d.polygon(pts, fill=RED)


def mark_image(px, box=NAVY, mark=WHITE, bg=None, inset=0.0, with_box=True, tag=True):
    """A square picture of the mark; inset is the share of the side left empty around it."""
    big = px * SS
    img = Image.new("RGBA", (big, big), bg + (255,) if bg else (0, 0, 0, 0))
    side = big * (1 - 2 * inset)
    off = (big - side) / 2
    draw_mark(ImageDraw.Draw(img), off, off, side, box, mark, with_box, tag)
    return img.resize((px, px), Image.LANCZOS)


def save(img, path, **kw):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, **kw)
    return path


def web_icons():
    save(mark_image(96), os.path.join(STATIC, "lejja-mark.png"))
    save(mark_image(192), os.path.join(STATIC, "icon-192.png"))
    save(mark_image(512), os.path.join(STATIC, "icon-512.png"))
    # Apple rounds the corners itself, so the touch icon is a full square.
    save(mark_image(180, bg=NAVY, inset=0.0).convert("RGB"), os.path.join(STATIC, "apple-touch-icon.png"))


def wrap(text, f, width, d):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if d.textlength(test, font=f) <= width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


CARDS = {
    "lejja-site": ("Lejja", "Review and organise your business with certainty.", "Sales, stock, expenses and credit for retail and wholesale shops"),
    "lejja-shop": ("Lejja", "Sign in to your shop", "Record sales, stock and expenses on a phone or a computer"),
    "lejja-office": ("Lejja", "Lejja management", "For the Lejja team only"),
    "lejja-app": ("Lejja", "Download the Lejja app", "For Android and iPhone. Keeps working when the internet is off"),
}


def share_card(name, brand, title, line):
    W, H = 1200, 630
    img = Image.new("RGB", (W * 2, H * 2), PAPER)
    d = ImageDraw.Draw(img)
    s = 2
    # The navy panel on the right with the mark.
    d.rounded_rectangle((760 * s, 60 * s, 1140 * s, 570 * s), radius=40 * s, fill=NAVY)
    draw_mark(d, 860 * s, 225 * s, 180 * s, box=NAVY, mark=WHITE)
    # A few faint ledger lines inside the panel.
    for i, y in enumerate((440, 474, 508)):
        d.rounded_rectangle((820 * s, y * s, (1080 - i * 60) * s, (y + 10) * s), radius=5 * s, fill=(36, 48, 76))
    # Text on the left.
    draw_mark(d, 72 * s, 72 * s, 52 * s)
    d.text((138 * s, 76 * s), brand, font=font("ExtraBold", 40 * s), fill=INK)
    big = font("ExtraBold", 58 * s)
    y = 200 * s
    for ln in wrap(title, big, 620 * s, d)[:3]:
        d.text((72 * s, y), ln, font=big, fill=INK)
        y += 72 * s
    small = font("Medium", 27 * s)
    y += 18 * s
    for ln in wrap(line, small, 620 * s, d)[:2]:
        d.text((72 * s, y), ln, font=small, fill=MUTED)
        y += 38 * s
    d.rounded_rectangle((72 * s, 530 * s, 152 * s, 538 * s), radius=4 * s, fill=RED)
    img = img.resize((W, H), Image.LANCZOS)
    path = os.path.join(STATIC, "share", f"{name}.jpg")
    for q in (86, 80, 74, 68):
        save(img, path, quality=q, optimize=True, progressive=True)
        if os.path.getsize(path) < 100_000:
            break
    return path


DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}


def android():
    res = os.path.join(APP, "android", "app", "src", "main", "res")
    for name, f in DENSITIES.items():
        # Classic icon (48dp) for phones before Android 8.
        save(mark_image(round(48 * f), inset=0.04), os.path.join(res, f"mipmap-{name}", "ic_launcher.png"))
        # Adaptive icon parts (108dp, the mark sits in the 66dp safe circle).
        save(mark_image(round(108 * f), mark=WHITE, inset=0.22, with_box=False), os.path.join(res, f"mipmap-{name}", "ic_launcher_foreground.png"))
        save(mark_image(round(108 * f), mark=WHITE, inset=0.22, with_box=False, tag=False), os.path.join(res, f"mipmap-{name}", "ic_launcher_monochrome.png"))
        # Splash: the mark at 96dp, light and dark.
        save(mark_image(round(96 * f)), os.path.join(res, f"drawable-{name}", "splash_logo.png"))
        save(mark_image(round(96 * f), box=WHITE, mark=NAVY), os.path.join(res, f"drawable-night-{name}", "splash_logo.png"))
        # Android 12 and later: a 288dp picture with the mark at 96dp in the middle.
        save(mark_image(round(288 * f), inset=1 / 3), os.path.join(res, f"drawable-{name}", "android12_splash.png"))
        save(mark_image(round(288 * f), box=WHITE, mark=NAVY, inset=1 / 3), os.path.join(res, f"drawable-night-{name}", "android12_splash.png"))


IOS_ICONS = [(20, 1), (20, 2), (20, 3), (29, 1), (29, 2), (29, 3), (40, 1), (40, 2), (40, 3), (60, 2), (60, 3), (76, 1), (76, 2), (83.5, 2), (1024, 1)]


def ios():
    xc = os.path.join(APP, "ios", "Runner", "Assets.xcassets")
    for pt, scale in IOS_ICONS:
        px = round(pt * scale)
        label = f"{pt:g}x{pt:g}"
        # Apple refuses icons with transparency.
        save(mark_image(px, bg=NAVY).convert("RGB"), os.path.join(xc, "AppIcon.appiconset", f"Icon-App-{label}@{scale}x.png"))
    for scale, suffix in ((1, ""), (2, "@2x"), (3, "@3x")):
        save(mark_image(96 * scale), os.path.join(xc, "LaunchImage.imageset", f"LaunchImage{suffix}.png"))


def main():
    web_icons()
    for name, (brand, title, line) in CARDS.items():
        path = share_card(name, brand, title, line)
        print(f"{path}  {os.path.getsize(path) // 1024} KB")
    save(mark_image(96), os.path.join(APP, "assets", "images", "logo.png"))
    if os.path.isdir(os.path.join(APP, "android")):
        android()
    if os.path.isdir(os.path.join(APP, "ios")):
        ios()
    print("Done.")


if __name__ == "__main__":
    sys.exit(main())
