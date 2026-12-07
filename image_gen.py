"""Phase 4: original 1080x1350 graphics with Pillow. Layout/palette rotate daily."""
import re
from datetime import date
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from config import ROOT, BRAND

W, H = 1080, 1350
# (gradient start, gradient end, accent colour)
PALETTES = [((10, 12, 30), (45, 10, 80), (0, 229, 255)),
            ((6, 22, 28), (10, 70, 80), (255, 196, 0)),
            ((24, 8, 12), (80, 14, 46), (255, 99, 132)),
            ((8, 10, 14), (24, 44, 100), (120, 255, 150))]
FONT_CANDIDATES = [ROOT / "assets" / "font-bold.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                   "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                   "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Helvetica.ttc"]
REG_CANDIDATES = [ROOT / "assets" / "font-regular.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                  "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                  "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc"]

def font(cands, size):
    for p in cands:
        try:
            return ImageFont.truetype(str(p), size)
        except OSError:
            continue
    return ImageFont.load_default(size)

def gradient(c1, c2, variant):
    mask = Image.linear_gradient("L").resize((W, H))
    mask = mask.rotate([0, 90, 180, 270][variant % 4], expand=False).resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), c2), Image.new("RGB", (W, H), c1), mask)

def accent_flags(words):
    flags = [bool(re.search(r"\d", w)) or (w.isupper() and len(w) > 1) or (i > 0 and w[:1].isupper())
             for i, w in enumerate(words)]
    if not any(flags):
        flags[max(range(len(words)), key=lambda i: len(words[i]))] = True
    return flags

def wrap(tokens, fnt, maxw, draw):
    lines, cur = [], []
    for tok in tokens:
        test = " ".join(t for t, _ in cur + [tok])
        if cur and draw.textlength(test, font=fnt) > maxw:
            lines.append(cur); cur = [tok]
        else:
            cur.append(tok)
    return lines + ([cur] if cur else [])

def render(title, bullets, source, out_path, day=None):
    d = day if day is not None else date.today().toordinal()
    c1, c2, accent = PALETTES[d % len(PALETTES)]
    layout = d % 3
    img = gradient(c1, c2, d // 3)
    draw = ImageDraw.Draw(img)
    pad = 80

    # logo: assets/logo.png if present, else a text wordmark
    logo = ROOT / "assets" / "logo.png"
    if logo.exists():
        lg = Image.open(logo).convert("RGBA"); lg.thumbnail((260, 90))
        img.paste(lg, (pad, 70), lg)
    else:
        draw.text((pad, 80), BRAND, font=font(FONT_CANDIDATES, 40), fill=accent)

    # accent decoration varies by layout
    if layout == 0:   draw.rectangle([pad, 170, pad + 140, 178], fill=accent)
    elif layout == 1: draw.rectangle([0, 0, 18, H], fill=accent)
    else:             draw.rectangle([0, H - 14, W, H], fill=accent)

    # headline: shrink font until it fits in <= 5 lines
    words = title.split()
    tokens = list(zip(words, accent_flags(words)))
    for size in range(104, 56, -4):
        hf = font(FONT_CANDIDATES, size)
        lines = wrap(tokens, hf, W - 2 * pad, draw)
        if len(lines) <= 5:
            break
    y = [230, 300, 210][layout]
    for line in lines:
        x = pad
        for w, hi in line:
            draw.text((x, y), w, font=hf, fill=accent if hi else (255, 255, 255))
            x += draw.textlength(w + " ", font=hf)
        y += int(size * 1.2)

    # bullets
    bf = font(REG_CANDIDATES, 38)
    y = max(y + 60, 760)
    for b in bullets:
        blines = wrap([(w, False) for w in b.split()], bf, W - 2 * pad - 50, draw)
        draw.ellipse([pad, y + 14, pad + 16, y + 30], fill=accent)
        for bl in blines:
            draw.text((pad + 44, y), " ".join(t for t, _ in bl), font=bf, fill=(225, 228, 238))
            y += 50
        y += 26

    sf = font(REG_CANDIDATES, 30)
    draw.text((pad, H - 110), f"Source: {source}", font=sf, fill=(150, 156, 175))
    draw.text((W - pad - draw.textlength("Follow for daily tech", font=sf), H - 110),
              "Follow for daily tech", font=sf, fill=accent)

    out = Path(out_path); out.parent.mkdir(exist_ok=True, parents=True)
    img.save(out, "JPEG", quality=92)   # Instagram requires JPEG
    return out
