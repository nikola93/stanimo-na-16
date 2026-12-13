from django import template

register = template.Library()


@register.filter
def group_heading(cl, index):
    """The heading over a row of the list, if a new group starts there. See GroupedChangeList in admin.py."""
    return getattr(cl, "group_headings", {}).get(index)
