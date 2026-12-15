"""
Reichweitenmessung im Shop: Plausible, dieselbe Seite wie die Website.

WARUM NICHT DAS FERTIGE PLAUSIBLE-SKRIPT: Es meldet die volle Adresse
jeder Seite. Auf Bestellseiten steht darin der geheime Schluessel, mit
dem sich die Bestellung oeffnen laesst; auf Gutscheinseiten der Code.
Hier nennt deshalb der SERVER dem Skript einen bereinigten Pfad aus einer
festen Liste (`_seite`). Was nicht auf der Liste steht, wird nicht
gemeldet. Zugleich laeuft so kein fremdes Skript im Shop: messung.js
liegt bei uns und schickt nur vier Felder an die Plausible-Schnittstelle.

WANN EIN KAUF ZAEHLT: Wenn die Bestellung bezahlt ist UND der Browser, der
sie bezahlt hat, die Bestellseite sieht. `?paid=yes` allein reicht nicht:
PAYONE bestaetigt ueber einen eigenen Rueckruf, der auch erst nach der
Rueckkehr des Kaeufers eintreffen kann. Dann wartet messung.js kurz
(`data-warten`). Wer spaeter den Link aus der Mail oeffnet, zaehlt nicht.
Gemerkt wird das in der Shop-Sitzung, die es ohnehin gibt; es wird nichts
zusaetzlich auf dem Geraet gespeichert.
"""
import logging
from urllib.parse import urlsplit

from django.dispatch import receiver
from django.template.loader import get_template
from django.templatetags.static import static

from pretix.presale.signals import html_head, process_response

logger = logging.getLogger(__name__)

PLAUSIBLE = "https://plausible.io"
GEMELDET = "dai_messung_gemeldet"


def _plausible_domain(sender, request):
    """Die Website-Domain, wenn der Shop auf einer Subdomain davon laeuft.

    Sonst leer, und es wird nichts gemessen: So schicken Testumgebungen
    (localhost, andere Domains) nie Zahlen in die echte Statistik.
    """
    if sender.testmode or not sender.live:
        return ""
    website = urlsplit(str(sender.settings.get("imprint_url") or "")).hostname or ""
    website = website.removeprefix("www.")
    shop = request.get_host().split(":")[0]
    return website if website and shop.endswith("." + website) else ""


def _seite(request):
    """Der bereinigte Pfad, oder None, wenn die Seite nicht gemeldet wird."""
    treffer = request.resolver_match
    if treffer is None:
        return None
    if treffer.url_name == "event.index":
        return "/shop"
    if treffer.url_name == "event.redeem":
        return "/shop/gutschein"
    if treffer.url_name == "event.checkout":
        schritt = treffer.kwargs.get("step")
        return {
            "questions": "/shop/kasse/daten",
            "confirm": "/shop/kasse/pruefen",
        }.get(schritt)
    if treffer.url_name == "event.order":
        return "/shop/bestellung"
    return None


def _kauf(sender, request):
    """(kauf, warten) fuer die Bestellseite."""
    if request.resolver_match.url_name != "event.order":
        return False, False
    kwargs = request.resolver_match.kwargs
    order = sender.orders.filter(
        code=kwargs.get("order"), secret__iexact=kwargs.get("secret")
    ).first()
    if order is None:
        return False, False

    selbst_bezahlt = (
        request.session.get("payment_payone_order_secret") == order.secret
        or "paid" in request.GET
        or "thanks" in request.GET
    )
    gemeldet = request.session.get(GEMELDET, [])
    if not selbst_bezahlt or order.code in gemeldet:
        return False, False

    if order.status == order.STATUS_PAID:
        request.session[GEMELDET] = [*gemeldet, order.code][-20:]
        return True, False
    if order.status == order.STATUS_PENDING:
        return False, order.payments.filter(state="pending").exists()
    return False, False


@receiver(html_head, dispatch_uid="dai_theme_messung_head")
def add_messung(sender, request=None, **kwargs):
    # Auf der Zahlungsseite laeuft nichts, was dort nicht gebraucht wird
    # (PCI DSS 6.4.3, Hinweis in pretix' Signal-Doku).
    if request is None or getattr(request, "pci_dss_payment_page", False):
        return ""
    try:
        domain = _plausible_domain(sender, request)
        seite = _seite(request) if domain else None
        if not seite:
            return ""
        kauf, warten = _kauf(sender, request)
    except Exception:
        # Eine Statistik darf nie den Verkauf stoeren.
        logger.exception("Messung uebersprungen")
        return ""

    request._dai_messung = True
    return get_template("pretix_dai_theme/messung.html").render(
        {
            "js": static("pretix_dai_theme/messung.js"),
            "domain": domain,
            "seite": seite,
            "kauf": kauf,
            "warten": warten,
        }
    )


@receiver(process_response, dispatch_uid="dai_theme_messung_csp")
def allow_plausible(sender, request=None, response=None, **kwargs):
    """Erlaubt dem Browser die Verbindung zu Plausible, nur wo gemessen wird."""
    if not getattr(request, "_dai_messung", False):
        return response
    from pretix.base.middleware import _merge_csp, _parse_csp, _render_csp

    csp = (
        _parse_csp(response["Content-Security-Policy"])
        if "Content-Security-Policy" in response
        else {}
    )
    _merge_csp(csp, {"connect-src": [PLAUSIBLE]})
    response["Content-Security-Policy"] = _render_csp(csp)
    return response
