"""Images and carousels (1080x1350). The category decides template, colours, icon and label; a template can be overridden per post."""
from pathlib import Path
from types import SimpleNamespace
import categories, highlight, templates
from templates import slides

def code_dict(pack):
    if not pack.get("code"):
        return None
    lang = pack.get("code_lang", "python")
    return dict(lines=highlight.highlight(pack["code"], lang), lang=lang, note=pack.get("note", ""),
                output=pack.get("output", ""), filename="query.sql" if lang == "sql" else "snippet.py")

def make_ctx(title, bullets, source, name, handle, cat, series_no=None, cta=None, logo=None, template=None, code=None):
    code = code or {}
    tpl = template if template in templates.TEMPLATES else cat["template"]
    return SimpleNamespace(title=title, bullets=bullets, source=source or "", name=name, handle=handle,
                           cta=cta or "FOLLOW  \u2192", logo=logo, label=cat["label"], template=tpl, icon=cat["icon"],
                           c1=cat["c1"], c2=cat["c2"], accent=cat["accent"],
                           series_no=series_no if cat.get("numbered") else None,
                           code_lines=code.get("lines"), code_lang=code.get("lang"), note=code.get("note", ""),
                           output=code.get("output", ""), filename=code.get("filename", "snippet"))

def render(title, bullets, source, out_path, name="Tech News", handle="@yourhandle", category=None, series_no=None,
           cta=None, logo=None, template=None, code=None):
    ctx = make_ctx(title, bullets, source, name, handle, category or categories.get("general"), series_no, cta, logo,
                   template, code)
    img = templates.render(ctx)
    out = Path(out_path); out.parent.mkdir(exist_ok=True, parents=True)
    img.save(out, "JPEG", quality=92)   # Instagram requires JPEG
    return out

def render_carousel(pack, source, out_dir, stamp, name, handle, category, series_no=None, cta=None, logo=None, template=None):
    """Cover + content slides + CTA slide (2 to 10 images). Returns the list of files."""
    code = code_dict(pack)
    ctx = make_ctx(pack["title"], pack["points"][:3], source, name, handle, category, series_no, cta, logo,
                   template if template != "code" else None, None)            # cover never shows the editor
    full = make_ctx(pack["title"], pack["points"][:4], source, name, handle, category, series_no, cta, logo, template, code)
    full.title = pack["title"]
    return slides.build(full, pack, out_dir, stamp, save_cover=lambda: templates.render(ctx))
