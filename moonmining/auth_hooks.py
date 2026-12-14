"""Hooks for Alliance Auth like the sidebar menu entry."""

from typing_extensions import override

from django.utils.translation import gettext_lazy as _

from allianceauth import hooks
from allianceauth.services.hooks import MenuItemHook, UrlHook

from moonmining import __title__, urls


class MoonMenu(MenuItemHook):
    """Menu entry shown only to users with access."""

    def __init__(self):
        """Create the menu entry."""
        MenuItemHook.__init__(
            self,
            _(__title__),
            "fas fa-moon fa-fw",
            "moonmining:index",
            navactive=["moonmining:"],
        )

    @override
    def render(self, request):
        if request.user.has_perm("moonmining.basic_access"):
            return MenuItemHook.render(self, request)
        return ""


@hooks.register("menu_item_hook")
def register_menu():
    """Register the menu entry."""
    return MoonMenu()


@hooks.register("url_hook")
def register_url():
    """Register the app's URLs."""
    return UrlHook(urls, "moonmining", r"^moonmining/")
