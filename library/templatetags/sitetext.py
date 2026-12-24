from django import template
from library.models import SiteText

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, page, original):
    """Show the admin's wording for this text, or the original if it was not changed."""
    cache = context.render_context.dicts[0]          # one query per page load
    if "site_text" not in cache:
        cache["site_text"] = {(r.page, r.original): r.text for r in SiteText.objects.all()}
    return cache["site_text"].get((page, original)) or original
