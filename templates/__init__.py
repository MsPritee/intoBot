"""Template registry. To add a template: create t_<name>.py with render(ctx) -> PIL image, register it here,
then point a category at it in categories.json ("template": "<name>")."""
from . import t_headline, t_center, t_split, t_card, t_minimal

TEMPLATES = {"headline": t_headline.render, "center": t_center.render, "split": t_split.render,
             "card": t_card.render, "minimal": t_minimal.render}

def render(ctx):
    return TEMPLATES.get(ctx.template, TEMPLATES["headline"])(ctx)
