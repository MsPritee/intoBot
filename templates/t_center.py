"""'center' - centred layout with a glowing icon between headline and bullets. (GADGET NEWS)"""
from PIL import ImageDraw
from .common import *

def render(ctx):
    img = background(ctx.c1, ctx.c2, ctx.accent)
    d = ImageDraw.Draw(img)
    badge(img, ctx, center=True, y=64)
    f = font(True, 24); t = ctx.name.upper()
    d.text(((W - d.textlength(t, font=f)) / 2, 142), t, font=f, fill=(150, 156, 175))
    y = draw_headline(d, ctx, 205, align="center", max_lines=3, sizes=range(96, 52, -4))
    limit, maxw = H - 250, W - 2 * PAD - 40
    _, _, _, total = layout_bullets(d, ctx.bullets, maxw, limit - (y + 40), sizes=range(34, 25, -2))
    left = (limit - (y + 40)) - total
    if left >= 250:                                   # enough room for the illustration
        r = min(105, (left - 70) // 2)
        cy = y + 30 + r
        glow_icon(img, ctx, W // 2, cy, int(r * 1.8))
        d = ImageDraw.Draw(img)
        y = cy + r + 20
    draw_bullets(d, ctx, y + 30, x=PAD, maxw=W - 2 * PAD, style="none", align="center", sizes=range(34, 25, -2))
    return footer(img, ctx)
