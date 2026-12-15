from django import template
from django.contrib.admin.views.main import PAGE_VAR

register = template.Library()


@register.simple_tag
def neighbor_page(cl, step):
    """The address of the previous (-1) or the next (1) page of a list, or nothing at its start or end."""
    number = cl.page_num + step
    return cl.get_query_string({PAGE_VAR: number}) if 1 <= number <= cl.paginator.num_pages else ""
