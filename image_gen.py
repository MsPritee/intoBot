"""Phase 4: original 1080x1350 graphics. The category decides template, colours, icon and label."""
from pathlib import Path
from types import SimpleNamespace
import categories, templates

def render(title, bullets, source, out_path, name="Tech News", handle="@yourhandle",
           category=None, series_no=None, cta=None, logo=None):
    cat = category or categories.get("general")
    ctx = SimpleNamespace(title=title, bullets=bullets, source=source, name=name, handle=handle,
                          cta=cta or "FOLLOW  \u2192", logo=logo, label=cat["label"], template=cat["template"],
                          icon=cat["icon"], c1=cat["c1"], c2=cat["c2"], accent=cat["accent"],
                          series_no=series_no if cat.get("numbered") else None)
    img = templates.render(ctx)
    out = Path(out_path); out.parent.mkdir(exist_ok=True, parents=True)
    img.save(out, "JPEG", quality=92)   # Instagram requires JPEG
    return out
