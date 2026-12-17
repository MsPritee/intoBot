"""Carousel slides: cover (the normal post look) + content slides + call-to-action slide."""
from copy import copy
from PIL import ImageDraw
from .common import *
from . import t_code

def _slide(ctx, kind, **kw):
    ctx = copy(ctx)
    ctx.__dict__.update(kw)
    img = background(ctx.c1, ctx.c2, ctx.accent)
    d = ImageDraw.Draw(img)
    badge(img, ctx, x=PAD, y=64)
    if getattr(ctx, "counter", None):
        f = font(True, 28); t = ctx.counter
        d.text((W - PAD - d.textlength(t, font=f), 80), t, font=f, fill=(150, 156, 175))
    return img, d, ctx

def point_slide(ctx, n, text, counter):
    img, d, c = _slide(ctx, "point", counter=counter, cta="SWIPE  \u2192", title=text)
    d.text((PAD, 230), f"{n:02d}", font=font(True, 330), fill=mix(c.c1, c.c2, .5), stroke_width=6, stroke_fill=c.accent)
    draw_headline(d, c, 640, max_lines=5, sizes=range(78, 44, -4))
    return footer(img, c)

def list_slide(ctx, counter):
    img, d, c = _slide(ctx, "list", counter=counter, cta="SWIPE  \u2192")
    d.text((PAD, 200), "HOW IT WORKS", font=font(True, 38), fill=c.accent)
    draw_bullets(d, c, 300, style="num", maxw=W - 2 * PAD - 110, sizes=range(46, 30, -2))
    return footer(img, c)

def code_slide(ctx, counter):
    img, d, c = _slide(ctx, "code", counter=counter, cta="SWIPE  \u2192")
    t_code.draw_code(img, c, 190, H - 250)
    return footer(img, c)

def cta_slide(ctx, outro, counter):
    img, d, c = _slide(ctx, "cta", counter=counter, cta="FOLLOW  \u2192", title=outro)
    glow_icon(img, c, W // 2, 470, 260)
    d = ImageDraw.Draw(img)
    y = draw_headline(d, c, 700, align="center", max_lines=3, sizes=range(84, 52, -4))
    f = font(True, 56); t = c.handle
    w = d.textlength(t, font=f) + 90
    d.rounded_rectangle([(W - w) / 2, y + 40, (W + w) / 2, y + 140], radius=50, fill=c.accent)
    d.text(((W - w) / 2 + 45, y + 56), t, font=f, fill=c.c1)
    d.text((PAD, y + 190), "", font=f)
    f2 = font(False, 34); t2 = "Save  \u00b7  Share  \u00b7  Follow"
    d.text(((W - d.textlength(t2, font=f2)) / 2, y + 175), t2, font=f2, fill=(180, 186, 205))
    return footer(img, c)

def build(cover_ctx, pack, out_dir, stamp, save_cover):
    """cover_ctx: the ctx used for the cover. Returns the list of slide files (cover first)."""
    from pathlib import Path
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    slides = [("cover", None)]
    has_code = bool(cover_ctx.code_lines)
    if has_code:
        slides += [("code", None), ("list", None)]
    else:
        slides += [("point", (i + 1, p)) for i, p in enumerate(pack["points"][:4])]
    slides.append(("cta", None))
    total = len(slides)
    paths = []
    for i, (kind, arg) in enumerate(slides, 1):
        counter = f"{i}/{total}"
        if kind == "cover":
            img = save_cover()
        elif kind == "code":
            img = code_slide(cover_ctx, counter)
        elif kind == "list":
            c = copy(cover_ctx); c.bullets = pack["points"][:4]
            img = list_slide(c, counter)
        elif kind == "point":
            img = point_slide(cover_ctx, arg[0], arg[1], counter)
        else:
            img = cta_slide(cover_ctx, pack["outro"], counter)
        p = out_dir / f"{stamp}-{i}.jpg"
        img.save(p, "JPEG", quality=92)
        paths.append(p)
    return paths
