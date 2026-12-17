"""Shared drawing helpers for all templates."""
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageChops
from config import ROOT

W, H, PAD = 1080, 1350, 80
BOLD = [ROOT / "assets" / "font-bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Helvetica.ttc"]
REG = [ROOT / "assets" / "font-regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
       "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "C:/Windows/Fonts/arial.ttf",
       "/System/Library/Fonts/Helvetica.ttc"]

MONO = [ROOT / "assets" / "font-mono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", "C:/Windows/Fonts/consola.ttf",
        "/System/Library/Fonts/Menlo.ttc"]

def mono(size):
    for p in MONO:
        try:
            return ImageFont.truetype(str(p), size)
        except OSError:
            continue
    return ImageFont.load_default(size)

def font(bold, size):
    for p in (BOLD if bold else REG):
        try:
            return ImageFont.truetype(str(p), size)
        except OSError:
            continue
    return ImageFont.load_default(size)

def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))

# ---------- background, glow, icons ----------
def background(c1, c2, accent, angle=0, grid=True):
    mask = Image.linear_gradient("L").rotate(angle).resize((W, H))        # rotate the square first, then stretch
    img = Image.composite(Image.new("RGB", (W, H), c2), Image.new("RGB", (W, H), c1), mask)
    if grid:                                                              # faint grid fading out of two corners
        lines = Image.new("L", (W, H), 0); d = ImageDraw.Draw(lines)
        for x in range(0, W, 90): d.line([(x, 0), (x, H)], fill=255, width=2)
        for y in range(0, H, 90): d.line([(0, y), (W, y)], fill=255, width=2)
        blob = ImageOps.invert(Image.radial_gradient("L")).resize((900, 900))
        fade = Image.new("L", (W, H), 0)
        fade.paste(blob, (W - 600, -300)); fade.paste(blob, (-300, H - 600))
        a = ImageChops.multiply(lines, fade).point(lambda v: int(v * 0.30))
        img.paste(Image.new("RGB", (W, H), accent), (0, 0), a)
    return img

def glow(img, shape_fn, color, radius=12, gain=1.7):
    layer = Image.new("L", (W, H), 0)
    shape_fn(ImageDraw.Draw(layer), 255)
    layer = layer.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * gain)))
    img.paste(Image.new("RGB", (W, H), color), (0, 0), layer)

def draw_icon(d, name, cx, cy, s, fill, width=None):
    w = width or max(4, s // 14)
    def R(x0, y0, x1, y1): return [int(cx + x0 * s), int(cy + y0 * s), int(cx + x1 * s), int(cy + y1 * s)]
    def P(x, y): return (int(cx + x * s), int(cy + y * s))
    rr = int(s * .05)
    if name == "chip":
        d.rounded_rectangle(R(-.26, -.26, .26, .26), radius=rr, outline=fill, width=w)
        d.rounded_rectangle(R(-.11, -.11, .11, .11), radius=rr // 2, outline=fill, width=w)
        for t in (-.15, 0, .15):
            d.line([P(t, -.26), P(t, -.40)], fill=fill, width=w); d.line([P(t, .26), P(t, .40)], fill=fill, width=w)
            d.line([P(-.26, t), P(-.40, t)], fill=fill, width=w); d.line([P(.26, t), P(.40, t)], fill=fill, width=w)
    elif name == "phone":
        d.rounded_rectangle(R(-.24, -.42, .24, .42), radius=int(s * .08), outline=fill, width=w)
        d.line([P(-.07, -.33), P(.07, -.33)], fill=fill, width=w)
        d.ellipse(R(-.035, .30, .035, .37), fill=fill)
    elif name == "shield":
        pts = [P(-.34, -.30), P(0, -.44), P(.34, -.30), P(.30, .10), P(0, .44), P(-.30, .10), P(-.34, -.30)]
        d.line(pts, fill=fill, width=w, joint="curve")
        d.line([P(-.14, 0), P(-.03, .12), P(.17, -.12)], fill=fill, width=w, joint="curve")
    elif name == "chart":
        for i, h in enumerate((.26, .52, .38)):
            x0 = -.30 + i * .22
            d.rounded_rectangle(R(x0, .30 - h, x0 + .14, .30), radius=int(s * .02), outline=fill, width=w)
        d.line([P(-.38, .34), P(.38, .34)], fill=fill, width=w)
    elif name == "app":
        for dx, dy in ((-.22, -.22), (.04, -.22), (-.22, .04), (.04, .04)):
            d.rounded_rectangle(R(dx, dy, dx + .18, dy + .18), radius=int(s * .035), outline=fill, width=w)
    elif name == "bulb":
        d.ellipse(R(-.22, -.40, .22, .04), outline=fill, width=w)
        d.line([P(-.10, .10), P(.10, .10)], fill=fill, width=w); d.line([P(-.07, .20), P(.07, .20)], fill=fill, width=w)
        d.line([P(-.12, .04), P(-.10, .10)], fill=fill, width=w); d.line([P(.12, .04), P(.10, .10)], fill=fill, width=w)
    elif name == "code":
        d.line([P(-.14, -.24), P(-.38, 0), P(-.14, .24)], fill=fill, width=w, joint="curve")
        d.line([P(.14, -.24), P(.38, 0), P(.14, .24)], fill=fill, width=w, joint="curve")
        d.line([P(.07, -.30), P(-.07, .30)], fill=fill, width=w)
    else:  # spark
        pts = [P(0, -.42), P(.09, -.09), P(.42, 0), P(.09, .09), P(0, .42), P(-.09, .09), P(-.42, 0), P(-.09, -.09), P(0, -.42)]
        d.line(pts, fill=fill, width=w, joint="curve")

def faint_icon(img, ctx, cx, cy, s, alpha=0.12):
    layer = Image.new("L", (W, H), 0)
    draw_icon(ImageDraw.Draw(layer), ctx.icon, cx, cy, s, 255, width=max(6, s // 12))
    img.paste(Image.new("RGB", (W, H), ctx.accent), (0, 0), layer.point(lambda v: int(v * alpha)))

def glow_icon(img, ctx, cx, cy, s):
    glow(img, lambda d, f: draw_icon(d, ctx.icon, cx, cy, s, f, width=max(6, s // 12)), ctx.accent, radius=14)
    draw_icon(ImageDraw.Draw(img), ctx.icon, cx, cy, s, ctx.accent, width=max(6, s // 12))

# ---------- text ----------
def accent_flags(words, limit=3):
    def score(i, w):
        if re.search(r"\d", w): return 3
        if w.isupper() and len(w) > 1: return 2
        return 1 if i > 0 and w[:1].isupper() else 0
    ranked = sorted(range(len(words)), key=lambda i: (score(i, words[i]), len(words[i])), reverse=True)
    pick = {i for i in ranked[:limit] if score(i, words[i]) > 0} or {max(range(len(words)), key=lambda i: len(words[i]))}
    return [i in pick for i in range(len(words))]

def wrap(tokens, fnt, maxw, draw):
    lines, cur = [], []
    for tok in tokens:
        if cur and draw.textlength(" ".join(t for t, _ in cur + [tok]), font=fnt) > maxw:
            lines.append(cur); cur = [tok]
        else:
            cur.append(tok)
    return lines + ([cur] if cur else [])

def draw_headline(d, ctx, y, x=PAD, maxw=W - 2 * PAD, sizes=range(104, 52, -4), max_lines=4,
                  align="left", base=(255, 255, 255), hi=None):
    hi = hi or ctx.accent
    words = ctx.title.split()
    tokens = list(zip(words, accent_flags(words)))
    for size in sizes:
        f = font(True, size)
        lines = wrap(tokens, f, maxw, d)
        if len(lines) <= max_lines:
            break
    for line in lines:
        wline = d.textlength(" ".join(t for t, _ in line), font=f)
        cx = x if align == "left" else x + (maxw - wline) / 2
        for w, h in line:
            d.text((cx, y), w, font=f, fill=hi if h else base)
            cx += d.textlength(w + " ", font=f)
        y += int(size * 1.18)
    return y

def layout_bullets(d, bullets, maxw, avail, sizes=range(40, 25, -2), gap=24):
    for size in sizes:
        f = font(False, size)
        wrapped = [wrap([(w, False) for w in b.split()], f, maxw, d) for b in bullets]
        total = sum(len(lines) * int(size * 1.3) + gap for lines in wrapped)
        if total <= avail:
            break
    return size, f, wrapped, total

def draw_bullets(d, ctx, y, x=PAD, maxw=W - 2 * PAD - 50, limit=H - 250, style="dot",
                 color=(225, 228, 238), accent=None, align="left", sizes=range(40, 25, -2)):
    accent = accent or ctx.accent
    size, f, wrapped, _ = layout_bullets(d, ctx.bullets, maxw, limit - y, sizes)
    for i, lines in enumerate(wrapped):
        tx = x
        if style == "dot":
            d.ellipse([x, y + size // 2 - 8, x + 16, y + size // 2 + 8], fill=accent); tx = x + 44
        elif style == "num":
            d.text((x, y), f"{i + 1:02d}", font=font(True, size), fill=accent); tx = x + int(size * 2.2)
        for ln in lines:
            text = " ".join(t for t, _ in ln)
            px = tx if align == "left" else x + (maxw - d.textlength(text, font=f)) / 2
            d.text((px, y), text, font=f, fill=color)
            y += int(size * 1.3)
        y += 24
    return y

# ---------- badge, corner name, footer ----------
def badge(img, ctx, x=PAD, y=64, center=False, solid=False, text_color=(10, 12, 20)):
    text = ctx.label + (f"  #{ctx.series_no}" if ctx.series_no else "")
    f = font(True, 30)
    d = ImageDraw.Draw(img)
    bw = d.textlength(text, font=f) + 56
    x0 = (W - bw) / 2 if center else x
    box = [x0, y, x0 + bw, y + 56]
    if solid:
        d.rounded_rectangle(box, radius=28, fill=ctx.accent)
        d.text((x0 + 28, y + 12), text, font=f, fill=text_color)
    else:
        glow(img, lambda dd, fl: dd.rounded_rectangle(box, radius=28, outline=fl, width=5), ctx.accent, radius=10)
        d.rounded_rectangle(box, radius=28, outline=ctx.accent, width=3)
        d.text((x0 + 28, y + 12), text, font=f, fill=(255, 255, 255))
    return int(box[3])

def corner(img, ctx, color=(150, 156, 175), y=78):
    if ctx.logo and Path(ctx.logo).exists():
        lg = Image.open(ctx.logo).convert("RGBA"); lg.thumbnail((220, 80))
        img.paste(lg, (W - PAD - lg.width, y - 14), lg)
        return
    d = ImageDraw.Draw(img); f = font(True, 26); t = ctx.name.upper()
    d.text((W - PAD - d.textlength(t, font=f), y), t, font=f, fill=color)

def footer(img, ctx, light=False):
    d = ImageDraw.Draw(img)
    if getattr(ctx, "source", ""):
        d.text((PAD, H - 212), f"Source: {ctx.source}", font=font(False, 28), fill=(110, 114, 130) if light else (150, 156, 175))
    box = [PAD, H - 165, W - PAD, H - 80]
    if light:
        d.rounded_rectangle(box, radius=26, fill=(20, 22, 31))
    else:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rounded_rectangle(box, radius=26, fill=(255, 255, 255, 24), outline=(255, 255, 255, 70), width=2)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"); d = ImageDraw.Draw(img)
    hf, cf = font(True, 34), font(True, 30)
    d.text((PAD + 32, H - 143), ctx.handle, font=hf, fill=(255, 255, 255))
    d.text((W - PAD - 32 - d.textlength(ctx.cta, font=cf), H - 141), ctx.cta, font=cf, fill=ctx.accent)
    return img
