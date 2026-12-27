"""Small helpers that pick wording from a template's own text model. A blank field keeps the original."""
import re

from django import template

register = template.Library()


def get(page, name, original):
    return getattr(page, name, "") or original


@register.filter
def label(field, page):
    return get(page, f"label_{field.name}", field.label)


@register.filter
def help_line(field, page):
    return get(page, f"help_{field.name}", field.help_text)


@register.filter
def editable(field, page):
    """A form field with its dropdown wording taken from the page's text model."""
    f, widget = field.field, field.field.widget
    if getattr(f, "empty_label", None):
        f.empty_label = get(page, f"empty_{field.name}", f.empty_label)
        widget.choices = f.choices
    elif hasattr(f, "choices"):
        key = lambda value: re.sub(r"\W+", "_", str(value)).strip("_").lower() or "blank"
        widget.choices = [(v, get(page, f"choice_{field.name}_{key(v)}", text)) for v, text in f.choices]
    return field


@register.filter
def status(item, page):
    return get(page, f"status_{item.status}", item.get_status_display())


@register.filter
def named(what, page):
    return get(page, f"what_{what}", what)


@register.filter
def warning_for(what, page):
    return get(page, f"warning_{what}", "")


@register.filter
def say(message, page):
    """Messages and form errors are written in the Base page text. {name} parts are kept."""
    text = str(message)
    for f in page._meta.fields:
        if f.name.startswith("msg_"):
            parts = re.split(r"\{(\w+)\}", f.default)
            pattern = "".join(f"(?P<{p}>.+?)" if i % 2 else re.escape(p) for i, p in enumerate(parts))
            match = re.fullmatch(pattern, text)
            if match:
                new = getattr(page, f.name) or f.default
                for name, value in match.groupdict().items():
                    new = new.replace("{%s}" % name, value)
                return new
    return text
