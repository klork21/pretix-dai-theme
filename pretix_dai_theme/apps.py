from django.utils.translation import gettext_lazy as _

from . import __version__

try:
    from pretix.base.plugins import PluginConfig
except ImportError:
    raise RuntimeError("Dieses Plugin braucht pretix (>= 2024.1).")


class PluginApp(PluginConfig):
    # `default = True` + Lage in apps.py: NUR so findet Django 4+ die
    # AppConfig. Die erste Fassung lag in __init__.py und haengte sich an
    # `default_app_config` — das ist seit Django 4.1 tot, Django nahm eine
    # leere Standard-Config, pretix sah keine PretixPluginMeta, und das
    # Plugin fehlte in der Erweiterungs-Liste (Fund 08.09.).
    default = True
    name = "pretix_dai_theme"
    verbose_name = "D.AI Theme"

    class PretixPluginMeta:
        name = _("D.AI Theme")
        author = "LEVER"
        description = _("Schriften, Farben und Layout des D.AI-Ticketshops.")
        visible = True
        version = __version__
        category = "CUSTOMIZATION"
        compatibility = "pretix>=2024.1"

    def ready(self):
        from . import eine_mail, messung, signals  # noqa: F401
