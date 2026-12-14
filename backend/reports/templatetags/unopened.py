from django import template

from reports.mail import conversations
from reports.models import Report

register = template.Library()


@register.simple_tag
def unopened_reports():
    return Report.objects.filter(opened_at=None).count()


@register.simple_tag
def unopened_messages():
    """Conversations, because the list has one row for each."""
    return conversations().filter(is_unopened=True).count()
