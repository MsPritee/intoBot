"""'minimal' - light paper background, dark text, solid badge. (TECH TIPS)"""
from PIL import Image, ImageDraw
from .common import *

def render(ctx):
    paper, ink = (246, 244, 238), (20, 22, 31)
    deep = mix(ctx.accent, (0, 0, 0), .35)
    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 22, H], fill=ctx.accent)
    badge(img, ctx, x=PAD + 10, y=64, solid=True)
    corner(img, ctx, color=(120, 124, 140))
    y = draw_headline(d, ctx, 225, x=PAD + 10, maxw=W - 2 * PAD - 10, base=ink, hi=deep, max_lines=4)
    d.rectangle([PAD + 10, y + 8, PAD + 170, y + 18], fill=ctx.accent)
    draw_bullets(d, ctx, y + 60, x=PAD + 10, maxw=W - 2 * PAD - 110, style="num", color=(50, 54, 70), accent=deep)
    return footer(img, ctx, light=True)
