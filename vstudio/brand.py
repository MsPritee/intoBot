"""Branding preview: shows how the handle, channel name and the background initials will look, before any video is made."""
from PIL import Image, ImageDraw
from templates.common import font

def video_mock(acc, cat, out):
    """A 540x960 mock of the maths video background (same positions as video/math.html)."""
    W, H = 1080, 1920
    mask = Image.linear_gradient("L").resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), cat["c2"]), Image.new("RGB", (W, H), cat["c1"]), mask)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.ellipse([260, 700, 820, 1260], outline=(255, 255, 255, 23), width=12)                       # the faint ring in the background
    f = font(True, 230 if len(acc["initials"]) < 3 else 170)
    d.text(((W - d.textlength(acc["initials"], font=f)) / 2, 880 if len(acc["initials"]) < 3 else 910), acc["initials"], font=f, fill=(255, 255, 255, 23))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"); d = ImageDraw.Draw(img)
    d.text((70, 92), acc["handle"], font=font(True, 28), fill=(205, 214, 235))                      # handle: top-left
    t = f"{cat['label']}  #1"; d.text((W - 70 - d.textlength(t, font=font(True, 26)), 92), t, font=font(True, 26), fill=(190, 200, 225))
    ef = font(True, 170); et = "12 × 13"; d.text(((W - d.textlength(et, font=ef)) / 2, 330), et, font=ef, fill=cat["accent"])
    d.rounded_rectangle([60, 1300, W - 60, 1440], radius=30, fill=(2, 6, 23))
    t = "Right box mein sirf ek seat hai!"; d.text(((W - d.textlength(t, font=font(True, 52))) / 2, 1340), t, font=font(True, 52), fill=(255, 255, 255))
    t = acc["handle"]; w = d.textlength(t, font=font(True, 44)) + 90
    d.rounded_rectangle([(W - w) / 2, 1500, (W + w) / 2, 1580], radius=40, outline=(45, 226, 230), width=4)
    d.text(((W - w) / 2 + 45, 1512), t, font=font(True, 44), fill=(45, 226, 230))                  # handle on the last screen
    out_img = img.resize((540, 960)); out_img.save(out, "JPEG", quality=90)
    return out
