"""'split' - slanted accent block with a huge icon + label on top, headline below. (SECURITY ALERT)"""
from PIL import ImageDraw
from .common import *

def render(ctx):
    img = background(ctx.c1, ctx.c2, ctx.accent, grid=False)
    d = ImageDraw.Draw(img)
    d.polygon([(0, 0), (W, 0), (W, 380), (0, 480)], fill=ctx.accent)
    dark = ctx.c1
    draw_icon(d, ctx.icon, 245, 225, 300, dark, width=22)
    f = font(True, 26)
    d.text((470, 70), ctx.name.upper(), font=f, fill=mix(dark, ctx.accent, .35))
    y = 120
    for word in ctx.label.split():
        d.text((470, y), word, font=font(True, 74), fill=dark); y += 84
    if ctx.series_no:
        d.text((470, y + 4), f"#{ctx.series_no}", font=font(True, 54), fill=mix(dark, ctx.accent, .35))
    y = draw_headline(d, ctx, 535, max_lines=3, sizes=range(84, 52, -4))
    draw_bullets(d, ctx, y + 40)
    return footer(img, ctx)
