"""'card' - headline inside a translucent card with numbered points. (TECH BUSINESS, APP & SOFTWARE)"""
from PIL import Image, ImageDraw
from .common import *

def render(ctx):
    img = background(ctx.c1, ctx.c2, ctx.accent, angle=90)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle([60, 140, W - 60, H - 250], radius=44, fill=(255, 255, 255, 20),
                                         outline=(255, 255, 255, 60), width=2)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    faint_icon(img, ctx, W - 190, 208, 120, 0.55)
    d = ImageDraw.Draw(img)
    corner(img, ctx, y=70)
    badge(img, ctx, x=110, y=180)
    y = draw_headline(d, ctx, 275, x=110, maxw=W - 220, max_lines=4, sizes=range(88, 52, -4))
    d.line([(110, y + 14), (W - 110, y + 14)], fill=(255, 255, 255, 60), width=2)
    draw_bullets(d, ctx, y + 44, x=110, maxw=W - 220 - 90, limit=H - 280, style="num")
    return footer(img, ctx)
