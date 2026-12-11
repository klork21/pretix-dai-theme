"""
Drei Andockpunkte in pretix' Shop-Seiten, dazu das Mail-Design
(`register_html_mail_renderers`, siehe mail.py):

- `html_head` haengt Schriften, unser CSS und ein kleines Skript in den
  <head> jeder Seite.
- `html_footer` haengt den Pflichthinweis zu den Preisen unter jede
  Seite.
- `html_page_header` setzt den Kopf mit Kalenderblatt — dasselbe Bild wie
  `TicketKopf` im Widget auf daifestival.dance. Das Logo stand hier bis
  zum 15.09.; `logo.png` liegt noch im static-Ordner, falls es
  zurueckkommen soll.

Der fruehere dritte Haken (sass_postamble) existiert in pretix 2026.x
nicht mehr — sein Import liess beim ersten ECHTEN Laden des Plugins
(08.09., nach dem apps.py-Fix) alle Web-Worker sterben. Das Styling ist
deshalb reines CSS in static/pretix_dai_theme/dai.css; Design-Aenderungen
dort, danach Container-Rebuild (local/README).
"""
from django.dispatch import receiver
from django.template.loader import get_template
from django.templatetags.static import static
from django.utils.translation import get_language, gettext

from pretix.base.signals import register_html_mail_renderers
from pretix.presale.signals import footer_link, html_footer, html_head, html_page_header


@receiver(html_head, dispatch_uid="dai_theme_html_head")
def add_head(sender, request=None, **kwargs):
    tpl = get_template("pretix_dai_theme/head.html")
    return tpl.render(
        {
            "css": static("pretix_dai_theme/dai.css"),
            "js": static("pretix_dai_theme/dai.js"),
        }
    )


@receiver(html_page_header, dispatch_uid="dai_theme_page_header")
def add_page_header(sender, request=None, **kwargs):
    """Logo und Kalenderblatt-Kopf auf jeder Shop-Seite.

    DAS DATUM KOMMT AUS DEM EVENT, nicht aus einer festen Zeichenkette:
    Wird der Termin in pretix verschoben, wandert das Kalenderblatt mit.
    Fehlt es (oder ist `sender` kein Event, etwa auf der
    Veranstalter-Uebersicht), rendert das Template nur das Logo — das
    CSS blendet pretix' eigene Titelzeile nur dort aus, wo unser Kopf
    tatsaechlich steht.
    """
    shop_url = ""
    try:
        from pretix.multidomain.urlreverse import eventreverse

        shop_url = eventreverse(sender, "presale:event.index")
    except Exception:
        # Ohne Link steht der Name eben als Text da. Ein kaputter Kopf
        # waere schlimmer als ein fehlender Rueckweg.
        shop_url = ""

    tpl = get_template("pretix_dai_theme/page_header.html")
    return tpl.render(
        {
            "event": sender,
            "shop_url": shop_url,
            **_partner_band(),
        }
    )


def _partner_band():
    """Das Partner-Band unter dem Kopf: BW-Bank GiroXtend auf jeder Seite.

    WARUM HIER UND NICHT IM TEMPLATE UEBERSETZT: Die Saetze enthalten ein
    Prozentzeichen; Djangos `{% trans %}` laesst solche Literale still
    unuebersetzt (siehe add_footer). Die Sprache kommt deshalb direkt aus
    der aktiven Sprache der Anfrage — Deutsch (Sie und Du) oder Englisch.
    """
    from django.utils.translation import get_language

    deutsch = (get_language() or "de").startswith("de")
    return {
        "partner_logo": static("pretix_dai_theme/bw-bank-giroxtend-weiss.png"),
        "partner_label": "Tickets powered by",
        "partner_angebot": (
            "GiroXtend-Kund:innen sparen 30 % mit ihrem Code"
            if deutsch
            else "GiroXtend customers save 30% with their code"
        ),
    }


@receiver(html_footer, dispatch_uid="dai_theme_html_footer")
def add_footer(sender, request=None, **kwargs):
    """Der Preishinweis, auf jeder Seite des Shops.

    WARUM `html_footer` UND NICHT `front_page_bottom`: Der Hinweis ist
    eine Pflichtangabe zu den Preisen und muss deshalb auch dort stehen,
    wo bezahlt wird — im Warenkorb, im Checkout, auf der Bestellseite.
    `front_page_bottom` gaebe es nur auf der Produktliste.

    DAS THEME NENNT KEINE ZAHL AUS EINER RECHNUNG. Was der Kunde zahlt,
    sagt pretix; hier stehen nur die Saetze, die in jedem Betrag
    stecken. Der Text ist statisch, er rechnet nichts und liest nichts
    aus.

    UEBERSETZT WIRD HIER, NICHT IM TEMPLATE: Djangos `{% trans %}`
    uebersetzt Literale mit einem Prozentzeichen nicht — der Satz
    bliebe stumm englisch, ohne dass irgendwo ein Fehler auftaucht
    (nachgestellt am 25.09.: „Total" wird uebersetzt, „… 7% VAT …"
    nicht). `gettext()` aus Python heraus hat das Problem nicht.
    """
    hinweis = gettext("All prices include 7% VAT and a 3.5% service fee.")

    # Der Zustimmungssatz wird mit den Adressen der Rechtstexte gefuellt.
    # Sie stehen in den Event-Einstellungen; fehlt eine, bleibt der Link
    # weg statt ins Leere zu zeigen.
    agb = f"{_website(sender)}/terms" if _website(sender) else ""
    datenschutz = str(sender.settings.get("privacy_url") or "") if sender else ""
    zustimmung = _zustimmungstext(agb, datenschutz)

    return get_template("pretix_dai_theme/price_note.html").render(
        {"hinweis": hinweis, "zustimmung": zustimmung}
    )


def _website(sender):
    """Die Adresse der Website, abgeleitet aus dem Impressums-Link.

    So steht die Domain an genau einer Stelle — in den
    Event-Einstellungen — und nicht zusaetzlich hier im Code.
    """
    # str(): seit pretix 2026.8 ist die Impressums-Adresse je Sprache
    # hinterlegbar und kommt als LazyI18nString — der kennt kein endswith,
    # und der ganze Shop antwortete mit Fehler 500 (gefunden 13.10.).
    url = str((getattr(sender, "settings", None) and sender.settings.get("imprint_url")) or "")
    return url.rsplit("/", 1)[0] if url.endswith("/imprint") else ""


def _zustimmungstext(agb, datenschutz):
    """Der Satz ueber dem Bestell-Knopf, mit Links wo vorhanden."""
    from django.utils.html import format_html

    if agb and datenschutz:
        return format_html(
            gettext(
                'By clicking "Place binding order" you agree to our '
                '<a href="{agb}" target="_blank" rel="noopener">terms and conditions</a> '
                'and confirm that you have read the '
                '<a href="{datenschutz}" target="_blank" rel="noopener">privacy notice</a>.'
            ),
            agb=agb,
            datenschutz=datenschutz,
        )
    return gettext(
        'By clicking "Place binding order" you agree to our terms and '
        "conditions and confirm that you have read the privacy notice."
    )


@receiver(register_html_mail_renderers, dispatch_uid="dai_theme_mail_renderer")
def add_mail_renderer(sender, **kwargs):
    from .mail import DaiMailRenderer

    return DaiMailRenderer


@receiver(footer_link, dispatch_uid="dai_theme_footer_link")
def add_footer_link(sender, request=None, **kwargs):
    """Die AGB in der Fusszeile, neben Datenschutz und Impressum."""
    seite = _website(sender)
    de = (get_language() or "").startswith("de")
    name = "AGB" if de else "Terms"
    return [{"label": name, "url": seite + "/terms"}] if seite else []
