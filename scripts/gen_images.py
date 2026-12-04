"""Generate favicon set + og:image for masjidlabis.my"""
from PIL import Image, ImageDraw, ImageFont
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = REPO        # favicon.ico goes to repo root
IMG = os.path.join(OUT, "images")
logo = Image.open(os.path.join(IMG, "logo.png")).convert("RGBA")

# Brand colours from site (theme-color #FFFDD0 cream, gold accent)
CREAM = (255, 253, 208, 255)
DARK  = (26, 58, 46, 255)      # deep green used on dark sections
GOLD  = (201, 162, 39, 255)    # gold accent

def fit(im, box):
    im = im.copy()
    im.thumbnail(box, Image.LANCZOS)
    return im

# ---------- FAVICON ----------
def make_favicon(size, bg=DARK, pad_ratio=0.14, out=None):
    canvas = Image.new("RGBA", (size, size), (0,0,0,0))
    d = ImageDraw.Draw(canvas)
    r = int(size * 0.22)
    # rounded square background
    d.rounded_rectangle([0,0,size-1,size-1], radius=r, fill=bg)
    pad = int(size * pad_ratio)
    inner = size - 2*pad
    lg = fit(logo, (inner, inner))
    # If logo has no visible pixels on dark (i.e. dark logo), keep as is; centre it
    x = (size - lg.width)//2
    y = (size - lg.height)//2
    canvas.alpha_composite(lg, (x, y))
    if out:
        canvas.save(out)
    return canvas

# Multi-size .ico + PNGs
make_favicon(32, out=os.path.join(IMG, "favicon-32.png"))
make_favicon(16, out=os.path.join(IMG, "favicon-16.png"))
make_favicon(180, bg=CREAM, pad_ratio=0.12, out=os.path.join(IMG, "apple-touch-icon.png"))
# ico with both light & dark handled by cream bg for tab clarity
ico = make_favicon(256, bg=DARK, pad_ratio=0.10)
ico.save(os.path.join(OUT, "favicon.ico"), sizes=[(16,16),(32,32),(48,48),(64,64)])

# ---------- OG IMAGE 1200x630 ----------
W, H = 1200, 630
og = Image.new("RGBA", (W, H), DARK)
d = ImageDraw.Draw(og)

# subtle gradient background (dark green -> slightly lighter)
for y in range(H):
    t = y / H
    r = int(DARK[0] + (40 - DARK[0]) * t)
    g = int(DARK[1] + (92 - DARK[1]) * t)
    b = int(DARK[2] + (74 - DARK[2]) * t)
    d.line([(0,y),(W,y)], fill=(r,g,b,255))

# gold accent bar top + bottom
d.rectangle([0,0,W,10], fill=GOLD)
d.rectangle([0,H-10,W,H], fill=GOLD)

# Arabic-style decorative corner arcs (simple)
for cx, cy in [(0,0),(W,0),(0,H),(W,H)]:
    d.ellipse([cx-180, cy-180, cx+180, cy+180], outline=(GOLD[0],GOLD[1],GOLD[2],60), width=3)

# Logo on left in a cream circular badge
badge = 300
circ = Image.new("RGBA", (badge,badge), (0,0,0,0))
dc = ImageDraw.Draw(circ)
dc.ellipse([0,0,badge-1,badge-1], fill=CREAM)
lg = fit(logo, (int(badge*0.72), int(badge*0.72)))
circ.alpha_composite(lg, ((badge-lg.width)//2, (badge-lg.height)//2))
og.alpha_composite(circ, (90, (H-badge)//2))

# Text
def font(sz, bold=True):
    for name in (["arialbd.ttf","segoeuib.ttf","DejaVuSans-Bold.ttf"] if bold else ["arial.ttf","DejaVuSans.ttf"]):
        for base in [r"C:\Windows\Fonts", "/usr/share/fonts/truetype"]:
            p = os.path.join(base, name)
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
    return ImageFont.load_default()

f_title = font(72)
f_sub   = font(38, bold=False)
f_small = font(30, bold=False)

tx = 90 + badge + 60
# draw text with manual wrap
def draw_text_lines(draw, xy, lines, fnt, fill, spacing=14):
    x, y = xy
    for ln in lines:
        draw.text((x,y), ln, font=fnt, fill=fill)
        bbox = draw.textbbox((x,y), ln, font=fnt)
        y = bbox[3] + spacing
    return y

title_lines = ["Masjid Bandar", "Labis"]
y = 150
y = draw_text_lines(d, (tx, y), title_lines, f_title, (255,255,255,255), spacing=6)
# gold underline
d.rectangle([tx, y+8, tx+520, y+14], fill=GOLD)
y += 40
sub_lines = ["Laman rasmi · Segamat, Johor", "Waktu solat · Aktiviti · Sumbangan"]
y = draw_text_lines(d, (tx, y), sub_lines, f_sub, (235,232,210,255), spacing=10)

# small cap: JAINJ line
draw_text_lines(d, (tx, H-110), ["Di bawah seliaan Pejabat Kadi Daerah Segamat · JAINJ"],
                f_small, (201,162,39,255))

og.convert("RGB").save(os.path.join(IMG, "og-image.jpg"), "JPEG", quality=88)
og.convert("RGB").save(os.path.join(IMG, "og-image.png"))

print("DONE")
for f in ["favicon.ico","images/favicon-16.png","images/favicon-32.png","images/apple-touch-icon.png","images/og-image.jpg","images/og-image.png"]:
    p = os.path.join(OUT, f)
    print(f, os.path.getsize(p), "bytes")
