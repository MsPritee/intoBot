"""Template registry. To add a template: create t_<name>.py with render(ctx) -> PIL image, register it here,
then point a category at it in categories.json ("template": "<name>")."""
from . import t_headline, t_center, t_split, t_card, t_minimal, t_code

TEMPLATES = {"headline": t_headline.render, "center": t_center.render, "split": t_split.render,
             "card": t_card.render, "minimal": t_minimal.render, "code": t_code.render}

def render(ctx):
    name = ctx.template if ctx.template in TEMPLATES else "headline"
    if name == "code" and not ctx.code_lines:        # nothing to show in the editor window
        name = "headline"
    return TEMPLATES[name](ctx)
