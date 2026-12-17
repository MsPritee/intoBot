"""'code' - dark editor window with syntax colours, optional output panel and a one-line note. (SQL / Python tips)"""
from PIL import ImageDraw
from .common import *

SYN = {"kw": (255, 121, 198), "str": (80, 250, 123), "num": (255, 184, 108), "com": (98, 114, 164),
       "fn": (139, 233, 253), "id": (248, 248, 242), "op": (255, 121, 198)}

def draw_code(img, ctx, top, max_bottom):
    """Draws the editor window (+ output + note) starting at `top`; returns the y where it ends."""
    d = ImageDraw.Draw(img)
    lines = ctx.code_lines
    out = [l for l in (ctx.output or "").splitlines()][:4]
    out_h = (30 + len(out) * 38 + 20) if out else 0
    note_h = 64 if ctx.note else 0
    max_win = max_bottom - top - out_h - note_h - 24
    inner_w = W - 2 * PAD - 60
    for size in range(52, 19, -2):
        f = mono(size)
        gutter = d.textlength("00", font=f) + 18
        widest = max(d.textlength("".join(t for t, _ in ln), font=f) for ln in lines)
        if widest + gutter <= inner_w and 84 + len(lines) * int(size * 1.5) + 24 <= max_win:
            break
    lh = int(size * 1.5)
    bottom = top + 84 + len(lines) * lh + 24
    d.rounded_rectangle([PAD, top, W - PAD, bottom], radius=30, fill=(13, 17, 28), outline=(60, 66, 86), width=2)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse([PAD + 30 + i * 38, top + 26, PAD + 52 + i * 38, top + 48], fill=c)
    nf = font(False, 26)
    d.text((W - PAD - 30 - d.textlength(ctx.filename, font=nf), top + 22), ctx.filename, font=nf, fill=(120, 126, 150))
    y = top + 84
    for i, ln in enumerate(lines, 1):
        d.text((PAD + 30, y), str(i), font=f, fill=(70, 76, 100))
        x = PAD + 30 + gutter
        for text, cls in ln:
            d.text((x, y), text, font=f, fill=SYN.get(cls, SYN["id"]))
            x += d.textlength(text, font=f)
        y += lh
    y = bottom
    if out:
        y += 14
        d.rounded_rectangle([PAD, y, W - PAD, y + out_h - 14], radius=22, fill=(8, 11, 20), outline=(60, 66, 86), width=2)
        d.text((PAD + 30, y + 14), "OUTPUT", font=font(True, 22), fill=ctx.accent)
        of = mono(28)
        for i, row in enumerate(out):
            d.text((PAD + 30, y + 46 + i * 38), row, font=of, fill=(200, 205, 220))
        y += out_h - 14
    if ctx.note:
        d.text((PAD, y + 22), "→ " + ctx.note, font=font(True, 30), fill=ctx.accent)
        y += note_h
    return y

def render(ctx):
    img = background(ctx.c1, ctx.c2, ctx.accent)
    d = ImageDraw.Draw(img)
    badge(img, ctx, x=PAD, y=64); corner(img, ctx)
    y = draw_headline(d, ctx, 190, max_lines=2, sizes=range(84, 48, -4)) if ctx.title else 170
    draw_code(img, ctx, y + 30, H - 250)
    return footer(img, ctx)
