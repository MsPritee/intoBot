"""'headline' - big left-aligned headline, big faint icon, dot bullets. (AI UPDATE, TECH NEWS)"""
from PIL import ImageDraw
from .common import *

def render(ctx):
    img = background(ctx.c1, ctx.c2, ctx.accent)
    faint_icon(img, ctx, W - 240, 800, 380, 0.10)
    d = ImageDraw.Draw(img)
    badge(img, ctx, x=PAD, y=64); corner(img, ctx)
    y = draw_headline(d, ctx, 230)
    draw_bullets(d, ctx, y + 50)
    return footer(img, ctx)
