from django import template

from ..web_present import rial

register = template.Library()


@register.filter(name="rial")
def rial_filter(value):
    return rial(value)


@register.filter(name="rial_signed")
def rial_signed_filter(value):
    return rial(value, signed=True)
